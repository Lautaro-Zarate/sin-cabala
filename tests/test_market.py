from datetime import UTC, date, datetime

import numpy as np
import pandas as pd
import pytest

from sincabala.db.core import League, Match, Odds, Season, Team
from sincabala.models.market import load_closing_odds, market_probs, remove_margin


def test_remove_margin_a_mano():
    # 1/1.6 + 1/4 + 1/5 = 0.625 + 0.25 + 0.2 = 1.075
    p = remove_margin([[1.6, 4.0, 5.0]])
    np.testing.assert_allclose(p, [[0.625 / 1.075, 0.25 / 1.075, 0.2 / 1.075]])
    np.testing.assert_allclose(remove_margin([[2.0, 4.0, 4.0]]), [[0.5, 0.25, 0.25]])


@pytest.mark.parametrize("bad", [[[1.0, 3.0, 4.0]], [[np.nan, 3.0, 4.0]], [2.0, 3.0, 4.0]])
def test_remove_margin_rechaza_entradas_invalidas(bad):
    with pytest.raises(ValueError):
        remove_margin(bad)


def test_market_probs_con_y_sin_over_under():
    odds = pd.DataFrame(
        {
            "match_id": [1, 2],
            "odds_home": [1.6, 2.0],
            "odds_draw": [4.0, 4.0],
            "odds_away": [5.0, 4.0],
            "odds_over25": [1.8, None],
            "odds_under25": [2.0, None],
        }
    )
    out = market_probs(odds)
    np.testing.assert_allclose(out[["p_home", "p_draw", "p_away"]].sum(axis=1), 1.0)
    np.testing.assert_allclose(out.margin, [0.075, 0.0], atol=1e-12)
    assert out.p_over25[0] == pytest.approx((1 / 1.8) / (1 / 1.8 + 1 / 2.0))
    assert np.isnan(out.p_over25[1])


def test_load_closing_odds_filtra_casa_y_momento(session):
    league = League(code="EPL", name="Premier League", country="England")
    teams = [Team(name="A", short_name="A"), Team(name="B", short_name="B")]
    session.add_all([league, *teams])
    session.flush()
    season = Season(
        league_id=league.id,
        label="2019/20",
        start_date=date(2019, 8, 9),
        end_date=date(2020, 7, 26),
    )
    session.add(season)
    session.flush()
    match = Match(
        league_id=league.id,
        season_id=season.id,
        kickoff_utc=datetime(2019, 8, 9, 19, tzinfo=UTC),
        home_team_id=teams[0].id,
        away_team_id=teams[1].id,
        status="finished",
        home_goals=1,
        away_goals=0,
    )
    session.add(match)
    session.flush()
    for bookmaker, snapshot, home in [
        ("market_avg", "closing", 2.0),
        ("market_avg", "opening", 2.1),
        ("pinnacle", "closing", 2.2),
    ]:
        session.add(
            Odds(
                match_id=match.id,
                bookmaker=bookmaker,
                snapshot=snapshot,
                odds_home=home,
                odds_draw=3.5,
                odds_away=4.0,
            )
        )
    session.flush()

    out = load_closing_odds(session.connection(), "market_avg")

    assert out.match_id.tolist() == [match.id]
    assert float(out.odds_home[0]) == 2.0
    assert market_probs(out).p_over25.isna().all()
