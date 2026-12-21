"""Métricas de evaluación para predicciones 1X2.

Convenciones (importan: si cambian, las comparaciones dejan de ser válidas):

- Probabilidades: array (n, 3) en orden LOCAL / EMPATE / VISITANTE.
- Resultado observado: array (n,) de enteros, 0 = local, 1 = empate, 2 = visitante.
- Log loss: -ln(p asignada al resultado real), con p recortada a [EPS, 1].
- Brier: SUMA de los tres términos (p_k - o_k)^2, no promedio sobre clases.
  Rango [0, 2]; el predictor uniforme da 2/3. (Algunas fuentes dividen por 3.)
- RPS: sobre acumuladas ordenadas local < empate < visitante, sumando las
  primeras k-1 = 2 categorías y dividiendo por (k-1). Rango [0, 1].
  A diferencia del Brier, respeta el orden: errar "lejos" penaliza más.

Cada métrica tiene una versión `*_per_match` (vector de n valores, útil para
bootstrap y comparaciones pareadas contra el mercado) y una versión promedio.
"""

from __future__ import annotations

import numpy as np

EPS = 1e-15  # recorte para evitar log(0); solo afecta predicciones con p ~ 0
SUM_TOL = 1e-6  # misma tolerancia que el CHECK de `predictions` en la base
N_CLASSES = 3


def outcome_from_goals(home_goals, away_goals) -> np.ndarray:
    """Convierte goles a índice de resultado: 0 local, 1 empate, 2 visitante."""
    h = np.asarray(home_goals)
    a = np.asarray(away_goals)
    if h.shape != a.shape:
        raise ValueError("home_goals y away_goals deben tener la misma forma")
    return np.where(h > a, 0, np.where(h == a, 1, 2)).astype(int)


def _validate(probs, outcomes) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(probs, dtype=float)
    y = np.asarray(outcomes)

    if p.ndim != 2 or p.shape[1] != N_CLASSES:
        raise ValueError(f"probs debe tener forma (n, 3); llegó {p.shape}")
    if y.ndim != 1 or y.shape[0] != p.shape[0]:
        raise ValueError(f"outcomes debe tener forma ({p.shape[0]},); llegó {y.shape}")
    if p.shape[0] == 0:
        raise ValueError("no hay partidos para evaluar")
    if not np.isfinite(p).all():
        raise ValueError("probs contiene NaN o infinitos")
    if (p < 0).any() or (p > 1).any():
        raise ValueError("probs debe estar en [0, 1]")
    if not np.allclose(p.sum(axis=1), 1.0, atol=SUM_TOL, rtol=0):
        raise ValueError(f"cada fila de probs debe sumar 1 (tol {SUM_TOL})")
    if not np.issubdtype(y.dtype, np.integer) or not np.isin(y, (0, 1, 2)).all():
        raise ValueError("outcomes debe contener enteros 0, 1 o 2")
    return p, y.astype(int)


def _one_hot(y: np.ndarray) -> np.ndarray:
    return np.eye(N_CLASSES)[y]


def log_loss_per_match(probs, outcomes) -> np.ndarray:
    p, y = _validate(probs, outcomes)
    p_real = p[np.arange(len(y)), y]
    return -np.log(np.clip(p_real, EPS, 1.0))


def brier_per_match(probs, outcomes) -> np.ndarray:
    p, y = _validate(probs, outcomes)
    return ((p - _one_hot(y)) ** 2).sum(axis=1)


def rps_per_match(probs, outcomes) -> np.ndarray:
    p, y = _validate(probs, outcomes)
    cum_p = np.cumsum(p, axis=1)[:, :-1]  # la última acumulada es 1 siempre
    cum_o = np.cumsum(_one_hot(y), axis=1)[:, :-1]
    return ((cum_p - cum_o) ** 2).sum(axis=1) / (N_CLASSES - 1)


def log_loss_1x2(probs, outcomes) -> float:
    return float(log_loss_per_match(probs, outcomes).mean())


def brier_1x2(probs, outcomes) -> float:
    return float(brier_per_match(probs, outcomes).mean())


def rps_1x2(probs, outcomes) -> float:
    return float(rps_per_match(probs, outcomes).mean())
