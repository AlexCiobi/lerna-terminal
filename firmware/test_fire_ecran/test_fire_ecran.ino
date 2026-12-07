#include <Arduino.h>
int SCKp,SDAp,CSp,DCp,RESp;
const int P[]={18,23,5,4,22,14,13,33,19,27,16,32,25,26,2,15,17,21,12}; const int NP=sizeof(P)/sizeof(int);
const char*N[]={"ecran SCL","ecran SDA","ecran CS","ecran A0","ecran RESET","D14","D13","D33","D19","A D27","B D16","mic D32","D25","D26","D2","D15","D17","D21","D12"};
void wr(uint8_t b){pinMode(SDAp,OUTPUT);for(int i=7;i>=0;i--){digitalWrite(SDAp,(b>>i)&1);delayMicroseconds(2);digitalWrite(SCKp,1);delayMicroseconds(2);digitalWrite(SCKp,0);delayMicroseconds(2);}}
uint32_t rd(uint8_t c,int bits,int dummy,int mode){
  digitalWrite(CSp,0);digitalWrite(DCp,0);wr(c);pinMode(SDAp,mode);digitalWrite(DCp,1);delayMicroseconds(4);
  uint32_t v=0;for(int i=0;i<dummy+bits;i++){digitalWrite(SCKp,1);delayMicroseconds(3);int x=digitalRead(SDAp);if(i>=dummy)v=(v<<1)|x;digitalWrite(SCKp,0);delayMicroseconds(3);}
  digitalWrite(CSp,1);delayMicroseconds(10);return v;}
void cmd(uint8_t c){digitalWrite(CSp,0);digitalWrite(DCp,0);wr(c);digitalWrite(CSp,1);}
void pins(int a,int b,int c,int d,int e){SCKp=a;SDAp=b;CSp=c;DCp=d;RESp=e;
  for(int p:{a,b,c,d,e})pinMode(p,OUTPUT);digitalWrite(a,0);digitalWrite(b,0);digitalWrite(c,1);digitalWrite(d,1);
  digitalWrite(e,1);delay(2);digitalWrite(e,0);delay(5);digitalWrite(e,1);delay(130);}
void rep(bool force){
  uint32_t i1=rd(4,24,1,INPUT_PULLUP),i2=rd(4,24,1,INPUT_PULLDOWN),p1=rd(0x0A,8,0,INPUT_PULLUP),p2=rd(0x0A,8,0,INPUT_PULLDOWN);
  cmd(0x11);delay(125);cmd(0x29);delay(5);
  uint32_t q1=rd(0x0A,8,0,INPUT_PULLUP),q2=rd(0x0A,8,0,INPUT_PULLDOWN);
  bool ok=(i1==i2&&i1!=0&&i1!=0xFFFFFF)||(p1==p2&&q1==q2&&p1!=q1);
  if(ok||force)Serial.printf("SCL=%d SDA=%d CS=%d A0=%d RST=%d  ID %06X/%06X  PM %02X/%02X -> %02X/%02X %s\n",SCKp,SDAp,CSp,DCp,RESp,i1,i2,p1,p2,q1,q2,ok?"RASPUNDE":"");
}
void run(){
  Serial.println("== scurturi ==");
  for(int i=0;i<NP;i++)pinMode(P[i],INPUT_PULLUP);delay(20);
  for(int i=0;i<NP;i++)if(!digitalRead(P[i]))Serial.printf("%s (D%d) e tras la GND\n",N[i],P[i]);
  for(int i=0;i<NP;i++){pinMode(P[i],INPUT_PULLDOWN);delay(5);if(digitalRead(P[i]))Serial.printf("%s (D%d) e tras la 3V3\n",N[i],P[i]);pinMode(P[i],INPUT_PULLUP);}
  delay(20);
  for(int i=0;i<NP;i++){bool bf[NP];for(int j=0;j<NP;j++)bf[j]=digitalRead(P[j]);pinMode(P[i],OUTPUT_OPEN_DRAIN);digitalWrite(P[i],0);delay(5);
    for(int j=0;j<NP;j++)if(j!=i&&bf[j]&&!digitalRead(P[j]))Serial.printf("UNITE: %s cu %s\n",N[i],N[j]);
    pinMode(P[i],INPUT_PULLUP);delay(5);}
  // semn de incarcare: timp de urcare pe pullup (fir lung / modul conectat)
  Serial.println("== capacitate ==");
  for(int i=0;i<NP;i++){uint32_t s=0;for(int k=0;k<50;k++){pinMode(P[i],OUTPUT);digitalWrite(P[i],0);delayMicroseconds(50);noInterrupts();uint32_t t=ESP.getCycleCount();pinMode(P[i],INPUT_PULLUP);while(!digitalRead(P[i])&&ESP.getCycleCount()-t<240000);s+=ESP.getCycleCount()-t;interrupts();}Serial.printf("%s:%u  ",N[i],s/50);}
  Serial.println("\n== ecran, pinii corecti ==");
  pins(18,23,5,4,22);rep(true);
  for(int p:{18,23,5,4,22})pinMode(p,INPUT);
  pinMode(4,INPUT_PULLUP);delay(20);Serial.printf("D4 cu pullup: %d mV\n",(int)analogReadMilliVolts(4));
  pinMode(2,INPUT_PULLUP);delay(20);Serial.printf("D2 cu pullup: %d mV\n",(int)analogReadMilliVolts(2));
  int mn=9999,mx=0;long su=0;pinMode(32,INPUT);for(int i=0;i<2000;i++){int v=analogReadMilliVolts(32);mn=min(mn,v);mx=max(mx,v);su+=v;}
  Serial.printf("mic D32: medie %ld mV, min %d, max %d\n",su/2000,mn,mx);
  pins(17,23,5,4,22);Serial.print("cu SCL pe D17: ");rep(true);
  Serial.println("== GATA ==");
}
void setup(){Serial.begin(115200);delay(300);run();}
void loop(){delay(1500);run();}
