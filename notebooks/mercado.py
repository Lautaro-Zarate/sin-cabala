"""Referencia de mercado: cuotas de cierre sin margen (D-021, D-028).

Uso: uv run python notebooks/mercado.py
"""

from sincabala.db.session import engine
from sincabala.models.data import load_finished_matches
from sincabala.models.market import load_closing_odds, market_probs
from sincabala.models.metrics import brier_1x2, log_loss_1x2, rps_1x2

TRAIN = ["2017/18", "2018/19"]
TEST = ["2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25", "2025/26"]


def metrics(d):
    p = d[["p_home", "p_draw", "p_away"]].to_numpy()
    y = d.outcome.to_numpy()
    return (
        f"n={len(d):<5} LL={log_loss_1x2(p, y):.4f} Brier={brier_1x2(p, y):.4f} "
        f"RPS={rps_1x2(p, y):.4f} margen={d.margin.mean():.4f}"
    )


matches = load_finished_matches(engine, league="EPL")

for bookmaker in ["market_avg", "pinnacle"]:
    probs = market_probs(load_closing_odds(engine, bookmaker))
    d = matches.merge(probs, on="match_id", how="left", validate="one_to_one")

    print(f"\n=== {bookmaker} (cierre) ===")
    for season in TRAIN + TEST:
        all_matches = d[d.season == season]
        with_odds = all_matches.dropna(subset=["p_home"])
        missing = len(all_matches) - len(with_odds)
        line = metrics(with_odds) if len(with_odds) else "sin cuotas"
        print(f"{season}  {line}  sin_cuota={missing}")

    for name, seasons in [("train", TRAIN), ("test", TEST)]:
        block = d[d.season.isin(seasons)].dropna(subset=["p_home"])
        if len(block):
            print(f"Total {name}: {metrics(block)}")
