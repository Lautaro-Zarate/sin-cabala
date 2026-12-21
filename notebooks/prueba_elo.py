from dataclasses import replace

import pandas as pd

from sincabala.db.session import engine
from sincabala.models.data import load_finished_matches
from sincabala.models.elo import _prepare, _simulate, fit_elo
from sincabala.models.metrics import brier_1x2, log_loss_1x2, rps_1x2

df = load_finished_matches(engine, league="EPL")

TRAIN = ["2016/17", "2017/18", "2018/19"]
fit = fit_elo(df, TRAIN, burn_in_seasons=1)
print(fit)

train = df[df.season.isin(TRAIN)]
d, days, tbs = _prepare(train)
scored = ~d.season.eq("2016/17").to_numpy()
y = d.outcome.to_numpy()[scored]
for reg in [0, 0.1, 0.2, 0.3, 0.4, 0.5]:
    probs = _simulate(d, days, tbs, replace(fit.params, season_regression=reg))[0]
    print(reg, round(log_loss_1x2(probs[scored], y), 3))

# 1) Chequeo exacto, sin redondear (conviene dejarlo como assert)
probs_tr = _simulate(d, days, tbs, fit.params)[0]
assert abs(log_loss_1x2(probs_tr[scored], y) - fit.log_loss) < 1e-9

# 2) Train y test con las tres métricas
d_all, days_all, tbs_all = _prepare(df)
probs_all = _simulate(d_all, days_all, tbs_all, fit.params)[0]
y_all = d_all.outcome.to_numpy()


TEST = ["2019/20", "2020/21", "2021/22", "2022/23", "2023/24", "2024/25", "2025/26"]
masks = {
    "train": d_all.season.isin(["2017/18", "2018/19"]).to_numpy(),
    "test": d_all.season.isin(TEST).to_numpy(),
}
for nombre, m in masks.items():
    p, yy = probs_all[m], y_all[m]
    print(
        nombre,
        m.sum(),
        f"LL={log_loss_1x2(p, yy):.4f}",
        f"Brier={brier_1x2(p, yy):.4f}",
        f"RPS={rps_1x2(p, yy):.4f}",
    )

filas = []
for s in sorted(d_all.season.unique()):
    if s == "2016/17":  # burn-in, no puntúa
        continue
    m = (d_all.season == s).to_numpy()
    p, yy = probs_all[m], y_all[m]
    filas.append(
        {
            "season": s,
            "n": int(m.sum()),
            "LL": log_loss_1x2(p, yy),
            "Brier": brier_1x2(p, yy),
            "RPS": rps_1x2(p, yy),
        }
    )
por_temporada = pd.DataFrame(filas)
print(por_temporada.round(4).to_string(index=False))

# Chequeo de coherencia: el promedio ponderado de las 7 de test debe dar el total
test = por_temporada[por_temporada.season.isin(TEST)]
print("LL test ponderado:", round((test.LL * test.n).sum() / test.n.sum(), 4))  # debe dar 0.9882


# ----------------------------------------------------------

# preds, model = run_elo(df, fit.params)

# # Control provisorio (las métricas formales vienen en el próximo chat)
# test = preds[preds.season.between("2019/20", "2025/26")]
# p = test[["p_home", "p_draw", "p_away"]].to_numpy()[np.arange(len(test)), test.outcome.to_numpy()]
# print("log loss test (Elo):", -np.log(p).mean())

# # Ratings actuales de los equipos que juegan 2026/27
# names = df.drop_duplicates("home_team_id").set_index("home_team_id")["home_team"]
# vigentes = {t: r for t, r in model.ratings.items() if t in model.active_teams}
# for t, r in sorted(vigentes.items(), key=lambda kv: -kv[1]):
#     print(f"{names[t]:<22}{r:7.1f}")

# print(test.assign(ll=-np.log(p)).groupby("season").ll.mean().round(3))
