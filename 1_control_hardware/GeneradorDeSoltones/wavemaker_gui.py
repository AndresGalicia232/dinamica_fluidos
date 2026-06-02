"""
Wavemaker GUI - Goring Soliton Controller
==========================================

Companion to wavemaker.ino (Arduino UNO + DRV8825 + NEMA17 + T8).

Computes the Goring (1979) piston wavemaker trajectory for one or
several KdV solitons, uploads it to the Arduino as an int16 step
table, and triggers execution.

Workflow:
    1. Connect to the Arduino serial port.
    2. Set microstepping (matches the M0/M1/M2 wiring you have).
    3. Jog the paddle to its home position and click "Marcar HOME".
    4. Enter depth (h, cm) and amplitude (a, mm).
    5. Click "Calcular & Previsualizar".
    6. Click "Enviar trayectoria".
    7. Click "DISPARAR".

Dependencies:
    pip install pyserial numpy matplotlib

Notes:
    - Trajectory is solved via the EXPLICIT parametric form
        chi   in [-chi_max, +chi_max]
        t(chi)  = chi/(kc) + (a/(kch)) * tanh(chi)
        xi(chi) = (a/(kh)) * (tanh(chi) + 1)
      so no Newton-Raphson is needed.
    - Reference: Goring, D.G. (1979), "Tsunamis - the propagation of
      long waves onto a shelf", Caltech KH-R-38.
    - For multi-soliton sequences, the paddle holds at +S between
      strokes (dwell period). The whole table fits in UNO SRAM
      provided total duration / sample period <= 700.
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import serial
import serial.tools.list_ports
import numpy as np
import threading
import time

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# =====================================================================
# Physics
# =====================================================================

G = 9.81
MAX_SAMPLES_ARDUINO = 700        # must match Arduino MAX_SAMPLES
MIN_SAMPLE_PERIOD_US = 500       # below this, step rate may exceed driver
DEFAULT_TARGET_PERIOD_US = 2000  # aim for 2 ms unless trajectory is long


def goring_single(a, h, n=500, chi_max=5.0):
    """
    Goring trajectory for ONE KdV soliton.

    Parameters
    ----------
    a : float   amplitude in meters
    h : float   undisturbed depth in meters
    n : int     number of output samples (uniformly spaced in time)
    chi_max : float
        Sweep range of the auxiliary variable chi. chi=5 corresponds
        to tanh(chi) within 1e-4 of +/-1, plenty for any practical case.

    Returns
    -------
    t : (n,) ndarray   time, seconds, starting at 0
    xi : (n,) ndarray  paddle displacement, meters, starting at 0
    info : dict        derived quantities (k, c, S, T_total, v_peak, a_peak)
    """
    k = np.sqrt(3.0 * a / (4.0 * h**3))
    c = np.sqrt(G * h) * (1.0 + a / (2.0 * h))
    S = 2.0 * a / (k * h)

    # Parametric (explicit) form
    chi = np.linspace(-chi_max, chi_max, 8000)
    t_p = chi / (k * c) + (a / (k * c * h)) * np.tanh(chi)
    xi_p = (a / (k * h)) * (np.tanh(chi) + 1.0)

    t_p -= t_p[0]
    T_total = t_p[-1]

    t = np.linspace(0.0, T_total, n)
    xi = np.interp(t, t_p, xi_p)

    v_peak = c * a / (h + a)            # at chi=0
    dxi = np.gradient(xi, t)
    d2xi = np.gradient(dxi, t)
    a_peak = float(np.max(np.abs(d2xi)))

    return t, xi, {
        'k': float(k), 'c': float(c), 'S': float(S),
        'T_total': float(T_total),
        'v_peak': float(v_peak), 'a_peak': a_peak,
    }


def goring_multi(amplitudes, dwells, h, n_per_soliton=300):
    """
    Sequential solitons: each stroke launches one soliton, paddle holds
    at the new offset during the dwell, then strokes the next.

    Parameters
    ----------
    amplitudes : list of float (m)
    dwells     : list of float (s), length len(amplitudes)-1
    h          : float (m)
    n_per_soliton : samples used per soliton in the dense representation

    Returns t, xi, info
    """
    if len(dwells) != len(amplitudes) - 1:
        raise ValueError("len(dwells) must be len(amplitudes) - 1")

    t_chunks, xi_chunks, sol_info = [], [], []
    t_offset = 0.0
    xi_offset = 0.0

    for i, a in enumerate(amplitudes):
        ti, xii, inf = goring_single(a, h, n=n_per_soliton)
        t_chunks.append(ti + t_offset)
        xi_chunks.append(xii + xi_offset)
        sol_info.append({
            'a': a, 't_start': t_offset, 'S_local': inf['S'],
            'T_local': inf['T_total'], 'c': inf['c'], 'v_peak': inf['v_peak'],
        })
        t_offset += inf['T_total']
        xi_offset += inf['S']

        if i < len(amplitudes) - 1:
            d = dwells[i]
            n_d = max(int(d / 0.01), 2)
            td = np.linspace(0.0, d, n_d)[1:] + t_offset
            xd = np.full_like(td, xi_offset)
            t_chunks.append(td)
            xi_chunks.append(xd)
            t_offset += d

    t = np.concatenate(t_chunks)
    xi = np.concatenate(xi_chunks)
    info = {
        'solitons': sol_info,
        'S_total': xi_offset,
        'T_total': t_offset,
    }
    return t, xi, info


def resample_for_arduino(t, xi, steps_per_mm,
                         max_samples=MAX_SAMPLES_ARDUINO,
                         target_period_us=DEFAULT_TARGET_PERIOD_US,
                         min_period_us=MIN_SAMPLE_PERIOD_US):
    """
    Resample (t, xi) onto a uniform time grid and convert to step table.

    Returns
    -------
    t_uni : (N,) ndarray   uniform time grid
    xi_uni : (N,) ndarray  interpolated displacement (m)
    steps : (N,) int16     absolute step positions
    period_us : int        sample period (microseconds)
    """
    T = float(t[-1])
    # Choose sampling
    n_at_target = int(np.ceil(T * 1e6 / target_period_us)) + 1
    if n_at_target <= max_samples:
        n = max(2, n_at_target)
    else:
        n = max_samples
    period_us = int(round(T * 1e6 / (n - 1)))
    if period_us < min_period_us:
        period_us = min_period_us
        n = int(T * 1e6 / period_us) + 1
        if n > max_samples:
            raise ValueError(
                f"Trajectory too long ({T:.2f} s) for {max_samples} samples "
                f"at minimum {min_period_us} µs period. Reduce dwell or "
                "split into multiple shots."
            )

    t_uni = np.linspace(0.0, T, n)
    xi_uni = np.interp(t_uni, t, xi)

    step_positions = np.round(xi_uni * 1000.0 * steps_per_mm).astype(np.int32)
    if step_positions.max() > 32767 or step_positions.min() < -32768:
        raise ValueError(
            f"Step positions exceed int16 range "
            f"({step_positions.min()}..{step_positions.max()}). "
            "Reduce microstepping factor."
        )

    return t_uni, xi_uni, step_positions.astype(np.int16), period_us


# =====================================================================
# GUI
# =====================================================================

class WavemakerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Wavemaker - Generador de solitones (Goring)")
        self.root.geometry("1150x820")

        # Hardware config
        self.lead_mm_per_rev = 8.0
        self.motor_steps_per_rev = 200
        self.microstep = 8
        self.jog_speed_mm_s = 5.0   # slow positioning

        # Serial
        self.ser = None
        self._reader_thread = None
        self._reader_stop = threading.Event()

        # Trajectory state
        self.t_dense = None
        self.xi_dense = None
        self.t_uni = None
        self.xi_uni = None
        self.steps_traj = None
        self.sample_period_us = None
        self.last_info = None
        self.traj_sent = False

        self._build_ui()
        self._refresh_ports()
        self.log("GUI lista. Conecta el Arduino para empezar.")

    @property
    def steps_per_mm(self):
        return self.motor_steps_per_rev * self.microstep / self.lead_mm_per_rev

    # ------------------------------f----------------------------------
    # UI construction
    # -----------------------------------------------------------------
    def _build_ui(self):
        main = ttk.Frame(self.root)
        main.pack(fill='both', expand=True, padx=8, pady=8)

        left = ttk.Frame(main)
        left.pack(side='left', fill='y', padx=4)

        right = ttk.Frame(main)
        right.pack(side='right', fill='both', expand=True, padx=4)

        # ----- EMERGENCY STOP (top, big, red) -----
        estop = tk.Button(left, text="⏹  STOP DE EMERGENCIA  ⏹",
                          bg='#cc0000', fg='white', activebackground='#990000',
                          font=('Arial', 14, 'bold'), height=2,
                          command=self.emergency_stop)
        estop.pack(fill='x', pady=(0, 8))

        # ----- Serial connection -----
        f_serial = ttk.LabelFrame(left, text="Conexión serial")
        f_serial.pack(fill='x', pady=4)
        ttk.Label(f_serial, text="Puerto:").grid(row=0, column=0, sticky='w', padx=4)
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(f_serial, textvariable=self.port_var,
                                       width=22, state='readonly')
        self.port_combo.grid(row=0, column=1, padx=4, pady=2)
        ttk.Button(f_serial, text="↻", width=3,
                   command=self._refresh_ports).grid(row=0, column=2)
        ttk.Button(f_serial, text="Conectar",
                   command=self.connect).grid(row=1, column=0, padx=4, pady=2, sticky='ew')
        ttk.Button(f_serial, text="Desconectar",
                   command=self.disconnect).grid(row=1, column=1, padx=4, sticky='ew')
        self.conn_label = ttk.Label(f_serial, text="● Desconectado", foreground='red')
        self.conn_label.grid(row=1, column=2, padx=4)

        # ----- Hardware -----
        f_hw = ttk.LabelFrame(left, text="Hardware")
        f_hw.pack(fill='x', pady=4)
        ttk.Label(f_hw, text="Microstepping (DRV8825):").grid(row=0, column=0, sticky='w', padx=4)
        self.ms_var = tk.IntVar(value=self.microstep)
        ms_combo = ttk.Combobox(f_hw, textvariable=self.ms_var,
                                values=[1, 2, 4, 8, 16, 32],
                                width=8, state='readonly')
        ms_combo.grid(row=0, column=1, padx=4, pady=2)
        ms_combo.bind('<<ComboboxSelected>>', self._on_microstep_change)

        ttk.Label(f_hw, text="Paso tornillo T (mm/rev):").grid(row=1, column=0, sticky='w', padx=4)
        self.lead_var = tk.DoubleVar(value=self.lead_mm_per_rev)
        ent = ttk.Entry(f_hw, textvariable=self.lead_var, width=10)
        ent.grid(row=1, column=1, padx=4, pady=2)
        ent.bind('<FocusOut>', self._on_lead_change)

        ttk.Label(f_hw, text="Resolución:").grid(row=2, column=0, sticky='w', padx=4)
        self.spmm_label = ttk.Label(f_hw, text=f"{self.steps_per_mm:.1f} pasos/mm")
        self.spmm_label.grid(row=2, column=1, sticky='w', padx=4)

        # ----- Soliton parameters -----
        f_phys = ttk.LabelFrame(left, text="Parámetros del solitón")
        f_phys.pack(fill='x', pady=4)
        ttk.Label(f_phys, text="h (profundidad, cm):").grid(row=0, column=0, sticky='w', padx=4)
        self.h_var = tk.DoubleVar(value=2.0)
        ttk.Entry(f_phys, textvariable=self.h_var, width=12).grid(row=0, column=1, padx=4, pady=2)

        ttk.Label(f_phys, text="a (amplitud, mm):").grid(row=1, column=0, sticky='w', padx=4)
        self.a_var = tk.DoubleVar(value=4.0)
        ttk.Entry(f_phys, textvariable=self.a_var, width=12).grid(row=1, column=1, padx=4, pady=2)

        ttk.Label(f_phys, text="N° de solitones:").grid(row=2, column=0, sticky='w', padx=4)
        self.nsol_var = tk.IntVar(value=1)
        nsol_combo = ttk.Combobox(f_phys, textvariable=self.nsol_var,
                                  values=[1, 2, 3], width=8, state='readonly')
        nsol_combo.grid(row=2, column=1, padx=4, pady=2)
        nsol_combo.bind('<<ComboboxSelected>>', self._on_nsol_change)

        ttk.Label(f_phys, text="a₂ (mm):").grid(row=3, column=0, sticky='w', padx=4)
        self.a2_var = tk.DoubleVar(value=6.0)
        self.a2_entry = ttk.Entry(f_phys, textvariable=self.a2_var, width=12, state='disabled')
        self.a2_entry.grid(row=3, column=1, padx=4, pady=2)

        ttk.Label(f_phys, text="Δt₁₋₂ (s):").grid(row=4, column=0, sticky='w', padx=4)
        self.dt12_var = tk.DoubleVar(value=1.0)
        self.dt12_entry = ttk.Entry(f_phys, textvariable=self.dt12_var, width=12, state='disabled')
        self.dt12_entry.grid(row=4, column=1, padx=4, pady=2)

        ttk.Label(f_phys, text="a₃ (mm):").grid(row=5, column=0, sticky='w', padx=4)
        self.a3_var = tk.DoubleVar(value=8.0)
        self.a3_entry = ttk.Entry(f_phys, textvariable=self.a3_var, width=12, state='disabled')
        self.a3_entry.grid(row=5, column=1, padx=4, pady=2)

        ttk.Label(f_phys, text="Δt₂₋₃ (s):").grid(row=6, column=0, sticky='w', padx=4)
        self.dt23_var = tk.DoubleVar(value=1.0)
        self.dt23_entry = ttk.Entry(f_phys, textvariable=self.dt23_var, width=12, state='disabled')
        self.dt23_entry.grid(row=6, column=1, padx=4, pady=2)

        ttk.Button(f_phys, text="Calcular & Previsualizar",
                   command=self.compute_preview).grid(row=7, column=0, columnspan=2,
                                                       pady=6, sticky='ew', padx=4)

        # ----- Calculated values -----
        f_calc = ttk.LabelFrame(left, text="Valores calculados")
        f_calc.pack(fill='x', pady=4)
        self.calc_text = tk.Text(f_calc, height=9, width=38, font=('Courier', 9))
        self.calc_text.pack(padx=4, pady=4)
        self.calc_text.config(state='disabled')

        # ----- Jog -----
        f_jog = ttk.LabelFrame(left, text="Jog (posicionamiento)")
        f_jog.pack(fill='x', pady=4)
        ttk.Label(f_jog, text="Paso (mm):").grid(row=0, column=0, sticky='w', padx=4)
        self.jog_size_var = tk.DoubleVar(value=1.0)
        ttk.Combobox(f_jog, textvariable=self.jog_size_var,
                     values=[0.1, 0.5, 1.0, 5.0, 10.0],
                     width=8).grid(row=0, column=1, padx=4, pady=2)

        ttk.Button(f_jog, text="◀  Atrás",
                   command=lambda: self.jog(-1)).grid(row=1, column=0, padx=4, pady=4, sticky='ew')
        ttk.Button(f_jog, text="Adelante  ▶",
                   command=lambda: self.jog(+1)).grid(row=1, column=1, padx=4, pady=4, sticky='ew')

        ttk.Button(f_jog, text="Marcar HOME",
                   command=self.set_home).grid(row=2, column=0, padx=4, pady=2, sticky='ew')
        ttk.Button(f_jog, text="Ir a HOME",
                   command=self.go_home).grid(row=2, column=1, padx=4, pady=2, sticky='ew')

        ttk.Label(f_jog, text="Posición:").grid(row=3, column=0, sticky='w', padx=4)
        self.pos_label = ttk.Label(f_jog, text="0 pasos / 0.000 mm")
        self.pos_label.grid(row=3, column=1, sticky='w', padx=4)

        # ----- Execution -----
        f_exec = ttk.LabelFrame(left, text="Ejecución")
        f_exec.pack(fill='x', pady=4)
        ttk.Button(f_exec, text="① Enviar trayectoria al Arduino",
                   command=self.send_trajectory).pack(fill='x', padx=4, pady=2)
        self.fire_button = tk.Button(f_exec, text="② ⚡  DISPARAR  ⚡",
                                     bg='#228822', fg='white',
                                     activebackground='#115511',
                                     font=('Arial', 12, 'bold'),
                                     command=self.fire)
        self.fire_button.pack(fill='x', padx=4, pady=4)
        ttk.Button(f_exec, text="Habilitar motor",
                   command=lambda: self.send('ENABLE')).pack(fill='x', padx=4, pady=2)
        ttk.Button(f_exec, text="Deshabilitar motor",
                   command=lambda: self.send('DISABLE')).pack(fill='x', padx=4, pady=2)

        # ----- Right panel: plot + log -----
        f_plot = ttk.LabelFrame(right, text="Trayectoria de la pala ξ(t)")
        f_plot.pack(fill='both', expand=True, pady=4)

        self.fig = Figure(figsize=(7, 5), dpi=90)
        self.ax_pos = self.fig.add_subplot(211)
        self.ax_vel = self.fig.add_subplot(212, sharex=self.ax_pos)
        self.ax_pos.set_ylabel('ξ (mm)')
        self.ax_pos.grid(alpha=0.3)
        self.ax_vel.set_ylabel('dξ/dt (mm/s)')
        self.ax_vel.set_xlabel('t (s)')
        self.ax_vel.grid(alpha=0.3)
        self.fig.tight_layout()

        self.canvas = FigureCanvasTkAgg(self.fig, master=f_plot)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        f_log = ttk.LabelFrame(right, text="Log")
        f_log.pack(fill='x', pady=4)
        self.log_text = scrolledtext.ScrolledText(f_log, height=10, font=('Courier', 9))
        self.log_text.pack(fill='both', expand=True)

    # -----------------------------------------------------------------
    # Event handlers
    # -----------------------------------------------------------------
    def _on_nsol_change(self, event=None):
        n = self.nsol_var.get()
        self.a2_entry.config(state='normal' if n >= 2 else 'disabled')
        self.dt12_entry.config(state='normal' if n >= 2 else 'disabled')
        self.a3_entry.config(state='normal' if n >= 3 else 'disabled')
        self.dt23_entry.config(state='normal' if n >= 3 else 'disabled')

    def _on_microstep_change(self, event=None):
        self.microstep = self.ms_var.get()
        self.spmm_label.config(text=f"{self.steps_per_mm:.1f} pasos/mm")
        if self.ser and self.ser.is_open:
            self.send(f'MICROSTEP:{self.microstep}')

    def _on_lead_change(self, event=None):
        try:
            v = float(self.lead_var.get())
            if v > 0:
                self.lead_mm_per_rev = v
                self.spmm_label.config(text=f"{self.steps_per_mm:.1f} pasos/mm")
        except (ValueError, tk.TclError):
            pass

    # -----------------------------------------------------------------
    # Serial
    # -----------------------------------------------------------------
    def _refresh_ports(self):
        ports = [p.device for p in serial.tools.list_ports.comports()]
        self.port_combo['values'] = ports
        if ports and not self.port_var.get():
            self.port_var.set(ports[0])

    def connect(self):
        port = self.port_var.get()
        if not port:
            messagebox.showerror("Error", "Selecciona un puerto.")
            return
        try:
            self.ser = serial.Serial(port, 115200, timeout=0.1)
            time.sleep(2.0)  # let Arduino reset
            self.ser.reset_input_buffer()
            self.conn_label.config(text="● Conectado", foreground='green')
            self.log(f"Conectado a {port}")

            self._reader_stop.clear()
            self._reader_thread = threading.Thread(target=self._serial_reader, daemon=True)
            self._reader_thread.start()

            self.send(f'MICROSTEP:{self.microstep}')
            time.sleep(0.1)
            self.send('PING')
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo conectar:\n{e}")
            self.ser = None

    def disconnect(self):
        self._reader_stop.set()
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(b'DISABLE\n')
                time.sleep(0.1)
                self.ser.close()
            except Exception:
                pass
        self.ser = None
        self.conn_label.config(text="● Desconectado", foreground='red')
        self.log("Desconectado.")

    def send(self, cmd):
        if not self.ser or not self.ser.is_open:
            self.log(f"[SIN CONEXIÓN] {cmd}")
            return False
        try:
            self.ser.write((cmd + '\n').encode())
            self.log(f">>> {cmd}")
            return True
        except Exception as e:
            self.log(f"ERR envío: {e}")
            return False

    def _serial_reader(self):
        buf = ""
        while not self._reader_stop.is_set() and self.ser and self.ser.is_open:
            try:
                data = self.ser.read(256)
                if not data:
                    continue
                buf += data.decode(errors='replace')
                while '\n' in buf:
                    line, buf = buf.split('\n', 1)
                    line = line.strip()
                    if line:
                        self.root.after(0, self._handle_response, line)
            except Exception as e:
                self.root.after(0, self.log, f"ERR lectura: {e}")
                break

    def _handle_response(self, line):
        self.log(f"<<< {line}")
        if line.startswith("POS:"):
            try:
                pos = int(line[4:])
                mm = pos / self.steps_per_mm
                self.pos_label.config(text=f"{pos} pasos / {mm:+.3f} mm")
            except ValueError:
                pass
        elif line.startswith("DONE"):
            self.traj_sent = False
            # parse "DONE:pos=N"
            if 'pos=' in line:
                try:
                    pos = int(line.split('pos=')[1])
                    mm = pos / self.steps_per_mm
                    self.pos_label.config(text=f"{pos} pasos / {mm:+.3f} mm")
                except (ValueError, IndexError):
                    pass

    # -----------------------------------------------------------------
    # Physics computation
    # -----------------------------------------------------------------
    def compute_preview(self):
        try:
            h_m = float(self.h_var.get()) / 100.0
            a_m = float(self.a_var.get()) / 1000.0
        except (ValueError, tk.TclError):
            messagebox.showerror("Error", "h y a deben ser numéricos.")
            return

        n = self.nsol_var.get()

        if h_m <= 0 or a_m <= 0:
            messagebox.showerror("Error", "h y a deben ser positivos.")
            return

        if a_m / h_m > 0.7:
            if not messagebox.askyesno(
                "Advertencia",
                f"a/h = {a_m/h_m:.2f} excede el límite KdV (~0.7).\n"
                "El solitón probablemente romperá. ¿Continuar?"):
                return

        try:
            if n == 1:
                t, xi, info = goring_single(a_m, h_m, n=600)
                info_full = {'singletons': [info],
                             'S_total': info['S'],
                             'T_total': info['T_total']}
            else:
                amplitudes = [a_m]
                dwells = []
                if n >= 2:
                    amplitudes.append(float(self.a2_var.get()) / 1000.0)
                    dwells.append(float(self.dt12_var.get()))
                if n >= 3:
                    amplitudes.append(float(self.a3_var.get()) / 1000.0)
                    dwells.append(float(self.dt23_var.get()))
                t, xi, info_full = goring_multi(
                    amplitudes, dwells, h_m,
                    n_per_soliton=400)

            t_uni, xi_uni, steps, period_us = resample_for_arduino(
                t, xi, self.steps_per_mm)

            self.t_dense = t
            self.xi_dense = xi
            self.t_uni = t_uni
            self.xi_uni = xi_uni
            self.steps_traj = steps
            self.sample_period_us = period_us
            self.last_info = info_full
            self.traj_sent = False

            self._plot_trajectory()
            self._update_calc_display(info_full, n)
            self.log(f"Trayectoria: {len(steps)} muestras, "
                     f"{period_us} µs/muestra, "
                     f"duración total {t_uni[-1]:.3f} s")

        except Exception as e:
            messagebox.showerror("Error de cálculo", str(e))
            self.log(f"ERR cálculo: {e}")

    def _plot_trajectory(self):
        self.ax_pos.clear()
        self.ax_vel.clear()

        t = self.t_dense
        xi_mm = self.xi_dense * 1000.0
        self.ax_pos.plot(t, xi_mm, 'b-', lw=1.5, label='ξ(t)')
        self.ax_pos.plot(self.t_uni, self.xi_uni * 1000.0,
                          'r.', ms=3, label=f'muestras Arduino (n={len(self.steps_traj)})')
        self.ax_pos.set_ylabel('ξ (mm)')
        self.ax_pos.legend(loc='upper left', fontsize=8)
        self.ax_pos.grid(alpha=0.3)

        v = np.gradient(xi_mm, t)
        self.ax_vel.plot(t, v, 'g-', lw=1.5)
        self.ax_vel.set_ylabel('dξ/dt (mm/s)')
        self.ax_vel.set_xlabel('t (s)')
        self.ax_vel.grid(alpha=0.3)

        self.fig.tight_layout()
        self.canvas.draw()

    def _update_calc_display(self, info, n):
        self.calc_text.config(state='normal')
        self.calc_text.delete('1.0', 'end')

        a_mm = float(self.a_var.get())
        h_cm = float(self.h_var.get())
        ah = a_mm / (h_cm * 10.0)

        lines = []
        lines.append(f"a/h         = {ah:.3f}")
        if ah > 0.5:
            lines.append("  ⚠ a/h > 0.5: solitón al límite")
        lines.append(f"Stroke tot. = {info['S_total']*1000:.2f} mm")
        lines.append(f"Duración    = {info['T_total']:.3f} s")
        lines.append(f"N muestras  = {len(self.steps_traj)}")
        lines.append(f"Período µs  = {self.sample_period_us}")
        lines.append(f"Pasos peak  = {int(self.steps_traj.max())}")

        if n == 1 and 'singletons' in info:
            s = info['singletons'][0]
            lines.append(f"c (solitón) = {s['c']*100:.2f} cm/s")
            lines.append(f"v pala peak = {s['v_peak']*1000:.1f} mm/s")
        elif 'solitons' in info:
            for i, s in enumerate(info['solitons']):
                lines.append(f"  sol{i+1}: a={s['a']*1000:.1f}mm "
                             f"S={s['S_local']*1000:.1f}mm "
                             f"c={s['c']*100:.1f}cm/s")

        self.calc_text.insert('1.0', '\n'.join(lines))
        self.calc_text.config(state='disabled')

    # -----------------------------------------------------------------
    # Upload and fire
    # -----------------------------------------------------------------
    def send_trajectory(self):
        if self.steps_traj is None:
            messagebox.showerror("Error", "Calcula primero la trayectoria.")
            return
        if not self.ser or not self.ser.is_open:
            messagebox.showerror("Error", "No hay conexión serial.")
            return

        n = len(self.steps_traj)
        period = self.sample_period_us
        self.send(f"TRAJ:{n},{period}")
        time.sleep(0.25)  # wait for READY

        try:
            blob = self.steps_traj.astype('<i2').tobytes()
            self.ser.write(blob)
            self.log(f"Trayectoria binaria enviada ({len(blob)} bytes)")
            self.traj_sent = True
        except Exception as e:
            messagebox.showerror("Error", f"Falló envío: {e}")

    def fire(self):
        if self.steps_traj is None:
            messagebox.showerror("Error", "No hay trayectoria calculada.")
            return
        if not self.traj_sent:
            if not messagebox.askyesno(
                "Advertencia",
                "¿Enviaste la trayectoria al Arduino? "
                "Si no, el disparo usará la trayectoria anterior (o nada)."):
                return

        stroke_mm = self.steps_traj.max() / self.steps_per_mm
        dur_s = len(self.steps_traj) * self.sample_period_us / 1e6
        if not messagebox.askyesno(
            "Confirmar disparo",
            f"¿Disparar?\n\n"
            f"  Stroke máximo:  {stroke_mm:.2f} mm\n"
            f"  Duración:       {dur_s:.3f} s\n"
            f"  N muestras:     {len(self.steps_traj)}\n\n"
            "Verifica que la pala tenga espacio para moverse."):
            return
        self.send('FIRE')

    def emergency_stop(self):
        if self.ser and self.ser.is_open:
            try:
                # Send STOP and DISABLE; the reader thread will log responses
                self.ser.write(b'STOP\n')
                time.sleep(0.02)
                self.ser.write(b'DISABLE\n')
            except Exception:
                pass
        self.log("==== STOP DE EMERGENCIA ====")

    # -----------------------------------------------------------------
    # Jog and homing
    # -----------------------------------------------------------------
    def jog(self, direction):
        if not self.ser or not self.ser.is_open:
            messagebox.showerror("Error", "No hay conexión serial.")
            return
        try:
            size_mm = float(self.jog_size_var.get())
        except (ValueError, tk.TclError):
            return
        steps = int(round(size_mm * self.steps_per_mm))
        interval_us = int(1e6 / (self.jog_speed_mm_s * self.steps_per_mm))
        interval_us = max(interval_us, 200)
        self.send(f'JOG:{direction},{steps},{interval_us}')

    def set_home(self):
        if messagebox.askyesno("Confirmar",
            "¿Marcar la posición actual como HOME (cero)?"):
            self.send('SETHOME')

    def go_home(self):
        if not self.ser or not self.ser.is_open:
            return
        interval_us = int(1e6 / (self.jog_speed_mm_s * self.steps_per_mm))
        interval_us = max(interval_us, 200)
        self.send(f'GOHOME:{interval_us}')

    # -----------------------------------------------------------------
    # Logging
    # -----------------------------------------------------------------
    def log(self, msg):
        ts = time.strftime('%H:%M:%S')
        self.log_text.insert('end', f"[{ts}] {msg}\n")
        self.log_text.see('end')


# =====================================================================
# Entry point
# =====================================================================

def main():
    root = tk.Tk()
    app = WavemakerGUI(root)

    def on_close():
        app.disconnect()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == '__main__':
    main()
