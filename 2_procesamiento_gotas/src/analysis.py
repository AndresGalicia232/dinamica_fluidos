import os
import pandas as pd
import numpy as np

def analizar_cinematica(ruta_csv):
    """
    Carga y limpia los datos de caída libre (Filtro Anti-Satélite),
    calculando el tiempo relativo y la velocidad terminal mediante ajuste lineal.
    """
    if not os.path.exists(ruta_csv):
        return None
    
    try:
        df = pd.read_csv(ruta_csv)
        if df.empty: return None
    except pd.errors.EmptyDataError:
        return None
        
    # FILTRO ANTI-GOTA SATÉLITE: Cortamos en el punto más bajo real
    idx_impacto_real = df['Posicion_Y_mm'].idxmax()
    df = df.loc[:idx_impacto_real].copy()
    
    # Normalización espacial
    y_max = df['Posicion_Y_mm'].max()
    df['Y_Fisica_mm'] = y_max - df['Posicion_Y_mm']
    
    # Sincronización temporal (t=0 en el impacto local)
    t_relativo = df['Tiempo_s'] - df['Tiempo_s'].iloc[-1]
    df['Tiempo_Relativo_s'] = t_relativo
    
    # Ajuste Lineal: y = mt + c
    coefs = np.polyfit(t_relativo, df['Y_Fisica_mm'], 1)
    df['Y_Ideal_mm'] = np.polyval(coefs, t_relativo)
    v_terminal = np.abs(coefs[0] / 1000.0) # Pendiente en m/s
    
    # Extraer la última velocidad instantánea válida (evitando el ruido final)
    if 'Velocidad_Y_m_s' in df.columns and len(df) > 1:
        v_inst_final = np.abs(df['Velocidad_Y_m_s'].iloc[-2]) 
    else:
        v_inst_final = 0.0
        
    return df, v_terminal, v_inst_final

def analizar_dinamica(ruta_csv):
    """
    Carga y normaliza los datos de expansión de la cavidad y el jet,
    situando el cero en la interfaz del agua.
    """
    if not os.path.exists(ruta_csv):
        return None
        
    try:
        df = pd.read_csv(ruta_csv)
        if df.empty: return None
    except pd.errors.EmptyDataError:
        return None
        
    # El primer frame del recorte marca el instante físico y la altura del agua
    t_imp = df['Tiempo_s'].iloc[0]
    y_interfaz = df['Fondo_Y_mm'].iloc[0]
    
    df['Profundidad_Relativa_mm'] = df['Fondo_Y_mm'] - y_interfaz
    
    return df, t_imp