"""
Interfaz gráfica para control de tres AD9833.
Dependencias:
    - pyserial      (pip install pyserial)
Uso:
    python wave_generator_gui.py
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import serial
import serial.tools.list_ports
import threading
import queue
import json
import time

# ---------------- Paleta ----------------
BG_MAIN      = "#f5f4f0"
BG_PANEL     = "#faf9f6"
FG_TEXT      = "#222222"
FG_MUTED     = "#666666"
ACCENT_BLUE  = "#2a5fa5"
ACCENT_RED   = "#b04030"
ACCENT_GREEN = "#3a7a5a"
ACCENT_ORANGE = "#cc7b5c"
TROUGH       = "#e8e5dd"
BORDER       = "#d8d4cc"

FONT_BASE   = ("IBM Plex Sans", 10)
FONT_MONO   = ("IBM Plex Mono", 10)
FONT_TITLE  = ("IBM Plex Sans", 11, "bold")
FONT_HEADER = ("IBM Plex Sans", 14, "bold")

UNIT_FACTORS = {"Hz": 1.0, "kHz": 1e3, "MHz": 1e6}

WAVE_NAMES = {0: "Senoidal", 1: "Cuadrada", 2: "Triangular"}


class AD9833GUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Control AD9833")
        self.root.configure(bg=BG_MAIN)
        self.root.geometry("860x940")
        self.root.minsize(720, 600)

        # Comunicación serial
        self.ser = None
        self.rx_queue = queue.Queue()
        self.stop_rx = threading.Event()
        self.rx_thread = None

        # Estado lógico por generador (siempre en Hz internamente)
        self.gen_state = [
            {"freq_hz": 1000.0, "unit": "Hz", "phase": 0.0,
             "wave": 0, "enabled": True}
            for _ in range(3)
        ]

        # Control de visibilidad
        self.num_visible = tk.IntVar(value=3)

        self._setup_styles()
        self._build_ui()

        self.root.after(100, self._poll_rx_queue)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ============================================================
    # Estilos
    # ============================================================
    def _setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TFrame", background=BG_MAIN)
        style.configure("Panel.TFrame", background=BG_PANEL,
                        relief="solid", borderwidth=1)
        style.configure("TLabel", background=BG_MAIN, foreground=FG_TEXT,
                        font=FONT_BASE)
        style.configure("Panel.TLabel", background=BG_PANEL,
                        foreground=FG_TEXT, font=FONT_BASE)
        style.configure("Title.TLabel", background=BG_PANEL,
                        foreground=ACCENT_BLUE, font=FONT_TITLE)
        style.configure("Muted.TLabel", background=BG_MAIN,
                        foreground=FG_MUTED, font=FONT_BASE)
        style.configure("MutedPanel.TLabel", background=BG_PANEL,
                        foreground=FG_MUTED, font=FONT_BASE)
        style.configure("Real.TLabel", background=BG_PANEL,
                        foreground=ACCENT_GREEN, font=FONT_MONO)

        style.configure("TButton", font=FONT_BASE, padding=4)

        style.configure("Accent.TButton", background=ACCENT_BLUE,
                        foreground="white", padding=5)
        style.map("Accent.TButton", background=[("active", "#1f4a82")])

        style.configure("Green.TButton", background=ACCENT_GREEN,
                        foreground="white", padding=5)
        style.map("Green.TButton", background=[("active", "#2e6248")])

        style.configure("Red.TButton", background=ACCENT_RED,
                        foreground="white", padding=5)
        style.map("Red.TButton", background=[("active", "#8b3326")])

        style.configure("TEntry", fieldbackground="white", font=FONT_MONO)
        style.configure("TCombobox", fieldbackground="white", font=FONT_BASE)
        style.configure("TRadiobutton", background=BG_PANEL, font=FONT_BASE)
        style.configure("Main.TRadiobutton", background=BG_MAIN, font=FONT_BASE)
        style.configure("TCheckbutton", background=BG_PANEL, font=FONT_BASE)

    # ============================================================
    # Interfaz
    # ============================================================
    def _build_ui(self):
        # ---- Header ----
        header = ttk.Frame(self.root, padding=(12, 10, 12, 4))
        header.pack(fill="x")
        ttk.Label(header, text="Control — AD9833",
                  font=FONT_HEADER, foreground=ACCENT_BLUE).pack(side="left")

        # ---- Conexión ----
        conn = ttk.Frame(self.root, padding=(12, 4))
        conn.pack(fill="x")

        ttk.Label(conn, text="Puerto:").pack(side="left", padx=(0, 5))
        self.port_combo = ttk.Combobox(conn, width=24, state="readonly")
        self.port_combo.pack(side="left", padx=2)
        ttk.Button(conn, text="↻", width=3,
                   command=self.refresh_ports).pack(side="left", padx=2)
        self.connect_btn = ttk.Button(conn, text="Conectar",
                                       style="Accent.TButton",
                                       command=self.toggle_connect)
        self.connect_btn.pack(side="left", padx=8)
        self.status_lbl = ttk.Label(conn, text="● Desconectado",
                                     foreground=FG_MUTED)
        self.status_lbl.pack(side="left", padx=10)
        self.refresh_ports()

        # ---- Controles globales ----
        controls = ttk.Frame(self.root, padding=(12, 8, 12, 4))
        controls.pack(fill="x")

        ttk.Label(controls, text="Generadores activos:").pack(side="left",
                                                               padx=(0, 5))
        for n in (1, 2, 3):
            ttk.Radiobutton(controls, text=str(n), variable=self.num_visible,
                            value=n, style="Main.TRadiobutton",
                            command=self._update_visible).pack(side="left",
                                                                padx=2)

        ttk.Separator(controls, orient="vertical").pack(side="left",
                                                         fill="y", padx=10)

        ttk.Button(controls, text="Sincronizar", style="Accent.TButton",
                   command=self.sync_all).pack(side="left", padx=2)
        ttk.Button(controls, text="Encender", style="Green.TButton",
                   command=self.all_on).pack(side="left", padx=2)
        ttk.Button(controls, text="Apagar", style="Red.TButton",
                   command=self.all_off).pack(side="left", padx=2)

        ttk.Separator(controls, orient="vertical").pack(side="left",
                                                         fill="y", padx=10)
        ttk.Button(controls, text="Guardar preset",
                   command=self.save_preset).pack(side="left", padx=2)
        ttk.Button(controls, text="Cargar preset",
                   command=self.load_preset).pack(side="left", padx=2)

        # ---- Contenedor de paneles de generadores ----
        self.gens_container = ttk.Frame(self.root, padding=(8, 4))
        self.gens_container.pack(fill="x")

        self.gen_widgets = []
        self.gen_panels = []
        for i in range(3):
            panel, widgets = self._build_gen_panel(self.gens_container, i)
            self.gen_panels.append(panel)
            self.gen_widgets.append(widgets)

        self._update_visible()

        # ---- Log ----
        log_frame = ttk.Frame(self.root, padding=(12, 8, 12, 12))
        log_frame.pack(fill="both", expand=True)

        log_head = ttk.Frame(log_frame)
        log_head.pack(fill="x")
        ttk.Label(log_head, text="Log de comunicación",
                  font=FONT_TITLE, foreground=ACCENT_BLUE).pack(side="left")
        ttk.Button(log_head, text="Limpiar",
                   command=self.clear_log).pack(side="right")

        self.log = scrolledtext.ScrolledText(log_frame, height=8, bg="white",
                                              fg=FG_TEXT, font=FONT_MONO,
                                              relief="solid", borderwidth=1)
        self.log.pack(fill="both", expand=True, pady=(5, 0))

    def _build_gen_panel(self, parent, idx):
        """Crea el panel del generador idx."""
        w = {}
        outer = ttk.Frame(parent, padding=(0, 4))

        panel = ttk.Frame(outer, style="Panel.TFrame", padding=12)
        panel.pack(fill="x")

        # --- Encabezado del panel ---
        head = ttk.Frame(panel, style="Panel.TFrame")
        head.grid(row=0, column=0, columnspan=5, sticky="ew", pady=(0, 10))
        head.columnconfigure(0, weight=1)

        ttk.Label(head, text=f"Generador {idx}",
                  style="Title.TLabel").grid(row=0, column=0, sticky="w")

        w["enabled_var"] = tk.BooleanVar(value=True)
        w["enabled_chk"] = ttk.Checkbutton(
            head, text="Salida activa", variable=w["enabled_var"],
            command=lambda: self.on_enable_change(idx))
        w["enabled_chk"].grid(row=0, column=1, sticky="e")

        # --- Frecuencia ---
        ttk.Label(panel, text="Frecuencia:",
                  style="Panel.TLabel").grid(row=1, column=0,
                                              sticky="w", pady=6)

        w["freq_var"] = tk.StringVar(value="1000")
        freq_entry = ttk.Entry(panel, textvariable=w["freq_var"],
                                width=14, font=FONT_MONO)
        freq_entry.grid(row=1, column=1, sticky="w", padx=4)
        freq_entry.bind("<Return>", lambda e: self.on_freq_change(idx))
        freq_entry.bind("<FocusOut>", lambda e: self.on_freq_change(idx))
        w["freq_entry"] = freq_entry

        # Botones de unidad (radio-button con apariencia de toggle)
        unit_frame = ttk.Frame(panel, style="Panel.TFrame")
        unit_frame.grid(row=1, column=2, sticky="w", padx=4)
        w["unit_var"] = tk.StringVar(value="Hz")
        for unit in ("Hz", "kHz", "MHz"):
            rb = tk.Radiobutton(
                unit_frame, text=unit, variable=w["unit_var"], value=unit,
                indicatoron=False, width=5, padx=2, pady=2,
                bg=BG_PANEL, fg=FG_TEXT,
                selectcolor=ACCENT_BLUE,
                activebackground=BG_PANEL,
                font=FONT_BASE, bd=1,
                command=lambda: self.on_unit_change(idx))
            rb.pack(side="left", padx=1)

        ttk.Label(panel, text="real:",
                  style="MutedPanel.TLabel").grid(row=1, column=3,
                                                   sticky="e", padx=(12, 4))
        w["freq_real"] = ttk.Label(panel, text="1000.000 Hz",
                                    style="Real.TLabel")
        w["freq_real"].grid(row=1, column=4, sticky="w")

        # --- Fase ---
        ttk.Label(panel, text="Fase (°):",
                  style="Panel.TLabel").grid(row=2, column=0,
                                              sticky="w", pady=6)

        w["phase_var"] = tk.StringVar(value="0.0")
        phase_entry = ttk.Entry(panel, textvariable=w["phase_var"],
                                 width=14, font=FONT_MONO)
        phase_entry.grid(row=2, column=1, sticky="w", padx=4)
        phase_entry.bind("<Return>",
                         lambda e: self.on_phase_entry_commit(idx))
        phase_entry.bind("<FocusOut>",
                         lambda e: self.on_phase_entry_commit(idx))
        w["phase_entry"] = phase_entry

        phase_slider = tk.Scale(panel, from_=0, to=360, orient="horizontal",
                                 resolution=0.1, length=380,
                                 bg=BG_PANEL, troughcolor=TROUGH,
                                 highlightthickness=0, font=FONT_MONO,
                                 showvalue=False,
                                 command=lambda v: self._on_phase_slider_move(
                                     idx, v))
        phase_slider.grid(row=2, column=2, columnspan=3, sticky="ew", padx=4)
        # Solo enviar al soltar el slider (no inundar el serial)
        phase_slider.bind("<ButtonRelease-1>",
                          lambda e: self.on_phase_slider_release(idx))
        w["phase_slider"] = phase_slider

        # --- Tipo de onda ---
        ttk.Label(panel, text="Forma:",
                  style="Panel.TLabel").grid(row=3, column=0,
                                              sticky="w", pady=6)

        w["wave_var"] = tk.IntVar(value=0)
        wave_frame = ttk.Frame(panel, style="Panel.TFrame")
        wave_frame.grid(row=3, column=1, columnspan=4, sticky="w", padx=4)
        for val, name in WAVE_NAMES.items():
            ttk.Radiobutton(wave_frame, text=name, variable=w["wave_var"],
                            value=val,
                            command=lambda: self.on_wave_change(idx)
                            ).pack(side="left", padx=10)

        panel.columnconfigure(4, weight=1)
        return outer, w

    def _update_visible(self):
        """Muestra solo los primeros num_visible paneles."""
        n = self.num_visible.get()
        for i, panel in enumerate(self.gen_panels):
            if i < n:
                panel.pack(fill="x")
            else:
                panel.pack_forget()

    # ============================================================
    # Conexión serial
    # ============================================================
    def refresh_ports(self):
        ports = serial.tools.list_ports.comports()
        labels = [f"{p.device} — {p.description}" for p in ports]
        self.port_combo["values"] = labels
        self._port_map = {labels[i]: ports[i].device for i in range(len(ports))}
        if labels and not self.port_combo.get():
            self.port_combo.current(0)

    def toggle_connect(self):
        if self.ser is None:
            self.connect()
        else:
            self.disconnect()

    def connect(self):
        sel = self.port_combo.get()
        if not sel:
            messagebox.showwarning("Sin puerto",
                                    "Selecciona un puerto serial.")
            return
        device = self._port_map.get(sel)
        if not device:
            return
        try:
            self.ser = serial.Serial(device, 115200, timeout=0.1)
            time.sleep(2.0)  # esperar reset del Arduino
            self.ser.reset_input_buffer()
        except serial.SerialException as e:
            messagebox.showerror("Error de conexión", str(e))
            self.ser = None
            return

        self.stop_rx.clear()
        self.rx_thread = threading.Thread(target=self._rx_loop, daemon=True)
        self.rx_thread.start()

        self.connect_btn.configure(text="Desconectar")
        self.status_lbl.configure(text=f"● Conectado ({device})",
                                   foreground=ACCENT_GREEN)
        self._log(f"[conectado a {device}]")

        # Re-enviar estado actual al Arduino, por si se reseteó
        self.root.after(200, self._push_state_to_arduino)

    def disconnect(self):
        self.stop_rx.set()
        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None
        self.connect_btn.configure(text="Conectar")
        self.status_lbl.configure(text="● Desconectado", foreground=FG_MUTED)
        self._log("[desconectado]")

    def _rx_loop(self):
        while not self.stop_rx.is_set():
            try:
                if self.ser and self.ser.in_waiting:
                    line = self.ser.readline().decode(errors="replace").strip()
                    if line:
                        self.rx_queue.put(line)
                else:
                    time.sleep(0.02)
            except Exception as e:
                self.rx_queue.put(f"[error rx] {e}")
                break

    def _poll_rx_queue(self):
        try:
            while True:
                line = self.rx_queue.get_nowait()
                self._log(f"← {line}")
        except queue.Empty:
            pass
        self.root.after(80, self._poll_rx_queue)

    def _send(self, cmd):
        if not self.ser:
            self._log(f"[no conectado] tx: {cmd}")
            return False
        try:
            self.ser.write((cmd + "\n").encode())
            self._log(f"→ {cmd}")
            return True
        except serial.SerialException as e:
            self._log(f"[error tx] {e}")
            self.disconnect()
            return False

    def _push_state_to_arduino(self):
        """Reenvía todo el estado guardado al Arduino."""
        for idx, st in enumerate(self.gen_state):
            self._send(f"{idx}F{st['freq_hz']:.3f}")
            self._send(f"{idx}P{st['phase']:.3f}")
            self._send(f"{idx}W{st['wave']}")
            self._send(f"{idx}E{1 if st['enabled'] else 0}")

    # ============================================================
    # Manejadores de eventos por generador
    # ============================================================
    def on_freq_change(self, idx):
        w = self.gen_widgets[idx]
        try:
            val = float(w["freq_var"].get())
        except ValueError:
            self._log(f"[gen {idx}] frecuencia inválida")
            return
        unit = w["unit_var"].get()
        hz = val * UNIT_FACTORS[unit]
        if hz < 0 or hz > 12_500_000:
            self._log(f"[gen {idx}] frecuencia fuera de rango (0–12.5 MHz)")
            return
        self.gen_state[idx]["freq_hz"] = hz
        self.gen_state[idx]["unit"] = unit
        w["freq_real"].configure(text=f"{hz:.3f} Hz")
        self._send(f"{idx}F{hz:.3f}")

    def on_unit_change(self, idx):
        # Al cambiar de unidad, mantengo el VALOR ESCRITO y recalculo en Hz
        # (es lo más útil al barrer rangos)
        self.on_freq_change(idx)

    def _on_phase_slider_move(self, idx, v):
        # Solo actualizo el entry mientras se arrastra; envío al soltar
        try:
            f = float(v)
        except ValueError:
            return
        self.gen_widgets[idx]["phase_var"].set(f"{f:.1f}")

    def on_phase_slider_release(self, idx):
        try:
            f = float(self.gen_widgets[idx]["phase_var"].get())
        except ValueError:
            return
        f = f % 360.0
        self.gen_state[idx]["phase"] = f
        self._send(f"{idx}P{f:.3f}")

    def on_phase_entry_commit(self, idx):
        w = self.gen_widgets[idx]
        try:
            f = float(w["phase_var"].get())
        except ValueError:
            self._log(f"[gen {idx}] fase inválida")
            return
        f = f % 360.0
        w["phase_var"].set(f"{f:.3f}")
        w["phase_slider"].set(f)
        self.gen_state[idx]["phase"] = f
        self._send(f"{idx}P{f:.3f}")

    def on_wave_change(self, idx):
        wave = self.gen_widgets[idx]["wave_var"].get()
        self.gen_state[idx]["wave"] = wave
        self._send(f"{idx}W{wave}")

    def on_enable_change(self, idx):
        en = self.gen_widgets[idx]["enabled_var"].get()
        self.gen_state[idx]["enabled"] = en
        self._send(f"{idx}E{1 if en else 0}")

    # ============================================================
    # Controles globales
    # ============================================================
    def sync_all(self):
        # Empujo el estado completo y mando sincronizar
        self._push_state_to_arduino()
        self._send("AS")

    def all_on(self):
        for st in self.gen_state:
            st["enabled"] = True
        for w in self.gen_widgets:
            w["enabled_var"].set(True)
        self._send("AO")

    def all_off(self):
        for st in self.gen_state:
            st["enabled"] = False
        for w in self.gen_widgets:
            w["enabled_var"].set(False)
        self._send("AX")

    # ============================================================
    # Presets
    # ============================================================
    def save_preset(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("Preset JSON", "*.json"), ("Todos", "*.*")],
            title="Guardar preset")
        if not path:
            return
        data = {
            "num_visible": self.num_visible.get(),
            "generators": self.gen_state,
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self._log(f"[preset guardado: {path}]")
        except Exception as e:
            messagebox.showerror("Error al guardar", str(e))

    def load_preset(self):
        path = filedialog.askopenfilename(
            filetypes=[("Preset JSON", "*.json"), ("Todos", "*.*")],
            title="Cargar preset")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Error al cargar", str(e))
            return

        gens = data.get("generators", [])
        for i in range(min(3, len(gens))):
            self.gen_state[i].update(gens[i])
            w = self.gen_widgets[i]
            st = self.gen_state[i]
            # Reconstruyo el valor mostrado en la unidad guardada
            factor = UNIT_FACTORS[st["unit"]]
            shown = st["freq_hz"] / factor
            w["freq_var"].set(f"{shown:g}")
            w["unit_var"].set(st["unit"])
            w["phase_var"].set(f"{st['phase']:.3f}")
            w["phase_slider"].set(st["phase"])
            w["wave_var"].set(st["wave"])
            w["enabled_var"].set(st["enabled"])
            w["freq_real"].configure(text=f"{st['freq_hz']:.3f} Hz")

        if "num_visible" in data:
            self.num_visible.set(int(data["num_visible"]))
            self._update_visible()

        self._log(f"[preset cargado: {path}]")
        # Si está conectado, empujar al Arduino
        if self.ser:
            self._push_state_to_arduino()

    # ============================================================
    # Log
    # ============================================================
    def _log(self, msg):
        ts = time.strftime("%H:%M:%S")
        self.log.insert("end", f"{ts}  {msg}\n")
        self.log.see("end")

    def clear_log(self):
        self.log.delete("1.0", "end")

    # ============================================================
    # Cierre
    # ============================================================
    def on_close(self):
        self.disconnect()
        self.root.destroy()


def main():
    root = tk.Tk()
    AD9833GUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
