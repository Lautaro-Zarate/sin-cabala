"""Tablas núcleo (migración 1): datos crudos y su normalización.

Claves de idempotencia:
- matches: UNIQUE (season_id, home_team_id, away_team_id). En una liga de ida
  y vuelta, cada cruce local/visitante ocurre una sola vez por temporada.
  Un partido postergado se ACTUALIZA (mismo registro), no se duplica.
- match_source_ids: PK (source, source_match_id). Une un mismo partido entre
  fuentes (la API .org trae id; los CSV de .co.uk no).
- odds: UNIQUE (match_id, bookmaker, snapshot).
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from sincabala.db.base import Base

# Todas las fechas con hora van en UTC y con zona horaria.
TIMESTAMPTZ = DateTime(timezone=True)

MATCH_STATUSES = ("scheduled", "postponed", "finished")


class League(Base):
    __tablename__ = "leagues"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)  # ej. "EPL"
    name: Mapped[str] = mapped_column(String(100))
    country: Mapped[str] = mapped_column(String(100))


class Season(Base):
    __tablename__ = "seasons"
    __table_args__ = (UniqueConstraint("league_id", "label", name="uq_seasons_league_label"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"))
    label: Mapped[str] = mapped_column(String(16))  # ej. "2024/25"
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)


class LeagueRules(Base):
    """Cupos y desempates configurables por liga y temporada (nada hardcodeado)."""

    __tablename__ = "league_rules"

    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"), primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"), primary_key=True)
    champions_spots: Mapped[int] = mapped_column(Integer)
    relegation_spots: Mapped[int] = mapped_column(Integer)
    tiebreak_rules: Mapped[dict] = mapped_column(JSONB, server_default="{}")


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)  # nombre canónico
    short_name: Mapped[str] = mapped_column(String(20))


class TeamAlias(Base):
    """Cómo escribe cada fuente el nombre de un equipo (ej. 'Man United')."""

    __tablename__ = "team_aliases"

    source: Mapped[str] = mapped_column(String(50), primary_key=True)
    alias: Mapped[str] = mapped_column(String(100), primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint(
            "season_id", "home_team_id", "away_team_id", name="uq_matches_season_home_away"
        ),
        CheckConstraint("home_team_id <> away_team_id", name="different_teams"),
        CheckConstraint("status IN ('scheduled', 'postponed', 'finished')", name="valid_status"),
        CheckConstraint(
            "status <> 'finished' OR (home_goals IS NOT NULL AND away_goals IS NOT NULL)",
            name="finished_has_score",
        ),
        CheckConstraint(
            "(home_goals IS NULL OR home_goals >= 0) AND (away_goals IS NULL OR away_goals >= 0)",
            name="goals_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"))
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"), index=True)
    matchday: Mapped[int | None] = mapped_column(Integer)
    # Los CSV viejos no traen hora: ahí se guarda 00:00 UTC de ese día.
    kickoff_utc: Mapped[datetime] = mapped_column(TIMESTAMPTZ, index=True)
    home_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    away_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    status: Mapped[str] = mapped_column(String(16), server_default="scheduled")
    home_goals: Mapped[int | None] = mapped_column(Integer)
    away_goals: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class MatchSourceId(Base):
    __tablename__ = "match_source_ids"
    __table_args__ = (
        UniqueConstraint("match_id", "source", name="uq_match_source_ids_match_source"),
    )

    source: Mapped[str] = mapped_column(String(50), primary_key=True)
    source_match_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), index=True)


class Odds(Base):
    __tablename__ = "odds"
    __table_args__ = (
        UniqueConstraint(
            "match_id", "bookmaker", "snapshot", name="uq_odds_match_bookmaker_snapshot"
        ),
        CheckConstraint("snapshot IN ('opening', 'closing')", name="valid_snapshot"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), index=True)
    bookmaker: Mapped[str] = mapped_column(String(50))  # ej. "Pinnacle", "Bet365"
    snapshot: Mapped[str] = mapped_column(String(16))  # "opening" / "closing"
    odds_home: Mapped[Decimal] = mapped_column(Numeric(7, 3))
    odds_draw: Mapped[Decimal] = mapped_column(Numeric(7, 3))
    odds_away: Mapped[Decimal] = mapped_column(Numeric(7, 3))
    odds_over25: Mapped[Decimal | None] = mapped_column(Numeric(7, 3))
    odds_under25: Mapped[Decimal | None] = mapped_column(Numeric(7, 3))


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = (CheckConstraint("status IN ('ok', 'error')", name="valid_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ)
    finished_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    status: Mapped[str] = mapped_column(String(16))
    rows_inserted: Mapped[int] = mapped_column(Integer, server_default="0")
    rows_updated: Mapped[int] = mapped_column(Integer, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text)
