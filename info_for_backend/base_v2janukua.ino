#include <SPI.h>
#include <LoRa.h>

#define SS    5
#define RST   14
#define DIO0  26

#define LED   2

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

    Serial.print("Recibido: ");
    Serial.println(mensaje);

    if(mensaje == "ALARMA"){

      Serial.println("************************");
      Serial.println("CAÑONAZO DETECTADO");
      Serial.println("************************");

      digitalWrite(LED,HIGH);
      delay(1000);
      digitalWrite(LED,LOW);
    }
  }
}
