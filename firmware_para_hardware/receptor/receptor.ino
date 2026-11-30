#include <SPI.h>
#include <LoRa.h>

#define SS    5
#define RST   14
#define DIO0  26

#define LED   2

const unsigned long REARME_SERIAL_MS = 2000;
unsigned long ultimoEnvio = 0;

void setup() {

  pinMode(LED, OUTPUT);
  digitalWrite(LED, LOW);

  Serial.begin(115200);

  SPI.begin(18, 19, 23, SS);

  LoRa.setPins(SS, RST, DIO0);

  Serial.println("Probando LoRa...");

  if (!LoRa.begin(433E6)) {
    Serial.println("Fallo");
    while(1);
  }

  Serial.println("EXITO");
  Serial.println("Esperando datos...");
}

void loop() {

  int packetSize = LoRa.parsePacket();

  if(packetSize){

    String mensaje="";

    while(LoRa.available()){
      mensaje += (char)LoRa.read();
    }

    Serial.print("DEBUG: paquete recibido, bytes=");
    Serial.println(packetSize);
    Serial.print("DEBUG: RSSI=");
    Serial.println(LoRa.packetRssi());

    if(mensaje == "ALARMA" && millis() - ultimoEnvio >= REARME_SERIAL_MS){

      ultimoEnvio = millis();

      Serial.println("ALARMA");

      digitalWrite(LED,HIGH);
      delay(1000);
      digitalWrite(LED,LOW);
    }
  }
}
