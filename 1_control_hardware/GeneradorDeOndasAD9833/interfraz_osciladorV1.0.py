import tkinter as tk
import serial
import time

# --- CONFIGURACIÓN ---
PUERTO = 'COM11' 
BAUD_RATE = 115200

# Variables de estado (La memoria del instrumento)
is_on = True
onda_actual = 0 # 0=Seno, 1=Cuad, 2=Tri

try:
    arduino = serial.Serial(PUERTO, BAUD_RATE, timeout=1)
    time.sleep(2) 
    print(f"Conectado a {PUERTO}")
except Exception as e:
    print(f"Error: {e}")
    arduino = None

# --- LÓGICA DE CONTROL Y SINCRONIZACIÓN ---

def enviar_frecuencia(valor, origen="caja"):
    """Envía el comando solo si el equipo está encendido"""
    try:
        freq = float(valor)
        if 0.1 <= freq <= 1000.0:
            if arduino and is_on:
                comando = f"F{freq:.1f}\n"
                arduino.write(comando.encode('utf-8'))
            
            # Si el usuario tecleó el número, movemos el slider automáticamente
            if origen == "caja":
                slider_frec.set(freq)
    except ValueError:
        pass

def evento_slider(v):
    """Actualiza la caja y envía datos cuando arrastras la barra"""
    v_float = round(float(v), 1)
    caja_frec.delete(0, tk.END)
    caja_frec.insert(0, str(v_float))
    enviar_frecuencia(v_float, origen="slider")

def procesar_caja(event=None):
    valor = caja_frec.get()
    enviar_frecuencia(valor, origen="caja")

def ajustar_paso(delta):
    """Lógica para los botones de +0.1, +1, etc."""
    try:
        actual = float(caja_frec.get())
        nuevo = round(actual + delta, 1)
        if 0.1 <= nuevo <= 1000.0:
            caja_frec.delete(0, tk.END)
            caja_frec.insert(0, str(nuevo))
            enviar_frecuencia(nuevo, origen="caja")
    except ValueError:
        pass

def cambiar_onda(id_onda):
    global onda_actual
    onda_actual = id_onda
    if arduino and is_on:
        arduino.write(f"W{id_onda}\n".encode())

# --- LÓGICA DE SEGURIDAD (TOGGLE RESTAURADO) ---

def toggle_output():
    global is_on
    if is_on:
        # Apagar señal (Modo Seguro)
        if arduino: 
            arduino.write(b"W3\n")
        btn_off.config(text="ENCENDER SEÑAL", bg="#a9dfbf", fg="black") # Verde
        is_on = False
    else:
        # Encender señal y restaurar parámetros
        is_on = True
        btn_off.config(text="APAGAR SEÑAL", bg="#f5b7b1", fg="black") # Rojo
        enviar_frecuencia(caja_frec.get(), origen="encendido")
        cambiar_onda(onda_actual)

def shutdown():
    if arduino:
        arduino.write(b"W3\n")
        arduino.close()
    root.destroy()

# --- INTERFAZ GRÁFICA ---
root = tk.Tk()
root.title("Control DDS v2.1 - Laboratorio")
root.geometry("400x520")
root.configure(pady=20, padx=20)

# 1. BOTÓN MAESTRO
btn_off = tk.Button(root, text="APAGAR SEÑAL", bg="#f5b7b1", font=("Arial", 12, "bold"), command=toggle_output)
btn_off.pack(fill="x", pady=(0, 15))

# 2. ENTRADA DE PRECISIÓN (CAJA Y ENTER)
frame_precision = tk.LabelFrame(root, text="Frecuencia Exacta (Hz)", padx=10, pady=10)
frame_precision.pack(fill="x", pady=5)

caja_frec = tk.Entry(frame_precision, font=("Arial", 24), justify="center")
caja_frec.insert(0, "10.0")
caja_frec.pack(side="left", padx=5, expand=True, fill="x")
caja_frec.bind('<Return>', procesar_caja)

btn_set = tk.Button(frame_precision, text="FIJAR", width=8, height=2, bg="#d5dbdb", command=procesar_caja)
btn_set.pack(side="right")

# 3. BOTONES DE PASO MILIMÉTRICO
frame_pasos = tk.Frame(root)
frame_pasos.pack(pady=10)

tk.Button(frame_pasos, text="-10", width=5, command=lambda: ajustar_paso(-10)).grid(row=0, column=0, padx=2)
tk.Button(frame_pasos, text="-1", width=5, command=lambda: ajustar_paso(-1)).grid(row=0, column=1, padx=2)
tk.Button(frame_pasos, text="-0.1", width=5, command=lambda: ajustar_paso(-0.1)).grid(row=0, column=2, padx=2)
tk.Button(frame_pasos, text="+0.1", width=5, command=lambda: ajustar_paso(0.1)).grid(row=0, column=3, padx=2)
tk.Button(frame_pasos, text="+1", width=5, command=lambda: ajustar_paso(1)).grid(row=0, column=4, padx=2)
tk.Button(frame_pasos, text="+10", width=5, command=lambda: ajustar_paso(10)).grid(row=0, column=5, padx=2)

# 4. SLIDER (BÚSQUEDA RÁPIDA)
slider_frec = tk.Scale(root, from_=0.1, to=1000.0, orient="horizontal", label="Ajuste Grueso", command=evento_slider)
slider_frec.set(10.0)
slider_frec.pack(fill="x", pady=10)

# 5. FORMAS DE ONDA
frame_ondas = tk.Frame(root)
frame_ondas.pack(pady=10)
tk.Button(frame_ondas, text="SENO", width=10, command=lambda: cambiar_onda(0)).pack(side="left", padx=5)
tk.Button(frame_ondas, text="CUAD", width=10, command=lambda: cambiar_onda(1)).pack(side="left", padx=5)
tk.Button(frame_ondas, text="TRI", width=10, command=lambda: cambiar_onda(2)).pack(side="left", padx=5)

# 6. CIERRE SEGURO
tk.Button(root, text="Cerrar App", command=shutdown).pack(side="bottom", pady=10)

root.protocol("WM_DELETE_WINDOW", shutdown)
root.mainloop()