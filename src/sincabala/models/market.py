"""Benchmark de mercado: cuotas de cierre convertidas en probabilidades (D-007, D-021).

El margen de la casa se quita de forma PROPORCIONAL (D-028):
p_i = (1 / cuota_i) / suma(1 / cuota_j).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

_QUERY = text(
    """
    SELECT
        o.match_id,
        o.odds_home, o.odds_draw, o.odds_away,
        o.odds_over25, o.odds_under25
    FROM odds o
    JOIN matches m ON m.id = o.match_id
    JOIN leagues l ON l.id = m.league_id
    WHERE o.snapshot = 'closing'
      AND o.bookmaker = :bookmaker
      AND l.code = :league
      AND m.status = 'finished'
    ORDER BY o.match_id
    """
)


def remove_margin(odds) -> np.ndarray:
    """Cuotas decimales (n, k) -> probabilidades (n, k) que suman 1 por fila."""
    o = np.asarray(odds, dtype=float)
    if o.ndim != 2:
        raise ValueError(f"odds debe tener forma (n, k); llegó {o.shape}")
    if not np.isfinite(o).all() or (o <= 1.0).any():
        raise ValueError("todas las cuotas deben ser finitas y mayores que 1")
    raw = 1.0 / o
    return raw / raw.sum(axis=1, keepdims=True)


def market_probs(odds: pd.DataFrame) -> pd.DataFrame:
    """Agrega p_home, p_draw, p_away, margin y p_over25 (NaN si no hay over/under)."""
    cols = ["odds_home", "odds_draw", "odds_away"]
    x2 = odds[cols].to_numpy(dtype=float)
    probs = remove_margin(x2)

    out = odds[["match_id"]].copy()
    out["p_home"], out["p_draw"], out["p_away"] = probs.T
    out["margin"] = (1.0 / x2).sum(axis=1) - 1.0

    ou = odds[["odds_over25", "odds_under25"]].to_numpy(dtype=float)
    has_ou = np.isfinite(ou).all(axis=1)
    p_over = np.full(len(odds), np.nan)
    if has_ou.any():
        p_over[has_ou] = remove_margin(ou[has_ou])[:, 0]
    out["p_over25"] = p_over
    return out


def load_closing_odds(
    engine: Engine | Connection, bookmaker: str, league: str = "EPL"
) -> pd.DataFrame:
    """Cuotas de cierre de UNA casa (nunca se mezclan casas, D-021)."""
    return pd.read_sql(_QUERY, engine, params={"bookmaker": bookmaker, "league": league})
