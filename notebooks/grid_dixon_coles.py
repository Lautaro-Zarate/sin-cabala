import time

import pandas as pd

from sincabala.db.session import engine
from sincabala.models.backtest import walk_forward
from sincabala.models.data import load_finished_matches
from sincabala.models.metrics import brier_1x2, log_loss_1x2, rps_1x2

# Solo entrenamiento: el período de test ni se carga
SEASONS = ["2016/17", "2017/18", "2018/19"]
EVAL = ["2017/18", "2018/19"]
HALF_LIVES = [180, 270, 365, 540, 730, None]
RIDGES = [1, 5, 10, 25, 50]

df = load_finished_matches(engine, league="EPL", seasons=SEASONS)

results = []
for half_life in HALF_LIVES:
    for ridge in RIDGES:
        start = time.perf_counter()
        preds = walk_forward(df, EVAL, half_life=half_life, ridge=ridge)
        probs = preds[["p_home", "p_draw", "p_away"]].to_numpy()
        y = preds.outcome.to_numpy()
        results.append(
            {
                "vida_media": half_life or "sin",
                "kappa": ridge,
                "n": len(preds),
                "LL": log_loss_1x2(probs, y),
                "Brier": brier_1x2(probs, y),
                "RPS": rps_1x2(probs, y),
            }
        )
        print(results[-1], f"({time.perf_counter() - start:.0f} s)", flush=True)

table = pd.DataFrame(results).sort_values("LL")
print(table.round(4).to_string(index=False))
