import os
import re
import matplotlib.pyplot as plt
import pandas as pd

plt.style.use(
    "seaborn-v0_8-whitegrid"
    if "seaborn-v0_8-whitegrid" in plt.style.available
    else "default"
)

# Cambiá el prefijo si querés usar otro nodo (ej. "metrics_10_0_0_103")
FILE_PREFIX = "metrics_10_0_0_102"
NODE_LABEL = "Sat-Rele-2 (102)" if "102" in FILE_PREFIX else FILE_PREFIX
DELAYS = [0, 5, 10, 15, 20]

METRIC_PATTERN = re.compile(
    r"\[(.*?)\] METRIC_DATA \| Interface:(.*?) \| RX_Bytes:(\d+) \|"
    r" TX_Bytes:(\d+) \| VMSTAT:\[(.*?)\]"
)


def parse_metric_file(filepath):
  data = []
  if not os.path.exists(filepath):
    return pd.DataFrame()

  with open(filepath, "r", encoding="utf-8") as f:
    for line in f:
      match = METRIC_PATTERN.search(line)
      if match:
        timestamp_str, iface, rx, tx, vmstat_str = match.groups()
        vmstat_fields = vmstat_str.split()
        if len(vmstat_fields) >= 15:
          free_mem_kb = int(vmstat_fields[3])
          cpu_idle = int(vmstat_fields[14])
          cpu_usage = 100 - cpu_idle
        else:
          free_mem_kb = 0
          cpu_usage = 0

        data.append({
            "timestamp": pd.to_datetime(timestamp_str),
            "rx_bytes": int(rx),
            "tx_bytes": int(tx),
            "total_bytes": int(rx) + int(tx),
            "cpu_usage_pct": cpu_usage,
            "free_mem_mb": free_mem_kb / 1024.0,
        })

  df = pd.DataFrame(data)
  if not df.empty:
    df = df.sort_values("timestamp").reset_index(drop=True)
    df["minutes"] = (
        df["timestamp"] - df["timestamp"].iloc[0]
    ).dt.total_seconds() / 60.0
    delta_bytes = df["total_bytes"].diff().fillna(0).clip(lower=0)
    delta_time = (
        df["timestamp"].diff().dt.total_seconds().fillna(5.0).clip(lower=0.1)
    )
    df["kbps"] = (delta_bytes / delta_time) / 1024.0
    df["total_mb"] = df["total_bytes"] / (1024.0 * 1024.0)
  return df


def main():
  script_dir = (
      os.path.dirname(os.path.abspath(__file__))
      if "__file__" in locals()
      else os.getcwd()
  )

  loaded = []
  for d in DELAYS:
    filename = f"{FILE_PREFIX}-{d}.txt"
    filepath = os.path.join(script_dir, filename)
    df = parse_metric_file(filepath)
    if not df.empty:
      loaded.append({"label": f"{d}s (RTT {2*d}s)", "df": df})
      print(f"[+] Cargado {filename}: {len(df)} registros.")
    else:
      print(f"[-] No encontrado o vacío: {filepath}")

  if not loaded:
    print("[-] No hay datos para graficar.")
    return

  # 1. Tráfico de Red Acumulado Superpuesto
  fig, ax = plt.subplots(figsize=(10, 6))
  for item in loaded:
    df = item["df"]
    ax.plot(
        df["minutes"],
        df["total_mb"],
        marker="o",
        markersize=2.5,
        linewidth=1.8,
        label=item["label"],
    )
  ax.set_title(
      f"Tráfico de Red Acumulado — {NODE_LABEL} según Retardo",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_xlabel("Tiempo Transcurrido (minutos)", fontsize=10)
  ax.set_ylabel("Volumen Total Acumulado (MB)", fontsize=10)
  ax.legend(title="Retardo")
  plt.tight_layout()
  out_a = os.path.join(script_dir, "consolidado_A_trafico_acumulado.png")
  plt.savefig(out_a, dpi=300)
  plt.close()

  # 2. Tasa de Transferencia / Overhead Instantáneo Superpuesto
  fig, ax = plt.subplots(figsize=(10, 6))
  for item in loaded:
    df = item["df"]
    ax.plot(
        df["minutes"],
        df["kbps"],
        alpha=0.75,
        linewidth=1.4,
        label=item["label"],
    )
  ax.set_title(
      f"Tasa de Tráfico Instantánea (Overhead) — {NODE_LABEL} según Retardo",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_xlabel("Tiempo Transcurrido (minutos)", fontsize=10)
  ax.set_ylabel("Tasa de Transferencia (KB/s)", fontsize=10)
  ax.legend(title="Retardo")
  plt.tight_layout()
  out_b = os.path.join(script_dir, "consolidado_B_overhead_instantaneo.png")
  plt.savefig(out_b, dpi=300)
  plt.close()

  # 3. CPU y Memoria RAM Libre Superpuestas a lo largo del tiempo
  fig, (ax_cpu, ax_ram) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
  for item in loaded:
    df = item["df"]
    ax_cpu.plot(
        df["minutes"],
        df["cpu_usage_pct"],
        alpha=0.8,
        linewidth=1.4,
        label=item["label"],
    )
    ax_ram.plot(
        df["minutes"],
        df["free_mem_mb"],
        alpha=0.8,
        linewidth=1.4,
        label=item["label"],
    )

  ax_cpu.set_title(
      f"Uso de CPU (%) y Memoria RAM Libre (MB) — {NODE_LABEL} según Retardo",
      fontsize=12,
      fontweight="bold",
  )
  ax_cpu.set_ylabel("Uso de CPU (%)", fontsize=10)
  ax_cpu.legend(title="Retardo", loc="upper right", ncol=2, fontsize=8)

  ax_ram.set_ylabel("RAM Libre (MB)", fontsize=10)
  ax_ram.set_xlabel("Tiempo Transcurrido (minutos)", fontsize=10)

  plt.tight_layout()
  out_c = os.path.join(script_dir, "consolidado_C_recursos_computo.png")
  plt.savefig(out_c, dpi=300)
  plt.close()

  print("\n[+] Generados:")
  print(f" - {out_a}")
  print(f" - {out_b}")
  print(f" - {out_c}")


if __name__ == "__main__":
  main()
