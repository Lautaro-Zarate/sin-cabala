"""elo-v2: Elo con ventana expansiva sobre el período de test (D-028).

Uso: uv run python notebooks/elo_v2.py
"""

from sincabala.db.session import engine
from sincabala.models.data import load_finished_matches
from sincabala.models.elo import walk_forward_elo
from sincabala.models.metrics import brier_1x2, log_loss_1x2, rps_1x2

TEST = ["2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25", "2025/26"]


def metrics(preds):
    p = preds[["p_home", "p_draw", "p_away"]].to_numpy()
    y = preds.outcome.to_numpy()
    return {
        "n": len(preds),
        "LL": log_loss_1x2(p, y),
        "Brier": brier_1x2(p, y),
        "RPS": rps_1x2(p, y),
    }


df = load_finished_matches(engine, league="EPL")
preds, fits = walk_forward_elo(df, TEST)

print("\nHiperparámetros por temporada")
print(fits.round(4).to_string(index=False))

print("\nMétricas por temporada")
for season, group in preds.groupby("season"):
    print(season, {k: round(v, 4) for k, v in metrics(group).items()})

print("\nTotal test:", {k: round(v, 4) for k, v in metrics(preds).items()})
