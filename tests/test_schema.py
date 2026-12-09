"""Verifica que las constraints de idempotencia y de integridad realmente rechacen datos malos.

Requiere una base de test (NO la de desarrollo, porque hace drop_all):
    docker compose exec db createdb -U <user> sincabala_test
    export TEST_DATABASE_URL=postgresql+psycopg://<user>:<pass>@localhost:5432/sincabala_test
"""

import os
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sincabala.db import Base
from sincabala.db.core import League, Match, Season, Team
from sincabala.db.modeling import ModelVersion, Prediction

TEST_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL no definida")


@pytest.fixture
def session():
    engine = create_engine(TEST_URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def base_data(session):
    league = League(code="EPL", name="Premier League", country="England")
    session.add(league)
    session.flush()
    season = Season(
        league_id=league.id,
        label="2024/25",
        start_date=date(2024, 8, 1),
        end_date=date(2025, 5, 31),
    )
    home, away = Team(name="Arsenal", short_name="ARS"), Team(name="Chelsea", short_name="CHE")
    session.add_all([season, home, away])
    session.flush()
    return league, season, home, away


def make_match(league, season, home, away, **kw):
    defaults = dict(
        league_id=league.id,
        season_id=season.id,
        kickoff_utc=datetime(2024, 9, 1, 15, 0, tzinfo=UTC),
        home_team_id=home.id,
        away_team_id=away.id,
        status="scheduled",
    )
    return Match(**{**defaults, **kw})


def test_duplicate_match_rejected(session, base_data):
    session.add(make_match(*base_data))
    session.flush()
    session.add(make_match(*base_data))
    with pytest.raises(IntegrityError):
        session.flush()


def test_finished_match_requires_score(session, base_data):
    session.add(make_match(*base_data, status="finished"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_team_cannot_play_itself(session, base_data):
    league, season, home, _ = base_data
    session.add(make_match(league, season, home, home))
    with pytest.raises(IntegrityError):
        session.flush()


def test_only_one_frozen_prediction_per_match_and_model(session, base_data):
    match = make_match(*base_data)
    model = ModelVersion(name="dixon_coles", version="0.1")
    session.add_all([match, model])
    session.flush()

    def pred(frozen):
        return Prediction(
            match_id=match.id,
            model_version_id=model.id,
            is_frozen=frozen,
            p_home=0.5,
            p_draw=0.3,
            p_away=0.2,
        )

    # Varias NO congeladas conviven sin problema...
    session.add_all([pred(False), pred(False)])
    session.flush()
    # ...pero dos congeladas del mismo modelo para el mismo partido, no.
    session.add_all([pred(True), pred(True)])
    with pytest.raises(IntegrityError):
        session.flush()


def test_probabilities_must_sum_to_one(session, base_data):
    match = make_match(*base_data)
    model = ModelVersion(name="elo", version="0.1")
    session.add_all([match, model])
    session.flush()
    session.add(
        Prediction(match_id=match.id, model_version_id=model.id, p_home=0.6, p_draw=0.3, p_away=0.3)
    )
    with pytest.raises(IntegrityError):
        session.flush()
