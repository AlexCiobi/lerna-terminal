// boxe: muzica de pe Mac prin USB (921600, canta.py) sau prin Wi-Fi (TCP 7000, canta_wifi.py) -> DAC D25 + D26 -> PAM8610
// fara Wi-Fi-ul de acasa face retea proprie: Lerna-boxe / CHANGE_ME, IP 192.168.4.1
// pe Mac: uv run python canta_wifi.py melodie.m4a [volum]
// are si ArduinoOTA: data viitoare se poate urca cod fara USB (lerna.local)
#include <WiFi.h>
#include <ESPmDNS.h>
#include <ArduinoOTA.h>
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
#include "driver/dac_continuous.h"
#include "secrets.h"

Adafruit_ST7735 tft(&SPI, 5, 4, 22);
dac_continuous_handle_t dac;
WiFiServer srv(7000);
bool acasa = false;
String ip;
uint8_t buf[1024];

void scrie(const char *a, const char *b) {
  tft.fillScreen(0x0000);
  tft.setTextColor(0x4DFF);  // amber pe panoul BGR
  tft.setTextSize(2); tft.setCursor(8, 20); tft.print(a);
  tft.setTextColor(0xFFFF); tft.setTextSize(1); tft.setCursor(8, 60); tft.print(b);
}

void liniste() { memset(buf, 128, sizeof(buf)); for (int i = 0; i < 16; i++) dac_continuous_write(dac, buf, sizeof(buf), NULL, 100); }

void setup() {
  Serial.setRxBufferSize(32768);
  Serial.begin(921600);
  SPI.begin(18, -1, 23, -1); tft.initR(INITR_BLACKTAB); tft.setRotation(1);
  scrie("boxe", "caut Wi-Fi...");
  dac_continuous_config_t cfg = {
    .chan_mask = DAC_CHANNEL_MASK_ALL, .desc_num = 8, .buf_size = 2048, .freq_hz = 22050,
    .offset = 0, .clk_src = DAC_DIGI_CLK_SRC_DEFAULT, .chan_mode = DAC_CHANNEL_MODE_SIMUL,
  };
  ESP_ERROR_CHECK(dac_continuous_new_channels(&cfg, &dac));
  ESP_ERROR_CHECK(dac_continuous_enable(dac));
  liniste();

  WiFi.mode(WIFI_STA); WiFi.setSleep(false);
  int n = WiFi.scanNetworks(), best = -1;
  for (int i = 0; i < n; i++) {
    Serial.printf("%s %s canal %d %d dBm\n", WiFi.SSID(i).c_str(), WiFi.BSSIDstr(i).c_str(), WiFi.channel(i), WiFi.RSSI(i));
    // repetorul C8:3A:35 da IP dar nu lasa pana la Mac
    if (WiFi.SSID(i) == WIFI_RETELE[0][0] && !WiFi.BSSIDstr(i).startsWith("C8:3A:35") && (best < 0 || WiFi.RSSI(i) > WiFi.RSSI(best))) best = i;
  }
  WiFi.setTxPower(WIFI_POWER_8_5dBm);
  if (best >= 0) WiFi.begin(WIFI_RETELE[0][0], WIFI_RETELE[0][1], WiFi.channel(best), WiFi.BSSID(best));
  else WiFi.begin(WIFI_RETELE[0][0], WIFI_RETELE[0][1]);
  for (int i = 0; i < 20 && WiFi.status() != WL_CONNECTED; i++) delay(500);
  acasa = WiFi.status() == WL_CONNECTED;
  if (!acasa) { WiFi.disconnect(); WiFi.mode(WIFI_AP); WiFi.softAP("Lerna-boxe", "CHANGE_ME"); }
  MDNS.begin("lerna");
  ArduinoOTA.setHostname("lerna"); ArduinoOTA.begin();
  srv.begin(); srv.setNoDelay(true);
  ip = acasa ? WiFi.localIP().toString() : String("USB sau Lerna-boxe");
  Serial.printf("Wi-Fi ok, IP %s\n", ip.c_str());
  scrie("boxe", ("astept muzica\n " + ip).c_str());
}

void loop() {
  ArduinoOTA.handle();
  if (acasa && WiFi.status() != WL_CONNECTED) { delay(3000); if (WiFi.status() != WL_CONNECTED) ESP.restart(); }
  if (Serial.available()) {   // muzica prin USB
    scrie("canta", "Kanye West (USB)");
    uint32_t t = millis();
    while (millis() - t < 1500) {
      int n = Serial.available();
      if (n <= 0) { delay(1); continue; }
      n = Serial.readBytes(buf, n > (int)sizeof(buf) ? sizeof(buf) : n);
      dac_continuous_write(dac, buf, n, NULL, -1); t = millis();
    }
    liniste(); scrie("boxe", ("astept muzica\n " + ip).c_str()); return;
  }
  WiFiClient c = srv.available();
  if (!c) { delay(5); return; }
  scrie("canta", "Kanye West");
  while (c.connected() || c.available()) {
    int n = c.read(buf, sizeof(buf));
    if (n > 0) dac_continuous_write(dac, buf, n, NULL, -1); else delay(1);
  }
  liniste();
  scrie("boxe", ("astept muzica\n " + ip).c_str());
}
