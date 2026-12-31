"""Punto de control sobre el período de test (D-028, D-029, D-030).

Uso: uv run python notebooks/evaluacion_test.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sincabala.db.session import engine
from sincabala.models.backtest import walk_forward
from sincabala.models.bootstrap import CLASSES, calibration_bias, date_bootstrap
from sincabala.models.data import load_finished_matches
from sincabala.models.elo import walk_forward_elo
from sincabala.models.market import load_closing_odds, market_probs
from sincabala.models.metrics import (
    brier_1x2,
    brier_per_match,
    log_loss_1x2,
    log_loss_per_match,
    rps_1x2,
    rps_per_match,
)

TEST = ["2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25", "2025/26"]
PROBS = ["p_home", "p_draw", "p_away"]
MAX_MARKET_GAP = 0.02  # D-028
MAIN, SENS, ELO, MARKET = "dc", "dc_sin_delta", "elo_v2", "mercado"

df = load_finished_matches(engine, league="EPL")
base = df[df.season.isin(TEST)][["match_id", "season", "match_date", "outcome"]]
base = base.reset_index(drop=True)

models = {
    MAIN: walk_forward(df, TEST),
    SENS: walk_forward(df, TEST, use_delta=False),
    ELO: walk_forward_elo(df, TEST)[0],
    MARKET: market_probs(load_closing_odds(engine, "market_avg")),
}

probs = {}
for name, preds in models.items():
    aligned = base[["match_id"]].merge(preds, on="match_id", how="left", validate="one_to_one")
    if aligned[PROBS].isna().any().any():
        raise ValueError(f"{name}: faltan partidos; no se compara sobre conjuntos distintos")
    probs[name] = aligned[PROBS].to_numpy()

y = base.outcome.to_numpy()
dates = base.match_date.to_numpy()

print(f"\n=== Métricas en test (n = {len(base)}) ===")
for name, p in probs.items():
    print(
        f"{name:<13} LL={log_loss_1x2(p, y):.4f} "
        f"Brier={brier_1x2(p, y):.4f} RPS={rps_1x2(p, y):.4f}"
    )

print("\n=== Log loss por temporada ===")
by_season = pd.DataFrame({n: log_loss_per_match(p, y) for n, p in probs.items()})
print(by_season.groupby(base.season).mean().round(4).to_string())

print("\n=== Diferencias pareadas (negativo = gana el primero), IC 95% ===")
pairs = [(MAIN, ELO), (MAIN, MARKET), (SENS, ELO), (SENS, MARKET), (MAIN, SENS)]
metrics = [("LL", log_loss_per_match), ("Brier", brier_per_match), ("RPS", rps_per_match)]
results = {}
for a, b in pairs:
    for label, fn in metrics:
        mean, low, high = date_bootstrap(fn(probs[a], y) - fn(probs[b], y), dates)
        results[a, b, label] = (mean[0], low[0], high[0])
        print(f"{a} - {b:<13} {label:<5} {mean[0]:+.4f}  [{low[0]:+.4f}, {high[0]:+.4f}]")

# Pinnacle aparte: solo donde tiene cierre (D-021). No entra en el punto de control.
pinnacle = base[["match_id"]].merge(
    market_probs(load_closing_odds(engine, "pinnacle")), on="match_id", how="left"
)
has = pinnacle[PROBS].notna().all(axis=1).to_numpy()
p_pin = pinnacle.loc[has, PROBS].to_numpy()
diff = log_loss_per_match(probs[MAIN][has], y[has]) - log_loss_per_match(p_pin, y[has])
mean, low, high = date_bootstrap(diff, dates[has])
print(f"\n=== Secundario: Pinnacle cierre (n = {has.sum()}) ===")
print(
    f"LL pinnacle={log_loss_1x2(p_pin, y[has]):.4f}  "
    f"dc={log_loss_1x2(probs[MAIN][has], y[has]):.4f}"
)
print(f"dc - pinnacle LL {mean[0]:+.4f}  [{low[0]:+.4f}, {high[0]:+.4f}]")

print("\n=== Calibración (D-030), Dixon-Coles con δ ===")
calibration = calibration_bias(probs[MAIN], y, dates)
print(calibration.round(4).to_string(index=False))

beats_elo = results[MAIN, ELO, "LL"][2] < 0
near_market = results[MAIN, MARKET, "LL"][0] <= MAX_MARKET_GAP
calibrated = not calibration.sesgo.any()
print("\n=== Punto de control ===")
print(f"Le gana a elo-v2 (IC excluye 0):   {'SÍ' if beats_elo else 'NO'}")
print(f"A no más de 0.02 del mercado:      {'SÍ' if near_market else 'NO'}")
print(f"Sin sesgo sistemático:             {'SÍ' if calibrated else 'NO'}")
print("APROBADO" if beats_elo and near_market and calibrated else "NO APROBADO")

# Curvas de calibración (diagnóstico visual)
out_dir = Path("reports")
out_dir.mkdir(exist_ok=True)
fig, axes = plt.subplots(1, 3, figsize=(13, 4.5))
edges = np.linspace(0, 1, 11)
for k, (ax, title) in enumerate(zip(axes, CLASSES, strict=True)):
    ax.plot([0, 1], [0, 1], "--", color="gray", linewidth=1)
    for name in (MAIN, MARKET):
        p = probs[name][:, k]
        bins = np.clip(np.digitize(p, edges) - 1, 0, 9)
        g = pd.DataFrame({"p": p, "o": (y == k).astype(float), "bin": bins}).groupby("bin")
        t = g.mean()[g.size() >= 20]  # bins con pocos partidos son ruido
        ax.plot(t.p, t.o, marker="o", label=name)
    ax.set(title=title, xlabel="probabilidad predicha", ylabel="frecuencia observada")
    ax.legend()
fig.tight_layout()
fig.savefig(out_dir / "calibracion.png", dpi=150)
print(f"\nCurvas guardadas en {out_dir / 'calibracion.png'}")
