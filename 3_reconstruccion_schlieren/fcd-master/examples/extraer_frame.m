% 1. Nombre de tu archivo de video
nombre_video = 'gota_reconstruccion_2.avi'; 

% Abrir el lector de video
v = VideoReader(nombre_video);

% 2. Leer el primer cuadro disponible 
primer_cuadro = readFrame(v);

% 3. Guardar ese cuadro como una imagen en tu carpeta
imwrite(primer_cuadro, 'referencia.png');

disp('Imagen extraída y guardada como referencia.png con éxito');