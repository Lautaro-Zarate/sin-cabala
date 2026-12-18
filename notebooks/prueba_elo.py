import numpy as np

from sincabala.db.session import engine
from sincabala.models.data import load_finished_matches
from sincabala.models.elo import fit_elo, run_elo

df = load_finished_matches(engine, league="EPL")

TRAIN = ["2016/17", "2017/18", "2018/19"]
fit = fit_elo(df, TRAIN, burn_in_seasons=1)
print(fit)

# train = df[df.season.isin(TRAIN)]
# d, days, tbs = _prepare(train)
# scored = ~d.season.eq("2016/17").to_numpy()
# y = d.outcome.to_numpy()[scored]
# for reg in [0, 0.1, 0.2, 0.3, 0.4, 0.5]:
#     probs = _simulate(d, days, tbs, replace(fit.params, season_regression=reg))[0]
#     print(reg, round(_mean_log_loss(probs[scored], y), 4))


preds, model = run_elo(df, fit.params)

# Control provisorio (las métricas formales vienen en el próximo chat)
test = preds[preds.season.between("2019/20", "2025/26")]
p = test[["p_home", "p_draw", "p_away"]].to_numpy()[np.arange(len(test)), test.outcome.to_numpy()]
print("log loss test (Elo):", -np.log(p).mean())

# Ratings actuales de los equipos que juegan 2026/27
names = df.drop_duplicates("home_team_id").set_index("home_team_id")["home_team"]
vigentes = {t: r for t, r in model.ratings.items() if t in model.active_teams}
for t, r in sorted(vigentes.items(), key=lambda kv: -kv[1]):
    print(f"{names[t]:<22}{r:7.1f}")

print(test.assign(ll=-np.log(p)).groupby("season").ll.mean().round(3))
