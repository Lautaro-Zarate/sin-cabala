import numpy as np
import pandas as pd
import pytest

from sincabala.models.elo import (
    EloModel,
    EloParams,
    fit_elo,
    goal_diff_multiplier,
    outcome_probs,
    run_elo,
    walk_forward_elo,
)


def _outcome(hg, ag):
    return np.where(hg > ag, 0, np.where(hg == ag, 1, 2))


def _round_robin(n):
    teams, rounds = list(range(n)), []
    for _r in range(n - 1):
        rounds.append([(teams[i], teams[n - 1 - i]) for i in range(n // 2)])
        teams = [teams[0]] + [teams[-1]] + teams[1:-1]
    return rounds


def make_league(n_teams=20, n_seasons=3, seed=0, hfa_log=0.2):
    rng = np.random.default_rng(seed)
    att, dfn = rng.normal(0, 0.25, n_teams), rng.normal(0, 0.25, n_teams)
    rows, mid = [], 0
    for s in range(n_seasons):
        start = pd.Timestamp(2016 + s, 8, 10)
        legs = _round_robin(n_teams)
        fixtures = [
            [(h, a) if (r + i) % 2 == 0 else (a, h) for i, (h, a) in enumerate(rd)]
            for r, rd in enumerate(legs)
        ]
        fixtures += [[(a, h) for h, a in rd] for rd in fixtures]
        for r, rd in enumerate(fixtures):
            for h, a in rd:
                mid += 1
                hg = rng.poisson(np.exp(0.18 + hfa_log + att[h] - dfn[a]))
                ag = rng.poisson(np.exp(0.18 + att[a] - dfn[h]))
                rows.append(
                    {
                        "match_id": mid,
                        "season": f"{2016 + s}/{17 + s}",
                        "match_date": start + pd.Timedelta(days=7 * r),
                        "home_team_id": h + 1,
                        "away_team_id": a + 1,
                        "home_goals": hg,
                        "away_goals": ag,
                    }
                )
    df = pd.DataFrame(rows)
    df["outcome"] = _outcome(df.home_goals.to_numpy(), df.away_goals.to_numpy())
    return df


def test_outcome_probs_properties():
    for dr in (-300, -50, 0, 80, 400):
        assert sum(outcome_probs(dr, 0.5)) == pytest.approx(1.0)
        assert all(p > 0 for p in outcome_probs(dr, 0.5))
    ph, pd_, _ = outcome_probs(120, 0.5)
    _, qd, qa = outcome_probs(-120, 0.5)
    assert ph == pytest.approx(qa) and pd_ == pytest.approx(qd)  # simetría
    assert outcome_probs(0, 0.5)[1] > outcome_probs(200, 0.5)[1]  # empate máximo si están parejos
    assert outcome_probs(200, 0.5)[0] > outcome_probs(100, 0.5)[0]  # monotonía


def test_goal_diff_multiplier():
    assert [goal_diff_multiplier(d) for d in (0, 1, -1, 2, -2, 3, 4)] == [
        1,
        1,
        1,
        1.5,
        1.5,
        1.75,
        1.875,
    ]


def test_params_validation():
    with pytest.raises(ValueError):
        EloParams(draw_c=0)
    with pytest.raises(ValueError):
        EloParams(k=-1)


def test_update_is_zero_sum_and_directional():
    m = EloModel(EloParams())
    m.start_season({1, 2})
    total = sum(m.ratings.values())
    delta = m.update(1, 2, 2, 0)
    assert delta > 0 and sum(m.ratings.values()) == pytest.approx(total)
    assert m.ratings[1] > 1500 > m.ratings[2]
    # un empate entre un local muy favorito y un débil lo hace BAJAR
    m2 = EloModel(EloParams())
    m2.start_season({1, 2})
    m2.ratings[1] = 1900
    assert m2.update(1, 2, 1, 1) < 0
    # a igual resultado, golear mueve más que ganar por uno
    a, b = EloModel(EloParams()), EloModel(EloParams())
    for x in (a, b):
        x.start_season({1, 2})
    assert a.update(1, 2, 3, 0) > b.update(1, 2, 1, 0)


def test_season_boundary_regression_and_newcomers():
    m = EloModel(EloParams(season_regression=0.5, newcomer_offset=-100))
    m.start_season({1, 2, 3})
    m.ratings.update({1: 1600.0, 2: 1500.0, 3: 1400.0})
    m.start_season({1, 2, 4})  # 3 desciende, 4 asciende
    assert m.ratings[1] == pytest.approx(1550) and m.ratings[2] == pytest.approx(1500)
    assert 3 not in m.ratings  # el que no juega no tiene rating vigente
    assert m.ratings[4] == pytest.approx(1500 - 100)  # media de los de la temporada previa + offset
    assert m.active_teams == {1, 2, 4}


def test_returning_team_is_treated_as_newcomer_not_with_stale_rating():
    m = EloModel(EloParams(season_regression=0.0, newcomer_offset=-100))
    m.start_season({1, 2, 3})
    m.ratings.update({1: 1600.0, 2: 1500.0, 3: 1300.0})  # 3 es el peor y desciende
    m.start_season({1, 2, 4})
    media_previa = (m.ratings[1] + m.ratings[2] + m.ratings[4]) / 3
    m.start_season({1, 2, 3})  # 3 vuelve
    assert m.ratings[3] == pytest.approx(media_previa - 100)  # no 1300


def test_unknown_team_fails_loudly():
    m = EloModel(EloParams())
    m.start_season({1, 2})
    with pytest.raises(KeyError):
        m.predict(1, 99)


def test_no_leakage_future_results_do_not_change_past_predictions():
    df = make_league(n_seasons=2)
    base, _ = run_elo(df)
    cutoff = df.match_date.sort_values().iloc[300]
    df2 = df.copy()
    mask = df2.match_date >= cutoff
    df2.loc[mask, ["home_goals", "away_goals"]] = df2.loc[
        mask, ["away_goals", "home_goals"]
    ].to_numpy()
    df2["outcome"] = _outcome(df2.home_goals.to_numpy(), df2.away_goals.to_numpy())
    alt, _ = run_elo(df2)
    cols = ["p_home", "p_draw", "p_away", "elo_home", "elo_away"]
    past = base.match_date <= cutoff  # incluye el propio día del corte
    np.testing.assert_array_equal(base.loc[past, cols].to_numpy(), alt.loc[past, cols].to_numpy())
    assert not np.allclose(base.loc[~past, cols].to_numpy(), alt.loc[~past, cols].to_numpy())


def test_run_is_deterministic_and_probs_valid():
    df = make_league(n_seasons=2)
    a, _ = run_elo(df)
    b, _ = run_elo(df)
    pd.testing.assert_frame_equal(a, b)
    assert np.allclose(a[["p_home", "p_draw", "p_away"]].sum(axis=1), 1.0)
    assert len(a) == len(df)


def test_fit_beats_climatology_and_stays_in_bounds():
    df = make_league(n_seasons=3, seed=1)
    seasons = sorted(df.season.unique())
    fit = fit_elo(df, seasons, burn_in_seasons=1)
    assert fit.log_loss < fit.log_loss_climatology - 0.005
    assert fit.params.hfa > 0
    assert 0.05 <= fit.params.draw_c <= 1.5
    assert fit.n_scored == 2 * 380


def test_fit_rejects_bad_inputs():
    df = make_league(n_seasons=2)
    with pytest.raises(ValueError):
        fit_elo(df, ["1999/00"])
    with pytest.raises(ValueError):
        fit_elo(df, sorted(df.season.unique()), burn_in_seasons=2)


def test_walk_forward_first_season_equals_fit_on_previous_ones():
    df = make_league(n_teams=8, n_seasons=4)
    s = sorted(df.season.unique())
    preds, fits = walk_forward_elo(df, s[2:])

    manual = fit_elo(df, s[:2])
    out, _ = run_elo(df[df.season <= s[2]], manual.params)
    cols = ["p_home", "p_draw", "p_away"]
    np.testing.assert_array_equal(
        preds.loc[preds.season == s[2], cols], out.loc[out.season == s[2], cols]
    )
    assert fits.season.tolist() == s[2:]
    assert fits.train_seasons.tolist() == [2, 3]  # la ventana crece


def test_walk_forward_no_leakage():
    df = make_league(n_teams=8, n_seasons=4)
    s = sorted(df.season.unique())
    dates = np.sort(df[df.season == s[2]].match_date.unique())
    cut = dates[len(dates) // 2]
    altered = df.copy()
    altered.loc[altered.match_date >= cut, ["home_goals", "away_goals"]] = [7, 0]
    altered["outcome"] = _outcome(altered.home_goals.to_numpy(), altered.away_goals.to_numpy())

    base, base_fits = walk_forward_elo(df, s[2:])
    alt, alt_fits = walk_forward_elo(altered, s[2:])

    cols = ["p_home", "p_draw", "p_away"]
    upto = base.match_date <= cut
    np.testing.assert_array_equal(base.loc[upto, cols], alt.loc[upto, cols])
    # Los params de la temporada del corte salen solo de temporadas anteriores
    pd.testing.assert_series_equal(base_fits.iloc[0], alt_fits.iloc[0])
    assert not np.allclose(base.loc[~upto, cols], alt.loc[~upto, cols])


def test_walk_forward_rejects_insufficient_history():
    df = make_league(n_teams=8, n_seasons=3)
    s = sorted(df.season.unique())
    with pytest.raises(ValueError):
        walk_forward_elo(df, [s[1]])  # solo una temporada previa: toda sería burn-in
    with pytest.raises(ValueError):
        walk_forward_elo(df, ["2040/41"])
