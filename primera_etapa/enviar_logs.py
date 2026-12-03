import subprocess
import sys
import socket
import threading
import time

# Configuración del servidor receptor de logs
SERVER_IP = "10.0.0.1"
SERVER_PORT = 5000

cmd = ["./interplanetary-demo", "-i", "samples/chat-demo/membership-2", "0"]

try:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((SERVER_IP, SERVER_PORT))
    print(f"[+] Conectado a {SERVER_IP}:{SERVER_PORT}. Iniciando aplicación...")
except Exception as e:
    print(f"[-] Error al conectar con el servidor de logs: {e}")
    sys.exit(1)

proceso = subprocess.Popen(
    cmd,
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    bufsize=1  # Line buffered
)

# Variables de control y sincronización
tx_en_vuelo = False
lock_estado = threading.Lock()

def auto_sender(proc):
    global tx_en_vuelo
    contador = 1
    time.sleep(5)  # Esperar a que el nodo conecte con sus pares de la red
    
    while proc.poll() is None:
        # 1. Comprobamos si hay una transacción anterior todavía en vuelo
        with lock_estado:
            if tx_en_vuelo:
                # Si todavía no se confirmó la anterior, esperamos un poco y reevaluamos
                # sin saturar la CPU ni enviar ráfagas
                time.sleep(0.1)
                continue
            
            # Marcamos que pasamos a tener una transacción en vuelo
            tx_en_vuelo = True

        try:
            mensaje = f"Telemetria-DSN-Auto-{contador}\n"
            proc.stdin.write(mensaje)
            proc.stdin.flush()
            print(f"[AUTO-TRANSACTION] Enviada transacción #{contador} (Esperando acuse...)")
            contador += 1
            
            # 2. Control estricto de tiempo: esperamos el OK o un máximo de 35 segundos
            inicio_espera = time.time()
            timeout_maximo = 90.0
            
            while True:
                with lock_estado:
                    if not tx_en_vuelo:
                        # ¡Llegó el OK del nodo! Rompemos el ciclo de espera
                        break
                
                if time.time() - inicio_espera > timeout_maximo:
                    print(f"[-] Warning: Timeout de {timeout_maximo}s esperando confirmación. Liberando bloqueo...")
                    with lock_estado:
                        tx_en_vuelo = False # Forzamos la liberación para no quedar colgados
                    break
                
                time.sleep(0.1)

            # 3. GARANTÍA DE INTERVALO: Una vez confirmada (o transcurrido el timeout), 
            # forzamos exactamente los 2 segundos de pausa antes de permitir el próximo envío.
            time.sleep(20.0)
            
        except Exception as ex:
            print(f"[-] Error enviando transacción automática: {ex}")
            break

# Lanzamos el hilo emisor controlado
hilo_emisor = threading.Thread(target=auto_sender, args=(proceso,), daemon=True)
hilo_emisor.start()

try:
    # Leer línea por línea la salida del programa y reenviarla al servidor central
    for linea in proceso.stdout:
        print(linea, end="")
        s.sendall(linea.encode('utf-8', errors='ignore'))
        
        # Detector de confirmación estricto basado en la entrega del consenso
        if "delivering with unanimous fast path" in linea or "decision=true" in linea:
            with lock_estado:
                if tx_en_vuelo:
                    tx_en_vuelo = False  # Activamos el OK para que el emisor sepa que ya se procesó
            
except KeyboardInterrupt:
    proceso.terminate()
finally:
    s.close()
    print("\n[-] Proceso finalizado y socket cerrado.")
