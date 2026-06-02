import tkinter as tk
from tkinter import ttk
import serial
import time

# --- CONFIGURACIÓN ---
PUERTO = 'COM11' 
BAUD_RATE = 115200

# Variables de estado
is_on = True
onda_actual = 0 # 0=Seno, 1=Cuadrada, 2=Triangulo

try:
    arduino = serial.Serial(PUERTO, BAUD_RATE, timeout=1)
    time.sleep(2) 
    print(f"Conectado exitosamente a {PUERTO}")
except Exception as e:
    print(f"Error en {PUERTO}: {e}")
    arduino = None

# --- FUNCIONES DE COMUNICACIÓN ---
def enviar_frecuencia(*args):
    if arduino and is_on:
        try:
            freq_str = var_frecuencia.get()
            freq = max(0.1, min(1000.0, float(freq_str)))
            comando = f"F{freq:.1f}\n"
            arduino.write(comando.encode('utf-8'))
        except ValueError:
            pass 

def actualizar_desde_slider(event):
    valor_redondeado = round(slider_frec.get(), 1)
    var_frecuencia.set(str(valor_redondeado))
    enviar_frecuencia()

def enviar_onda(tipo_onda_id):
    global onda_actual
    onda_actual = tipo_onda_id
    if arduino and is_on:
        comando = f"W{tipo_onda_id}\n"
        arduino.write(comando.encode('utf-8'))

# --- FUNCIONES DE SEGURIDAD (NUEVO) ---
def toggle_encendido():
    global is_on
    if is_on:
        # Rutina de apagado
        if arduino:
            arduino.write(b"W3\n") # Enviar comando de OFF
        btn_power.config(text="⏻ ENCENDER", bg="#a9dfbf", fg="black") # Verde suave
        is_on = False
    else:
        # Rutina de encendido
        is_on = True
        btn_power.config(text="⏻ APAGAR", bg="#f5b7b1", fg="black") # Rojo suave
        enviar_frecuencia() # Restaurar la frecuencia
        enviar_onda(onda_actual) # Restaurar la forma de onda

def cerrar_app_segura():
    """Apaga el generador antes de liberar el puerto y cerrar"""
    if arduino:
        arduino.write(b"W3\n") # Forzar apagado de hardware
        arduino.close()        # Liberar el COM1
    root.destroy()             # Cerrar la interfaz

# --- INTERFAZ GRÁFICA ---
root = tk.Tk()
root.title("Panel DDS - Laboratorio")
root.geometry("450x420") # Ventana un poco más alta
root.configure(padx=20, pady=20)

tk.Label(root, text="Controlador de Oscilación AD9833", font=("Arial", 14, "bold")).pack(pady=5)

# --- Panel Maestro (NUEVO) ---
marco_master = tk.Frame(root)
marco_master.pack(fill="x", pady=(0, 10))

btn_power = tk.Button(marco_master, text="⏻ APAGAR", bg="#f5b7b1", font=("Arial", 12, "bold"), width=15, height=2, command=toggle_encendido)
btn_power.pack(pady=5)

# Variable de frecuencia
var_frecuencia = tk.StringVar(value="10.0")
var_frecuencia.trace_add("write", enviar_frecuencia) 

# --- Panel de Frecuencia ---
marco_frecuencia = tk.LabelFrame(root, text="Frecuencia (0.1 - 1000 Hz)", padx=10, pady=10)
marco_frecuencia.pack(fill="x", pady=5)

frame_controles = tk.Frame(marco_frecuencia)
frame_controles.pack(fill="x")

slider_frec = ttk.Scale(frame_controles, from_=0.1, to=1000.0, variable=var_frecuencia, orient="horizontal", command=actualizar_desde_slider)
slider_frec.pack(side="left", fill="x", expand=True, padx=(0, 10))

caja_frec = ttk.Entry(frame_controles, textvariable=var_frecuencia, width=8, font=("Arial", 12))
caja_frec.pack(side="right")
tk.Label(frame_controles, text="Hz", font=("Arial", 12)).pack(side="right", padx=(0, 5))

# --- Panel de Forma de Onda ---
marco_onda = tk.LabelFrame(root, text="Perfil de Onda", padx=10, pady=10)
marco_onda.pack(fill="x", pady=5)

btn_seno = tk.Button(marco_onda, text="∿ Senoidal", width=12, height=2, command=lambda: enviar_onda(0))
btn_seno.grid(row=0, column=0, padx=5)

btn_cuadrada = tk.Button(marco_onda, text="⎍ Cuadrada", width=12, height=2, command=lambda: enviar_onda(1))
btn_cuadrada.grid(row=0, column=1, padx=5)

btn_triangulo = tk.Button(marco_onda, text="◮ Triangular", width=12, height=2, command=lambda: enviar_onda(2))
btn_triangulo.grid(row=0, column=2, padx=5)

marco_onda.grid_columnconfigure(0, weight=1)
marco_onda.grid_columnconfigure(1, weight=1)
marco_onda.grid_columnconfigure(2, weight=1)

# --- Botón de Cierre (NUEVO) ---
btn_cerrar = tk.Button(root, text="Cerrar Aplicación", bg="#e5e7e9", fg="black", command=cerrar_app_segura)
btn_cerrar.pack(side="bottom", pady=15, fill="x")

# Ligar la 'X' de la ventana a la función segura también
root.protocol("WM_DELETE_WINDOW", cerrar_app_segura)
root.mainloop()
