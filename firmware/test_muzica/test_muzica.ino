// test boxe pe 12 V: muzica de pe Mac prin USB -> DAC D25 + D26 -> PAM8610
// pe Mac: uv run --with pyserial python canta.py melodie.m4a
#include "driver/dac_continuous.h"

dac_continuous_handle_t dac;
uint8_t buf[1024];

void setup() {
  Serial.setRxBufferSize(32768);
  Serial.begin(921600);
  dac_continuous_config_t cfg = {
    .chan_mask = DAC_CHANNEL_MASK_ALL,
    .desc_num = 8,
    .buf_size = 2048,
    .freq_hz = 22050,
    .offset = 0,
    .clk_src = DAC_DIGI_CLK_SRC_DEFAULT,
    .chan_mode = DAC_CHANNEL_MODE_SIMUL,
  };
  ESP_ERROR_CHECK(dac_continuous_new_channels(&cfg, &dac));
  ESP_ERROR_CHECK(dac_continuous_enable(dac));
  memset(buf, 128, sizeof(buf));
  for (int i = 0; i < 16; i++) dac_continuous_write(dac, buf, sizeof(buf), NULL, -1);
}

void loop() {
  int n = Serial.available();
  if (n <= 0) { delay(1); return; }
  if (n > (int)sizeof(buf)) n = sizeof(buf);
  n = Serial.readBytes(buf, n);
  if (n > 0) dac_continuous_write(dac, buf, n, NULL, -1);
}
