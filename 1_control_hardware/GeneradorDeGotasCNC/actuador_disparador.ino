#include <AccelStepper.h>

// 1. DEFINICIÓN DE PINES (Mapeo X e Y - CNC Shield V3)

// MOTOR 1 - Conectado al zócalo X
#define STEP1 2    
#define DIR1 5     

// MOTOR 2 - Conectado al zócalo Y
#define STEP2 3    
#define DIR2 6     

// ENABLE COMÚN - Pin 8
#define EN_MOTORES 8

// CAMARA CHRONOS - Pin 12
#define PIN_CAMARA 12 

// 2. CONFIGURACIÓN DE LOS MOTORES
AccelStepper motor1(AccelStepper::DRIVER, STEP1, DIR1); 
AccelStepper motor2(AccelStepper::DRIVER, STEP2, DIR2);

// 3. PARÁMETROS MODIFICABLES EN TIEMPO REAL
long pasosPorGota = 200;      
float velocidadGota = 400.0;  
unsigned long desfaseMs = 500;

// 4. VARIABLES DE CONTROL DE TIEMPO 
unsigned long tiempoInicioGota = 0; 
bool esperandoDesfase = false; 

unsigned long tiempoDisparoCamara = 0;
bool esperandoCamara = false; 
unsigned long retrasoCamaraMs = 1500; 

void setup() {
  Serial.begin(9600);
  Serial.println("=== Sistema de Gotas Iniciado (X e Y) ===");
  Serial.println("Comandos: P(pasos), V(velocidad), D(desfase ms)");
  Serial.println("Disparos: 1(Motor1-X), 2(Motor2-Y), S(Simultaneo), R(Retraso)");

  motor1.setMaxSpeed(2000.0);
  motor2.setMaxSpeed(2000.0);

  pinMode(EN_MOTORES, OUTPUT);
  digitalWrite(EN_MOTORES, LOW); 
  
  pinMode(PIN_CAMARA, OUTPUT); 
  digitalWrite(PIN_CAMARA, LOW); 
}

void loop() {
  if (Serial.available() > 0) {
    String comando = Serial.readStringUntil('\n'); 
    comando.trim(); 
    procesarComando(comando);
  }

  // --- LÓGICA DE DESFASE ---
  if (esperandoDesfase && (millis() - tiempoInicioGota >= desfaseMs)) {
    motor2.move(pasosPorGota);     
    motor2.setSpeed(velocidadGota);
    esperandoDesfase = false;      
    Serial.println("-> Motor 2 (Y) activado");
  }

  // --- LÓGICA DE DISPARO DE LA CÁMARA ---  
  if (esperandoCamara && (millis() - tiempoDisparoCamara >= retrasoCamaraMs)) {
    digitalWrite(PIN_CAMARA, HIGH);
    delay(10); 
    digitalWrite(PIN_CAMARA, LOW);
    esperandoCamara = false;      
    Serial.println("Pulso enviado a la Chronos");
  }

  motor1.runSpeedToPosition();
  motor2.runSpeedToPosition();
}

void iniciarTemporizadorCamara() {
  tiempoDisparoCamara = millis(); 
  esperandoCamara = true;
  Serial.println(" Temporizador de cámara iniciado...");
}

void procesarComando(String cmd) {
  if (cmd.length() == 0) return;

  char tipo = cmd.charAt(0);          
  String valorStr = cmd.substring(1); 
  long valor = valorStr.toInt();      

  switch (tipo) {
    case 'P': 
      pasosPorGota = valor;
      Serial.print("Pasos: "); Serial.println(pasosPorGota);
      break;
    case 'V': 
      velocidadGota = valor;
      Serial.print("Velocidad: "); Serial.println(velocidadGota);
      break;
    case 'D': 
      desfaseMs = valor;
      Serial.print("Desfase: "); Serial.println(desfaseMs);
      break;
    case '1': 
      motor1.move(pasosPorGota);
      motor1.setSpeed(velocidadGota);
      Serial.println("Disparo: Motor 1 (X)");
      iniciarTemporizadorCamara();    
      break;
    case '2': 
      motor2.move(pasosPorGota);
      motor2.setSpeed(velocidadGota);
      Serial.println("Disparo: Motor 2 (Y)");
      iniciarTemporizadorCamara();
      break;
    case 'S': 
      motor1.move(pasosPorGota);
      motor2.move(pasosPorGota);
      motor1.setSpeed(velocidadGota);
      motor2.setSpeed(velocidadGota);
      Serial.println("Disparo: Simultáneo (X e Y)");
      iniciarTemporizadorCamara();
      break;
    case 'R': 
      motor1.move(pasosPorGota);
      motor1.setSpeed(velocidadGota);
      tiempoInicioGota = millis(); 
      esperandoDesfase = true;     
      Serial.println("Disparo: Motor 1 (X)... esperando para Motor 2 (Y)");
      iniciarTemporizadorCamara();
      break;
    default:
      Serial.println("Comando no reconocido.");
  }
}