from sincabala.db.session import engine
from sincabala.models.data import load_finished_matches
from sincabala.models.diagnostics import (
    home_advantage_by_season,
    restart_after_longest_gap,
    rolling_home_advantage,
)

df = load_finished_matches(engine, league="EPL")
tabla = home_advantage_by_season(df)
print(tabla.round(3))

# Evolución suave, sin cortes por temporada
roll = rolling_home_advantage(df, window=190)
roll.plot(x="match_date", y="home_goal_diff")

# Ojo: 2019/20 también tiene partidos sin público
reinicio = restart_after_longest_gap(df, "2019/20")
s = df[df.season == "2019/20"].assign(sin_publico=lambda d: d.match_date >= reinicio)
print(
    home_advantage_by_season(
        s.assign(season=s.sin_publico.map({True: "sin público", False: "con público"}))
    )
)
