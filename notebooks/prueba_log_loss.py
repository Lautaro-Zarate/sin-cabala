import pandas as pd

from sincabala.db.session import engine
from sincabala.models.data import load_finished_matches
from sincabala.models.metrics import log_loss_1x2

df = load_finished_matches(engine, seasons=["2017/18", "2018/19"])
odds = pd.read_sql(
    "SELECT match_id, odds_home, odds_draw, odds_away FROM odds "
    "WHERE bookmaker = 'pinnacle' AND snapshot = 'closing'",
    engine,
)
m = df.merge(odds, on="match_id")
p = 1 / m[["odds_home", "odds_draw", "odds_away"]].astype(float).to_numpy()
p /= p.sum(axis=1, keepdims=True)  # quita el margen
print(len(m), log_loss_1x2(p, m.outcome.to_numpy()))
