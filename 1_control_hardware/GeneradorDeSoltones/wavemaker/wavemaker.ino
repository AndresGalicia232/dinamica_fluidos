/*
 * Wavemaker Goring Soliton Controller
 *
 * Hardware:  Arduino UNO + DRV8825 (protoboard) + NEMA17 + T8 lead screw
 * Companion: wavemaker_gui.py (Python host)
 *
 * Receives a precomputed paddle position table from the host and
 * executes it with uniform time discretization.
 *
 * Protocol:  ASCII commands terminated by '\n', plus one binary blob
 *            (little-endian int16[]) following the "TRAJ:" header.
 * Baud:      115200
 *
 * SRAM budget on Arduino UNO (2048 bytes total):
 *   - trajectory[700] * int16  = 1400 bytes
 *   - other globals             ~  40 bytes
 *   - serial buffers           ~ 128 bytes
 *   - stack peak               ~ 200 bytes
 *   Total                      ~1770 bytes (comfortable margin)
 *
 * Wiring (default; change the constexpr below if needed):
 *   DRV8825 STEP  → D9
 *   DRV8825 DIR   → D8
 *   DRV8825 ~EN   → D7   (LOW = motor energized)
 *   DRV8825 M0    → D4
 *   DRV8825 M1    → D5
 *   DRV8825 M2    → D6
 *   DRV8825 SLEEP → tied to RESET (both HIGH via 10 kΩ pull-up)
 *   DRV8825 VMOT  → 12-24 V external supply (NOT from Arduino 5V!)
 *   DRV8825 GND   → common with Arduino GND
 *   100 µF cap across VMOT/GND close to the driver (mandatory).
 *
 * Current limit: adjust VREF on the DRV8825 trim pot.
 *   I_max ≈ VREF × 2.  For NEMA17 ~1.5 A nominal start with VREF ≈ 0.55 V.
 *   On a protoboard without heatsink, keep below 1 A.
 */

#include <Arduino.h>

// ===== Pin map =====
constexpr uint8_t STEP_PIN = 3;
constexpr uint8_t DIR_PIN  = 2;
constexpr uint8_t EN_PIN   = 4;
constexpr uint8_t M0_PIN   = 5;
constexpr uint8_t M1_PIN   = 6;
constexpr uint8_t M2_PIN   = 7;

// ===== Constants =====
constexpr uint16_t MAX_SAMPLES   = 700;
constexpr uint8_t  PULSE_HIGH_US = 3;   // DRV8825 needs ≥ 1.9 µs STEP HIGH
constexpr uint8_t  DIR_SETUP_US  = 5;   // ≥ 650 ns DIR setup before STEP

constexpr uint8_t DIR_FORWARD  = HIGH;
constexpr uint8_t DIR_BACKWARD = LOW;

// ===== State =====
int16_t  trajectory[MAX_SAMPLES];
uint16_t n_samples         = 0;
uint16_t sample_period_us  = 1000;

int32_t  current_position  = 0;       // absolute, in microsteps
bool     driver_enabled    = false;
uint8_t  current_microstep = 8;
volatile bool stop_requested = false;

// ===== Low-level stepping =====
inline void pulseStep() {
  digitalWrite(STEP_PIN, HIGH);
  delayMicroseconds(PULSE_HIGH_US);
  digitalWrite(STEP_PIN, LOW);
}

// Check serial buffer for an emergency STOP without blocking.
// Called periodically inside long blocking moves.
bool peekStop() {
  if (Serial.available() && Serial.peek() == 'S') {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "STOP") {
      stop_requested = true;
      return true;
    }
  }
  return false;
}

// Blocking move at uniform step interval. Used for jog and homing.
void moveSteps(int32_t delta, uint16_t step_interval_us) {
  if (delta == 0) return;

  uint8_t dir = (delta > 0) ? DIR_FORWARD : DIR_BACKWARD;
  digitalWrite(DIR_PIN, dir);
  delayMicroseconds(DIR_SETUP_US);

  int32_t abs_delta = (delta < 0) ? -delta : delta;
  if (step_interval_us < PULSE_HIGH_US * 2) step_interval_us = PULSE_HIGH_US * 2;
  uint16_t low_delay = step_interval_us - PULSE_HIGH_US;

  for (int32_t i = 0; i < abs_delta; i++) {
    if ((i & 0x3F) == 0 && peekStop()) return;   // every 64 steps
    pulseStep();
    delayMicroseconds(low_delay);
    current_position += (dir == DIR_FORWARD) ? 1 : -1;
  }
}

// ===== Microstepping =====
void setMicrostep(uint8_t mode) {
  uint8_t m0, m1, m2;
  switch (mode) {
    case 1:  m0=LOW;  m1=LOW;  m2=LOW;  break;
    case 2:  m0=HIGH; m1=LOW;  m2=LOW;  break;
    case 4:  m0=LOW;  m1=HIGH; m2=LOW;  break;
    case 8:  m0=HIGH; m1=HIGH; m2=LOW;  break;
    case 16: m0=LOW;  m1=LOW;  m2=HIGH; break;
    case 32: m0=HIGH; m1=HIGH; m2=HIGH; break;
    default:
      Serial.print(F("ERR:bad_microstep:")); Serial.println(mode);
      return;
  }
  digitalWrite(M0_PIN, m0);
  digitalWrite(M1_PIN, m1);
  digitalWrite(M2_PIN, m2);
  current_microstep = mode;
  Serial.print(F("INFO:microstep=1/")); Serial.println(mode);
}

void enableDriver(bool en) {
  digitalWrite(EN_PIN, en ? LOW : HIGH);
  driver_enabled = en;
  Serial.print(F("INFO:driver=")); Serial.println(en ? F("on") : F("off"));
}

// ===== Trajectory execution =====
//
// For each sample i in [0, N), the paddle must reach trajectory[i] at
// time t_target = t_start + i * sample_period_us.
// Within each window we issue (target - current) step pulses, evenly
// spaced over the window, so the velocity profile is preserved.
//
void executeTrajectory() {
  if (n_samples == 0) { Serial.println(F("ERR:no_trajectory")); return; }

  if (!driver_enabled) enableDriver(true);
  stop_requested = false;

  // Warn if there's a position jump at the start
  int32_t start_jump = (int32_t)trajectory[0] - current_position;
  if (start_jump > 5 || start_jump < -5) {
    Serial.print(F("INFO:start_jump=")); Serial.println(start_jump);
  }

  Serial.println(F("INFO:firing"));
  unsigned long t_start = micros();

  for (uint16_t i = 0; i < n_samples; i++) {
    unsigned long t_target = t_start + (unsigned long)i * (unsigned long)sample_period_us;

    int32_t target = (int32_t)trajectory[i];
    int32_t delta  = target - current_position;
    int32_t abs_delta = (delta < 0) ? -delta : delta;

    if (delta != 0) {
      digitalWrite(DIR_PIN, (delta > 0) ? DIR_FORWARD : DIR_BACKWARD);
      delayMicroseconds(DIR_SETUP_US);

      // Issue abs_delta pulses spaced over [t_target - period, t_target]
      for (int32_t s = 1; s <= abs_delta; s++) {
        unsigned long t_step = t_target
            - (uint32_t)(abs_delta - s) * (uint32_t)sample_period_us / (uint32_t)abs_delta;

        while ((long)(micros() - t_step) < 0) {
          if (stop_requested) goto aborted;
        }
        pulseStep();
        current_position += (delta > 0) ? 1 : -1;
      }
    } else {
      // No motion in this window: just wait
      while ((long)(micros() - t_target) < 0) {
        if (peekStop()) goto aborted;
      }
    }

    if (peekStop()) goto aborted;
  }

  Serial.print(F("DONE:pos=")); Serial.println(current_position);
  return;

aborted:
  enableDriver(false);
  Serial.print(F("INFO:aborted_at=")); Serial.println(current_position);
}

// ===== Binary trajectory upload =====
void receiveTrajectoryBinary() {
  uint16_t expected = n_samples * 2;
  uint16_t received = 0;
  unsigned long t0 = millis();

  Serial.println(F("READY"));

  while (received < expected) {
    if (millis() - t0 > 10000UL) {
      Serial.println(F("ERR:traj_timeout"));
      n_samples = 0;
      return;
    }
    if (Serial.available() >= 2) {
      uint8_t lo = Serial.read();
      uint8_t hi = Serial.read();
      trajectory[received / 2] = (int16_t)((uint16_t)lo | ((uint16_t)hi << 8));
      received += 2;
    }
  }

  Serial.print(F("OK:")); Serial.println(n_samples);
}

// ===== Command parser =====
void processCommand(const String &line) {
  if (line.length() == 0) return;

  if (line == "PING") {
    Serial.println(F("PONG"));
  }
  else if (line == "ENABLE") {
    enableDriver(true);
  }
  else if (line == "DISABLE") {
    enableDriver(false);
  }
  else if (line.startsWith("MICROSTEP:")) {
    int m = line.substring(10).toInt();
    setMicrostep((uint8_t)m);
  }
  else if (line.startsWith("JOG:")) {
    // JOG:dir,steps,interval_us  (dir: +1 fwd, -1 back)
    int c1 = line.indexOf(',', 4);
    int c2 = line.indexOf(',', c1 + 1);
    if (c1 < 0 || c2 < 0) { Serial.println(F("ERR:jog_format")); return; }
    int   dir   = line.substring(4, c1).toInt();
    long  steps = line.substring(c1 + 1, c2).toInt();
    long  inter = line.substring(c2 + 1).toInt();
    if (!driver_enabled) enableDriver(true);
    moveSteps((dir > 0) ? steps : -steps, (uint16_t)inter);
    Serial.print(F("POS:")); Serial.println(current_position);
  }
  else if (line == "SETHOME") {
    current_position = 0;
    Serial.println(F("INFO:home_set"));
  }
  else if (line.startsWith("GOHOME:")) {
    int inter = line.substring(7).toInt();
    if (!driver_enabled) enableDriver(true);
    moveSteps(-current_position, (uint16_t)inter);
    Serial.print(F("POS:")); Serial.println(current_position);
  }
  else if (line == "POS?") {
    Serial.print(F("POS:")); Serial.println(current_position);
  }
  else if (line.startsWith("TRAJ:")) {
    int c1 = line.indexOf(',', 5);
    if (c1 < 0) { Serial.println(F("ERR:traj_format")); return; }
    long n = line.substring(5, c1).toInt();
    long p = line.substring(c1 + 1).toInt();
    if (n < 2 || n > MAX_SAMPLES) {
      Serial.print(F("ERR:n_range_max=")); Serial.println(MAX_SAMPLES);
      return;
    }
    if (p < 200 || p > 60000) {
      Serial.println(F("ERR:period_range_200_to_60000"));
      return;
    }
    n_samples        = (uint16_t)n;
    sample_period_us = (uint16_t)p;
    receiveTrajectoryBinary();
  }
  else if (line == "FIRE") {
    executeTrajectory();
  }
  else if (line == "STOP") {
    stop_requested = true;
    enableDriver(false);
    Serial.println(F("INFO:stopped"));
  }
  else {
    Serial.print(F("ERR:unknown:")); Serial.println(line);
  }
}

// ===== Arduino entry points =====
void setup() {
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN,  OUTPUT);
  pinMode(EN_PIN,   OUTPUT);
  pinMode(M0_PIN,   OUTPUT);
  pinMode(M1_PIN,   OUTPUT);
  pinMode(M2_PIN,   OUTPUT);

  digitalWrite(STEP_PIN, LOW);
  digitalWrite(DIR_PIN,  LOW);
  digitalWrite(EN_PIN,   HIGH);   // disabled at boot for safety

  setMicrostep(8);                // default 1/8

  Serial.begin(115200);
  while (!Serial) { ; }
  Serial.println(F("INFO:wavemaker_ready"));
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');,
    line.trim();
    processCommand(line);
  }
}
