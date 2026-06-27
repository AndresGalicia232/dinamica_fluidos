% 1. Configuración de Archivos y Recorte
nombre_video = 'f20.0_fps120_1.avi'; 
recorte = [0.0265, 0.1225, 1.1540, 0.4840] * 1.0e+03; 
tiempo_inicio = 0; 
tiempo_fin = 3; 

% 2. Inicialización
disp('Inicializando el sistema óptico...');
v = VideoReader(nombre_video);
Iref_rgb = readFrame(v); 
Iref_gray = rgb2gray(Iref_rgb);
Iref_crop = imcrop(Iref_gray, recorte); 
Iref = double(Iref_crop);

[kr, ku] = findorthcarrierpks(Iref, 4*pi/min(size(Iref)), Inf);
krad = sqrt(sum((kr-ku).^2))/2;
fIref = fft2(Iref);
cr = getcarrier(fIref, kr, krad);
cu = getcarrier(fIref, ku, krad);
disp('Sistema calibrado. Iniciando análisis dinámico');

% 3. Posicionar el video y configurar la barra
v.CurrentTime = tiempo_inicio; % <- Salto exacto al segundo n
total_frames = round((tiempo_fin - tiempo_inicio) * v.FrameRate);
barra_progreso = waitbar(0, 'Iniciando la reconstrucción matemática...');

% 4. El Bucle Único de Procesamiento
frame_count = 1;
H_video = []; 
disp('Procesando video...');

for i = 1:total_frames
    Idef_rgb = readFrame(v);
    Idef_gray = rgb2gray(Idef_rgb);
    Idef = double(imcrop(Idef_gray, recorte));

    fIdef = fft2(Idef);
    [u, v_disp] = fcd_dispfield(fIdef, cr, cu);
    h = fftinvgrad(-u, -v_disp);
    H_video(:,:,i) = h; 

    % <- Actualización dinámica de la barra de progreso
    porcentaje = i / total_frames;
    mensaje = sprintf('Procesando fotograma %d de %d', i, total_frames);
    waitbar(porcentaje, barra_progreso, mensaje);
end


close(barra_progreso); % 
disp('Cálculo terminado Datos guardados en H_video.');
save('salida_experimento1.mat', 'H_video', 'recorte');


