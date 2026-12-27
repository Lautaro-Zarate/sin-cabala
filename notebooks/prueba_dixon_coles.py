import numpy as np
import pandas as pd

from sincabala.db.session import engine
from sincabala.models.data import load_finished_matches
from sincabala.models.dixon_coles import fit

TRAIN = ["2016/17", "2017/18", "2018/19"]

df = load_finished_matches(engine, league="EPL", seasons=TRAIN)

teams = sorted(set(df.home_team_id) | set(df.away_team_id))
index = {team_id: i for i, team_id in enumerate(teams)}
names = dict(zip(df.home_team_id, df.home_team, strict=False))

# D-023: desde el reinicio post-COVID hasta el fin de 2020/21
sin_publico = df.match_date.between("2020-06-17", "2021-05-23").astype(int)

p = fit(
    df.home_team_id.map(index),
    df.away_team_id.map(index),
    df.home_goals,
    df.away_goals,
    sin_publico,
    n_teams=len(teams),
)

print(f"partidos={len(df)} equipos={len(teams)} convergio={p.converged}")
print(f"c={p.c:.4f} gamma={p.gamma:.4f} delta={p.delta:.4f} rho={p.rho:.4f}")
print(f"visitante promedio={np.exp(p.c):.3f} local promedio={np.exp(p.c + p.gamma):.3f}")

tabla = pd.DataFrame(
    {
        "equipo": [names[t] for t in teams],
        "ataque": p.attack,
        "defensa": p.defense,
        "total": p.attack + p.defense,
        "temporadas": [df[df.home_team_id == t].season.nunique() for t in teams],
    }
).sort_values("total", ascending=False)
print(tabla.round(3).to_string(index=False))
