% =========================================================================
% EXTRACCIÓN DE ENVOLVENTE Y EXPORTACIÓN A CURVE FITTER
% =========================================================================
clear; clc;

% 1. Cargar los datos del experimento
load('salida_experimento1.mat');
h_2D = squeeze(mean(H_video, 1)); 
Fsx = 10; % Píxeles por centímetro

% Seleccionamos el 
idx_fotograma = 20; 

% Extraemos y centramos la señal
h_espacial = h_2D(:, idx_fotograma);
h_espacial = h_espacial - mean(h_espacial);
x_axis = (0:length(h_espacial)-1)' / Fsx; % Eje X en cm 

% 2. Encontrar los picos (Máximos locales)
[picos, loc_picos] = findpeaks(h_espacial, 'MinPeakDistance', 10);
x_picos = x_axis(loc_picos); 

% 3. Limpieza de datos (Preparación para el ajuste exponencial)
% Evitamos ceros o valores negativos que arruinen el modelo físico
indices_validos = picos > 0;
x_fit = x_picos(indices_validos);
y_fit = picos(indices_validos);

disp('Datos extraídos correctamente. Intentando abrir la herramienta de ajuste...');

% =========================================================================
% 4. APERTURA SEGURA DE LA HERRAMIENTA (Manejo de versiones)
% =========================================================================
try
    % Intento 1: Versiones nuevas de MATLAB
    curveFitter(x_fit, y_fit);
    disp('Curve Fitter (versión moderna) abierto con éxito.');
catch
    try
        % Intento 2: Versiones clásicas de MATLAB
        cftool(x_fit, y_fit);
        disp('CFTOOL (versión clásica) abierto con éxito.');
    catch
        % Intento 3: Si MATLAB bloquea el comando, las variables ya están listas
        disp('======================================================');
        disp('ATENCIÓN: MATLAB no dejó abrir la app por código.');
        disp('Pero tus variables "x_fit" y "y_fit" ya están listas.');
        disp('Ve a la pestaña "APPS" en MATLAB y dale clic a "Curve Fitter",');
        disp('o escribe "curveFitter" en la consola de abajo y dale Enter.');
        disp('======================================================');
    end
end