
% AUTOMATIZACIÓN DE ANÁLISIS ÓPTICO Y DE FOURIER PARA OLAS

clear; clc; close all;

% 1. Configuración de Directorios
carpeta_videos = uigetdir('', 'Selecciona la carpeta con los videos (ej. hidrofobico)');
if carpeta_videos == 0
    disp('Operación cancelada por el usuario.');
    return;
end

carpeta_resultados = fullfile(carpeta_videos, 'Resultados_Analisis');
if ~exist(carpeta_resultados, 'dir')
    mkdir(carpeta_resultados);
end

% 2. Búsqueda de archivos de video dinámicos (Ignorará el de referencia)
archivos = dir(fullfile(carpeta_videos, 'f*.avi'));
num_videos = length(archivos);

if num_videos == 0
    disp('No se encontraron videos con el prefijo "f" en la carpeta.');
    return;
end

fprintf('Se encontraron %d videos dinámicos para procesar.\n', num_videos);


% 2.5 INTERFAZ DE RECORTE Y CALIBRACIÓN (Fondo de Referencia Estático)

disp('Cargando el video estático de referencia...');

ruta_ref = fullfile(carpeta_videos, 'VideoReferencia.avi'); 

if ~exist(ruta_ref, 'file')
    error('No se encontró "VideoReferencia.avi" en la carpeta. Verifica el nombre exacto.');
end

v_ref = VideoReader(ruta_ref); %[cite: 4]
primer_cuadro_rgb = readFrame(v_ref); %[cite: 4]
primer_cuadro_gray = rgb2gray(primer_cuadro_rgb); %[cite: 3]

disp('Dibuja un rectángulo sobre la zona limpia del tablero y haz doble clic.');
fig_recorte = figure('Name', 'Selección de Área de Análisis');
title('Selecciona tu área de interés y haz doble clic');
[Iref_crop_img, recorte] = imcrop(primer_cuadro_gray); %[cite: 3]
close(fig_recorte);

disp('---------------------------------------------------');
disp('Coordenadas de recorte guardadas [x, y, ancho, alto]:'); %[cite: 3]
disp(recorte); %[cite: 3]
disp('---------------------------------------------------');

% --- CÁLCULO ÚNICO DE LA REFERENCIA ÓPTICA ---
disp('Calculando parámetros ópticos del fondo de referencia (Se hace solo una vez)...');
Iref_crop = double(Iref_crop_img); %[cite: 3]
try
    [kr, ku] = findorthcarrierpks(Iref_crop, 4*pi/min(size(Iref_crop)), Inf); %[cite: 3]
    krad = sqrt(sum((kr-ku).^2))/2;
    fIref = fft2(Iref_crop);
    cr = getcarrier(fIref, kr, krad);
    cu = getcarrier(fIref, ku, krad);
    disp('Validación superada: La configuración óptica del recorte está lista.'); %[cite: 3]
catch
    error('El área seleccionada no contiene un patrón válido. Vuelve a ejecutar e intenta otro recorte.');
end
disp('===================================================');

% 3. Inicialización de variables para la tabla de Excel
NombresArchivos = string(zeros(num_videos, 1));
FrecuenciasNominales = zeros(num_videos, 1);
FPS = zeros(num_videos, 1);
Intentos = zeros(num_videos, 1);

Fs_exp = zeros(num_videos, 1);
Lambda_exp = zeros(num_videos, 1);
K_exp = zeros(num_videos, 1);
F_exp = zeros(num_videos, 1);
T_exp_val = zeros(num_videos, 1);
Omega_exp = zeros(num_videos, 1);
Vp_exp = zeros(num_videos, 1);

% Configuración fija del análisis
Fsx = 10; % Píxeles por cm
idx_pixel = 20; % Píxel para análisis temporal (x fijo)

% 4. BUCLE PRINCIPAL DE PROCESAMIENTO

for i = 1:num_videos
    nombre_actual = archivos(i).name;
    ruta_completa = fullfile(carpeta_videos, nombre_actual);
    NombresArchivos(i) = nombre_actual;
    
    fprintf('\n--- Procesando video %d de %d: %s ---\n', i, num_videos, nombre_actual);
    
    % --- A. Extracción de metadatos ---
    datos_nombre = sscanf(nombre_actual, 'f%f_fps%d_%d');
    if length(datos_nombre) == 3
        FrecuenciasNominales(i) = datos_nombre(1);
        FPS(i) = datos_nombre(2);
        Intentos(i) = datos_nombre(3);
    end
    
    % --- B. Procesamiento Óptico Dinámico (FCD) ---
    v = VideoReader(ruta_completa);
    Fst = v.FrameRate; 
    
    % Cálculo del intervalo central
    duracion_total = v.Duration;
    mitad_video = duracion_total / 2;
    ventana_analisis = 1.0; % Analizamos 1 segundo central
    tiempo_inicio = max(0, mitad_video - (ventana_analisis / 2));
    tiempo_fin = min(duracion_total, mitad_video + (ventana_analisis / 2));
    
    % Salto al tiempo de análisis 
    v.CurrentTime = tiempo_inicio;
    total_frames = round((tiempo_fin - tiempo_inicio) * Fst);
    H_video = zeros(size(Iref_crop, 1), size(Iref_crop, 2), total_frames);
    
    % ¡Fíjate que aquí ya no recalculamos cr ni cu! Usamos los del VideoReferencia
    for f_idx = 1:total_frames
        if hasFrame(v)
            Idef_rgb = readFrame(v);
            Idef_gray = rgb2gray(Idef_rgb);
            Idef = double(imcrop(Idef_gray, recorte));
            fIdef = fft2(Idef);
            [u, v_disp] = fcd_dispfield(fIdef, cr, cu);
            H_video(:,:,f_idx) = fftinvgrad(-u, -v_disp);
        end
    end
    
    % --- C. Separación Dimensional y FFT ---
    h_2D = squeeze(mean(H_video, 1)); 
    
    idx_fotograma_dinamico = round(size(h_2D, 2) / 2);
    
    h_espacial = h_2D(:, idx_fotograma_dinamico) - mean(h_2D(:, idx_fotograma_dinamico));
    h_temporal = h_2D(idx_pixel, :) - mean(h_2D(idx_pixel, :));
    
    % FFT Espacial
    L_x = length(h_espacial);
    Y_x = fft(h_espacial);
    P1_x = abs(Y_x/L_x); P1_x = P1_x(1:floor(L_x/2)+1); P1_x(2:end-1) = 2*P1_x(2:end-1);
    f_espacial = Fsx * (0:(L_x/2)) / L_x;
    
    % FFT Temporal
    L_t = length(h_temporal);
    Y_t = fft(h_temporal);
    P1_t = abs(Y_t/L_t); P1_t = P1_t(1:floor(L_t/2)+1); P1_t(2:end-1) = 2*P1_t(2:end-1);
    f_temporal = Fst * (0:(L_t/2)) / L_t;
    
    % Extracción de parámetros
    frec_corte = 0.05; 
    indices_validos = find(f_espacial >= frec_corte); 
    [~, idx_relativo] = max(P1_x(indices_validos)); 
    idx_real_x = indices_validos(idx_relativo);
    
    Fs_exp(i) = f_espacial(idx_real_x); 
    Lambda_exp(i) = 1 / Fs_exp(i); 
    K_exp(i) = 2 * pi * Fs_exp(i); 
    
    [~, idx_t] = max(P1_t(2:end));
    F_exp(i) = f_temporal(idx_t + 1); 
    T_exp_val(i) = 1 / F_exp(i); 
    Omega_exp(i) = 2 * pi * F_exp(i); 
    Vp_exp(i) = Omega_exp(i) / K_exp(i); 
    
    % --- D. Generación y Guardado de Gráficas ---
    nombre_base = nombre_actual(1:end-4); 
    
    fig1 = figure('Visible', 'off');
    subplot(1,2,1); plot((0:L_x-1)/Fsx, h_espacial, 'b'); title('Perfil Espacial'); grid on;
    subplot(1,2,2); plot((0:L_t-1)/Fst, h_temporal, 'r'); title('Dinámica Temporal'); grid on;
    exportgraphics(fig1, fullfile(carpeta_resultados, sprintf('%s_Senales.pdf', nombre_base)), 'ContentType', 'vector');
    close(fig1);
    
    fig2 = figure('Visible', 'off');
    subplot(1,2,1); plot(f_espacial, P1_x, 'b'); title('Espectro Espacial'); xlim([0, Fsx/2]); grid on;
    subplot(1,2,2); plot(f_temporal, P1_t, 'r'); title('Espectro Temporal'); xlim([0, Fst/2]); grid on;
    exportgraphics(fig2, fullfile(carpeta_resultados, sprintf('%s_Fourier.pdf', nombre_base)), 'ContentType', 'vector');
    close(fig2);
end


% 5. CONSOLIDACIÓN DE DATOS EN EXCEL

disp('==================================================');
disp('Creando tabla de resultados y exportando a Excel...');
TablaResultados = table(NombresArchivos, FrecuenciasNominales, FPS, Intentos, ...
    Fs_exp, Lambda_exp, K_exp, F_exp, T_exp_val, Omega_exp, Vp_exp, ...
    'VariableNames', {'Archivo', 'Frec_Nominal_Hz', 'FPS', 'Intento', ...
    'Fs_ciclos_cm', 'Lambda_cm', 'k_rad_cm', 'Frec_Temporal_Hz', 'Periodo_s', 'Omega_rad_s', 'V_fase_cm_s'});

ruta_excel = fullfile(carpeta_resultados, 'Resumen_Parametros_Olas.xlsx');
writetable(TablaResultados, ruta_excel);

disp('¡Proceso automatizado completado con éxito!');
disp(['Resultados guardados en: ', carpeta_resultados]);