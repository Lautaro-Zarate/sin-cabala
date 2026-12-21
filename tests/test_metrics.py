"""Tests de metrics.py contra valores calculados a mano."""

import numpy as np
import pytest

from sincabala.models.metrics import (
    brier_1x2,
    brier_per_match,
    log_loss_1x2,
    outcome_from_goals,
    rps_1x2,
    rps_per_match,
)

UNIFORM = np.full((1, 3), 1 / 3)


# ---------- outcome_from_goals ----------
def test_outcome_from_goals():
    y = outcome_from_goals([2, 1, 0], [0, 1, 3])
    assert y.tolist() == [0, 1, 2]


# ---------- predicción perfecta ----------
@pytest.mark.parametrize("k", [0, 1, 2])
def test_perfect_prediction_is_zero(k):
    p = np.eye(3)[[k]]
    assert brier_1x2(p, [k]) == 0.0
    assert rps_1x2(p, [k]) == 0.0
    assert log_loss_1x2(p, [k]) == pytest.approx(0.0, abs=1e-9)


# ---------- predicción uniforme ----------
@pytest.mark.parametrize("k", [0, 1, 2])
def test_uniform_log_loss_is_ln3(k):
    assert log_loss_1x2(UNIFORM, [k]) == pytest.approx(np.log(3))


@pytest.mark.parametrize("k", [0, 1, 2])
def test_uniform_brier_is_two_thirds(k):
    # (1/3-1)^2 + 2*(1/3)^2 = 4/9 + 2/9 = 6/9
    assert brier_1x2(UNIFORM, [k]) == pytest.approx(2 / 3)


def test_uniform_rps_by_outcome():
    # local o visitante: (2/3)^2 + (1/3)^2 = 5/9, dividido 2 = 5/18
    assert rps_1x2(UNIFORM, [0]) == pytest.approx(5 / 18)
    assert rps_1x2(UNIFORM, [2]) == pytest.approx(5 / 18)
    # empate: (1/3)^2 + (1/3)^2 = 2/9, dividido 2 = 1/9
    assert rps_1x2(UNIFORM, [1]) == pytest.approx(1 / 9)


# ---------- caso mixto a mano: p = [0.5, 0.3, 0.2] ----------
P = np.array([[0.5, 0.3, 0.2]])


def test_mixed_case_home_win():
    assert log_loss_1x2(P, [0]) == pytest.approx(-np.log(0.5))
    assert brier_1x2(P, [0]) == pytest.approx(0.25 + 0.09 + 0.04)  # 0.38
    # cum_p=[.5,.8], cum_o=[1,1] -> (.25+.04)/2
    assert rps_1x2(P, [0]) == pytest.approx(0.145)


def test_mixed_case_away_win():
    assert log_loss_1x2(P, [2]) == pytest.approx(-np.log(0.2))
    assert brier_1x2(P, [2]) == pytest.approx(0.25 + 0.09 + 0.64)  # 0.98
    # cum_p=[.5,.8], cum_o=[0,0] -> (.25+.64)/2
    assert rps_1x2(P, [2]) == pytest.approx(0.445)


# ---------- lo que distingue al RPS del Brier ----------
def test_rps_penalizes_far_errors_more_than_near_errors():
    """Gana el visitante. Predecir 'local seguro' es errar lejos;
    predecir 'empate seguro' es errar cerca."""
    far = np.array([[1.0, 0.0, 0.0]])
    near = np.array([[0.0, 1.0, 0.0]])
    assert rps_1x2(far, [2]) == pytest.approx(1.0)
    assert rps_1x2(near, [2]) == pytest.approx(0.5)
    # El Brier no distingue: ambos dan 2.
    assert brier_1x2(far, [2]) == pytest.approx(2.0)
    assert brier_1x2(near, [2]) == pytest.approx(2.0)


# ---------- promedio y per_match ----------
def test_mean_is_average_of_per_match():
    p = np.array([[0.5, 0.3, 0.2], [0.2, 0.3, 0.5], [0.4, 0.4, 0.2]])
    y = [0, 2, 1]
    assert brier_1x2(p, y) == pytest.approx(brier_per_match(p, y).mean())
    assert rps_1x2(p, y) == pytest.approx(rps_per_match(p, y).mean())
    assert rps_per_match(p, y).shape == (3,)


# ---------- recorte de log(0) ----------
def test_zero_probability_on_real_outcome_is_finite():
    p = np.array([[0.0, 0.5, 0.5]])
    ll = log_loss_1x2(p, [0])
    assert np.isfinite(ll)
    assert ll == pytest.approx(-np.log(1e-15))


# ---------- validación de entrada ----------
def test_rows_must_sum_to_one():
    with pytest.raises(ValueError, match="sumar 1"):
        brier_1x2([[0.5, 0.3, 0.3]], [0])


def test_negative_probability_rejected():
    with pytest.raises(ValueError):
        log_loss_1x2([[1.2, -0.2, 0.0]], [0])


def test_nan_rejected():
    with pytest.raises(ValueError, match="NaN"):
        rps_1x2([[np.nan, 0.5, 0.5]], [0])


def test_bad_shape_rejected():
    with pytest.raises(ValueError, match=r"\(n, 3\)"):
        rps_1x2([[0.5, 0.5]], [0])


def test_length_mismatch_rejected():
    with pytest.raises(ValueError):
        brier_1x2(np.tile(UNIFORM, (2, 1)), [0])


@pytest.mark.parametrize("bad", [[3], [-1], [1.0]])
def test_bad_outcomes_rejected(bad):
    with pytest.raises(ValueError, match="0, 1 o 2"):
        brier_1x2(UNIFORM, bad)


def test_empty_rejected():
    with pytest.raises(ValueError, match="no hay partidos"):
        log_loss_1x2(np.empty((0, 3)), np.empty((0,), dtype=int))
