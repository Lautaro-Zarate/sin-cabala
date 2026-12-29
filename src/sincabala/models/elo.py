"""Elo ordinal: baseline de comparación (D-003).

Diseño:
- Un rating por equipo. La ventaja de local es UN valor global (en puntos Elo).
- Probabilidades 1X2 con un modelo logístico ordinal sobre la diferencia de
  rating: un umbral `draw_c` define la banda de empate. La misma probabilidad
  que se predice es la que usa la actualización (E = P(local) + 0.5 * P(empate)),
  así predicción y aprendizaje son coherentes.
- La escala está fija en la convención clásica (400 puntos, base 10). Fijarla no
  resta generalidad: reescalar los ratings equivale a reescalar K, ventaja de
  local y offset de ascendidos.
- Anti-fuga (D-006): se predice TODO un día antes de actualizar con ese día.
- Baseline "ingenuo" a propósito: ignora el flag `sin_publico` de D-023.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd
from scipy.optimize import minimize

LN10 = math.log(10.0)
ELO_SCALE = 400.0


@dataclass(frozen=True)
class EloParams:
    k: float = 20.0  # velocidad de aprendizaje (puntos por partido)
    hfa: float = 60.0  # ventaja de local, en puntos Elo
    draw_c: float = 0.55  # umbral de empate (unidades logit)
    season_regression: float = 0.25  # fracción que se regresa a la media entre temporadas
    newcomer_offset: float = -100.0  # ascendidos/que vuelven entran a (media + offset); prior fijo
    base_rating: float = 1500.0
    use_goal_diff: bool = True

    def __post_init__(self) -> None:
        if self.k <= 0:
            raise ValueError("k debe ser > 0")
        if self.draw_c <= 0:
            raise ValueError("draw_c debe ser > 0 (si no, P(empate) <= 0)")
        if not 0.0 <= self.season_regression <= 1.0:
            raise ValueError("season_regression debe estar en [0, 1]")


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def outcome_probs(rating_diff: float, draw_c: float) -> tuple[float, float, float]:
    """(P local, P empate, P visitante) a partir de la diferencia de rating
    (local + ventaja - visitante). Logística ordinal con banda de empate simétrica."""
    x = rating_diff * LN10 / ELO_SCALE
    p_home = _sigmoid(x - draw_c)
    p_not_away = _sigmoid(x + draw_c)
    return p_home, p_not_away - p_home, 1.0 - p_not_away


def goal_diff_multiplier(goal_diff: int) -> float:
    """Multiplicador de K por diferencia de goles (convención de eloratings.net)."""
    n = abs(int(goal_diff))
    if n <= 1:
        return 1.0
    if n == 2:
        return 1.5
    return (11.0 + n) / 8.0


class EloModel:
    """Estado de ratings + reglas de predicción y actualización."""

    def __init__(self, params: EloParams) -> None:
        self.params = params
        self.ratings: dict[int, float] = {}
        self._active: set[int] = set()

    @property
    def active_teams(self) -> set[int]:
        return set(self._active)

    def start_season(self, teams: Iterable[int]) -> None:
        """Llamar al comenzar cada temporada con los equipos que la juegan (se
        conocen antes de que arranque, no es fuga).

        Primera temporada: todos a `base_rating`. Después, los equipos que
        jugaron la temporada anterior se regresan hacia su media; todo equipo que
        NO la jugó (ascendido, nuevo o que vuelve tras años) entra a
        (media + offset). Su rating viejo está desactualizado y no se reutiliza:
        sin esto, con regresión ~0, un equipo que vuelve tras ocho años
        reaparecería con su rating de entonces."""
        teams = set(teams)
        p = self.params
        if not self.ratings:
            self.ratings = {t: p.base_rating for t in teams}
        else:
            m = sum(self.ratings[t] for t in self._active) / len(self._active)
            keep = 1.0 - p.season_regression
            self.ratings = {
                t: m + keep * (self.ratings[t] - m) if t in self._active else m + p.newcomer_offset
                for t in teams
            }
        self._active = teams

    def predict(self, home_id: int, away_id: int) -> tuple[float, float, float]:
        dr = self.ratings[home_id] + self.params.hfa - self.ratings[away_id]
        return outcome_probs(dr, self.params.draw_c)

    def update(
        self,
        home_id: int,
        away_id: int,
        home_goals: int,
        away_goals: int,
        probs: tuple[float, float, float] | None = None,
    ) -> float:
        """Corrige los ratings según la sorpresa del resultado. Devuelve el delta del local."""
        p_home, p_draw, _ = probs if probs is not None else self.predict(home_id, away_id)
        expected = p_home + 0.5 * p_draw
        if home_goals > away_goals:
            score = 1.0
        elif home_goals == away_goals:
            score = 0.5
        else:
            score = 0.0
        g = goal_diff_multiplier(home_goals - away_goals) if self.params.use_goal_diff else 1.0
        delta = self.params.k * g * (score - expected)
        self.ratings[home_id] += delta
        self.ratings[away_id] -= delta
        return delta


# --------------------------------------------------------------------------
# Corrida cronológica
# --------------------------------------------------------------------------


def _prepare(df: pd.DataFrame):
    """Ordena y agrupa por FECHA. Devuelve (df ordenado, días, equipos por temporada)."""
    d = df.sort_values(["match_date", "match_id"]).reset_index(drop=True)
    teams_by_season = {
        s: set(g["home_team_id"]).union(g["away_team_id"]) for s, g in d.groupby("season")
    }
    days = []
    for _, g in d.groupby("match_date", sort=True):
        seasons = g["season"].unique()
        if len(seasons) > 1:
            raise ValueError("Un mismo día mezcla temporadas distintas.")
        days.append((seasons[0], g.index.to_numpy()))
    return d, days, teams_by_season


def _simulate(d, days, teams_by_season, params: EloParams):
    h = d["home_team_id"].tolist()
    a = d["away_team_id"].tolist()
    hg = d["home_goals"].tolist()
    ag = d["away_goals"].tolist()
    n = len(d)
    probs = np.empty((n, 3))
    elo_h = np.empty(n)
    elo_a = np.empty(n)
    model = EloModel(params)
    current = None
    for season, idx in days:
        if season != current:
            model.start_season(teams_by_season[season])
            current = season
        batch = []
        for i in idx:  # 1) predecir todo el día con ratings previos al día...
            pr = model.predict(h[i], a[i])
            probs[i] = pr
            elo_h[i] = model.ratings[h[i]]
            elo_a[i] = model.ratings[a[i]]
            batch.append((i, pr))
        for i, pr in batch:  # 2) ...y recién después actualizar
            model.update(h[i], a[i], hg[i], ag[i], pr)
    return probs, elo_h, elo_a, model


def run_elo(df: pd.DataFrame, params: EloParams | None = None) -> tuple[pd.DataFrame, EloModel]:
    """Recorre los partidos en orden y devuelve, para cada uno, la predicción
    hecha ANTES de verlo, más el modelo con los ratings finales."""
    params = params or EloParams()
    d, days, tbs = _prepare(df)
    probs, elo_h, elo_a, model = _simulate(d, days, tbs, params)
    out = d[["match_id", "season", "match_date", "home_team_id", "away_team_id", "outcome"]].copy()
    out["p_home"], out["p_draw"], out["p_away"] = probs[:, 0], probs[:, 1], probs[:, 2]
    out["elo_home"], out["elo_away"] = elo_h, elo_a
    return out, model


# --------------------------------------------------------------------------
# Ajuste de hiperparámetros (SOLO con temporadas de entrenamiento)
# --------------------------------------------------------------------------


def _mean_log_loss(probs: np.ndarray, outcome: np.ndarray) -> float:
    p = probs[np.arange(len(outcome)), outcome]
    return float(-np.mean(np.log(np.clip(p, 1e-12, 1.0))))


@dataclass(frozen=True)
class EloFit:
    params: EloParams
    log_loss: float  # en las temporadas puntuadas del entrenamiento
    log_loss_climatology: float  # referencia: predecir siempre las frecuencias globales
    n_scored: int
    n_evals: int
    converged: bool


def fit_elo(
    df: pd.DataFrame,
    train_seasons: Iterable[str],
    burn_in_seasons: int = 1,
    base: EloParams | None = None,
) -> EloFit:
    """Ajusta k, hfa, draw_c y season_regression minimizando log loss.

    Usa únicamente `train_seasons`. Las primeras `burn_in_seasons` corren (los
    ratings aprenden) pero no puntúan: arrancar todos en 1500 vuelve ruidosas
    las primeras predicciones y empujaría K hacia arriba sin razón."""
    base = base or EloParams()
    seasons = sorted(train_seasons)
    train = df[df["season"].isin(seasons)]
    faltan = set(seasons) - set(train["season"].unique())
    if faltan:
        raise ValueError(f"Temporadas de entrenamiento sin datos: {sorted(faltan)}")
    if burn_in_seasons >= len(seasons):
        raise ValueError("burn_in_seasons debe ser menor que la cantidad de temporadas.")

    d, days, tbs = _prepare(train)
    scored = ~d["season"].isin(seasons[:burn_in_seasons]).to_numpy()
    outcome = d["outcome"].to_numpy()[scored]

    def objective(x: np.ndarray) -> float:
        p = replace(base, k=x[0], hfa=x[1], draw_c=x[2], season_regression=x[3])
        probs = _simulate(d, days, tbs, p)[0]
        return _mean_log_loss(probs[scored], outcome)

    x0 = np.array([base.k, base.hfa, base.draw_c, base.season_regression])
    bounds = [(1.0, 100.0), (0.0, 150.0), (0.05, 1.5), (0.0, 0.8)]
    res = minimize(
        objective,
        x0,
        method="Nelder-Mead",
        bounds=bounds,
        options={"xatol": 1e-3, "fatol": 1e-7, "maxiter": 800},
    )
    best = replace(
        base,
        k=float(res.x[0]),
        hfa=float(res.x[1]),
        draw_c=float(res.x[2]),
        season_regression=float(res.x[3]),
    )
    freq = np.bincount(outcome, minlength=3) / len(outcome)
    clim = float(-np.sum(freq[freq > 0] * np.log(freq[freq > 0])))
    return EloFit(best, float(res.fun), clim, int(scored.sum()), int(res.nfev), bool(res.success))


# --------------------------------------------------------------------------
# elo-v2: ventana expansiva (D-028)
# --------------------------------------------------------------------------


def walk_forward_elo(
    df: pd.DataFrame,
    eval_seasons: Iterable[str],
    burn_in_seasons: int = 1,
    base: EloParams | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """elo-v2: antes de cada temporada evaluada reajusta los hiperparámetros con
    TODAS las temporadas anteriores. Los ratings se siguen actualizando por día.

    `df` debe traer la historia completa. Devuelve (predicciones de las
    temporadas evaluadas, un ajuste por temporada).
    """
    seasons = sorted(df["season"].unique())
    preds, fits = [], []
    for season in sorted(eval_seasons):
        if season not in seasons:
            raise ValueError(f"No hay datos de la temporada {season}")
        previous = seasons[: seasons.index(season)]
        if len(previous) <= burn_in_seasons:
            raise ValueError(f"{season} no tiene historia suficiente para ajustar")

        fit = fit_elo(df, previous, burn_in_seasons=burn_in_seasons, base=base)
        # Se corre desde el principio para que los ratings salgan de los mismos params
        out, _ = run_elo(df[df["season"] <= season], fit.params)
        preds.append(out[out["season"] == season])
        fits.append(
            {
                "season": season,
                "train_seasons": len(previous),
                "k": fit.params.k,
                "hfa": fit.params.hfa,
                "draw_c": fit.params.draw_c,
                "season_regression": fit.params.season_regression,
                "train_log_loss": fit.log_loss,
                "converged": fit.converged,
            }
        )
    return pd.concat(preds, ignore_index=True), pd.DataFrame(fits)
