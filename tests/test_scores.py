import numpy as np
import pytest
from scipy.stats import poisson

from sincabala.models.dixon_coles import DixonColesParams
from sincabala.models.scores import expected_goals, markets, promoted_prior, score_matrix


def _params():
    return DixonColesParams(
        c=0.1,
        attack=np.array([0.3, 0.0, -0.3]),
        defense=np.array([0.2, 0.0, -0.2]),
        gamma=0.25,
        delta=-0.2,
        rho=-0.1,
        converged=True,
        log_likelihood=0.0,
    )


def test_expected_goals_y_sin_publico():
    lam, mu = expected_goals(_params(), 0, 2)
    assert lam == pytest.approx(np.exp(0.1 + 0.3 + 0.2 + 0.25))
    assert mu == pytest.approx(np.exp(0.1 - 0.3 - 0.2))
    lam_sp, mu_sp = expected_goals(_params(), 0, 2, sin_publico=True)
    assert lam_sp == pytest.approx(lam * np.exp(-0.2))
    assert mu_sp == mu


def test_equipo_sin_parametros_usa_prior():
    lam, mu = expected_goals(_params(), None, 1, prior=(-0.25, -0.1))
    assert lam == pytest.approx(np.exp(0.1 - 0.25 + 0.25))
    assert mu == pytest.approx(np.exp(0.1 + 0.1))
    with pytest.raises(ValueError):
        expected_goals(_params(), None, 1)


def test_matriz_suma_uno_y_mercados_contra_poisson():
    lam, mu = 1.6, 1.1
    m = score_matrix(lam, mu, rho=0.0)
    mk = markets(m)
    assert m.sum() == pytest.approx(1)
    assert mk["p_home"] + mk["p_draw"] + mk["p_away"] == pytest.approx(1)
    assert mk["p_over25"] == pytest.approx(poisson.sf(2, lam + mu), abs=1e-5)
    assert mk["p_btts"] == pytest.approx((1 - np.exp(-lam)) * (1 - np.exp(-mu)), abs=1e-5)


def test_rho_negativo_sube_empates_bajos():
    base, dc = score_matrix(1.4, 1.1, 0.0), score_matrix(1.4, 1.1, -0.1)
    assert dc[0, 0] > base[0, 0]
    assert dc[1, 1] > base[1, 1]
    assert dc[1, 0] < base[1, 0]
    assert dc[0, 1] < base[0, 1]


def test_prior_de_ascendidos():
    seasons = ["2016/17", "2017/18"]
    assert promoted_prior(_params(), seasons, [0, 0], [1, 2]) == (-0.3, -0.2)
    with pytest.raises(ValueError):
        promoted_prior(_params(), ["2016/17"], [0], [1])
