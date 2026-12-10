"""Carga idempotente de los CSV de football-data.co.uk a Postgres.

Diseño (ver D-009, D-019, D-021):
- Todo es upsert (INSERT ... ON CONFLICT DO UPDATE): correr dos veces no duplica.
- El UPDATE solo ocurre si algún valor cambió (WHERE ... IS DISTINCT FROM). Así
  una segunda corrida reporta 0 insertadas y 0 actualizadas, y `updated_at` no
  se mueve sin motivo.
- "Insertada vs. actualizada" se distingue con `RETURNING (xmax = 0)`: en Postgres
  xmax vale 0 en una fila recién insertada y distinto de 0 en una actualizada.
- Se parsean TODOS los CSV antes de tocar la base: un nombre de equipo desconocido
  falla antes de escribir nada.
- Una transacción (commit) por temporada. Si una falla, las anteriores quedan
  cargadas (y como es idempotente, se puede reintentar sin problema).
- Cada corrida deja una fila en `pipeline_runs`, también las fallidas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
from sqlalchemy import func, literal_column, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sincabala.db.core import (
    League,
    Match,
    Odds,
    PipelineRun,
    Season,
    Team,
    TeamAlias,
)
from sincabala.ingest.aliases import SOURCE_FDUK, TEAMS_FDUK
from sincabala.ingest.footballdata_uk import ParsedSeason, read_season

LEAGUE_CODE = "EPL"
CHUNK = 1000  # filas por INSERT (psycopg3 admite hasta 65.535 parámetros por sentencia)

# `inserted` es True si la fila es nueva (xmax = 0), False si fue un UPDATE.
_INSERTED = literal_column("(xmax = 0)").label("inserted")


@dataclass
class SeasonStats:
    label: str
    matches_inserted: int = 0
    matches_updated: int = 0
    odds_inserted: int = 0
    odds_updated: int = 0


@dataclass
class RunSummary:
    seasons: list[SeasonStats] = field(default_factory=list)

    @property
    def rows_inserted(self) -> int:
        return sum(s.matches_inserted + s.odds_inserted for s in self.seasons)

    @property
    def rows_updated(self) -> int:
        return sum(s.matches_updated + s.odds_updated for s in self.seasons)


def _chunks(rows: list[dict], size: int = CHUNK):
    for i in range(0, len(rows), size):
        yield rows[i : i + size]


def _count(result) -> tuple[int, int]:
    """(insertadas, actualizadas) a partir de un resultado con RETURNING inserted."""
    flags = [bool(r.inserted) for r in result]
    return sum(flags), len(flags) - sum(flags)


def _dec(value) -> Decimal | None:
    """float de pandas -> Decimal exacto (o None). Nunca NaN: Postgres lo aceptaría en numeric."""
    if value is None or pd.isna(value):
        return None
    return Decimal(str(value))


# --------------------------------------------------------------------------- semilla


def seed_reference(session: Session) -> int:
    """Crea (si no existen) la liga y los equipos con sus aliases. Devuelve league_id."""
    league_id = session.execute(
        insert(League)
        .values(code=LEAGUE_CODE, name="Premier League", country="England")
        .on_conflict_do_update(index_elements=[League.code], set_={"name": "Premier League"})
        .returning(League.id)
    ).scalar_one()

    teams = {name: short for name, short in TEAMS_FDUK.values()}
    team_stmt = insert(Team).values([{"name": n, "short_name": s} for n, s in teams.items()])
    session.execute(
        team_stmt.on_conflict_do_update(
            index_elements=[Team.name], set_={"short_name": team_stmt.excluded.short_name}
        )
    )
    team_ids = dict(session.execute(select(Team.name, Team.id).where(Team.name.in_(teams))).all())

    alias_stmt = insert(TeamAlias).values(
        [
            {"source": SOURCE_FDUK, "alias": alias, "team_id": team_ids[canonical]}
            for alias, (canonical, _) in TEAMS_FDUK.items()
        ]
    )
    session.execute(
        alias_stmt.on_conflict_do_update(
            index_elements=[TeamAlias.source, TeamAlias.alias],
            set_={"team_id": alias_stmt.excluded.team_id},
        )
    )
    return league_id


def _upsert_season(session: Session, league_id: int, parsed: ParsedSeason) -> int:
    stmt = insert(Season).values(
        league_id=league_id,
        label=parsed.label,
        start_date=parsed.start_date,
        end_date=parsed.end_date,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[Season.league_id, Season.label],
        set_={
            # Rango que solo se ensancha: una recarga parcial no lo achica.
            "start_date": func.least(Season.start_date, stmt.excluded.start_date),
            "end_date": func.greatest(Season.end_date, stmt.excluded.end_date),
        },
    ).returning(Season.id)
    return session.execute(stmt).scalar_one()


# --------------------------------------------------------------------------- carga


def load_season(session: Session, league_id: int, parsed: ParsedSeason) -> SeasonStats:
    stats = SeasonStats(label=parsed.label)
    season_id = _upsert_season(session, league_id, parsed)

    alias_to_team = dict(
        session.execute(
            select(TeamAlias.alias, TeamAlias.team_id).where(TeamAlias.source == SOURCE_FDUK)
        ).all()
    )

    # --- matches (clave natural de D-019) ---
    match_rows = [
        {
            "league_id": league_id,
            "season_id": season_id,
            "kickoff_utc": pd.Timestamp(r.kickoff_utc).to_pydatetime(),
            "home_team_id": alias_to_team[r.home_alias],
            "away_team_id": alias_to_team[r.away_alias],
            "status": r.status,
            "home_goals": int(r.home_goals),  # numpy.int64 no lo adapta psycopg
            "away_goals": int(r.away_goals),
        }
        for r in parsed.matches.itertuples(index=False)
    ]
    for chunk in _chunks(match_rows):
        stmt = insert(Match).values(chunk)
        ex = stmt.excluded
        stmt = stmt.on_conflict_do_update(
            index_elements=[Match.season_id, Match.home_team_id, Match.away_team_id],
            set_={
                "kickoff_utc": ex.kickoff_utc,
                "status": ex.status,
                "home_goals": ex.home_goals,
                "away_goals": ex.away_goals,
                "updated_at": func.now(),
            },
            where=or_(
                Match.kickoff_utc.is_distinct_from(ex.kickoff_utc),
                Match.status.is_distinct_from(ex.status),
                Match.home_goals.is_distinct_from(ex.home_goals),
                Match.away_goals.is_distinct_from(ex.away_goals),
            ),
        ).returning(Match.id, _INSERTED)
        ins, upd = _count(session.execute(stmt))
        stats.matches_inserted += ins
        stats.matches_updated += upd

    # Los ids se leen después (el RETURNING no devuelve las filas sin cambios).
    match_id = {
        (h, a): mid
        for mid, h, a in session.execute(
            select(Match.id, Match.home_team_id, Match.away_team_id).where(
                Match.season_id == season_id
            )
        ).all()
    }

    # --- odds ---
    odds_rows = [
        {
            "match_id": match_id[(alias_to_team[r.home_alias], alias_to_team[r.away_alias])],
            "bookmaker": r.bookmaker,
            "snapshot": r.snapshot,
            "odds_home": _dec(r.odds_home),
            "odds_draw": _dec(r.odds_draw),
            "odds_away": _dec(r.odds_away),
            "odds_over25": _dec(r.odds_over25),
            "odds_under25": _dec(r.odds_under25),
        }
        for r in parsed.odds.itertuples(index=False)
    ]
    for chunk in _chunks(odds_rows):
        stmt = insert(Odds).values(chunk)
        ex = stmt.excluded
        cols = ("odds_home", "odds_draw", "odds_away", "odds_over25", "odds_under25")
        stmt = stmt.on_conflict_do_update(
            index_elements=[Odds.match_id, Odds.bookmaker, Odds.snapshot],
            set_={c: getattr(ex, c) for c in cols},
            where=or_(*[getattr(Odds, c).is_distinct_from(getattr(ex, c)) for c in cols]),
        ).returning(Odds.id, _INSERTED)
        ins, upd = _count(session.execute(stmt))
        stats.odds_inserted += ins
        stats.odds_updated += upd

    return stats


def run_ingest(session: Session, csv_dir: str | Path) -> RunSummary:
    """Ingesta todos los E0_*.csv de `csv_dir` y registra la corrida en pipeline_runs."""
    started = datetime.now(UTC)
    summary = RunSummary()
    try:
        # Primero se parsea todo: si algo está mal en un CSV, no se escribe nada.
        parsed_all = [read_season(p) for p in sorted(Path(csv_dir).glob("E0_*.csv"))]
        if not parsed_all:
            raise FileNotFoundError(f"No hay archivos E0_*.csv en {csv_dir}")

        league_id = seed_reference(session)
        session.commit()
        for parsed in parsed_all:
            summary.seasons.append(load_season(session, league_id, parsed))
            session.commit()  # una transacción por temporada
    except Exception as exc:
        session.rollback()
        session.add(
            PipelineRun(
                started_at=started,
                finished_at=datetime.now(UTC),
                status="error",
                rows_inserted=summary.rows_inserted,
                rows_updated=summary.rows_updated,
                error_message=f"{type(exc).__name__}: {exc}"[:2000],
            )
        )
        session.commit()
        raise

    session.add(
        PipelineRun(
            started_at=started,
            finished_at=datetime.now(UTC),
            status="ok",
            rows_inserted=summary.rows_inserted,
            rows_updated=summary.rows_updated,
        )
    )
    session.commit()
    return summary
