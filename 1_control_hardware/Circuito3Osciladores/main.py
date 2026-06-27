# main.py
import tkinter as tk
from modelo_datos import StateManager
from controlador_serial import SerialController
from interfaz_visual import VistaGUI

class AppController:
    def __init__(self, root):
        self.root = root
        self.modelo = StateManager()
        self.puerto = SerialController()
        
        # Aquí puedes descomentar tus valores reales de calibración empírica
        # para que Python los procese antes de enviar los datos por serial.
        self.calibracion_fase = {
            0: 0.0,   
            1: 0.0,   # Ej. 105.0 si requieres esa compensación
            2: 0.0    # Ej. 170.0 (o 180.0 para la inversión de fase corregida)
        }
        # ----------------------------------------------
        self._conectar_hardware()
        
        # Se pasa el manejador de eventos a la vista
        self.vista = VistaGUI(self.root, self.cb_individual, self.cb_global)
        
        # Sincronizar la pantalla con los valores iniciales por defecto
        self._actualizar_vista_completa()

    def _conectar_hardware(self):
        print("Buscando hardware...")
        com_port = "COM7" 
        exito, msg = self.puerto.connect(com_port)
        print(msg)

    def cb_individual(self, idx, param, valor):
        """Atrapa un cambio individual desde la interfaz (ej. mover el slider de fase o el switch de mute)."""
        # Intentamos guardar el valor en la memoria central
        if self.modelo.update_channel(idx, param, valor):
            # Si el valor era válido y se guardó, leemos el estado limpio
            estado = self.modelo.get_channel_state(idx)
            
            # Forzamos a la ventana a mostrar el número corregido
            self.vista.actualizar_vista(idx, estado)
            
            # Disparamos el comando hacia el hardware
            self._enviar_comando_serial(idx, param, estado)
        else:
            print(f"Error: Valor inválido '{valor}' para {param} en CH{idx}")
            # Si escribieron letras en la frecuencia, restauramos la vista al último valor válido
            self.vista.actualizar_vista(idx, self.modelo.get_channel_state(idx))

    def cb_global(self, accion, targets=None, conf=None):
        """Atrapa los clics del panel derecho (Aplicar a varios, Sincronizar, Apagar todo, Mutes globales)."""
        if accion == 'APPLY_MULTI' and targets and conf:
            # Actualiza la memoria de los canales seleccionados
            self.modelo.apply_global_settings(targets, conf)
            
            for idx in targets:
                estado = self.modelo.get_channel_state(idx)
                self.vista.actualizar_vista(idx, estado) # Actualiza la columna izquierda
                
                # Manda las ráfagas por USB
                if 'freq_hz' in conf:
                    self._enviar_comando_serial(idx, 'freq_hz', estado)
                if 'wave_type' in conf:
                    self._enviar_comando_serial(idx, 'wave_type', estado)
                    
        elif accion == 'SYNC_CH0':
            print("Sincronizando todo al CH0...")
            self.modelo.sync_to_master(0)
            self._actualizar_vista_completa()
            
            # --- EL PARCHE DE ALINEACIÓN ---
            # Forzamos a Python a enviarle los datos actualizados a la 
            # placa Steren antes de que ejecute el reinicio maestro.
            estado_maestro = self.modelo.get_channel_state(0)
            for i in range(1, 3):
                self._enviar_comando_serial(i, 'freq_hz', estado_maestro)
                self._enviar_comando_serial(i, 'phase_deg', estado_maestro)
                self._enviar_comando_serial(i, 'wave_type', estado_maestro)
                self._enviar_comando_serial(i, 'enabled', estado_maestro)
            # -----------------
            
            # Ahora sí, el disparo de salida (Arrancan en fase absoluta)
            self.puerto.send_command("AS")
            
        elif accion == 'KILL_ALL':
            print("¡APAGADO DE EMERGENCIA Y REPOSO TÉRMICO TOTAL!")
            # Actualizamos la memoria para que los switches visuales se apaguen
            for i in range(3):
                self.modelo.update_channel(i, 'enabled', False)
                # Si tu modelo maneja el estado del mute, lo ponemos en True (Silenciado)
                if hasattr(self.modelo, 'muted'):
                    self.modelo.update_channel(i, 'muted', True)
                    
            self._actualizar_vista_completa()
            
            # COMANDOS DE HARDWARE EN CADENA:
            self.puerto.send_command("AX") # 1. Corta señales lógicas del AD9833 a 0V
            self.puerto.send_command("AM") # 2. NUEVO: Asfixia las etapas de potencia de los amplis (0 Amperios)

        # ---- NUEVOS ENLACES DE CONTROL TÉRMICO GLOBAL ----
        elif accion == 'MUTE_ALL':
            print("Enviando orden de Mute Térmico Global...")
            self.puerto.send_command("AM")
            
        elif accion == 'UNMUTE_ALL':
            print("Enviando orden de Activación Eléctrica Global...")
            self.puerto.send_command("AU")

    def _enviar_comando_serial(self, idx, param, estado):
        """Traduce la variable cambiada al formato de texto que entiende el microcontrolador."""
        cmd = ""
        if param == 'freq_hz':
            # El candado de los 100Hz ya no existe en el controlador. Envía el flotante puro.
            cmd = f"{idx}F{estado['freq_hz']:.3f}"
            
        elif param == 'phase_deg':
            # Sumamos tu valor de la interfaz + tu constante de calibración
            fase_compensada = estado['phase_deg'] + self.calibracion_fase[idx]
            # Aplicamos módulo 360 por seguridad geométrica
            fase_compensada = fase_compensada % 360.0
            cmd = f"{idx}P{fase_compensada:.3f}"
            
        elif param == 'wave_type':
            cmd = f"{idx}W{estado['wave_type']}"
            
        elif param == 'enabled':
            cmd = f"{idx}E{1 if estado['enabled'] else 0}"
            
        # ---- NUEVA TRADUCCIÓN: CONTROL INDIVIDUAL DE MUTE ----
        elif param == 'muted':
            # Mapea al comando individual del firmware (ej. '1M1' para silenciar el Amp 1)
            cmd = f"{idx}M{1 if estado['muted'] else 0}"
            
        if cmd:
            self.puerto.send_command(cmd)
            print(f"Enviado: {cmd}")

    def _actualizar_vista_completa(self):
        """Refresca todos los paneles de la interfaz de un jalón."""
        for i in range(3):
            self.vista.actualizar_vista(i, self.modelo.get_channel_state(i))

# --- Ejecución Principal ---
if __name__ == "__main__":
    root = tk.Tk()
    app = AppController(root)
    
    # Rutina de limpieza: Al darle a la 'X' de la ventana, desconectamos el puerto limpiamente
    def on_closing():
        print("Cerrando aplicación, activando mutes de seguridad y liberando puerto USB...")
        app.puerto.send_command("AM") # Bloquea los amplificadores antes de soltar el puerto
        app.puerto.disconnect()
        root.destroy()
        
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()