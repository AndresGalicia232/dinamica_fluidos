#include <SPI.h>

// 1. CAPA FÍSICA - CONTROL LÓGICO Y DE POTENCIA
const int FNC_PIN[3]  = {10, 9, 8}; // Selección (FSYNC) para AD9833
const int MUTE_PIN[3] = {7, 6, 5};  // Control de Mute para Amplificadores (Amp0, Amp1, Amp2)

// --- CONFIGURACIÓN DEL RELÉ SÓLIDO (MUTE) ---
// Si tu placa se apaga tocando GND, deja ESTADO_MUTE en LOW.
// Si tu placa se apaga tocando 5V, cambia ESTADO_MUTE a HIGH y ESTADO_PLAY a LOW.
const int ESTADO_MUTE = HIGH;
const int ESTADO_PLAY = LOW;

// --- CRONÓMETRO DE DERIVA ---
unsigned long ultimoSync = 0;
const unsigned long intervaloSync = 120000; // 2 minutos en milisegundos

// 2. CAPA DE MEMORIA
float frecuencia[3] = {10.0, 10.0, 10.0}; 
float fase[3]       = {0.0, 0.0, 0.0};
int   onda[3]       = {0, 0, 0};           // 0=Seno, 1=Cuadrada, 2=Triangular
bool  activo[3]     = {true, true, true};

// --- CALIBRACIÓN FÍSICA DE CABLES/MÓDULOS ---
float cal_fase[3]   = {0.0, 0.0, 0.0}; // Ajusta aquí si notas desfases fijos
// --------------------------------------------

void enviarPalabraSPI(int pin, uint16_t palabra) {
  digitalWrite(pin, LOW);
  SPI.transfer16(palabra);
  digitalWrite(pin, HIGH);
}

void cargarConfiguracionEnPausa(int i) {
  uint16_t ctrl = 0x2100; // Siempre con el RESET encendido para cargar en silencio
  if (onda[i] == 1)      ctrl |= 0x0028; 
  else if (onda[i] == 2) ctrl |= 0x0002; 

  uint32_t f_val = (uint32_t)((frecuencia[i] * 268435456.0) / 25000000.0);
  uint16_t f_lsb = (f_val & 0x3FFF) | 0x4000;
  uint16_t f_msb = ((f_val >> 14) & 0x3FFF) | 0x4000;

  float fase_compensada = fase[i] + cal_fase[i];
  while (fase_compensada >= 360.0) fase_compensada -= 360.0;
  while (fase_compensada < 0.0) fase_compensada += 360.0;
  uint16_t p_val = (uint16_t)((fase_compensada * 4096.0) / 360.0) & 0x0FFF;
  uint16_t p_reg = p_val | 0xC000;

  enviarPalabraSPI(FNC_PIN[i], ctrl);  
  enviarPalabraSPI(FNC_PIN[i], f_lsb); 
  enviarPalabraSPI(FNC_PIN[i], f_msb); 
  enviarPalabraSPI(FNC_PIN[i], p_reg); 
}

// LA RUTINA MAESTRA (Detiene, Carga y Dispara)
void sincronizarTodos() {
  for (int i = 0; i < 3; i++) enviarPalabraSPI(FNC_PIN[i], 0x2100); 
  for (int i = 0; i < 3; i++) cargarConfiguracionEnPausa(i);
  for (int i = 0; i < 3; i++) {
    if (activo[i]) {
      uint16_t ctrl_despierto = 0x2000;
      if (onda[i] == 1)      ctrl_despierto = 0x2028;
      else if (onda[i] == 2) ctrl_despierto = 0x2002;
      enviarPalabraSPI(FNC_PIN[i], ctrl_despierto);
    } else {
      enviarPalabraSPI(FNC_PIN[i], 0x2100); 
    }
  }
}

void setup() {
  Serial.begin(115200);
  SPI.begin();
  SPI.beginTransaction(SPISettings(4000000, MSBFIRST, SPI_MODE2));

  for (int i = 0; i < 3; i++) {
    // Configuración SPI AD9833
    pinMode(FNC_PIN[i], OUTPUT);
    digitalWrite(FNC_PIN[i], HIGH); 
    
    // Configuración Térmica de Amplificadores
    pinMode(MUTE_PIN[i], OUTPUT);
    digitalWrite(MUTE_PIN[i], ESTADO_PLAY); // Arrancan encendidos
  }

  sincronizarTodos();
  Serial.println("READY");
}

void loop() {
  // --- GATILLO DE AUTO-SINCRONIZACIÓN (Evita la deriva de fase) ---
  if (millis() - ultimoSync >= intervaloSync) {
    sincronizarTodos();
    ultimoSync = millis();
    Serial.println("INFO AUTO_SYNC_OK"); 
  }

  // --- ESCUCHA DEL PUERTO SERIAL ---
  if (Serial.available() <= 0) return;

  String comando = Serial.readStringUntil('\n');
  comando.trim();
  if (comando.length() < 2) return;

  char mod = comando.charAt(0);
  char acc = comando.charAt(1);
  String val = comando.substring(2);

  // --- Comandos Globales ---
  if (mod == 'A') {
    if (acc == 'S') {
      sincronizarTodos(); 
      ultimoSync = millis();
      Serial.println("OK AS");
    } else if (acc == 'X') { // Corte lógico de señal
      for (int i = 0; i < 3; i++) enviarPalabraSPI(FNC_PIN[i], 0x2100);
      Serial.println("OK AX");
    } else if (acc == 'O') {
      sincronizarTodos();
      ultimoSync = millis();
      Serial.println("OK AO");
    } else if (acc == 'M') { // NUEVO: Mute Global (Enfría los 3 amplificadores)
      for (int i = 0; i < 3; i++) digitalWrite(MUTE_PIN[i], ESTADO_MUTE);
      Serial.println("OK AM (ALL_MUTE)");
    } else if (acc == 'U') { // NUEVO: Unmute Global (Despierta los 3 amplificadores)
      for (int i = 0; i < 3; i++) digitalWrite(MUTE_PIN[i], ESTADO_PLAY);
      Serial.println("OK AU (ALL_UNMUTE)");
    }
    return;
  }

  // --- Comandos Individuales ---
  int idx = -1;
  if      (mod == '0') idx = 0;
  else if (mod == '1') idx = 1;
  else if (mod == '2') idx = 2;
  if (idx < 0) return;

  if (acc == 'F') {
    frecuencia[idx] = val.toFloat();
    sincronizarTodos();
    ultimoSync = millis();
    Serial.print("OK "); Serial.print(idx); Serial.print("F "); Serial.println(frecuencia[idx], 3);
  } 
  else if (acc == 'P') {
    fase[idx] = val.toFloat();
    sincronizarTodos(); 
    ultimoSync = millis();
    Serial.print("OK "); Serial.print(idx); Serial.print("P "); Serial.println(fase[idx], 3);
  } 
  else if (acc == 'W') {
    onda[idx] = val.toInt();
    sincronizarTodos();
    ultimoSync = millis();
    Serial.print("OK "); Serial.print(idx); Serial.print("W "); Serial.println(onda[idx]);
  } 
  else if (acc == 'E') {
    activo[idx] = (val.toInt() != 0);
    sincronizarTodos();
    ultimoSync = millis();
    Serial.print("OK "); Serial.print(idx); Serial.print("E "); Serial.println(activo[idx] ? 1 : 0);
  }
  else if (acc == 'M') { // NUEVO: Mute Individual (ej. "1M1" apaga el Amp 1, "1M0" lo enciende)
    bool activar_mute = (val.toInt() != 0);
    digitalWrite(MUTE_PIN[idx], activar_mute ? ESTADO_MUTE : ESTADO_PLAY);
    Serial.print("OK "); Serial.print(idx); Serial.print("M "); Serial.println(activar_mute ? 1 : 0);
  }
}