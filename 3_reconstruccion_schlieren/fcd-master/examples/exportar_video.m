% === 1. CONFIGURACIÓN DEL VIDEO DE SALIDA ===
nombre_salida = 'superficie_reconstruida.mp4';
vidObj = VideoWriter(nombre_salida, 'MPEG-4'); % Formato MP4 estándar

% Configurar la tasa de cuadros del video final
vidObj.FrameRate = 5; 
open(vidObj);

% PARAMETRIZACIÓN ESPACIAL
cm_por_pixel = 0.05; % Factor de conversión
[filas, columnas, num_frames] = size(H_video);
h_maxima = max(abs(H_video(:))); 

x_cm = (1:columnas) * cm_por_pixel;
y_cm = (1:filas) * cm_por_pixel;

% === 3. CREACIÓN DEL LIENZO INVISIBLE ===
fig = figure('Visible', 'off', 'Position', [100, 100, 900, 650]); % Asi no se miran cada una en patalla por separado
ax = axes('Parent', fig);

disp('Exportando video');
barra_progreso = waitbar(0, 'Creando archivo de video');

% AQUI VOY A PEGAR TODOS LOS FOTOGRAMAS
for i = 1:num_frames
    % Limpiar los ejes para evitar sobrecargar la memoria del lienzo
    cla(ax);

    % Renderizar la superficie con los vectores espaciales escalados
    surf(ax, x_cm, y_cm, H_video(:,:,i), 'EdgeColor', 'none'); 

    % Fijar paleta, color y límites para que el video no sufra saltos visuales
    colormap(ax, jet);
    caxis(ax, [-100, 100]); 
    zlim(ax, [-h_maxima, h_maxima]);  
    view(ax, [-45, 45]); % Ángulo de perspectiva 3D

    % Configuración de iluminación para simular la superficie del fluido
    lighting(ax, 'gouraud'); 
    camlight(ax, 'right');            
    grid(ax, 'on');

    % Formato de etiquetas académicas
    title(ax, sprintf('Reconstrucción de Superficie - Tiempo (Frame: %d)', i));
    xlabel(ax, 'x (cm)');
    ylabel(ax, 'y (cm)');
    zlabel(ax, 'Amplitud (h)');

    % Capturar el estado actual de la figura invisible
    frame_capturado = getframe(fig);

    % Escribir el fotograma en el archivo de video
    writeVideo(vidObj, frame_capturado);

    % Actualizar la barra de progreso informativa
    waitbar(i/num_frames, barra_progreso, sprintf('Progreso: %d%%', round((i/num_frames)*100)));
end

% === 5. CIERRE Y GUARDADO ===
close(vidObj); % Cierra el archivo y finaliza la compresión del MP4
close(fig);    % Elimina la figura invisible de la memoria RAM
close(barra_progreso);

disp(['Video exportado exitosamente con el nombre: ', nombre_salida, '!']);