"""Diagnósticos descriptivos de los datos (no son modelos)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from sincabala.models.data import AWAY, DRAW, HOME


def home_advantage_by_season(df: pd.DataFrame) -> pd.DataFrame:
    """Ventaja de local por temporada, con incertidumbre.

    `diff_mean` = promedio de (goles local - goles visitante). Con ~380
    partidos por temporada el error estándar ronda 0.07 goles: diferencias
    menores a eso entre temporadas son ruido, no efecto.
    """
    d = df.assign(diff=df["home_goals"] - df["away_goals"])
    g = d.groupby("season", sort=True)
    out = g.agg(
        n=("diff", "size"),
        home_goals=("home_goals", "mean"),
        away_goals=("away_goals", "mean"),
        diff_mean=("diff", "mean"),
        diff_std=("diff", "std"),
        p_home=("outcome", lambda s: (s == HOME).mean()),
        p_draw=("outcome", lambda s: (s == DRAW).mean()),
        p_away=("outcome", lambda s: (s == AWAY).mean()),
    )
    out["goal_ratio"] = out["home_goals"] / out["away_goals"]
    out["diff_se"] = out["diff_std"] / np.sqrt(out["n"])
    out["diff_ci_low"] = out["diff_mean"] - 1.96 * out["diff_se"]
    out["diff_ci_high"] = out["diff_mean"] + 1.96 * out["diff_se"]
    return out.drop(columns="diff_std")


def rolling_home_advantage(df: pd.DataFrame, window: int = 190) -> pd.DataFrame:
    """Diferencia de goles local-visitante en ventana móvil de `window` partidos
    (190 = media temporada de 380 partidos). Sirve para
    ver cuándo cae y cuándo se recupera, sin cortes artificiales por temporada."""
    d = df.sort_values(["match_date", "match_id"]).reset_index(drop=True)
    diff = d["home_goals"] - d["away_goals"]
    return pd.DataFrame(
        {
            "match_date": d["match_date"],
            "season": d["season"],
            "home_goal_diff": diff.rolling(window).mean(),
        }
    ).dropna()


def restart_after_longest_gap(df: pd.DataFrame, season: str) -> pd.Timestamp:
    """Fecha del primer partido tras la pausa más larga DENTRO de una temporada.
    Para 2019/20 detecta el reinicio post-COVID (partidos sin público)."""
    s = df[df["season"] == season].sort_values("match_date")
    gaps = s["match_date"].diff()
    return s.loc[gaps.idxmax(), "match_date"]
