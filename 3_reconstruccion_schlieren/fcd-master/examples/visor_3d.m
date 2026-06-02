% === 1. CALIBRACIÓN ESPACIAL ===
cm_por_pixel = 0.05; 

% Obtener dimensiones de tu matriz de datos
[filas, columnas, num_frames] = size(H_video);
h_maxima = max(abs(H_video(:))); 

% Crear los vectores de coordenadas físicas reales en centímetros
x_cm = (1:columnas) * cm_por_pixel;
y_cm = (1:filas) * cm_por_pixel;

% === 2. INTERFAZ GRÁFICA ===
fig = figure('Name', 'Visor 3D FCD', 'Position', [100, 100, 800, 600]);
ax = axes('Parent', fig, 'Position', [0.1, 0.2, 0.8, 0.7]);

slider = uicontrol('Parent', fig, 'Style', 'slider', ...
    'Position', [80, 20, 640, 20], ...
    'Min', 1, 'Max', num_frames, 'Value', 1, ...
    'SliderStep', [1/num_frames, 10/num_frames]);

txt_frame = uicontrol('Parent', fig, 'Style', 'text', ...
    'Position', [350, 45, 100, 20], 'String', 'Frame: 1');

% Inicializar la primera vista
dibujar_sabana(1, H_video, x_cm, y_cm, ax, h_maxima);

% Ligar el slider a la actualización
addlistener(slider, 'ContinuousValueChange', @(es, ed) actualizar_visor(es, ax, H_video, x_cm, y_cm, h_maxima, txt_frame));

% === FUNCIONES DEL VISOR ===
function actualizar_visor(slider_obj, ax, H_video, x_cm, y_cm, h_max, txt_obj)
idx = round(slider_obj.Value);
txt_obj.String = sprintf('Frame: %d', idx);
dibujar_sabana(idx, H_video, x_cm, y_cm, ax, h_max);
end

function dibujar_sabana(idx, H_video, x_cm, y_cm, ax, h_max)
% Graficar usando los vectores espaciales x_cm y y_cm
surf(ax, x_cm, y_cm, H_video(:,:,idx), 'EdgeColor', 'none'); 

colormap(ax, jet);
caxis(ax, [-100, 100]); 
zlim(ax, [-h_max, h_max]);  
view(ax, [-45, 45]); 

lighting(ax, 'gouraud'); 
camlight(ax);            
axis(ax, 'tight');
grid(ax, 'on');

% --- Etiquetas formales ---
title(ax, 'Reconstrucción de Superficie');
xlabel(ax, 'x (cm)');
ylabel(ax, 'y (cm)');
zlabel(ax, 'Amplitud relativa (h)');
end