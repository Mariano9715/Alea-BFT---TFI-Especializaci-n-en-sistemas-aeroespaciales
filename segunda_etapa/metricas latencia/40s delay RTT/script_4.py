import os
import re
from datetime import datetime
import matplotlib.pyplot as plt
import pandas as pd

# Configuración estética de los gráficos
plt.style.use(
    "seaborn-v0_8-whitegrid"
    if "seaborn-v0_8-whitegrid" in plt.style.available
    else "default"
)

# Nombre del archivo de log
log_file = "simulation_raw_logs-5nodos-20+20delay.txt"

# Estructuras para almacenar los datos extraídos
throughput_data = []
rounds_data = []
events_data = []
latency_records = {}  # Diccionario para emparejar envío y procesamiento por ID

# Expresiones regulares adaptadas al formato real del log
rx_timestamp = r"^\[(.*?)\]"
rx_total_tx = r"totalProcessedTxsCount=(\d+)"
rx_ag_round = r"agRound=(\d+)"
rx_timeout = r"INPUT AG \(timeout\).*?value=(true|false)"
rx_sending = r"\[📤 ENVIANDO A LA RED\]\s*->\s*([a-zA-Z0-9_-]+)"
rx_processed = r"Processing \(already ordered\) transaction.*?txData=([a-zA-Z0-9_-]+)"

print(
    "Analizando archivo de logs con resolución temporal detallada y extracción"
    " completa..."
)

with open(log_file, "r", encoding="utf-8") as f:
  for line in f:
    # Extraer timestamp completo
    m_time = re.search(rx_timestamp, line)
    if not m_time:
      continue
    full_time_str = m_time.group(1)
    try:
      dt = pd.to_datetime(full_time_str.replace(",", "."))
    except Exception:
      continue

    # 1. Extracción para Throughput (totalProcessedTxsCount)
    m_tx = re.search(rx_total_tx, line)
    if m_tx:
      throughput_data.append(
          {"datetime": dt, "total_tx": int(m_tx.group(1))}
      )

    # 2. Extracción para Rondas de Consenso (agRound)
    m_round = re.search(rx_ag_round, line)
    if m_round:
      rounds_data.append({"datetime": dt, "ag_round": int(m_round.group(1))})

    # 3. Extracción de Eventos de Consenso (Éxito vs Timeout)
    m_timeout = re.search(rx_timeout, line)
    if m_timeout:
      is_timeout = m_timeout.group(1).lower() == "true"
      events_data.append({"datetime": dt, "is_timeout": is_timeout})

    # 4. Extracción para Latencia de Consenso (Envío vs Procesamiento Ordenado)
    m_send = re.search(rx_sending, line)
    if m_send:
      tx_id = m_send.group(1)
      latency_records[tx_id] = {"send_time": dt}

    m_proc = re.search(rx_processed, line)
    if m_proc:
      tx_id = m_proc.group(1)
      if (
          tx_id in latency_records
          and "send_time" in latency_records[tx_id]
      ):
        delta = (dt - latency_records[tx_id]["send_time"]).total_seconds()
        if 0 <= delta < 300:  # Filtrar anomalías
          latency_records[tx_id]["latency"] = delta
          latency_records[tx_id]["proc_time"] = dt

print(
    "Procesando marcas temporales relativas y generando las 4 imágenes"
    " independientes..."
)

# Encontrar el tiempo de inicio global (t=0) para calcular minutos transcurridos
all_datetimes = []
for d in throughput_data:
  all_datetimes.append(d["datetime"])
for d in rounds_data:
  all_datetimes.append(d["datetime"])
for d in events_data:
  all_datetimes.append(d["datetime"])
for v in latency_records.values():
  if "send_time" in v:
    all_datetimes.append(v["send_time"])
  if "proc_time" in v:
    all_datetimes.append(v["proc_time"])

start_time = min(all_datetimes) if all_datetimes else None

script_dir = (
    os.path.dirname(os.path.abspath(__file__))
    if "__file__" in locals()
    else os.getcwd()
)

# --- Gráfico 1: Tasa de Transacciones (Throughput Acumulado) ---
fig, ax = plt.subplots(figsize=(10, 6))
df_tx = pd.DataFrame(throughput_data)
if not df_tx.empty and start_time:
  df_tx["minutes"] = (
      df_tx["datetime"] - start_time
  ).dt.total_seconds() / 60.0
  ax.plot(
      df_tx["minutes"],
      df_tx["total_tx"],
      marker="o",
      color="tab:blue",
      linewidth=2,
      drawstyle="steps-post",
  )
  ax.set_title(
      "Tasa de Transacciones (Throughput Acumulado) con un delay de 40 segundos RTT",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_ylabel("Total Txs Procesadas")
  ax.set_xlabel("Tiempo Transcurrido (minutos)")
else:
  ax.text(
      0.5,
      0.5,
      "Sin datos de transacciones",
      ha="center",
      va="center",
      transform=ax.transAxes,
  )
plt.tight_layout()
out1 = os.path.join(script_dir, "grafico_1_throughput.png")
plt.savefig(out1, dpi=300)
plt.close()

# --- Gráfico 2: Evolución de Rondas de Consenso (`agRound`) ---
fig, ax = plt.subplots(figsize=(10, 6))
df_rounds = pd.DataFrame(rounds_data)
if not df_rounds.empty and start_time:
  df_rounds["minutes"] = (
      df_rounds["datetime"] - start_time
  ).dt.total_seconds() / 60.0
  ax.plot(
      df_rounds["minutes"],
      df_rounds["ag_round"],
      marker="x",
      color="tab:orange",
      linewidth=1.5,
      linestyle="--",
  )
  ax.set_title(
      "Evolución de Rondas de Acuerdo (`agRound`) con un delay de 40 segundos RTT",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_ylabel("Ronda de Acuerdo")
  ax.set_xlabel("Tiempo Transcurrido (minutos)")
else:
  ax.text(
      0.5,
      0.5,
      "Sin datos de rondas",
      ha="center",
      va="center",
      transform=ax.transAxes,
  )
plt.tight_layout()
out2 = os.path.join(script_dir, "grafico_2_rondas.png")
plt.savefig(out2, dpi=300)
plt.close()

# --- Gráfico 3: Tasa de Éxito del Consenso ---
fig, ax = plt.subplots(figsize=(10, 6))
df_events = pd.DataFrame(events_data)
if not df_events.empty and start_time:
  df_events["minutes"] = (
      df_events["datetime"] - start_time
  ).dt.total_seconds() / 60.0
  df_success = df_events[~df_events["is_timeout"]]
  df_timeouts = df_events[df_events["is_timeout"]]

  if not df_success.empty:
    ax.scatter(
        df_success["minutes"],
        [1] * len(df_success),
        color="tab:green",
        s=80,
        label="Acuerdo Exitoso (Fast Path)",
        zorder=3,
    )
  if not df_timeouts.empty:
    ax.scatter(
        df_timeouts["minutes"],
        [0] * len(df_timeouts),
        color="tab:red",
        s=80,
        marker="x",
        label="Estancamiento (Timeout)",
        zorder=3,
    )

  ax.set_title(
      "Tasa de Éxito del Consenso (Eventos individuales) con un delay de 40 segundos RTT",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_yticks([0, 1])
  ax.set_yticklabels(["Timeout (false/true)", "Exitoso"])
  ax.set_ylabel("Estado del Consenso")
  ax.set_xlabel("Tiempo Transcurrido (minutos)")
  ax.legend()
else:
  ax.text(
      0.5,
      0.5,
      "Sin datos de eventos de timeout",
      ha="center",
      va="center",
      transform=ax.transAxes,
  )
plt.tight_layout()
out3 = os.path.join(script_dir, "grafico_3_exito.png")
plt.savefig(out3, dpi=300)
plt.close()

# --- Gráfico 4: Latencia de Consenso por Transacción ---
fig, ax = plt.subplots(figsize=(10, 6))
latencies = [
    (
        (v["proc_time"] - start_time).total_seconds() / 60.0,
        v["latency"],
    )
    for v in latency_records.values()
    if "latency" in v and start_time
]
if latencies:
  minutes_list, lats = zip(*latencies)
  ax.scatter(
      minutes_list, lats, color="tab:purple", alpha=0.8, edgecolors="k", s=50
  )
  ax.plot(minutes_list, lats, color="tab:purple", alpha=0.3, linestyle=":")
  ax.set_title(
      "Latencia de Consenso por Transacción (Envío vs Consolidación) con un delay de 40 segundos RTT",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_ylabel("Latencia Absoluta (segundos)")
  ax.set_xlabel("Tiempo Transcurrido (minutos)")
else:
  ax.text(
      0.5,
      0.5,
      "No se registraron pares suficientes",
      ha="center",
      va="center",
      transform=ax.transAxes,
  )
  ax.set_title("4. Latencia de Consenso", fontsize=12, fontweight="bold")
  ax.set_xlabel("Tiempo Transcurrido (minutos)")
plt.tight_layout()
out4 = os.path.join(script_dir, "grafico_4_latencia.png")
plt.savefig(out4, dpi=300)
plt.close()

print("\n¡Las 4 imágenes independientes se han generado con éxito en:")
print(f" 1. {out1}")
print(f" 2. {out2}")
print(f" 3. {out3}")
print(f" 4. {out4}")
