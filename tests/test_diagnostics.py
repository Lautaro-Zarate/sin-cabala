import numpy as np
import pandas as pd

from sincabala.models.diagnostics import (
    home_advantage_by_season,
    restart_after_longest_gap,
    rolling_home_advantage,
)


def _fake(n=400, home_mu=1.5, away_mu=1.1, season="2019/20", start="2019-08-01", seed=0):
    rng = np.random.default_rng(seed)
    hg, ag = rng.poisson(home_mu, n), rng.poisson(away_mu, n)
    outcome = np.where(hg > ag, 0, np.where(hg == ag, 1, 2))
    return pd.DataFrame(
        {
            "match_id": np.arange(n),
            "season": season,
            "match_date": pd.date_range(start, periods=n, freq="D"),
            "home_goals": hg,
            "away_goals": ag,
            "outcome": outcome,
        }
    )


def test_home_advantage_recovers_known_effect():
    res = home_advantage_by_season(_fake(n=20000))
    assert abs(res.loc["2019/20", "diff_mean"] - 0.4) < 0.05
    assert abs(res[["p_home", "p_draw", "p_away"]].sum(axis=1).iloc[0] - 1) < 1e-9


def test_rolling_and_gap():
    df = _fake(n=300)
    df.loc[150:, "match_date"] += pd.Timedelta(days=100)
    assert restart_after_longest_gap(df, "2019/20") == df.loc[150, "match_date"]
    assert len(rolling_home_advantage(df, window=50)) == 251
