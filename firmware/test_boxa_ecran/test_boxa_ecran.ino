// test boxa pe USB (fara 12 V): D17 -> rezistor 220..1k -> boxa ; celalalt fir al boxei -> GND
// ecran alb = luminozitatea maxima
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
Adafruit_ST7735 tft(&SPI, 5, 4, 22);
const int F[]={523,659,784,1047}; const char*N[]={"DO","MI","SOL","DO"};
void setup(){
  Serial.begin(115200); pinMode(17,OUTPUT); digitalWrite(17,LOW);
  SPI.begin(18,-1,23,-1); tft.setSPISpeed(8000000); tft.initR(INITR_BLACKTAB); tft.setRotation(1);
  tft.fillScreen(ST77XX_WHITE); tft.setTextColor(ST77XX_BLACK); tft.setTextSize(2);
  tft.setCursor(26,18); tft.print("TEST BOXE"); tft.setTextSize(1); tft.setCursor(32,40); tft.print("D17 + rezistor");
  Serial.println("test boxe + ecran");
}
void loop(){
  for(int i=0;i<4;i++){
    tft.fillRect(0,64,160,40,ST77XX_WHITE); tft.setTextSize(4); tft.setTextColor(ST77XX_BLUE); tft.setCursor(80-12*strlen(N[i]),66); tft.print(N[i]);
    tone(17,F[i],300); delay(360); noTone(17); digitalWrite(17,LOW);
  }
  tft.fillRect(0,64,160,40,ST77XX_WHITE); delay(1200);
}
