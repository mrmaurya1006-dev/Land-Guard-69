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
void setup() {
  Serial.begin(115200);
  if(!radioBegin()) { Serial.println("RADIO INIT FAILED"); while(true) delay(1000); }
  Serial.println("RADIO READY");
}
void loop() {
  int n=LoRa.parsePacket();
  if(!n)return;
  String packet;
  while(LoRa.available()) packet+=(char)LoRa.read();
  Serial.printf("RX %s | RSSI=%d dBm | SNR=%.1f dB\n",packet.c_str(),LoRa.packetRssi(),LoRa.packetSnr());
}
