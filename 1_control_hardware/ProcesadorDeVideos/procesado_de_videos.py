
# #Este programa analiza un video y le inserta una referencia de escala deseada
# asi como un temporalizador, aumenta el brillo evitando perder constraste y encuentra el momento de impacto

import cv2
import numpy as np
import os

captura = cv2.VideoCapture("video_prueba.mp4") #Leemos el archivo de video



def impact_finder(ruta_video,x_impact,y_impact,humbral=30,salto_inicial=100): #Esta función analiza un punto fijo especial en un video y obtiene el fotograma correspondiente a cuando este cambia mas que cierto humbral

    captura = cv2.VideoCapture(ruta_video) #Abrimos el archivo a analizar
    f_actual = 0 #Contador de fotogramas
    valor_anterior = None #Valor del pixel a comparar
    t_0 = 0 #Fotograma donde el cambio del pixel es mayor al humbral

    while captura.isOpened():
        exito, fotograma = captura.read() #

        if not exito: #El video tiene menos de 2 fotogramas
            break

        if f_actual < salto_inicial: #No analizaremos los fotogramas anteriores hasta un salto dado para ahorrar calculos
            f_actual += 1
            continue


        gris = cv2.cvtColor(fotograma, cv2.COLOR_BGR2GRAY)   # Convertimos a grises para simplificar el cálculo de luz



        valor_actual = int(gris[y_impact, x_impact])  # Usamos int() para evitar errores si la resta da números negativos

        if valor_anterior is None:
            valor_anterior = valor_actual
            f_actual += 1
            continue


        diferencia = abs(valor_actual - valor_anterior) # Calculamos la diferencia absoluta entre el fotograma anterior y este


        if diferencia > umbral:
            t_0_encontrado = f_actual
            print(f" ¡Impacto detectado en el fotograma {t_0_encontrado}!")
            break

        valor_anterior = valor_actual
        f_actual += 1

    cap_temp.release()
    return t_0_encontrado



if not captura.isOpened():
    print("ERROR: No se encuentra el video. Revisa la carpeta local.")  #Creamos este error por si el script no halla el archivo
else:

  #Extraemos las propiedades del archivo para replicarlas en el nuevo y evitar deformacion
  alto = int(captura.get(cv2.CAP_PROP_FRAME_HEIGHT))
  ancho = int(captura.get(cv2.CAP_PROP_FRAME_WIDTH))
  total_fotogramas = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))


  factor_temporal_fisico = 1024 #fps de captura del video
  factor_temporal_reproduccion =captura.get(cv2.CAP_PROP_FPS) #fps que se asigna al archivo para creacion y reproducción
  gamma = 2 #Factor de aumento de brillo
  tabla = np.array([((i / 255.0) ** (1.0 / gamma)) * 255 for i in np.arange(0, 256)]).astype("uint8") # Este objeto es mapeo que normaliza, exponencia y regresa al dominio original

  t_0 = total_fotogramas/2#impact_finder('video_prueba.mp4', x_impact=600, y_impact=800, umbral=40) #Define el fotograma asignado a nuestro cero temporal


  ##Factor de calibración, referencia espacial del video

  factor_espacial = 50 # Cantidad de pixeles a la que equivale una distancia de 1mm en el video.
  escala_espacial = 10 #Tamaño maximo de la barra de escala en mm

  codec = cv2.VideoWriter_fourcc(*'mp4v') #Este es el codec que necesitamos para generar un archivo .mp4
  resultado = cv2.VideoWriter('resultado.mp4', codec, factor_temporal_reproduccion, (ancho,alto))  #Esto crea nuestro nuevo video a la velocidad deseada

  f_actual = 0 #Iniciamos el contador de fotogramas

  longitud_barra = escala_espacial * factor_espacial # El tamaño de la barra de referencia espacial en pixeles
  x_inicio = ancho - factor_espacial * escala_espacial - 50 #Coordenada horizontal de la barra
  y_barra = alto - 100 #Coordenada espacial


  while captura.isOpened():

    t_ms = (f_actual - t_0 )/factor_temporal_fisico * 1000  # Calculamos el valor correspondiente al tiempo en segundos
    t = f"{t_ms:.2f}" # Solo dos decimales


    condicion, foto = captura.read() # condicion == False cuando el video termina y foto es la matriz que alberga al fotograma

    if condicion == True: # Asignamos las escalas




      #Aplicamos el mapeo de exponenciación a la matriz de la imagen
      foto_clara = cv2.LUT(foto, tabla)


      #Aplicamos la escala temporal
      cv2.putText(foto_clara, "t = " + t + "ms", (50,200), cv2.FONT_HERSHEY_SIMPLEX, fontScale= 1, color = (255, 255, 255))

      #Aplicamos la escala espacial
      cv2.line(foto_clara, (x_inicio, y_barra), (x_inicio + longitud_barra, y_barra), (255, 255, 255), thickness=2)
      cv2.line(foto_clara, (x_inicio, y_barra + 4), (x_inicio , y_barra - 4 ), (255, 255, 255), thickness=2)
      cv2.line(foto_clara, (x_inicio + longitud_barra, y_barra + 4), (x_inicio + longitud_barra , y_barra - 4 ), (255, 255, 255), thickness=2)
      cv2.putText(foto_clara, str(escala_espacial) + "mm", (x_inicio + int(longitud_barra/4), y_barra - 20), cv2.FONT_HERSHEY_SIMPLEX, fontScale=1, color=(255, 255, 255))

      resultado.write(foto_clara)


    else : #Cerramos y nos vamos
      break
    f_actual = f_actual + 1

    if f_actual < total_fotogramas: # Esto solo nos imprime el progreso del procesado en porcentaje
        os.system('cls')
        print(f"\rProcesando fotogramas: {f_actual/total_fotogramas * 100:.0f} %",end="", flush=True)


  captura.release()
  resultado.release()
  print("\nEscalas añadidas con exito")


