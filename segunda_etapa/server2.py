import asyncio
import csv
from datetime import datetime
import os

CSV_FILENAME = "simulation_metrics.csv"

# Inicializar o sobrescribir el CSV con las columnas requeridas para el TFI
def init_csv_log():
    with open(CSV_FILENAME, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            "real_timestamp", 
            "sim_time", 
            "mode", 
            "node_queried",
            "delay_ms", 
            "tap_tx_bytes",
            "tap_rx_bytes",
            "cluster_status",
            "consensus_latency_ms",
            "event_description"
        ])

def append_metric_row(sim_time, mode, node_ip, status_msg, event_desc):
    with open(CSV_FILENAME, mode='a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            sim_time,
            mode,
            node_ip,
            0, # delay_ms por defecto
            0, # tap_tx_bytes
            0, # tap_rx_bytes
            status_msg,
            0.0, # consensus_latency_ms
            event_desc
        ])
        f.flush()

async def handle_client(reader, writer):
    peername = writer.get_extra_info('peername')
    node_ip = peername[0]
    print(f"\n[+] Nodo conectado desde: {peername}")
    
    try:
        while True:
            data = await reader.readline()
            if not data:
                break
            
            mensaje = data.decode('utf-8', errors='ignore').strip()
            print(f"[{node_ip}] {mensaje}")
            
            # --- PARSER INTELIGENTE DE LOGS AL VUELO ---
            sim_time_dummy = 0 
            
            if "Processing (already ordered) transaction" in mensaje:
                append_metric_row(
                    sim_time=sim_time_dummy, 
                    mode="ACTIVE CONTACT (TX)", 
                    node_ip=node_ip, 
                    status_msg=mensaje, 
                    event_desc="Transacción comprometida y procesada por consenso"
                )
            elif "Failed connecting" in mensaje or "context deadline exceeded" in mensaje:
                append_metric_row(
                    sim_time=sim_time_dummy, 
                    mode="BLACKOUT / ISOLATION", 
                    node_ip=node_ip, 
                    status_msg=mensaje, 
                    event_desc="Fallo de enlace detectado en el motor de red"
                )

    except asyncio.CancelledError:
        pass
    finally:
        print(f"\n[-] Nodo desconectado: {peername}")
        writer.close()
        await writer.wait_closed()

async def main():
    init_csv_log()
    server = await asyncio.start_server(handle_client, '0.0.0.0', 5000)
    
    addr = server.sockets[0].getsockname()
    print(f"🚀 Servidor central de logs y métricas escuchando en {addr}...")
    print(f"📁 Generando y actualizando automáticamente: {CSV_FILENAME}")

    async with server:
        await server.serve_forever()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nServidor detenido por el usuario.")
