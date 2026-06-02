#include "AD9833.h" 
#include <SPI.h>

const int FNC_PIN = 10;
AD9833 AD(FNC_PIN);

void setup() {
  Serial.begin(115200); 
  SPI.begin();
  AD.begin();
  
  AD.setWave(AD9833_SINE);
  AD.setFrequency(1000.0); 
}

void loop() {
  if (Serial.available() > 0) {
    String comando = Serial.readStringUntil('\n');
    comando.trim(); 
    
    if (comando.startsWith("F")) {
      float nuevaFrecuencia = comando.substring(1).toFloat();
      AD.setFrequency(nuevaFrecuencia);
    }
    else if (comando.startsWith("W")) {
      int tipoOnda = comando.substring(1).toInt();
      switch(tipoOnda) {
        case 0: AD.setWave(AD9833_SINE); break;
        case 1: AD.setWave(AD9833_SQUARE1); break;
        case 2: AD.setWave(AD9833_TRIANGLE); break;
        case 3: AD.setWave(AD9833_OFF); break; // Corta la señal de forma segura
      }
    }
  }
}