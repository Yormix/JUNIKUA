#include <SPI.h>
#include <LoRa.h>

#define SS    5
#define RST   14
#define DIO0  26

#define LED   2
#define MICRO 34

int umbral = 3000;      // Ajusta según pruebas
bool alarmaActiva = false;
const unsigned long REARME_ENVIO_MS = 2000;
unsigned long ultimoEnvio = 0;

void setup() {

  pinMode(LED, OUTPUT);
  digitalWrite(LED, LOW);

  Serial.begin(115200);

  SPI.begin(18, 19, 23, SS);

  LoRa.setPins(SS, RST, DIO0);

  if (!LoRa.begin(433E6)) {
    Serial.println("Error LoRa");
    while (1);
  }

  Serial.println("Detector listo");
}

void loop() {

  int lectura = analogRead(MICRO);

  Serial.print("Microfono: ");
  Serial.println(lectura);

  if (lectura >= umbral && !alarmaActiva && millis() - ultimoEnvio >= REARME_ENVIO_MS) {

    alarmaActiva = true;
    ultimoEnvio = millis();

    Serial.println("CAÑONAZO DETECTADO");

    LoRa.beginPacket();
    LoRa.print("ALARMA");
    LoRa.endPacket();

    Serial.println("ALARMA ENVIADA");

    digitalWrite(LED, HIGH);
    delay(200);
    digitalWrite(LED, LOW);
  }

  // Rearma la detección cuando el sonido baja
  if (lectura < (umbral - 200)) {
    alarmaActiva = false;
  }

  delay(50);
}
