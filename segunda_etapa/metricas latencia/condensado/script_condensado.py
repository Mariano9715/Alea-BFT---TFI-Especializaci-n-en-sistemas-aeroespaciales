import os
import re
import matplotlib.pyplot as plt
import pandas as pd

plt.style.use(
    "seaborn-v0_8-whitegrid"
    if "seaborn-v0_8-whitegrid" in plt.style.available
    else "default"
)

# Configurá acá los 5 archivos y su etiqueta de retardo
# (Ajustá los nombres de archivo según como los tengas guardados)
scenarios = [
    {"label": "0s (RTT 0s)", "file": "simulation_raw_logs-5nodos-0+0delay.txt"},
    {"label": "5s (RTT 10s)", "file": "simulation_raw_logs-5nodos-5+5delay.txt"},
    {"label": "10s (RTT 20s)", "file": "simulation_raw_logs-5nodos-10+10delay.txt"},
    {"label": "15s (RTT 30s)", "file": "simulation_raw_logs-5nodos-15+15delay.txt"},
    {"label": "20s (RTT 40s)", "file": "simulation_raw_logs-5nodos-20+20delay.txt"},
]

rx_timestamp = r"^\[(.*?)\]"
rx_total_tx = r"totalProcessedTxsCount=(\d+)"
rx_ag_round = r"agRound=(\d+)"
rx_timeout = r"INPUT AG \(timeout\).*?value=(true|false)"
rx_sending = r"\[📤 ENVIANDO A LA RED\]\s*->\s*([a-zA-Z0-9_-]+)"
rx_processed = r"Processing \(already ordered\) transaction.*?txData=([a-zA-Z0-9_-]+)"

script_dir = (
    os.path.dirname(os.path.abspath(__file__))
    if "__file__" in locals()
    else os.getcwd()
)


def parse_log_file(filepath):
  throughput_data = []
  rounds_data = []
  events_data = []
  latency_records = {}
  all_datetimes = []

  with open(filepath, "r", encoding="utf-8") as f:
    for line in f:
      m_time = re.search(rx_timestamp, line)
      if not m_time:
        continue
      try:
        dt = pd.to_datetime(m_time.group(1).replace(",", "."))
      except Exception:
        continue

      all_datetimes.append(dt)

      m_tx = re.search(rx_total_tx, line)
      if m_tx:
        throughput_data.append({"datetime": dt, "total_tx": int(m_tx.group(1))})

      m_round = re.search(rx_ag_round, line)
      if m_round:
        rounds_data.append({"datetime": dt, "ag_round": int(m_round.group(1))})

      m_timeout = re.search(rx_timeout, line)
      if m_timeout:
        is_timeout = m_timeout.group(1).lower() == "true"
        events_data.append({"datetime": dt, "is_timeout": is_timeout})

      m_send = re.search(rx_sending, line)
      if m_send:
        tx_id = m_send.group(1)
        latency_records[tx_id] = {"send_time": dt}

      m_proc = re.search(rx_processed, line)
      if m_proc:
        tx_id = m_proc.group(1)
        if tx_id in latency_records and "send_time" in latency_records[tx_id]:
          delta = (dt - latency_records[tx_id]["send_time"]).total_seconds()
          if 0 <= delta < 300:
            latency_records[tx_id]["latency"] = delta
            latency_records[tx_id]["proc_time"] = dt

  start_time = min(all_datetimes) if all_datetimes else None

  df_tx = pd.DataFrame(throughput_data)
  if not df_tx.empty and start_time:
    df_tx["minutes"] = (df_tx["datetime"] - start_time).dt.total_seconds() / 60.0

  df_rounds = pd.DataFrame(rounds_data)
  if not df_rounds.empty and start_time:
    df_rounds["minutes"] = (df_rounds["datetime"] - start_time).dt.total_seconds() / 60.0

  df_events = pd.DataFrame(events_data)
  if not df_events.empty and start_time:
    df_events["minutes"] = (df_events["datetime"] - start_time).dt.total_seconds() / 60.0

  lat_rows = [
      {
          "minutes": (v["proc_time"] - start_time).total_seconds() / 60.0,
          "latency": v["latency"],
      }
      for v in latency_records.values()
      if "latency" in v and start_time
  ]
  df_lat = pd.DataFrame(lat_rows)

  total_events = len(df_events)
  success_rate = (
      ((~df_events["is_timeout"]).sum() / total_events) * 100.0
      if total_events > 0
      else None
  )

  return {
      "tx": df_tx,
      "rounds": df_rounds,
      "events": df_events,
      "latency": df_lat,
      "success_rate": success_rate,
      "total_events": total_events,
  }


parsed_scenarios = []
for sc in scenarios:
  full_path = os.path.join(script_dir, sc["file"])
  if not os.path.exists(full_path):
    print(f"[!] Archivo no encontrado, se omite: {full_path}")
    continue
  print(f"Procesando {sc['file']} ({sc['label']})...")
  data = parse_log_file(full_path)
  data["label"] = sc["label"]
  parsed_scenarios.append(data)

# --- 1. Throughput Acumulado Consolidado ---
fig, ax = plt.subplots(figsize=(10, 6))
has_data = False
for sc in parsed_scenarios:
  df_tx = sc["tx"]
  if not df_tx.empty:
    has_data = True
    ax.plot(
        df_tx["minutes"],
        df_tx["total_tx"],
        marker="o",
        markersize=3,
        linewidth=2,
        drawstyle="steps-post",
        label=sc["label"],
    )
if has_data:
  ax.set_title(
      "Throughput Acumulado de Transacciones según Retardo Unidireccional",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_ylabel("Total Txs Procesadas")
  ax.set_xlabel("Tiempo Transcurrido (minutos)")
  ax.legend(title="Retardo")
else:
  ax.text(0.5, 0.5, "Sin datos de transacciones", ha="center", va="center", transform=ax.transAxes)
plt.tight_layout()
out1 = os.path.join(script_dir, "consolidado_1_throughput.png")
plt.savefig(out1, dpi=300)
plt.close()

# --- 2. Evolución de Rondas (`agRound`) Consolidado ---
fig, ax = plt.subplots(figsize=(10, 6))
has_data = False
for sc in parsed_scenarios:
  df_r = sc["rounds"]
  if not df_r.empty:
    has_data = True
    ax.plot(
        df_r["minutes"],
        df_r["ag_round"],
        marker="x",
        markersize=3,
        linewidth=1.5,
        linestyle="--",
        label=sc["label"],
    )
if has_data:
  ax.set_title(
      "Evolución de Rondas de Acuerdo (`agRound`) según Retardo",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_ylabel("Ronda de Acuerdo (`agRound`)")
  ax.set_xlabel("Tiempo Transcurrido (minutos)")
  ax.legend(title="Retardo")
else:
  ax.text(0.5, 0.5, "Sin datos de rondas", ha="center", va="center", transform=ax.transAxes)
plt.tight_layout()
out2 = os.path.join(script_dir, "consolidado_2_rondas.png")
plt.savefig(out2, dpi=300)
plt.close()

# --- 3. Latencia de Consenso Consolidada (Distribución por Escenario) ---
fig, ax = plt.subplots(figsize=(10, 6))
box_data = []
box_labels = []
for sc in parsed_scenarios:
  df_l = sc["latency"]
  if not df_l.empty:
    box_data.append(df_l["latency"].values)
    box_labels.append(sc["label"])
if box_data:
  ax.boxplot(box_data, labels=box_labels, showmeans=True)
  ax.set_title(
      "Distribución de Latencia de Consenso por Escenario de Retardo",
      fontsize=12,
      fontweight="bold",
  )
  ax.set_ylabel("Latencia Absoluta (segundos)")
  ax.set_xlabel("Escenario de Retardo")
else:
  ax.text(
      0.5,
      0.5,
      "Sin pares de latencia registrados (revisar regex de envío/procesamiento)",
      ha="center",
      va="center",
      transform=ax.transAxes,
  )
plt.tight_layout()
out3 = os.path.join(script_dir, "consolidado_3_latencia.png")
plt.savefig(out3, dpi=300)
plt.close()

# --- 4. Tasa de Éxito / Timeouts Consolidada ---
fig, ax = plt.subplots(figsize=(10, 6))
bar_labels = [sc["label"] for sc in parsed_scenarios]
bar_rates = [
    sc["success_rate"] if sc["success_rate"] is not None else 0.0
    for sc in parsed_scenarios
]
bars = ax.bar(bar_labels, bar_rates, width=0.5)
ax.set_ylim(0, 110)
ax.set_title(
      "Tasa de Éxito de Eventos de Consenso por Escenario",
      fontsize=12,
      fontweight="bold",
  )
ax.set_ylabel("Tasa de Éxito (%)")
ax.set_xlabel("Escenario de Retardo")
for bar, sc in zip(bars, parsed_scenarios):
  rate = sc["success_rate"]
  txt = f"{rate:.1f}%\n(n={sc['total_events']})" if rate is not None else "Sin eventos"
  ax.text(
      bar.get_x() + bar.get_width() / 2.0,
      bar.get_height() + 2.0,
      txt,
      ha="center",
      va="bottom",
      fontsize=9,
  )
plt.tight_layout()
out4 = os.path.join(script_dir, "consolidado_4_exito.png")
plt.savefig(out4, dpi=300)
plt.close()

print("\nGráficos consolidados generados en:")
for p in [out1, out2, out3, out4]:
  print(f" - {p}")
