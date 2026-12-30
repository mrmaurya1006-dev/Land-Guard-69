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
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
#include <TinyGPSPlus.h>
#include <esp_system.h>
// Classic ESP32 WROOM DevKit ONLY. Verify pinout first.
const int SOIL=34, RAIN=35, VIB=27;
// Keep -1 until measured. Record dry/wet raw ADC for each sensor.
const int SOIL_DRY=-1, SOIL_WET=-1, RAIN_DRY=-1, RAIN_WET=-1;
const bool VIB_VERIFIED=false; // set true only after bench test
const bool MPU_VERIFIED=false; // set true after rigid mount and baseline checks
const int VIB_ACTIVE=HIGH; // verify actual polarity
const uint32_t INTERVAL=3000;
Adafruit_MPU6050 mpu;
TinyGPSPlus gps;
HardwareSerial gpsSerial(2);
bool mpuOK=false;
float bx=0,by=0,bz=0;
uint32_t lastSend=0,lastVib=0,seq=0,bootId=0;
int vib=0,streak=0,prevVib=LOW;
int readADC(int pin){long sum=0;for(int i=0;i<16;i++){sum+=analogRead(pin);delay(2);}return sum/16;}
float relative(int raw,int dry,int wet){
  if(dry<0||wet<0||abs(wet-dry)<50)return -1;
  return constrain(100.0f*(raw-dry)/(wet-dry),0.0f,100.0f);
}
float tilt(){
  if(!mpuOK||!MPU_VERIFIED)return -1;
  sensors_event_t a,g,t;mpu.getEvent(&a,&g,&t);
  float x=a.acceleration.x,y=a.acceleration.y,z=a.acceleration.z;
  float n=sqrt(x*x+y*y+z*z),b=sqrt(bx*bx+by*by+bz*bz);
  if(n<6||n>14||b<6||b>14)return -1;
  return acos(constrain((x*bx+y*by+z*bz)/(n*b),-1.0f,1.0f))*180/PI;
}
void setup(){
  Serial.begin(115200);bootId=esp_random();analogReadResolution(12);
  pinMode(VIB,INPUT);
  Wire.begin(21,22);mpuOK=mpu.begin();
  if(mpuOK){for(int i=0;i<50;i++){sensors_event_t a,g,t;mpu.getEvent(&a,&g,&t);bx+=a.acceleration.x/50;by+=a.acceleration.y/50;bz+=a.acceleration.z/50;delay(20);}}
  gpsSerial.begin(9600,SERIAL_8N1,16,17);
  if(!radioBegin()){Serial.println("RADIO INIT FAILED");while(true)delay(1000);}
  Serial.println("NODE A READY; uncalibrated sensors report fault");
}
void loop(){
  while(gpsSerial.available())gps.encode(gpsSerial.read());
  int level=digitalRead(VIB);
  if(level==VIB_ACTIVE && prevVib!=VIB_ACTIVE && millis()-lastVib>80){vib++;lastVib=millis();}
  prevVib=level;
  if(millis()-lastSend<INTERVAL)return;
  lastSend=millis();
  int sr=readADC(SOIL),rr=readADC(RAIN);
  float s=relative(sr,SOIL_DRY,SOIL_WET),r=relative(rr,RAIN_DRY,RAIN_WET),t=tilt();
  int v=VIB_VERIFIED?vib:-1;vib=0;
  // Illustrative bench thresholds ONLY; not geotechnical thresholds.
  int state=3;
  if(s>=0&&r>=0&&t>=0&&v>=0){
    int count=(s>=75)+(r>=65)+(t>=8)+(v>=3);
    streak=count>=2?min(streak+1,2):0;
    state=streak>=2?2:count?1:0;
  }else streak=0;
  bool fix=gps.location.isValid() && gps.location.age()<5000;
  double lat=fix?gps.location.lat():0,lon=fix?gps.location.lng():0;
  char packet[180];
  snprintf(packet,sizeof(packet),"LG1,%lu,%lu,%d,%d,%.1f,%.1f,%.1f,%d,%d,%d,%.6f,%.6f",
    (unsigned long)bootId,(unsigned long)++seq,sr,rr,s,r,t,v,state,(int)fix,lat,lon);
  LoRa.beginPacket();LoRa.print(packet);int ok=LoRa.endPacket();
  Serial.printf("TX %d %s\n",ok,packet);
}
