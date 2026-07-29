load('salida_experimento1.mat')

% =========================================================================
% 1. SEPARACIÓN DE DIMENSIONES A PARTIR DE H_video
% =========================================================================
disp('Iniciando separación de dimensiones...');
h_2D = squeeze(mean(H_video, 1)); 

Fsx = 10; % Píxeles por centímetro (Verifica que coincida con tu FOV)
Fst = v.FrameRate; % Fotogramas por segundo 

% Calculamos los límites máximos para que sepas hasta dónde puedes llegar
total_fotogramas = size(h_2D, 2);
total_pixeles = size(h_2D, 1);

% -------------------------------------------------------------------------
% --- ¡AQUÍ CAMBIAS LOS NÚMEROS! ---
% -------------------------------------------------------------------------

% 1. TIEMPO FIJO (Análisis Espacial)
% Congelamos el tiempo exactamente a la mitad del video. 
% Aquí aseguramos que el Steren Duino está operando a velocidad constante.
idx_fotograma = 20; 

% 2. POSICIÓN FIJA (Análisis Temporal)
% Para los 20 Hz (régimen capilar que pierde energía muy rápido), 
% analizamos a un tercio del tanque. Lo suficientemente lejos de la pala 
% para evitar turbulencia, pero antes de que la ola muera o rebote en la pared.
idx_pixel = 20; 

% -------------------------------------------------------------------------
% -------------------------------------------------------------------------

% Extraemos las señales y eliminamos el Componente DC (Centrado en cero)
h_espacial = h_2D(:, idx_fotograma);
h_espacial = h_espacial - mean(h_espacial);

h_temporal = h_2D(idx_pixel, :);
h_temporal = h_temporal - mean(h_temporal);

% Traducimos los índices a unidades físicas
tiempo_fijo_s = (idx_fotograma - 1) / Fst; 
posicion_fija_cm = (idx_pixel - 1) / Fsx; 
fprintf('Análisis Espacial congelado en t = %.3f s (Fotograma %d de %d)\n', tiempo_fijo_s, idx_fotograma, total_fotogramas);
fprintf('Análisis Temporal congelado en x = %.3f cm (Píxel %d de %d)\n', posicion_fija_cm, idx_pixel, total_pixeles);

% =========================================================================
% 2. GRÁFICAS DE SEÑALES PURAS (Dominio Físico)
% =========================================================================
fig1 = figure('Name', 'Señales Físicas Puras', 'Position', [100, 100, 800, 400]);

% Gráfica Espacial
subplot(1,2,1);
x_axis = (0:length(h_espacial)-1) / Fsx; % Eje en cm
plot(x_axis, h_espacial, 'b', 'LineWidth', 1.5);
title('Perfil Espacial (t = constante)');
xlabel('Posición x (cm)');
ylabel('Amplitud Relativa');
axis tight; % Ajusta los bordes
grid on;

% Gráfica Temporal
subplot(1,2,2);
t_axis = (0:length(h_temporal)-1) / Fst; % Eje en segundos
plot(t_axis, h_temporal, 'r', 'LineWidth', 1.5);
title('Dinámica Temporal (x = constante)');
xlabel('Tiempo (s)');
ylabel('Amplitud Relativa');
axis tight; % Ajusta los bordes
grid on;

% =========================================================================
% 3. ANÁLISIS DE FOURIER (FFT) Y GRÁFICAS (Dominio de Frecuencias)
% =========================================================================
% =========================================================================
% 3. ANÁLISIS DE FOURIER (FFT) Y GRÁFICAS (Dominio de Frecuencias)
% =========================================================================
fig2 = figure('Name', 'Espectros de Fourier', 'Position', [150, 150, 800, 400]);

% --- FFT Espacial ---
L_x = length(h_espacial);
Y_x = fft(h_espacial);
P2_x = abs(Y_x / L_x);
P1_x = P2_x(1:floor(L_x/2)+1);
P1_x(2:end-1) = 2*P1_x(2:end-1);
f_espacial = Fsx * (0:(L_x/2)) / L_x; 

subplot(1,2,1);
plot(f_espacial, P1_x, 'b', 'LineWidth', 1.5);
title('Espectro de Frecuencia Espacial');
xlabel('Frecuencia Espacial (ciclos/cm)');
ylabel('|P1(x)|');
xlim([0, 0.5]); % AMPLIADO a 0.5 para poder ver el pico espacial de 20 Hz
grid on;

% --- FFT Temporal ---
L_t = length(h_temporal);
Y_t = fft(h_temporal);
P2_t = abs(Y_t / L_t);
P1_t = P2_t(1:floor(L_t/2)+1);
P1_t(2:end-1) = 2*P1_t(2:end-1);
f_temporal = Fst * (0:(L_t/2)) / L_t; 

subplot(1,2,2);
plot(f_temporal, P1_t, 'r', 'LineWidth', 1.5);
title('Espectro de Frecuencia Temporal');
xlabel('Frecuencia Temporal (Hz)');
ylabel('|P1(t)|');
xlim([0, 30]); % AMPLIADO a 30 Hz para poder ver los picos de 12 y 20 Hz
grid on;
% --- EXPORTACIÓN PARA LATEX ---
disp('Exportando gráficas a PDF vectorial...');
exportgraphics(fig1, 'senales_fisicas_20Hz.0.pdf', 'ContentType', 'vector');
exportgraphics(fig2, 'espectros_fourier_20Hz.0.pdf', 'ContentType', 'vector');

% =========================================================================
% 4. EXTRACCIÓN DE PARÁMETROS (TOTALMENTE INDEPENDIENTES)
% =========================================================================

% --- A. ANÁLISIS ESPACIAL (Filtro Pasa-Altas) ---
% Filtramos las frecuencias muy bajas
frec_corte = 0.05; % Ignorar olas más largas que 20 cm
indices_validos = find(f_espacial >= frec_corte); 

% Buscamos el pico máximo SOLO dentro del rango válido
[~, idx_relativo] = max(P1_x(indices_validos)); 
idx_real_x = indices_validos(idx_relativo); % Recuperamos el índice original del arreglo

f_s = f_espacial(idx_real_x); % Frecuencia espacial (ciclos/cm)
lambda_exp = 1 / f_s; 
k_exp = 2 * pi * f_s; 

% --- B. ANÁLISIS TEMPORAL ---
% Aquí solo ignoramos el componente DC (índice 1)
[~, idx_t] = max(P1_t(2:end));
f_t = f_temporal(idx_t + 1); % Frecuencia temporal (Hz)
T_exp = 1 / f_t; 
omega_exp = 2 * pi * f_t; 

% --- C. CONTRASTE (Velocidad de Fase) ---
v_fase = omega_exp / k_exp; % cm/s

% --- RESULTADOS ---
disp('--------------------------------------------------');
disp('RESULTADOS DEL ANÁLISIS UNIDIMENSIONAL (FFT)');
disp('--------------------------------------------------');
fprintf('[CONDICIÓN ESPACIAL] -> Analizado en t = %.3f s\n', tiempo_fijo_s);
fprintf('  Frecuencia espacial (fs) : %.4f ciclos/cm\n', f_s);
fprintf('  Longitud de onda (lambda): %.4f cm\n', lambda_exp);
fprintf('  Número de onda (k)       : %.4f rad/cm\n', k_exp);
disp('--------------------------------------------------');
fprintf('[CONDICIÓN TEMPORAL] -> Analizado en x = %.3f cm\n', posicion_fija_cm);
fprintf('  Frecuencia temporal (f)  : %.4f Hz\n', f_t);
fprintf('  Periodo (T)              : %.4f s\n', T_exp);
fprintf('  Frecuencia angular (w)   : %.4f rad/s\n', omega_exp);
disp('--------------------------------------------------');
disp('[PARÁMETRO DE CONTRASTE]');
fprintf('  Velocidad de Fase (vp)   : %.4f cm/s\n', v_fase);
disp('--------------------------------------------------');