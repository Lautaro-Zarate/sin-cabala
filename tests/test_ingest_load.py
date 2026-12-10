"""Tests del cargador contra Postgres real (idempotencia, updates, errores).

Requieren TEST_DATABASE_URL (ver tests/conftest.py). Usan CSV sintéticos, y un
test extra usa los CSV reales si están en data/raw/.
"""

from pathlib import Path

import pytest
from sqlalchemy import func, select

from sincabala.db.core import Match, Odds, PipelineRun, Team, TeamAlias
from sincabala.ingest.footballdata_uk import UnknownTeamError, read_season
from sincabala.ingest.load import run_ingest

HEADER = (
    "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,B365H,B365D,B365A,PSCH,PSCD,PSCA,B365>2.5,B365<2.5"
)
ROWS = (
    "E0,17/08/2024,20:00,Man United,Fulham,1,0,1.6,4.2,5.5,1.65,4.1,5.4,1.7,2.2\n"
    "E0,24/08/2024,12:30,Arsenal,Wolves,2,0,1.2,7,13,1.22,6.5,12,1.3,3.5\n"
)


def _write_csv(folder: Path, rows: str = ROWS) -> Path:
    (folder / "E0_2425.csv").write_text(f"{HEADER}\n{rows}", encoding="utf-8")
    return folder


def _count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_second_run_changes_nothing(session, tmp_path):
    _write_csv(tmp_path)
    first = run_ingest(session, tmp_path)
    n_matches, n_odds = _count(session, Match), _count(session, Odds)
    assert n_matches == 2
    # Este CSV sintético trae 2 series por partido: pinnacle/closing y bet365/opening.
    assert n_odds == 2 * 2
    assert first.rows_inserted == n_matches + n_odds

    second = run_ingest(session, tmp_path)
    assert (second.rows_inserted, second.rows_updated) == (0, 0)
    assert (_count(session, Match), _count(session, Odds)) == (n_matches, n_odds)
    assert _count(session, PipelineRun) == 2


def test_changed_result_is_updated_not_duplicated(session, tmp_path):
    _write_csv(tmp_path)
    run_ingest(session, tmp_path)
    # El sitio corrige un resultado: 1-0 pasa a 2-0.
    _write_csv(tmp_path, ROWS.replace(",1,0,1.6", ",2,0,1.6"))
    summary = run_ingest(session, tmp_path)
    assert summary.seasons[0].matches_updated == 1
    assert summary.seasons[0].matches_inserted == 0
    assert _count(session, Match) == 2
    goals = session.scalar(select(Match.home_goals).order_by(Match.kickoff_utc).limit(1))
    assert goals == 2


def test_aliases_and_teams_seeded_once(session, tmp_path):
    _write_csv(tmp_path)
    run_ingest(session, tmp_path)
    run_ingest(session, tmp_path)
    assert _count(session, Team) == 35
    assert _count(session, TeamAlias) == 35


def test_unknown_team_writes_error_run_and_no_matches(session, tmp_path):
    _write_csv(tmp_path, ROWS.replace("Fulham", "Fulhamm"))
    with pytest.raises(UnknownTeamError):
        run_ingest(session, tmp_path)
    assert _count(session, Match) == 0
    run = session.scalars(select(PipelineRun)).one()
    assert run.status == "error"
    assert "Fulhamm" in run.error_message


def test_real_data_is_idempotent(session):
    folder = Path("data/raw/football-data-uk")
    files = sorted(folder.glob("E0_*.csv"))
    if not files:
        pytest.skip("No hay CSV reales en data/raw/")
    expected_matches = sum(len(read_season(f).matches) for f in files)
    expected_odds = sum(len(read_season(f).odds) for f in files)

    run_ingest(session, folder)
    assert _count(session, Match) == expected_matches
    assert _count(session, Odds) == expected_odds

    again = run_ingest(session, folder)
    assert (again.rows_inserted, again.rows_updated) == (0, 0)
    assert _count(session, Match) == expected_matches
