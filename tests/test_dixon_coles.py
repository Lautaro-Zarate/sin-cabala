import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.stats import poisson

from sincabala.models.dixon_coles import fit


def _fixtures(rng, n_teams, n):
    home = rng.integers(0, n_teams, n)
    away = (home + rng.integers(1, n_teams, n)) % n_teams
    return home, away


def test_coincide_con_glm_poisson():
    rng = np.random.default_rng(1)
    n_teams, n = 10, 900
    home, away = _fixtures(rng, n_teams, n)
    x, y = rng.poisson(1.5, n), rng.poisson(1.1, n)
    p = fit(home, away, x, y, np.zeros(n), n_teams, fix_rho=0.0)

    data = pd.DataFrame(
        {
            "goals": np.concatenate([x, y]),
            "att": np.concatenate([home, away]),
            "dfn": np.concatenate([away, home]),
            "local": np.repeat([1, 0], n),
        }
    )
    glm = smf.glm("goals ~ local + C(att) + C(dfn)", data=data, family=sm.families.Poisson()).fit()

    lam = np.exp(p.c + p.attack[home] - p.defense[away] + p.gamma)
    mu = np.exp(p.c + p.attack[away] - p.defense[home])
    np.testing.assert_allclose(np.concatenate([lam, mu]), glm.fittedvalues, atol=1e-4)
    assert p.delta == 0.0
    assert p.attack.sum() == pytest.approx(0, abs=1e-9)
    assert p.defense.sum() == pytest.approx(0, abs=1e-9)


def test_recupera_parametros_sinteticos():
    rng = np.random.default_rng(42)
    n_teams, n = 20, 20_000
    attack = rng.normal(0, 0.25, n_teams)
    defense = rng.normal(0, 0.25, n_teams)
    attack -= attack.mean()
    defense -= defense.mean()
    c, gamma, delta, rho = 0.1, 0.25, -0.2, -0.1

    home, away = _fixtures(rng, n_teams, n)
    s = (np.arange(n) % 2).astype(float)
    lam = np.exp(c + attack[home] - defense[away] + gamma + delta * s)
    mu = np.exp(c + attack[away] - defense[home])

    goals = np.arange(16)
    x, y = np.empty(n, dtype=int), np.empty(n, dtype=int)
    for i in range(n):
        m = np.outer(poisson.pmf(goals, lam[i]), poisson.pmf(goals, mu[i]))
        m[0, 0] *= 1 - lam[i] * mu[i] * rho
        m[0, 1] *= 1 + lam[i] * rho
        m[1, 0] *= 1 + mu[i] * rho
        m[1, 1] *= 1 - rho
        cell = rng.choice(m.size, p=m.ravel() / m.sum())
        x[i], y[i] = divmod(cell, len(goals))

    p = fit(home, away, x, y, s, n_teams)
    np.testing.assert_allclose(p.attack, attack, atol=0.08)
    np.testing.assert_allclose(p.defense, defense, atol=0.08)
    assert p.c == pytest.approx(c, abs=0.08)
    assert p.gamma == pytest.approx(gamma, abs=0.08)
    assert p.delta == pytest.approx(delta, abs=0.08)
    assert p.rho == pytest.approx(rho, abs=0.05)


def test_equipo_sin_partidos_da_error():
    with pytest.raises(ValueError):
        fit([0], [1], [1], [0], [0], n_teams=3)
