import serial
import time


# CONFIGURACIÓN 

PUERTO_ARDUINO = "COM3" # Puerto usb donde esta conectado el arduino
BAUD_RATE = 9600 #Asi sincronizamos la comunicación

def conectar_arduino():
    """Abre la comunicación por USB."""
    try:
        arduino = serial.Serial(PUERTO_ARDUINO, BAUD_RATE, timeout=1)
        time.sleep(2) # Pausa para que el Arduino se reinicie al abrir puerto
        print(f"Conectado al Arduino en {PUERTO_ARDUINO}")
        return arduino
    except Exception as e:
        print(f"Error al conectar: {e}")
        return None

def enviar_comando_y_escuchar(arduino, comando):
    """Envía la orden y lee lo que el Arduino responde."""
    if arduino and arduino.is_open:
        # Enviar
        arduino.write((comando + '\n').encode('utf-8'))
        print(f"\nOrden enviada: '{comando}'")
        
        tiempo_espera = 4 # Esperamos que suceda todo el evento experimental
        tiempo_inicio = time.time()
        
        while (time.time() - tiempo_inicio) < tiempo_espera:
            if arduino.in_waiting > 0:
                respuesta = arduino.readline().decode('utf-8').strip()
                print(f"   [Arduino]: {respuesta}")

if __name__ == "__main__":
    arduino = conectar_arduino()
    
    if arduino:
        try:
            # Aquí decides qué experimento quieres correr hoy.
            # Ejemplos: "1", "2", "S", "R", "D300", "P250"
            
            comando_prueba = "S"
            enviar_comando_y_escuchar(arduino, comando_prueba)
            
        finally:
            arduino.close()
            print("\n Puerto cerrado de forma segura.")