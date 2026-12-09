"""Tablas de modelos, predicciones y Monte Carlo (migración 2).

Las predicciones no se sobrescriben. Una vez
is_frozen = true la fila no se toca, y el índice único parcial garantiza
que no existan dos congeladas del mismo modelo para el mismo partido.
"""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from sincabala.db.base import Base
from sincabala.db.core import TIMESTAMPTZ

# Las salidas del modelo (probabilidades, ratings) son float de doble precisión:
# no son dinero ni datos crudos, y evitamos conversiones Decimal en el cómputo.


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("name", "version", name="uq_model_versions_name_version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))  # "elo", "dixon_coles"
    version: Mapped[str] = mapped_column(String(50))
    params: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    trained_through: Mapped[date | None] = mapped_column(Date)  # último dato usado
    git_commit: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=func.now())


class TeamRating(Base):
    __tablename__ = "team_ratings"
    __table_args__ = (
        UniqueConstraint(
            "team_id", "model_version_id", "as_of_date", name="uq_team_ratings_team_model_date"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    as_of_date: Mapped[date] = mapped_column(Date)
    elo: Mapped[float | None]
    attack: Mapped[float | None]
    defense: Mapped[float | None]
    home_advantage: Mapped[float | None]


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("abs(p_home + p_draw + p_away - 1) < 1e-6", name="probs_sum_to_one"),
        # Una sola predicción congelada por (partido, modelo).
        Index(
            "uq_predictions_frozen_match_model",
            "match_id",
            "model_version_id",
            unique=True,
            postgresql_where=text("is_frozen"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"), index=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=func.now())
    is_frozen: Mapped[bool] = mapped_column(Boolean, server_default="false")
    p_home: Mapped[float]
    p_draw: Mapped[float]
    p_away: Mapped[float]
    p_over25: Mapped[float | None]
    p_btts: Mapped[float | None]
    score_matrix: Mapped[list | None] = mapped_column(JSONB)  # matriz de marcadores
    expected_goals_home: Mapped[float | None]
    expected_goals_away: Mapped[float | None]


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"))
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"))
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    run_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=func.now())
    n_sims: Mapped[int] = mapped_column(Integer)
    matchday_cutoff: Mapped[int] = mapped_column(Integer)


class SimulationResult(Base):
    __tablename__ = "simulation_results"

    run_id: Mapped[int] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), primary_key=True
    )
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), primary_key=True)
    p_champion: Mapped[float]
    p_champions_league: Mapped[float]
    p_relegation: Mapped[float]
    expected_position: Mapped[float]
    expected_points: Mapped[float]
    position_dist: Mapped[list | None] = mapped_column(JSONB)


class MatchImportance(Base):
    __tablename__ = "match_importance"

    run_id: Mapped[int] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), primary_key=True
    )
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"), primary_key=True)
    importance_index: Mapped[float]
    detail: Mapped[dict | None] = mapped_column(JSONB)  # título / Champions / descenso
