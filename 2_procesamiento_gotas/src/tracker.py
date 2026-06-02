import os
import cv2
import numpy as np
import pandas as pd

# Importamos las variables desde nuestro propio panel de control
from src.config import (
    DATA_RAW_DIR, 
    DATA_PROCESSED_DIR, 
    TABLA_GAMMA, 
    FACTOR_ESPACIAL, 
    FPS_FISICA
)

def impact_finder(nombre_video, x_impact, y_impact, umbral=30, salto_inicial=0):
    """
    Escanea la columna X indicada para encontrar el fotograma exacto
    donde la gota rompe la superficie del agua.
    """
    ruta_video = os.path.join(DATA_RAW_DIR, nombre_video)
    cap_temp = cv2.VideoCapture(ruta_video)
    
    if not cap_temp.isOpened():
        print(f" Error: No se pudo abrir el video en {ruta_video}")
        return None
        
    f_actual = 0
    valor_anterior = None
    t_0_encontrado = 0
    
    while cap_temp.isOpened():
        exito, fotograma = cap_temp.read()
        if not exito: break
        
        if f_actual < salto_inicial:
            f_actual += 1
            continue
            
        gris = cv2.cvtColor(fotograma, cv2.COLOR_BGR2GRAY)
        y_safe = min(y_impact, gris.shape[0] - 1)
        x_safe = min(x_impact, gris.shape[1] - 1)
        valor_actual = int(gris[y_safe, x_safe])
        
        if valor_anterior is None:
            valor_anterior = valor_actual
            f_actual += 1
            continue
            
        if abs(valor_actual - valor_anterior) > umbral:
            t_0_encontrado = f_actual
            break
            
        valor_anterior = valor_actual
        f_actual += 1
        
    cap_temp.release()
    return t_0_encontrado

def extraer_datos_roi(nombre_video, t_0_local, t_0_global, x_centro, ancho_roi, nombre_gota):
    """
    Motor Multi-ROI: Aísla la región de la gota, rastrea la caída libre
    y la expansión de la cavidad. Exporta los resultados a CSV.
    """
    ruta_entrada = os.path.join(DATA_RAW_DIR, nombre_video)
    captura = cv2.VideoCapture(ruta_entrada)
    
    if not captura.isOpened():
        print(f"Error: No se pudo abrir el video en {ruta_entrada}")
        return
        
    ancho_total = int(captura.get(cv2.CAP_PROP_FRAME_WIDTH))
    
    x_min = int(max(0, x_centro - ancho_roi))
    x_max = int(min(ancho_total, x_centro + ancho_roi))

    if x_min >= x_max:
        print(f"ADVERTENCIA: La ROI para {nombre_gota} está fuera de los límites del video.")
        captura.release()
        return

    # ==========================================
    # 1. RASTREO DE CAÍDA (Pre-Impacto Local)
    # ==========================================
    inicio_f = max(0, t_0_local - 100)
    captura.set(cv2.CAP_PROP_POS_FRAMES, inicio_f)
    _, fondo_bgr = captura.read()
    fondo_gris = cv2.cvtColor(cv2.LUT(fondo_bgr, TABLA_GAMMA), cv2.COLOR_BGR2GRAY)
    fondo_crop = fondo_gris[:, x_min:x_max] 
    
    registro_caida = []
    f_actual = inicio_f + 1
    
    while f_actual < t_0_local:
        exito, fotograma = captura.read()
        if not exito: break
        
        gris = cv2.cvtColor(cv2.LUT(fotograma, TABLA_GAMMA), cv2.COLOR_BGR2GRAY)
        gris_crop = gris[:, x_min:x_max]
        
        diferencia = cv2.absdiff(gris_crop, fondo_crop)
        _, mascara = cv2.threshold(diferencia, 30, 255, cv2.THRESH_BINARY)
        contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contorno in contornos:
            if 10 < cv2.contourArea(contorno) < 5000:
                momentos = cv2.moments(contorno)
                if momentos["m00"] != 0:
                    c_y_px = int(momentos["m01"] / momentos["m00"])
                    registro_caida.append({
                        "Fotograma": int(f_actual),
                        "Tiempo_s": float((f_actual - t_0_global) / FPS_FISICA),
                        "Posicion_Y_mm": float(c_y_px / FACTOR_ESPACIAL)
                    })
                    break 
        f_actual += 1

    # ==========================================
    # 2. RASTREO DE CAVIDAD (Post-Impacto Local)
    # ==========================================
    captura.set(cv2.CAP_PROP_POS_FRAMES, max(0, t_0_local - 2))
    _, fondo_bgr_cav = captura.read()
    fondo_gris_cav = cv2.cvtColor(cv2.LUT(fondo_bgr_cav, TABLA_GAMMA), cv2.COLOR_BGR2GRAY)
    fondo_crop_cav = fondo_gris_cav[:, x_min:x_max]
    
    captura.set(cv2.CAP_PROP_POS_FRAMES, t_0_local)
    registro_cavidad = []
    f_actual = t_0_local
    fin_f = t_0_local + 250
    kernel = np.ones((5,5), np.uint8)
    
    while f_actual <= fin_f:
        exito, fotograma = captura.read()
        if not exito: break
        
        gris = cv2.cvtColor(cv2.LUT(fotograma, TABLA_GAMMA), cv2.COLOR_BGR2GRAY)
        gris_crop = gris[:, x_min:x_max]
        
        diferencia = cv2.absdiff(gris_crop, fondo_crop_cav)
        _, mascara = cv2.threshold(diferencia, 35, 255, cv2.THRESH_BINARY)
        mascara = cv2.morphologyEx(mascara, cv2.MORPH_CLOSE, kernel)
        contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if contornos:
            contornos_validos = [c for c in contornos if cv2.contourArea(c) > 150]
            if contornos_validos:
                contorno_principal = max(contornos_validos, key=cv2.contourArea)
                _, y, w, h = cv2.boundingRect(contorno_principal)
                registro_cavidad.append({
                    "Fotograma": int(f_actual),
                    "Tiempo_s": float((f_actual - t_0_global) / FPS_FISICA),
                    "Diametro_mm": float(w / FACTOR_ESPACIAL),
                    "Fondo_Y_mm": float((y + h) / FACTOR_ESPACIAL)
                })
        f_actual += 1
        
    captura.release()
    
    # ==========================================
    # 3. EXPORTACIÓN A CSV
    # ==========================================
    prefijo = nombre_gota.lower().replace(" ", "") 
    df_caida = pd.DataFrame(registro_caida)
    
    if len(df_caida) > 1:
        dy = np.gradient(df_caida['Posicion_Y_mm'])
        dt = np.gradient(df_caida['Tiempo_s'])
        df_caida['Velocidad_Y_m_s'] = (dy / dt) / 1000.0
        
    ruta_caida = os.path.join(DATA_PROCESSED_DIR, f'caida_{prefijo}.csv')
    df_caida.to_csv(ruta_caida, index=False)
    
    df_cavidad = pd.DataFrame(registro_cavidad)
    ruta_cavidad = os.path.join(DATA_PROCESSED_DIR, f'cavidad_{prefijo}.csv')
    df_cavidad.to_csv(ruta_cavidad, index=False)
    
    print(f"[{nombre_gota}] Datos exportados a CSV (t0 local={t_0_local}).")

def procesar_video_final(nombre_video, x_gota_1, x_gota_2, ancho_roi, t_0_global):
    """
    Renderiza un video con las cajas de las ROIs y el tiempo físico superpuesto,
    guardándolo directamente en la carpeta de datos procesados.
    """
    ruta_entrada = os.path.join(DATA_RAW_DIR, nombre_video)
    ruta_salida = os.path.join(DATA_PROCESSED_DIR, 'resultado_analisis.mp4')
    
    captura = cv2.VideoCapture(ruta_entrada)
    if not captura.isOpened():
        print(f"❌ Error al abrir video para renderizado: {ruta_entrada}")
        return
        
    alto = int(captura.get(cv2.CAP_PROP_FRAME_HEIGHT))
    ancho = int(captura.get(cv2.CAP_PROP_FRAME_WIDTH))
    fps_video = captura.get(cv2.CAP_PROP_FPS)
    
    codec = cv2.VideoWriter_fourcc(*'mp4v')
    resultado = cv2.VideoWriter(ruta_salida, codec, fps_video, (ancho, alto))
    
    f_actual = 0
    x_inicio = int(ancho - 177 - 50)
    y_barra = alto - 100
    
    while captura.isOpened():
        exito, foto = captura.read()
        if not exito: break
        
        foto_clara = cv2.LUT(foto, TABLA_GAMMA)
        
        # Dibujar guías visuales de las ROIs
        cv2.rectangle(foto_clara, (max(0, x_gota_1 - ancho_roi), 0), (min(ancho, x_gota_1 + ancho_roi), alto), (255, 150, 100), 1)
        cv2.rectangle(foto_clara, (max(0, x_gota_2 - ancho_roi), 0), (min(ancho, x_gota_2 + ancho_roi), alto), (100, 100, 255), 1)
        
        # Estampa de tiempo física en ms
        t_ms = (f_actual - t_0_global) / FPS_FISICA * 1000
        cv2.putText(foto_clara, f"t = {t_ms:.2f} ms", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        
        # Barra de escala (10 mm)
        cv2.line(foto_clara, (x_inicio, y_barra), (x_inicio + 177, y_barra), (255, 255, 255), 2)
        cv2.putText(foto_clara, "10 mm", (x_inicio + 10, y_barra - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        resultado.write(foto_clara)
        f_actual += 1

    captura.release()
    resultado.release()
    print(f"🎬 Video demostrativo exportado a: {ruta_salida}")