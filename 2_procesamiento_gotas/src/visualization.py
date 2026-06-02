import matplotlib.pyplot as plt
from src.config import ESTILO_GRAFICAS, COLORES_DATOS, COLORES_AJUSTE

def crear_dashboard(resultados_cinematica, resultados_dinamica):
    """
    Toma los diccionarios de datos limpios y genera el panel de 4 gráficas.
    resultados_cinematica: {'Gota 1': (df, v_term, v_inst), 'Gota 2': ...}
    resultados_dinamica:   {'Gota 1': (df, t_imp), 'Gota 2': ...}
    """
    plt.style.use(ESTILO_GRAFICAS)
    
    fig, axs = plt.subplots(2, 2, figsize=(16, 12))
    ax_pos, ax_vel = axs[0, 0], axs[0, 1]
    ax_diam, ax_prof = axs[1, 0], axs[1, 1]

    # Títulos y etiquetas
    ax_pos.set(title="1. Cinemática: Caída Libre (Datos Limpios)", xlabel="Tiempo relativo al impacto (s)", ylabel="Altura (mm)")
    ax_vel.set(title="2. Cinemática: Vel. Instantánea vs. Terminal", xlabel="Tiempo relativo al impacto (s)", ylabel="Velocidad Magnitud (m/s)")
    ax_diam.set(title="3. Dinámica: Expansión del Diámetro", xlabel="Tiempo global (s)", ylabel="Diámetro (mm)")
    ax_prof.set(title="4. Dinámica: Profundidad y Jet (Interfaz = 0)", xlabel="Tiempo global (s)", ylabel="Profundidad Relativa (mm)")

    # ==========================================
    # GRAFICAR CAÍDA (Paneles Superiores)
    # ==========================================
    for nombre, datos in resultados_cinematica.items():
        if datos is None: continue
        df_c, v_terminal, v_inst = datos
        
        t_rel = df_c['Tiempo_Relativo_s']
        y_fisica = df_c['Y_Fisica_mm']
        y_ideal = df_c['Y_Ideal_mm']
        
        # Posición
        ax_pos.plot(t_rel, y_fisica, 'o-', color=COLORES_DATOS[nombre], markersize=5, linewidth=2, alpha=0.9, label=f'{nombre} (Datos)')
        ax_pos.plot(t_rel, y_ideal, '--', color=COLORES_AJUSTE[nombre], linewidth=1.5, alpha=0.6)
        
        # Velocidad (ignorando el último punto para evitar el ruido de la derivada central final)
        if 'Velocidad_Y_m_s' in df_c.columns and len(df_c) > 2:
            ax_vel.plot(t_rel[:-1], np.abs(df_c['Velocidad_Y_m_s'].iloc[:-1]), 'o-', color=COLORES_DATOS[nombre], markersize=5, linewidth=1.5, alpha=0.5, label=f'{nombre} (Inst.)')
        ax_vel.axhline(y=v_terminal, color=COLORES_AJUSTE[nombre], linestyle='--', linewidth=2.5, alpha=0.9, label=f'V. Term. {nombre}: {v_terminal:.2f} m/s')

    # ==========================================
    # GRAFICAR CAVIDAD (Paneles Inferiores)
    # ==========================================
    tiempos_impacto = {}
    for nombre, datos in resultados_dinamica.items():
        if datos is None: continue
        df_v, t_imp = datos
        tiempos_impacto[nombre] = t_imp
        
        # Diámetro
        ax_diam.plot(df_v['Tiempo_s'], df_v['Diametro_mm'], '.-', color=COLORES_DATOS[nombre], linewidth=2, markersize=8, label=nombre)
        ax_diam.axvline(x=t_imp, color=COLORES_AJUSTE[nombre], linestyle=':', alpha=0.5)
        
        # Profundidad Relativa
        ax_prof.plot(df_v['Tiempo_s'], df_v['Profundidad_Relativa_mm'], '.-', color=COLORES_DATOS[nombre], linewidth=2, markersize=8, label=nombre)
        ax_prof.axvline(x=t_imp, color=COLORES_AJUSTE[nombre], linestyle=':', alpha=0.5)

    ax_prof.axhline(y=0, color='black', linestyle='--', linewidth=1, alpha=0.5, label='Interfaz de Agua')

    # ==========================================
    # CÁLCULO FINAL Y FORMATO
    # ==========================================
    print("-" * 60)
    if 'Gota 1' in tiempos_impacto and 'Gota 2' in tiempos_impacto:
        delta_t = abs(tiempos_impacto['Gota 2'] - tiempos_impacto['Gota 1'])
        print(f"⏱️  RETRASO TEMPORAL (Delta t) entre impactos: {delta_t*1000:.2f} ms")
    print("=" * 60)

    # Limpieza de leyendas (para no duplicar etiquetas como la Interfaz)
    for ax in axs.flat:
        handles, labels = ax.get_legend_handles_labels()
        by_label = dict(zip(labels, handles))
        if by_label: ax.legend(by_label.values(), by_label.keys())
    
    plt.tight_layout()
    plt.show()