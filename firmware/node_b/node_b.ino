#include <SPI.h>
#include <LoRa.h>
bool radioBegin() {
  SPI.begin(18,19,23,5);
  LoRa.setPins(5,14,26);
  if (!LoRa.begin(433E6)) return false;
  LoRa.setSpreadingFactor(7);
  LoRa.setSignalBandwidth(125E3);
  LoRa.setCodingRate4(5);
  LoRa.setSyncWord(0x12);
  LoRa.enableCrc();
  LoRa.setTxPower(10);
  return true;
}
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
const int GREEN=25,YELLOW=32,RED=33,BUZZ=27;
Adafruit_SSD1306 oled(128,64,&Wire,-1);
bool displayOK=false,received=false;
uint32_t lastPacket=0;
unsigned long prevBoot=0,prevSeq=0;
void outputs(int state){
  digitalWrite(GREEN,state==0);
  digitalWrite(YELLOW,state==1||state==3||state==4);
  digitalWrite(RED,state==2);
  digitalWrite(BUZZ,state==2); // active buzzer via correctly rated driver
}
const char* names[]={"NORMAL","WATCH","WARNING","SENSOR FAULT","COMM LOST"};
void show(int state,int rssi=0,unsigned long seq=0){
  outputs(state);
  if(!displayOK)return;
  oled.clearDisplay();oled.setTextColor(SSD1306_WHITE);oled.setTextSize(1);
  oled.setCursor(0,0);oled.println("LANDGUARD 360");oled.println();
  oled.setTextSize(1);oled.println(names[state]);
  if(state!=4){oled.print("Packet ");oled.println(seq);oled.print("RSSI ");oled.println(rssi);}
  else oled.println("No current packet");
  oled.display();
}
void nullable(float value){if(value<0||!isfinite(value))Serial.print("null");else Serial.print(value,1);}
void setup(){
  Serial.begin(115200);pinMode(GREEN,OUTPUT);pinMode(YELLOW,OUTPUT);pinMode(RED,OUTPUT);pinMode(BUZZ,OUTPUT);
  Wire.begin(21,22);displayOK=oled.begin(SSD1306_SWITCHCAPVCC,0x3C);
  show(4);
  if(!radioBegin()){Serial.println("RADIO INIT FAILED");while(true)delay(1000);}
  Serial.println("NODE B READY");
}
void loop(){
  if(received&&millis()-lastPacket>10000){received=false;show(4);Serial.println("COMMUNICATION LOST");}
  int n=LoRa.parsePacket();if(!n)return;
  if(n>179){while(LoRa.available())LoRa.read();return;}
  char buf[180];int i=0;while(LoRa.available()&&i<179)buf[i++]=(char)LoRa.read();buf[i]=0;
  unsigned long boot,seq;int sr,rr,v,state,fix,tail=0;float s,r,t,lat,lon;
  int parsed=sscanf(buf,"LG1,%lu,%lu,%d,%d,%f,%f,%f,%d,%d,%d,%f,%f%n",&boot,&seq,&sr,&rr,&s,&r,&t,&v,&state,&fix,&lat,&lon,&tail);
  if(parsed!=12||tail!=i||sr<0||sr>4095||rr<0||rr>4095||!isfinite(s)||!isfinite(r)||!isfinite(t)||s< -1||s>100||r< -1||r>100||t< -1||t>180||v< -1||v>100000||state<0||state>3||fix<0||fix>1||!isfinite(lat)||!isfinite(lon)||fabs(lat)>90||fabs(lon)>180||((s<0||r<0||t<0||v<0)&&state!=3)){Serial.println("INVALID PACKET");return;}
  if(received&&boot==prevBoot&&seq<=prevSeq){Serial.println("DUPLICATE PACKET");return;}
  prevBoot=boot;prevSeq=seq;received=true;lastPacket=millis();int rssi=LoRa.packetRssi();float snr=LoRa.packetSnr();
  show(state,rssi,seq);
  Serial.printf("LGJSON {\"boot\":%lu,\"sequence\":%lu,\"soil_raw\":%d,\"rain_raw\":%d,\"soil\":",boot,seq,sr,rr);
  nullable(s);Serial.print(",\"rain\":");nullable(r);Serial.print(",\"tilt\":");nullable(t);
  Serial.print(",\"vibration\":");if(v<0)Serial.print("null");else Serial.print(v);
  Serial.print(",\"lat\":");if(fix)Serial.print(lat,6);else Serial.print("null");
  Serial.print(",\"lon\":");if(fix)Serial.print(lon,6);else Serial.print("null");
  Serial.printf(",\"rssi\":%d,\"snr\":%.1f,\"state\":\"%s\"}\n",rssi,snr,names[state]);
}
