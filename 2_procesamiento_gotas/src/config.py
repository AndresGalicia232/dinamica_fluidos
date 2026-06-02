import os
import numpy as np

# ==========================================
# 1. RUTAS DEL SISTEMA (Entorno Local WSL)
# ==========================================
# Esto detecta automáticamente dónde está tu carpeta
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SRC_DIR)

# Carpetas de datos
DATA_RAW_DIR = os.path.join(BASE_DIR, 'data', 'raw')
DATA_PROCESSED_DIR = os.path.join(BASE_DIR, 'data', 'processed')

# ==========================================
# 2. PARÁMETROS FÍSICOS DEL LABORATORIO
# ==========================================
FPS_FISICA = 1024.0          # Tasa de captura de la cámara
FACTOR_ESPACIAL = 17.7       # Calibración: 177 px / 10 mm = 17.7 px/mm

# ==========================================
# 3. CONFIGURACIÓN DE VISIÓN POR COMPUTADORA
# ==========================================
GAMMA = 2.0
TABLA_GAMMA = np.array([
    ((i / 255.0) ** (1.0 / GAMMA)) * 255 for i in np.arange(0, 256)
]).astype("uint8")

# ==========================================
# 4. CONFIGURACIÓN VISUAL (Gráficas)
# ==========================================
ESTILO_GRAFICAS = 'seaborn-v0_8-whitegrid'
COLORES_DATOS = {'Gota 1': '#FF007F', 'Gota 2': '#00D2FF'}
COLORES_AJUSTE = {'Gota 1': '#800040', 'Gota 2': '#006980'}