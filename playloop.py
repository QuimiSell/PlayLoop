import time
import re
import pyautogui
import win32gui
import win32con
import win32api

# ============================================================
#  AUTO-CLICK VIDEO — Inyección en Segundo Plano con Detección
# ============================================================

DURACION_TOTAL = 4 * 3600
CUENTA_REGRESIVA = 5
HOLGURA_AUTOMATICA = 2.0  # Holgura calculada automáticamente en segundos

def solicitar_duracion():
    while True:
        entrada = input("Ingrese la duración del video en formato MM:SS (ej. 01:45): ").strip()
        match = re.match(r"^(\d+):([0-5]\d)$", entrada)
        if match:
            minutos = int(match.group(1))
            segundos = int(match.group(2))
            return minutos * 60 + segundos
        else:
            print("Formato inválido. Por favor use el formato MM:SS (ejemplo: 02:05 o 00:58).")

def cuenta_regresiva_captura():
    # 1. Captura del botón PLAY/PAUSE
    print("\n=== PASO 1: CAPTURA DEL BOTÓN PLAY ===")
    print("Posiciona el mouse sobre el botón PLAY en tu reproductor/navegador.")
    for i in range(CUENTA_REGRESIVA, 0, -1):
        print(f"Capturando botón en {i}...", end="\r", flush=True)
        time.sleep(1)
    
    x_click, y_click = pyautogui.position()
    hwnd = win32gui.WindowFromPoint((x_click, y_click))
    x_rel, y_rel = win32gui.ScreenToClient(hwnd, (x_click, y_click))
    print(f"\n✓ Coordenadas del botón capturadas: ({x_click}, {y_click}) | Relativas: ({x_rel}, {y_rel})")

    # 2. Captura del área del video con movimiento
    print("\n=== PASO 2: CAPTURA DEL ÁREA DEL VIDEO ===")
    print("Posiciona el mouse sobre una zona del video que tenga movimiento constante (para detectar si se pausa).")
    for i in range(CUENTA_REGRESIVA, 0, -1):
        print(f"Capturando zona de video en {i}...", end="\r", flush=True)
        time.sleep(1)
    
    x_video, y_video = pyautogui.position()
    print(f"\n✓ Coordenadas de monitoreo de video capturadas: ({x_video}, {y_video})")
    
    return hwnd, x_rel, y_rel, x_video, y_video

def click_fondo(hwnd, x_rel, y_rel):
    """
    Envía un clic a la ventana mediante la API de Windows.
    No mueve el cursor físico del usuario.
    """
    lparam = win32api.MAKELONG(x_rel, y_rel)
    # Enviar botón presionado
    win32gui.PostMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lparam)
    time.sleep(0.05)
    # Enviar botón soltado
    win32gui.PostMessage(hwnd, win32con.WM_LBUTTONUP, 0, lparam)

def capture_region(x, y, size=15):
    """
    Captura una pequeña región alrededor de las coordenadas globales (x, y) de la pantalla.
    """
    left = x - size // 2
    top = y - size // 2
    return pyautogui.screenshot(region=(left, top, size, size))

def images_are_equal(img1, img2, tolerance=5):
    """
    Compara dos imágenes de PIL píxel a píxel permitiendo cierta tolerancia.
    """
    if img1 is None or img2 is None:
        return False
    if img1.size != img2.size:
        return False
    
    data1 = list(img1.getdata())
    data2 = list(img2.getdata())
    
    diff_count = 0
    total_pixels = len(data1)
    
    for p1, p2 in zip(data1, data2):
        if isinstance(p1, tuple) and isinstance(p2, tuple):
            dist = sum(abs(c1 - c2) for c1, c2 in zip(p1, p2))
            if dist > tolerance:
                diff_count += 1
        else:
            if abs(p1 - p2) > tolerance:
                diff_count += 1
                
    # Si más del 98% de los píxeles son iguales, consideramos que son idénticos (estático)
    return diff_count <= (total_pixels * 0.02)

def main():
    duracion_video = solicitar_duracion()
    holgura = HOLGURA_AUTOMATICA
    
    hwnd, x_rel, y_rel, x_video, y_video = cuenta_regresiva_captura()
    
    inicio = time.time()
    clicks = 0
    tiempo_restante = DURACION_TOTAL
    
    print("\nIniciando automatización con detección de pausas y re-reproducción.")
    print("El video debe permanecer visible en la pantalla para poder detectar si se pausa.")
    print("Ya puedes dejar el mouse libre.\n")
    
    # Hacer el primer click para iniciar la reproducción
    click_fondo(hwnd, x_rel, y_rel)
    clicks += 1
    ultimo_click_time = time.time()
    print(f"Click #{clicks} | Video iniciado a las {time.strftime('%H:%M:%S')}")
    
    ultimo_frame = None
    ultimo_check_time = time.time()
    CHECK_INTERVAL = 2.0  # Cada cuánto verificar si el video se pausó
    GRACE_PERIOD = 3.0    # Tiempo de gracia tras hacer clic para dar tiempo a reproducir
    
    while tiempo_restante > 0:
        try:
            ahora = time.time()
            transcurrido = ahora - inicio
            tiempo_restante = DURACION_TOTAL - transcurrido
            
            tiempo_desde_ultimo_click = ahora - ultimo_click_time
            
            # 1. Comprobar si ya pasó la duración del video + holgura para el siguiente bucle natural
            if tiempo_desde_ultimo_click >= (duracion_video + holgura):
                print(f"\n[+] Duración de video completada ({duracion_video}s + {holgura}s holgura). Reiniciando reproducción...")
                click_fondo(hwnd, x_rel, y_rel)
                clicks += 1
                ultimo_click_time = time.time()
                ultimo_frame = None  # Limpiar buffer de frame
                time.sleep(GRACE_PERIOD)  # Dar tiempo para que comience
                continue
            
            # 2. Comprobar si el video se ha pausado (fotograma estático en el video)
            if ahora - ultimo_check_time >= CHECK_INTERVAL:
                ultimo_check_time = ahora
                
                # Solo verificamos fuera del periodo de gracia inmediato después del clic
                if tiempo_desde_ultimo_click > GRACE_PERIOD:
                    frame_actual = capture_region(x_video, y_video)
                    
                    if ultimo_frame is not None:
                        if images_are_equal(ultimo_frame, frame_actual, tolerance=5):
                            print(f"\n[!] ¡PAUSA DETECTADA! Fotograma estático en ({x_video}, {y_video}).")
                            print("Re-reproduciendo...")
                            click_fondo(hwnd, x_rel, y_rel)
                            clicks += 1
                            ultimo_click_time = time.time()
                            ultimo_frame = None
                            time.sleep(GRACE_PERIOD)
                            continue
                            
                    ultimo_frame = frame_actual
            
            # Dormir para evitar alto consumo de CPU
            time.sleep(0.1)
            
        except KeyboardInterrupt:
            print("\nDetenido por el usuario con Ctrl+C.")
            break

if __name__ == "__main__":
    main()