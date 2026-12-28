import numpy as np
import pandas as pd

from sincabala.models.backtest import walk_forward
from sincabala.models.dixon_coles import fit

PROBS = ["p_home", "p_draw", "p_away"]


def _liga():
    """Dos temporadas de 6 equipos, con un ascenso en la segunda."""
    rng = np.random.default_rng(7)
    rows = []
    for season, teams, start in [
        ("2016/17", [1, 2, 3, 4, 5, 6], "2016-08-13"),
        ("2017/18", [1, 2, 3, 4, 5, 7], "2017-08-12"),
    ]:
        pairs = [(h, a) for h in teams for a in teams if h != a]
        rng.shuffle(pairs)
        for k, (home, away) in enumerate(pairs):
            x, y = rng.poisson(1.5), rng.poisson(1.1)
            rows.append(
                {
                    "match_id": len(rows),
                    "season": season,
                    "match_date": pd.Timestamp(start) + pd.Timedelta(weeks=k // 3),
                    "home_team_id": int(home),
                    "away_team_id": int(away),
                    "home_goals": x,
                    "away_goals": y,
                    "outcome": 0 if x > y else 1 if x == y else 2,
                }
            )
    return pd.DataFrame(rows)


def test_no_usa_la_fecha_que_predice_ni_las_posteriores():
    df = _liga()
    cut = df[df.season == "2017/18"].match_date.unique()[4]
    altered = df.copy()
    altered.loc[altered.match_date >= cut, ["home_goals", "away_goals"]] = [7, 0]

    a = walk_forward(df, ["2017/18"], half_life=365, ridge=5)
    b = walk_forward(altered, ["2017/18"], half_life=365, ridge=5)

    upto = a.match_date <= cut
    np.testing.assert_array_equal(a.loc[upto, PROBS], b.loc[upto, PROBS])
    assert not np.allclose(a.loc[~upto, PROBS], b.loc[~upto, PROBS])


def test_mas_ridge_acerca_al_objetivo():
    df = _liga()
    args = [
        df.home_team_id - 1,
        df.away_team_id - 1,
        df.home_goals,
        df.away_goals,
        np.zeros(len(df)),
        7,
    ]
    loose, tight = fit(*args, ridge=1), fit(*args, ridge=500)
    assert np.abs(tight.attack).max() < np.abs(loose.attack).max()
    assert loose.log_likelihood > tight.log_likelihood


def test_sin_delta_equivale_a_no_marcar_ningun_partido():
    df = _liga()  # 2016/17 y 2017/18: ningún partido cae en la ventana de D-023
    # Corrida 3 años, la segunda temporada cae entera sin público
    covid = df.assign(match_date=df.match_date + pd.Timedelta(weeks=156))
    args = {"eval_seasons": ["2017/18"], "half_life": 365, "ridge": 5}

    base = walk_forward(df, **args)
    sin_delta = walk_forward(covid, **args, use_delta=False)
    con_delta = walk_forward(covid, **args)

    np.testing.assert_allclose(sin_delta[PROBS], base[PROBS])
    assert not np.allclose(con_delta[PROBS], base[PROBS])
