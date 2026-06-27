# prueba_integracion.py
import time
from modelo_datos import StateManager
from controlador_serial import SerialController

def main():
    print("--- INICIANDO PRUEBA DE INTEGRACIÓN ---")
    
    # 1. Instanciamos nuestros módulos
    memoria = StateManager()
    puerto = SerialController()
    
    # 2. Buscamos y conectamos la placa Steren
    puertos_disp = puerto.get_available_ports()
    print("Puertos detectados:", puertos_disp)
    
    # Comenta esta línea para que no tome el osciloscopio por accidente:
    # com_port = puertos_disp[0] 

    # Escribe el puerto correcto a mano
    com_port = "COM7" 
    
    exito, msg = puerto.connect(com_port)
    
    if not exito:
        return

    # 3. Modificamos la Memoria Central (El Modelo)
    # Vamos a poner el Generador 0 a 432.5 Hz, Onda Cuadrada (1) y Desfase de 90°
    memoria.update_channel(0, "freq_hz", 50)
    memoria.update_channel(0, "wave_type", 0)
    memoria.update_channel(0, "phase_deg", 0)
    
    # Verificamos que la memoria se actualizó correctamente
    estado_ch0 = memoria.get_channel_state(0)
    print(f"\nEstado lógico interno del CH0: {estado_ch0}")
    
    # 4. Traducimos la memoria a comandos crudos y los enviamos al hardware
    print("\nTransmitiendo comandos por SPI...")
    
    # Formateamos exactamente como lo pide tu código de C++
    cmd_frecuencia = f"0F{estado_ch0['freq_hz']:.3f}"
    cmd_onda = f"0W{estado_ch0['wave_type']}"
    cmd_fase = f"0P{estado_ch0['phase_deg']:.3f}"
    
    puerto.send_command(cmd_frecuencia)
    puerto.send_command(cmd_onda)
    puerto.send_command(cmd_fase)
    
    # Damos un respiro corto para que la placa procese y responda
    time.sleep(0.5)
    
    # 5. Leemos la respuesta de la placa
    respuestas = puerto.get_incoming_messages()
    print("\nRespuestas de la placa:")
    for r in respuestas:
        print(f"← {r}")
        
    # 6. Desconectamos limpiamente
    puerto.disconnect()
    print("\n--- PRUEBA FINALIZADA ---")

if __name__ == "__main__":
    main()