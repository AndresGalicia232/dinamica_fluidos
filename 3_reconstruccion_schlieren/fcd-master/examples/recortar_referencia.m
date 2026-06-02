% 1. Cargar la imagen que acabas de extraer
I_rgb = imread('referencia.png'); 
I_gray = rgb2gray(I_rgb); % Convertir a escala de grises

% 2. Iniciar la herramienta de recorte
disp('Dibuja un rectángulo sobre la zona limpia del tablero.');

figure(1);
title('Selecciona tu área de interés y haz doble clic');
[Iref_crop_img, rectangulo] = imcrop(I_gray); 

% 3. Imprimir las coordenadas de recorte
disp('---------------------------------------------------');
disp('[x, y, ancho, alto]:');
disp(rectangulo);
disp('---------------------------------------------------');

% 4. Prueba matemática: ¿Es válida esta región?
% Convertimos a formato numérico (double) para que FCD pueda hacer el cálculo
Iref_crop = double(Iref_crop_img);

% Buscamos los picos portadores 
[kr, ku] = findorthcarrierpks(Iref_crop, 4*pi/min(size(Iref_crop)), Inf);

disp('La configuración óptica está lista.');

% Te mostramos cómo quedó tu área final
figure(2);
imshow(Iref_crop_img);
title('Área oficial de análisis FCD');