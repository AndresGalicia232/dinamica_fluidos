# interfaz_visual.py
import tkinter as tk
from tkinter import ttk

class VistaGUI:
    def __init__(self, root, accion_individual_callback, accion_global_callback):
        self.root = root
        self.root.title("Control de Generadores de Onda")
        self.root.geometry("850x450")
        
        # Estas funciones nos las pasará el Bloque 4 (AppController) para conectar la lógica
        self.cb_individual = accion_individual_callback
        self.cb_global = accion_global_callback
        
        # Diccionarios para guardar las variables de la interfaz
        self.vars_ch = {0: {}, 1: {}, 2: {}}
        self.vars_master = {}
        self.check_targets = {}

        self._construir_interfaz()

    def _construir_interfaz(self):
        # Marco principal
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Columna Izquierda: Los 3 canales
        panel_izquierdo = ttk.Frame(main_frame)
        panel_izquierdo.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        for i in range(3):
            self._crear_panel_canal(panel_izquierdo, i)

        # Columna Derecha: Panel Maestro
        panel_derecho = ttk.Frame(main_frame)
        panel_derecho.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10)
        self._crear_panel_maestro(panel_derecho)

    def _crear_panel_canal(self, parent, idx):
        frame = ttk.LabelFrame(parent, text=f"Oscilador {idx}", padding="10")
        frame.pack(fill=tk.X, pady=5)

        # Variables de Tkinter (Ahora ancladas explícitamente al frame visible)
        self.vars_ch[idx]['freq'] = tk.StringVar(master=frame, value="1000.0")
        self.vars_ch[idx]['phase'] = tk.StringVar(master=frame, value="0.0")  
        self.vars_ch[idx]['wave'] = tk.IntVar(master=frame, value=0)
        self.vars_ch[idx]['enabled'] = tk.BooleanVar(master=frame, value=True)

        # Fila 1: Frecuencia y Botón Enviar
        ttk.Label(frame, text="Frec. (Hz):").grid(row=0, column=0, padx=5, sticky=tk.W)
        ttk.Entry(frame, textvariable=self.vars_ch[idx]['freq'], width=10).grid(row=0, column=1, padx=5)
        ttk.Button(frame, text="Fijar Frec", command=lambda i=idx: self._notificar_cambio(i, 'freq_hz', self.vars_ch[i]['freq'].get())).grid(row=0, column=2, padx=5)
        
        # Fila 2: Fase (Texto y Botón - Únicamente)
        ttk.Label(frame, text="Fase (°):").grid(row=1, column=0, padx=5, sticky=tk.W)
        ttk.Entry(frame, textvariable=self.vars_ch[idx]['phase'], width=10).grid(row=1, column=1, padx=5)
        ttk.Button(frame, text="Fijar Fase", command=lambda i=idx: self._notificar_cambio(i, 'phase_deg', self.vars_ch[i]['phase'].get())).grid(row=1, column=2, padx=5)

        # Fila 3: Forma de Onda
        f_ondas = ttk.Frame(frame)
        f_ondas.grid(row=2, column=0, columnspan=3, pady=5, sticky=tk.W)
        ttk.Radiobutton(f_ondas, text="Seno", variable=self.vars_ch[idx]['wave'], value=0, command=lambda i=idx: self._notificar_cambio(i, 'wave_type', 0)).pack(side=tk.LEFT, padx=2)
        ttk.Radiobutton(f_ondas, text="Cuadrada", variable=self.vars_ch[idx]['wave'], value=1, command=lambda i=idx: self._notificar_cambio(i, 'wave_type', 1)).pack(side=tk.LEFT, padx=2)
        ttk.Radiobutton(f_ondas, text="Triangular", variable=self.vars_ch[idx]['wave'], value=2, command=lambda i=idx: self._notificar_cambio(i, 'wave_type', 2)).pack(side=tk.LEFT, padx=2)

        # Fila 4: Toggle Encendido
        ttk.Checkbutton(frame, text="Activar Salida", variable=self.vars_ch[idx]['enabled'], command=lambda i=idx: self._notificar_cambio(i, 'enabled', self.vars_ch[i]['enabled'].get())).grid(row=3, column=0, columnspan=3, sticky=tk.W)

    def _crear_panel_maestro(self, parent):
        frame = ttk.LabelFrame(parent, text="Control Maestro y Selección", padding="10")
        frame.pack(fill=tk.BOTH, expand=True)

        # Selección de objetivos
        ttk.Label(frame, text="Aplicar a:").pack(anchor=tk.W)
        f_checks = ttk.Frame(frame)
        f_checks.pack(fill=tk.X, pady=5)
        for i in range(3):
            # Agregar el master=frame aquí
            var = tk.BooleanVar(master=frame, value=True)
            self.check_targets[i] = var
            ttk.Checkbutton(f_checks, text=f"CH{i}", variable=var).pack(side=tk.LEFT, padx=5)

        # Separador
        ttk.Separator(frame, orient='horizontal').pack(fill=tk.X, pady=10)

        # Controles Maestros Temporales (Agregar el master=frame aquí)
        self.vars_master['freq'] = tk.StringVar(master=frame, value="50.0")
        self.vars_master['wave'] = tk.IntVar(master=frame, value=0)
        
        ttk.Label(frame, text="Nueva Frecuencia Global (Hz):").pack(anchor=tk.W)
        ttk.Entry(frame, textvariable=self.vars_master['freq']).pack(fill=tk.X, pady=2)
        
        f_ondas = ttk.Frame(frame)
        f_ondas.pack(fill=tk.X, pady=5)
        ttk.Radiobutton(f_ondas, text="Seno", variable=self.vars_master['wave'], value=0).pack(side=tk.LEFT)
        ttk.Radiobutton(f_ondas, text="Cuad", variable=self.vars_master['wave'], value=1).pack(side=tk.LEFT)
        ttk.Radiobutton(f_ondas, text="Trian", variable=self.vars_master['wave'], value=2).pack(side=tk.LEFT)

        # Botón de Aplicar Múltiple
        btn_aplicar = ttk.Button(frame, text="Aplicar a Selección", command=self._aplicar_maestro)
        btn_aplicar.pack(fill=tk.X, pady=10)

        ttk.Separator(frame, orient='horizontal').pack(fill=tk.X, pady=10)

        # Botones de Acción Crítica
        btn_sync = ttk.Button(frame, text="Sincronizar todo al CH0", command=lambda: self.cb_global('SYNC_CH0'))
        btn_sync.pack(fill=tk.X, pady=5)

        btn_kill = tk.Button(frame, text="APAGADO DE EMERGENCIA", bg="red", fg="white", font=("Arial", 10, "bold"), command=lambda: self.cb_global('KILL_ALL'))
        btn_kill.pack(fill=tk.X, pady=20)

    def _notificar_cambio(self, idx, param, valor):
        """Atrapa el evento de la interfaz y se lo pasa al Controlador principal."""
        self.cb_individual(idx, param, valor)

    def _aplicar_maestro(self):
        """Lee los parámetros globales y avisa al Controlador a qué canales aplicarlos."""
        targets = [i for i in range(3) if self.check_targets[i].get()]
        config = {
            'freq_hz': self.vars_master['freq'].get(),
            'wave_type': self.vars_master['wave'].get()
        }
        self.cb_global('APPLY_MULTI', targets, config)

    def actualizar_vista(self, idx, estado_dic):
        """El Controlador llama a esta función para forzar a la interfaz a mostrar los valores reales."""
        self.vars_ch[idx]['freq'].set(str(estado_dic['freq_hz']))
        self.vars_ch[idx]['phase'].set(str(estado_dic['phase_deg']))  
        self.vars_ch[idx]['wave'].set(estado_dic['wave_type'])
        self.vars_ch[idx]['enabled'].set(estado_dic['enabled'])

# --- Prueba visual aislada ---
if __name__ == "__main__":
    def dummy_indiv(idx, param, val): print(f"Canal {idx} cambió {param} a {val}")
    def dummy_global(accion, targets=None, conf=None): print(f"Global: {accion} | Obj: {targets} | Conf: {conf}")
    
    root = tk.Tk()
    app = VistaGUI(root, dummy_indiv, dummy_global)
    root.mainloop()