"""Carga de partidos desde Postgres hacia DataFrames para modelado.

Regla anti-fuga (D-006): los modelos deciden qué partidos "conocen" por
FECHA (match_date), nunca por hora. Los CSV viejos guardan 00:00 UTC, así
que dentro de un mismo día el orden por hora no es confiable.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

# Codificación ordinal del resultado: importa para RPS (local < empate < visitante).

HOME, DRAW, AWAY = 0, 1, 2

# D-023
SIN_PUBLICO_DESDE, SIN_PUBLICO_HASTA = "2020-06-17", "2021-05-23"


def sin_publico_flag(dates: pd.Series) -> np.ndarray:
    return dates.between(SIN_PUBLICO_DESDE, SIN_PUBLICO_HASTA).to_numpy().astype(int)


_QUERY = text(
    """
    SELECT
        m.id                                   AS match_id,
        l.code                                 AS league,
        s.label                                AS season,
        m.matchday,
        m.kickoff_utc,
        (m.kickoff_utc AT TIME ZONE 'UTC')::date AS match_date,
        m.home_team_id,
        m.away_team_id,
        ht.name                                AS home_team,
        aw.name                                AS away_team,
        m.home_goals,
        m.away_goals
    FROM matches m
    JOIN leagues l ON l.id = m.league_id
    JOIN seasons s ON s.id = m.season_id
    JOIN teams ht  ON ht.id = m.home_team_id
    JOIN teams aw  ON aw.id = m.away_team_id
    WHERE m.status = 'finished'
      AND l.code = :league
    ORDER BY match_date, m.kickoff_utc, m.id
    """
)


def load_finished_matches(
    engine: Engine,
    league: str = "EPL",
    seasons: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Devuelve los partidos terminados de una liga, en orden cronológico.

    Columnas extra: `outcome` (0 local, 1 empate, 2 visitante).
    """
    df = pd.read_sql(
        _QUERY,
        engine,
        params={"league": league},
        parse_dates=["kickoff_utc", "match_date"],
    )
    if seasons is not None:
        df = df[df["season"].isin(list(seasons))].reset_index(drop=True)

    if df[["home_goals", "away_goals"]].isna().any().any():
        raise ValueError("Hay partidos 'finished' sin goles: revisar ingesta.")

    df["outcome"] = np.select(
        [df["home_goals"] > df["away_goals"], df["home_goals"] == df["away_goals"]],
        [HOME, DRAW],
        default=AWAY,
    )
    return df
