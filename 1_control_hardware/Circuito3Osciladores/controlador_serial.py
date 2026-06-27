# controlador_serial.py
import serial
import serial.tools.list_ports
import threading
import queue
import time

class SerialController:
    def __init__(self, baudrate=115200):
        self.baudrate = baudrate
        self.ser = None
        self.rx_queue = queue.Queue()  # Cola para guardar los mensajes que llegan de la placa
        self.stop_event = threading.Event()
        self.rx_thread = None

    @staticmethod
    def get_available_ports():
        """Devuelve una lista de los puertos seriales disponibles (ej. ['COM3', 'COM4'])."""
        ports = serial.tools.list_ports.comports()
        return [p.device for p in ports]

    def connect(self, port):
        """Intenta abrir la comunicación con la placa."""
        if self.ser and self.ser.is_open:
            self.disconnect()

        try:
            self.ser = serial.Serial(port, self.baudrate, timeout=0.1)
            # Damos 2 segundos obligatorios para que el bootloader de la placa termine de reiniciar
            time.sleep(2.0) 
            self.ser.reset_input_buffer()
            
            # Arrancamos el hilo secundario que estará "escuchando"
            self.stop_event.clear()
            self.rx_thread = threading.Thread(target=self._listen_loop, daemon=True)
            self.rx_thread.start()
            
            return True, f"Conectado exitosamente a {port}"
        except serial.SerialException as e:
            self.ser = None
            return False, f"Error al conectar: {str(e)}"

    def disconnect(self):
        """Cierra el puerto de forma limpia y detiene el hilo de escucha."""
        self.stop_event.set()
        if self.rx_thread:
            self.rx_thread.join(timeout=1.0)
            
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None

    def is_connected(self):
        return self.ser is not None and self.ser.is_open

    def send_command(self, cmd_string):
        """
        Envía un comando crudo (ej. '0F5000'). 
        Agrega automáticamente el salto de línea que pide tu código de C++.
        """
        if not self.is_connected():
            return False
            
        try:
            # Añadimos el '\n' y convertimos el texto a bytes
            self.ser.write((cmd_string + '\n').encode('utf-8'))
            return True
        except serial.SerialException:
            # Si el cable USB se jaló por accidente, cerramos de emergencia
            self.disconnect()
            return False

    def get_incoming_messages(self):
        """Vacía la cola de mensajes recibidos y los entrega como una lista."""
        messages = []
        try:
            while True:
                messages.append(self.rx_queue.get_nowait())
        except queue.Empty:
            pass
        return messages

    def _listen_loop(self):
        """Ciclo infinito del hilo secundario. Atrapa los 'OK' o 'READY' de la placa."""
        while not self.stop_event.is_set():
            if self.is_connected() and self.ser.in_waiting:
                try:
                    # Lee hasta encontrar un salto de línea
                    line = self.ser.readline().decode('utf-8', errors='replace').strip()
                    if line:
                        self.rx_queue.put(line)
                except Exception:
                    break
            else:
                time.sleep(0.01) # Pequeña pausa para no quemar CPU de tu laptop


# --- Prueba de escritorio sin interfaz gráfica ---
if __name__ == "__main__":
    puertos = SerialController.get_available_ports()
    print("Puertos detectados:", puertos)
    
    if puertos:
        puerto_prueba = puertos[0]  # Toma el primer puerto que encuentre
        print(f"Intentando conectar a {puerto_prueba}...")
        
        controlador = SerialController()
        exito, msg = controlador.connect(puerto_prueba)
        print(msg)
        
        if exito:
            print("Enviando comando de prueba: Sincronizar todos (AS)")
            controlador.send_command("AS")
            
            # Esperamos un momento a que la placa procese y responda
            time.sleep(0.5)
            
            respuestas = controlador.get_incoming_messages()
            print("La placa respondió:", respuestas)
            
            controlador.disconnect()
            print("Puerto cerrado. Prueba finalizada.")