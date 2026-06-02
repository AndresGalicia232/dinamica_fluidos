import os
import src.tracker as tr
import src.analysis as an
import src.visualization as vis
from src.config import DATA_RAW_DIR, DATA_PROCESSED_DIR

def main():
    print("="*60)
    print(" INICIANDO PLATAFORMA DE ANÁLISIS MULTI-ROI (LOCAL) ")
    print("="*60)

    # ==========================================
    # 1. PARÁMETROS DEL EXPERIMENTO REAL
    # ==========================================
    NOMBRE_VIDEO = 'video_prueba.mp4'  # Debe estar dentro de data/raw/
    
    FOTOGRAMA_IMPACTO_GOTA1 = 21       # Configuración empírica
    X_GOTA_1 = 140                     
    
    FOTOGRAMA_IMPACTO_GOTA2 = 310      
    X_GOTA_2 = 345                     
    
    Y_SUPERFICIE = 800                 
    ANCHO_ROI = 100                    

    ruta_comp = os.path.join(DATA_RAW_DIR, NOMBRE_VIDEO)
    if not os.path.exists(ruta_comp):
        print(f" Error: Coloca el archivo '{NOMBRE_VIDEO}' en la ruta: {DATA_RAW_DIR}")
        return

    # ==========================================
    # 2. CALIBRACIÓN DE RELOJES Y SEPARACIÓN
    # ==========================================
    t_0_g1 = FOTOGRAMA_IMPACTO_GOTA1
    t_0_global = t_0_g1 

    if FOTOGRAMA_IMPACTO_GOTA2 is not None:
        t_0_g2 = FOTOGRAMA_IMPACTO_GOTA2
    else:
        print("Buscando automáticamente el impacto de la Gota 2...")
        t_0_g2 = tr.impact_finder(NOMBRE_VIDEO, X_GOTA_2, Y_SUPERFICIE, salto_inicial=t_0_g1) 
        if t_0_g2 is None or t_0_g2 == 0:
            print(" No se pudo hallar el impacto secundario de forma automática. Usando t0_global.")
            t_0_g2 = t_0_g1

    print(f"-> Reloj Gota 1 sincronizado en frame: {t_0_g1}")
    print(f"-> Reloj Gota 2 sincronizado en frame: {t_0_g2}")
    
    # Procesamiento matemático de las imágenes (OpenCV)
    print("\n[Fase 1] Extrayendo trayectorias matriciales...")
    tr.extraer_datos_roi(NOMBRE_VIDEO, t_0_g1, t_0_global, X_GOTA_1, ANCHO_ROI, 'Gota 1')
    tr.extraer_datos_roi(NOMBRE_VIDEO, t_0_g2, t_0_global, X_GOTA_2, ANCHO_ROI, 'Gota 2')

    # ==========================================
    # 3. FILTRADO Y MODELADO FÍSICO
    # ==========================================
    print("\n[Fase 2] Ejecutando filtros estadísticos y ajustes de velocidad...")
    resultados_cin = {}
    resultados_din = {}
    
    for nombre in ['Gota 1', 'Gota 2']:
        prefijo = nombre.lower().replace(" ", "")
        ruta_caida = os.path.join(DATA_PROCESSED_DIR, f'caida_{prefijo}.csv')
        ruta_cavidad = os.path.join(DATA_PROCESSED_DIR, f'cavidad_{prefijo}.csv')
        
        resultados_cin[nombre] = an.analizar_cinematica(ruta_caida)
        resultados_din[nombre] = an.analizar_dinamica(ruta_cavidad)

    # ==========================================
    # 4. EXPORTACIÓN GRÁFICA Y VIDEO
    # ==========================================
    print("\n[Fase 3] Exportando video con métricas superpuestas...")
    tr.procesar_video_final(NOMBRE_VIDEO, X_GOTA_1, X_GOTA_2, ANCHO_ROI, t_0_global)

    print("\n[Fase 4] Desplegando Dashboard Científico...")
    vis.crear_dashboard(resultados_cin, resultados_din)
    
    print("\n Proceso de análisis concluido.")

if __name__ == "__main__":
    main()