# modelo_datos.py

class StateManager:
    def __init__(self):
        """
        Inicializa la memoria central con 3 canales independientes.
        Cada canal guarda su frecuencia, fase, forma de onda y estado (encendido/apagado).
        """
        self.channels = []
        for _ in range(3):
            self.channels.append({
                "freq_hz": 200.0,
                "phase_deg": 0.0,
                "wave_type": 0,  # 0: Seno, 1: Cuadrada, 2: Triangular
                "enabled": True
            })

    def update_channel(self, idx, param, value):
        """
        Actualiza un parámetro de un canal específico pasando por filtros de seguridad.
        Retorna True si el valor fue válido y se actualizó, False en caso contrario.
        """
        if idx < 0 or idx > 2:
            return False

        try:
            if param == "freq_hz":
                val = float(value)
                # Límite físico práctico del AD9833 (0 a 12.5 MHz)
                if 0 <= val <= 12500000:
                    self.channels[idx][param] = val
                else:
                    return False

            elif param == "phase_deg":
                # El uso del módulo (%) asegura que si tecleas 400°, se guarde como 40°
                val = float(value) % 360.0
                self.channels[idx][param] = val

            elif param == "wave_type":
                val = int(value)
                if val in [0, 1, 2]:
                    self.channels[idx][param] = val
                else:
                    return False

            elif param == "enabled":
                self.channels[idx][param] = bool(value)

            else:
                return False

            return True

        except ValueError:
            # Si se intenta inyectar texto donde va un número, se rechaza
            return False

    def get_channel_state(self, idx):
        """Devuelve una copia segura del estado actual de un canal."""
        if 0 <= idx <= 2:
            return self.channels[idx].copy()
        return None

    def apply_global_settings(self, target_indices, config_dict):
        """
        Aplica un diccionario de configuración temporal a varios canales a la vez.
        (Ideal para tu botón de 'Aplicar a Selección' en la interfaz).
        """
        for t_idx in target_indices:
            if 0 <= t_idx <= 2:
                for param, value in config_dict.items():
                    self.update_channel(t_idx, param, value)

    def sync_to_master(self, master_idx):
        """
        Copia exactamente la configuración del canal maestro (ej. CH1) a los demás.
        """
        if 0 <= master_idx <= 2:
            master_state = self.get_channel_state(master_idx)
            for i in range(3):
                if i != master_idx:
                    self.channels[i] = master_state.copy()


# --- Pequeña prueba de escritorio ---
if __name__ == "__main__":
    modelo = StateManager()
    
    print("Estado inicial CH0:", modelo.get_channel_state(0))
    
    # Intentamos meter un ángulo loco de 450 grados al CH0
    modelo.update_channel(0, "phase_deg", 450)
    print("Estado CH0 tras inyectar 450°:", modelo.get_channel_state(0))
    
    # Sincronizamos todo al CH0
    modelo.sync_to_master(0)
    print("Estado CH2 tras sincronizar con CH0:", modelo.get_channel_state(2))