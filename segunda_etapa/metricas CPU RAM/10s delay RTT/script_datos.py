import re
import os
import pandas as pd
import matplotlib.pyplot as plt

# Mapeo de archivos y nombres legibles de los nodos
NODES_FILES = {
    "DSN (100)": "metrics_10_0_0_100.txt",
    "Sat-Rele-1 (101)": "metrics_10_0_0_101.txt",
    "Sat-Rele-2 (102)": "metrics_10_0_0_102.txt",
    "Rover-1 (103)": "metrics_10_0_0_103.txt",
    "Rover-2 (104)": "metrics_10_0_0_104.txt"
}

def parse_metric_file(filepath):
    """Parsea un archivo de texto plano de métricas y devuelve un DataFrame de Pandas."""
    data = []
    # Expresión regular para extraer timestamp, RX, TX y los valores de vmstat
    pattern = re.compile(
        r'\[(.*?)\] METRIC_DATA \| Interface:(.*?) \| RX_Bytes:(\d+) \| TX_Bytes:(\d+) \| VMSTAT:\[(.*?)\]'
    )
    
    if not os.path.exists(filepath):
        print(f"[-] Advertencia: No se encontró el archivo {filepath}")
        return pd.DataFrame()

    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            match = pattern.search(line)
            if match:
                timestamp_str, iface, rx, tx, vmstat_str = match.groups()
                vmstat_fields = vmstat_str.split()
                if len(vmstat_fields) >= 15:
                    free_mem_kb = int(vmstat_fields[3])
                    cpu_idle = int(vmstat_fields[14]) # Campo 'id' de vmstat
                    cpu_usage = 100 - cpu_idle
                else:
                    free_mem_kb = 0
                    cpu_usage = 0
                
                data.append({
                    'timestamp': pd.to_datetime(timestamp_str),
                    'rx_bytes': int(rx),
                    'tx_bytes': int(tx),
                    'total_bytes': int(rx) + int(tx),
                    'cpu_usage_pct': cpu_usage,
                    'free_mem_mb': free_mem_kb / 1024
                })
                
    return pd.DataFrame(data)

def main():
    dfs = {}
    print("[*] Procesando archivos de métricas...")
    for node_name, filename in NODES_FILES.items():
        df = parse_metric_file(filename)
        if not df.empty:
            dfs[node_name] = df
            print(f"[+] Cargado {node_name}: {len(df)} registros.")

    if not dfs:
        print("[-] Error: No se pudieron cargar datos.")
        return

    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    
    # -------------------------------------------------------------------------
    # GRÁFICO A: Acumulado de Tráfico de Red por Nodo
    # -------------------------------------------------------------------------
    plt.figure(figsize=(10, 6))
    for node_name, df in dfs.items():
        time_elapsed = (df['timestamp'] - df['timestamp'].iloc[0]).dt.total_seconds() / 60.0
        total_mb = df['total_bytes'] / (1024 * 1024)
        plt.plot(time_elapsed, total_mb, marker='o', markersize=3, label=node_name)
        
    plt.title("Alea-BFT (Delay 10 segundos RTT): Tráfico de Red Acumulado por Nodo", fontsize=12, fontweight='bold')
    plt.xlabel("Tiempo Transcurrido (minutos)", fontsize=10)
    plt.ylabel("Volumen Total Acumulado (MB)", fontsize=10)
    plt.legend(loc='upper left')
    plt.tight_layout()
    plt.savefig("grafico_A_trafico_acumulado.png", dpi=300)
    print("[*] Generado: grafico_A_trafico_acumulado.png")
    plt.close()

    # -------------------------------------------------------------------------
    # GRÁFICO B: Tasa de Transferencia / Overhead Instantáneo (KB/s)
    # -------------------------------------------------------------------------
    plt.figure(figsize=(10, 6))
    for node_name, df in dfs.items():
        time_elapsed = (df['timestamp'] - df['timestamp'].iloc[0]).dt.total_seconds() / 60.0
        delta_bytes = df['total_bytes'].diff().fillna(0)
        delta_time = df['timestamp'].diff().dt.total_seconds().fillna(5)
        throughput_kbps = (delta_bytes / delta_time) / 1024
        
        plt.plot(time_elapsed, throughput_kbps, alpha=0.7, label=node_name)

    plt.title("Alea-BFT (Delay 10 segundos RTT): Tasa de Tráfico Instantánea (Overhead)", fontsize=12, fontweight='bold')
    plt.xlabel("Tiempo Transcurrido (minutos)", fontsize=10)
    plt.ylabel("Tasa de Transferencia (KB/s)", fontsize=10)
    plt.legend(loc='upper right')
    plt.tight_layout()
    plt.savefig("grafico_B_throughput_instantaneo.png", dpi=300)
    print("[*] Generado: grafico_B_throughput_instantaneo.png")
    plt.close()

    # -------------------------------------------------------------------------
    # GRÁFICO C: Uso Promedio de Cómputo (CPU y Memoria RAM)
    # -------------------------------------------------------------------------
    nodes = list(dfs.keys())
    avg_cpu = [dfs[n]['cpu_usage_pct'].mean() for n in nodes]
    avg_mem_free = [dfs[n]['free_mem_mb'].mean() for n in nodes]

    x = range(len(nodes))
    fig, ax1 = plt.subplots(figsize=(10, 6))

    ax1.bar(x, avg_cpu, color='tab:red', alpha=0.8, width=0.4, label='CPU Uso (%)')
    ax1.set_xlabel('Nodos Validadores', fontsize=10, fontweight='bold')
    ax1.set_ylabel('Uso Promedio de CPU (%)', color='tab:red', fontsize=10)
    ax1.tick_params(axis='y', labelcolor='tab:red')
    ax1.set_xticks(x)
    ax1.set_xticklabels(nodes)
    ax1.set_ylim(0, 10)

    ax2 = ax1.twinx()
    ax2.bar([p + 0.4 for p in x], avg_mem_free, color='tab:blue', alpha=0.6, width=0.4, label='RAM Libre (MB)')
    ax2.set_ylabel('Memoria RAM Libre Promedio (MB)', color='tab:blue', fontsize=10)
    ax2.tick_params(axis='y', labelcolor='tab:blue')

    plt.title("Alea-BFT (Delay 10 segundos RTT): Carga Promedio de Recursos de Cómputo", fontsize=12, fontweight='bold')
    plt.tight_layout()
    plt.savefig("grafico_C_recursos_computo.png", dpi=300)
    print("[*] Generado: grafico_C_recursos_computo.png")
    plt.close()
    
    print("[+] ¡Todos los gráficos se generaron con éxito y están listos para tu TFI!")

if __name__ == "__main__":
    main()
