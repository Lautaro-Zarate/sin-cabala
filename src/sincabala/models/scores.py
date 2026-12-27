"""De parámetros Dixon-Coles a goles esperados, matriz de marcadores y mercados."""

import numpy as np
from scipy.stats import poisson

from sincabala.models.dixon_coles import DixonColesParams

MAX_GOALS = 10


def promoted_prior(params: DixonColesParams, seasons, home_idx, away_idx):
    """(ataque, defensa) promedio de los ascendidos dentro de la ventana de ajuste.

    Ascendido = juega una temporada sin haber jugado la anterior. `seasons` son
    etiquetas ordenables ('2016/17'). Pasar solo los partidos usados en el ajuste.
    """
    teams_by_season = {}
    for season, home, away in zip(seasons, home_idx, away_idx, strict=True):
        teams_by_season.setdefault(season, set()).update((int(home), int(away)))

    ordered = sorted(teams_by_season)
    promoted = [
        team
        for prev, cur in zip(ordered, ordered[1:], strict=False)
        for team in sorted(teams_by_season[cur] - teams_by_season[prev])
    ]
    if not promoted:
        raise ValueError("No hay ascendidos en la ventana: se necesitan 2+ temporadas")
    return float(params.attack[promoted].mean()), float(params.defense[promoted].mean())


def expected_goals(params, home, away, sin_publico=False, prior=None):
    """(lambda, mu). `home` o `away` en None = equipo sin parámetros: usa `prior`."""

    def strength(team):
        if team is not None:
            return params.attack[team], params.defense[team]
        if prior is None:
            raise ValueError("Equipo sin parámetros y no se pasó `prior`")
        return prior

    a_home, d_home = strength(home)
    a_away, d_away = strength(away)
    home_adv = params.gamma + (params.delta if sin_publico else 0.0)
    lam = np.exp(params.c + a_home - d_away + home_adv)
    mu = np.exp(params.c + a_away - d_home)
    return float(lam), float(mu)


def score_matrix(lam, mu, rho, max_goals=MAX_GOALS):
    """m[i, j] = P(local hace i, visitante hace j), renormalizada."""
    goals = np.arange(max_goals + 1)
    m = np.outer(poisson.pmf(goals, lam), poisson.pmf(goals, mu))
    tau = np.array([[1 - lam * mu * rho, 1 + lam * rho], [1 + mu * rho, 1 - rho]])
    if np.any(tau <= 0):
        raise ValueError("tau no positivo para estos lambda, mu y rho")
    m[:2, :2] *= tau
    return m / m.sum()


def markets(matrix):
    i, j = np.indices(matrix.shape)
    return {
        "p_home": float(matrix[i > j].sum()),
        "p_draw": float(matrix[i == j].sum()),
        "p_away": float(matrix[i < j].sum()),
        "p_over25": float(matrix[i + j >= 3].sum()),
        "p_btts": float(matrix[(i > 0) & (j > 0)].sum()),
    }
