const int outputPin = 9; 
const float frecuencia = 1; //Frecuencia de la onda a simular en Hz
const float amplitud = 127.5; //Los valores de sen van de -1 a 1 y y el valor "analogico" de arduino de 0 a 255
const float offset = 127.5; //Con este offset subimos toda la onda a valores positivos



void setup() {
  pinMode(outputPin, OUTPUT); //Definimos que el pin es de salida

  Serial.begin(9600);

}

void loop() {
  float tiempo = millis() / 1000.0; // mili() cuenta cuantos milisegundos han pasado desde que el arduino se enciende y lo pasamos a segundos 

  int val = offset + amplitud * sin(6.2832 * frecuencia * tiempo); //Esta es solo la ecuacion de la onda para nuestros valores, queremos el valor entero para poder transformarlo a "analogo"

  analogWrite(outputPin, val); //Escribimos el valor de la onda al tiempo t en el pin de salida

  Serial.println(val);

}
