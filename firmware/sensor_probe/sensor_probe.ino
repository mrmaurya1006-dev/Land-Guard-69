#include <Wire.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
#include <TinyGPSPlus.h>
Adafruit_MPU6050 mpu; TinyGPSPlus gps; HardwareSerial gpsSerial(2);
bool ok; uint32_t last=0; int changes=0,prev=0;
void setup(){
 Serial.begin(115200);analogReadResolution(12);pinMode(27,INPUT);
 Wire.begin(21,22);ok=mpu.begin();gpsSerial.begin(9600,SERIAL_8N1,16,17);
 Serial.println("Probe: soil GPIO34, rain GPIO35, vibration GPIO27");
}
void loop(){
 while(gpsSerial.available())gps.encode(gpsSerial.read());
 int v=digitalRead(27);if(v!=prev)changes++;prev=v;
 if(millis()-last<1000)return;last=millis();
 Serial.printf("SOIL=%d RAIN=%d SW420=%d changes=%d ",analogRead(34),analogRead(35),v,changes);changes=0;
 if(ok){sensors_event_t a,g,t;mpu.getEvent(&a,&g,&t);Serial.printf("ACC %.2f %.2f %.2f ",a.acceleration.x,a.acceleration.y,a.acceleration.z);}
 else Serial.print("MPU NOT FOUND ");
 if(gps.location.isValid()&&gps.location.age()<5000)Serial.printf("GPS %.6f %.6f",gps.location.lat(),gps.location.lng());else Serial.print("GPS NO FIX");
 Serial.println();
}
