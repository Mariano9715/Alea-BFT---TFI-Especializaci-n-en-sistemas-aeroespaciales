import asyncio
import csv
import subprocess
from datetime import datetime

CSV_FILENAME = "latency_sweep_metrics.csv"

# Mapeo de IDs de VMs en Proxmox según tu topología previa
YAML_TO_VM = {110: 100, 120: 101, 220: 102, 11: 103, 21: 104}

def init_csv_log():
    with open(CSV_FILENAME, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            "real_timestamp", "step_duration_s", "target_delay_ms", 
            "active_node", "tap_tx_bytes", "tap_rx_bytes", "status_description"
        ])

def append_csv_row(delay_ms, active_node, tx, rx, desc):
    with open(CSV_FILENAME, mode='a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            60, delay_ms, active_node, tx, rx, desc
        ])
        f.flush()

def apply_tc_to_all(delay_ms):
    """Aplica el retardo simétrico a todas las interfaces tap del clúster de nodos"""
    for node, vm_id in YAML_TO_VM.items():
        dev = f"tap{vm_id}i0"
        if delay_ms == 0:
            cmd = f"sudo tc qdisc del dev {dev} root 2>/dev/null || true"
        else:
            cmd = f"sudo tc qdisc replace dev {dev} root netem delay {delay_ms}ms"
        subprocess.run(cmd, shell=True, capture_output=True)

def get_stats(node):
    vm_id = YAML_TO_VM.get(node)
    if not vm_id: return 0, 0
    try:
        with open(f"/sys/class/net/tap{vm_id}i0/statistics/tx_bytes") as f: tx = int(f.read().strip())
        with open(f"/sys/class/net/tap{vm_id}i0/statistics/rx_bytes") as f: rx = int(f.read().strip())
        return tx, rx
    except:
        return 0, 0

async def main():
    init_csv_log()
    
    # Definimos los escalones de retardo (en milisegundos) que quieres probar
    # Desde 0s hasta 35s, subiendo de 5s en 5s (puedes ajustarlo a tu gusto)
    delay_steps = [0, 5000, 10000, 15000, 20000, 25000, 30000, 35000]
    
    print("\n🚀 [ORQUESTADOR - BARRIDO INCREMENTAL] Iniciando pruebas de estrés de latencia...")
    
    for delay in delay_steps:
        print(f"\n--------------------------------------------------")
        print(f"⏱️ [ESCALÓN DE LATENCIA] Aplicando {delay}ms ({delay/1000}s) de retardo a la red...")
        apply_tc_to_all(delay)
        
        # Mantenemos este nivel de retardo durante 60 segundos
        # Imprimimos estado y revisamos tráfico cada 2 segundos
        step_time = 60
        elapsed = 0
        
        while elapsed < step_time:
            await asyncio.sleep(2.0) # <--- Intervalo de 2 segundos pedido
            elapsed += 2
            
            # Recolectamos estadísticas del nodo principal (ej: nodo 110/VM 100)
            node_test = 110
            tx, rx = get_stats(node_test)
            
            desc = f"Operando con delay de {delay}ms (t={elapsed}s)"
            append_csv_row(delay, node_test, tx, rx, desc)
            print(f"   [MONITOREO] t={elapsed}s | Delay: {delay}ms | TX: {tx} bytes | RX: {rx} bytes")

    # Limpieza final al terminar todos los escalones
    print("\n🧹 [LIMPIEZA] Eliminando reglas de red netem...")
    apply_tc_to_all(0)
    print("✅ ¡Barrido incremental completado con éxito! Métricas guardadas en", CSV_FILENAME)

if __name__ == "__main__":
    asyncio.run(main())