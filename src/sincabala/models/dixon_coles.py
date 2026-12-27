"""Dixon-Coles: ajuste por máxima verosimilitud (sin dependencias de db ni api).

log λ = c + a_local - d_visita + gamma + delta * sin_publico
log μ = c + a_visita - d_local
Restricciones: sum(a) = 0 y sum(d) = 0. Defensa positiva = defiende mejor.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln

RHO_BOUNDS = (-0.2, 0.2)


@dataclass(frozen=True)
class DixonColesParams:
    c: float
    attack: np.ndarray
    defense: np.ndarray
    gamma: float
    delta: float
    rho: float
    converged: bool
    log_likelihood: float


def fit(
    home_idx,
    away_idx,
    home_goals,
    away_goals,
    sin_publico,
    n_teams,
    weights=None,
    fix_rho=None,
    ridge=0.0,
    attack_target=None,
    defense_target=None,
) -> DixonColesParams:
    """`ridge` (kappa) suma kappa/2 * sum((parámetro - objetivo)**2) a la pérdida."""
    home = np.asarray(home_idx, dtype=int)
    away = np.asarray(away_idx, dtype=int)
    x = np.asarray(home_goals, dtype=float)
    y = np.asarray(away_goals, dtype=float)
    s = np.asarray(sin_publico, dtype=float)
    w = np.ones_like(x) if weights is None else np.asarray(weights, dtype=float)

    _validate(home, away, x, y, s, w, n_teams)

    target_a = np.zeros(n_teams) if attack_target is None else np.asarray(attack_target, float)
    target_d = np.zeros(n_teams) if defense_target is None else np.asarray(defense_target, float)
    if ridge < 0 or target_a.shape != (n_teams,) or target_d.shape != (n_teams,):
        raise ValueError("ridge u objetivos inválidos")

    used = w > 0
    fit_delta = bool(np.any(s[used] == 1))
    if fit_delta and np.all(s[used] == 1):
        raise ValueError("Todos los partidos son sin público: gamma y delta no se separan")

    # Casillas de la corrección tau (marcador = local, visitante)
    m00 = (x == 0) & (y == 0)
    m01 = (x == 0) & (y == 1)
    m10 = (x == 1) & (y == 0)
    m11 = (x == 1) & (y == 1)

    k = n_teams - 1
    constant = np.sum(w * (gammaln(x + 1) + gammaln(y + 1)))
    scale = w.sum()

    def unpack(theta):
        c = theta[0]
        attack = np.append(theta[1 : 1 + k], -theta[1 : 1 + k].sum())
        defense = np.append(theta[1 + k : 1 + 2 * k], -theta[1 + k : 1 + 2 * k].sum())
        pos = 1 + 2 * k
        gamma = theta[pos]
        pos += 1
        delta = 0.0
        if fit_delta:
            delta = theta[pos]
            pos += 1
        rho = theta[pos] if fix_rho is None else fix_rho
        return c, attack, defense, gamma, delta, rho

    def objective(theta):
        c, attack, defense, gamma, delta, rho = unpack(theta)
        log_lam = c + attack[home] - defense[away] + gamma + delta * s
        log_mu = c + attack[away] - defense[home]
        lam, mu = np.exp(log_lam), np.exp(log_mu)

        tau = np.ones_like(lam)
        tau[m00] = 1 - lam[m00] * mu[m00] * rho
        tau[m01] = 1 + lam[m01] * rho
        tau[m10] = 1 + mu[m10] * rho
        tau[m11] = 1 - rho
        if np.any(tau <= 0):
            return 1e10, np.zeros_like(theta)

        ll = np.sum(w * (x * log_lam - lam + y * log_mu - mu + np.log(tau)))

        # Derivadas respecto de log λ, log μ y rho
        g_lam = x - lam
        g_mu = y - mu
        g_rho = np.zeros_like(lam)

        d00 = -lam[m00] * mu[m00] * rho / tau[m00]
        g_lam[m00] += d00
        g_mu[m00] += d00
        g_lam[m01] += lam[m01] * rho / tau[m01]
        g_mu[m10] += mu[m10] * rho / tau[m10]
        g_rho[m00] = -lam[m00] * mu[m00] / tau[m00]
        g_rho[m01] = lam[m01] / tau[m01]
        g_rho[m10] = mu[m10] / tau[m10]
        g_rho[m11] = -1 / tau[m11]

        g_lam *= w
        g_mu *= w

        g_attack = np.bincount(home, g_lam, n_teams) + np.bincount(away, g_mu, n_teams)
        g_defense = -np.bincount(away, g_lam, n_teams) - np.bincount(home, g_mu, n_teams)

        diff_a, diff_d = attack - target_a, defense - target_d
        penalty = 0.5 * ridge * (diff_a @ diff_a + diff_d @ diff_d)
        g_attack -= ridge * diff_a
        g_defense -= ridge * diff_d

        grad = [
            [g_lam.sum() + g_mu.sum()],
            g_attack[:-1] - g_attack[-1],
            g_defense[:-1] - g_defense[-1],
            [g_lam.sum()],
        ]
        if fit_delta:
            grad.append([np.sum(g_lam * s)])
        if fix_rho is None:
            grad.append([np.sum(w * g_rho)])

        return -(ll - constant - penalty) / scale, -np.concatenate(grad) / scale

    theta0 = [0.0] * (1 + 2 * k) + [0.2]
    theta0[0] = np.log(max(np.average(np.concatenate([x, y]), weights=np.tile(w, 2)), 0.1))
    bounds = [(-3.0, 3.0)] * len(theta0)
    if fit_delta:
        theta0.append(0.0)
        bounds.append((-1.0, 1.0))
    if fix_rho is None:
        theta0.append(0.0)
        bounds.append(RHO_BOUNDS)

    result = minimize(
        objective,
        np.array(theta0),
        jac=True,
        method="L-BFGS-B",
        bounds=bounds,
        options={"maxiter": 2000, "ftol": 1e-12, "gtol": 1e-7},
    )
    if not result.success:
        raise RuntimeError(f"Dixon-Coles no convergió: {result.message}")

    c, attack, defense, gamma, delta, rho = unpack(result.x)
    diff_a, diff_d = attack - target_a, defense - target_d
    penalty = 0.5 * ridge * (diff_a @ diff_a + diff_d @ diff_d)
    return DixonColesParams(
        c=float(c),
        attack=attack,
        defense=defense,
        gamma=float(gamma),
        delta=float(delta),
        rho=float(rho),
        converged=True,
        log_likelihood=float(-result.fun * scale + penalty),
    )


def _validate(home, away, x, y, s, w, n_teams):
    if len({len(v) for v in (home, away, x, y, s, w)}) != 1 or len(x) == 0:
        raise ValueError("Los arrays deben tener el mismo largo y no estar vacíos")
    if np.any(home == away):
        raise ValueError("Hay partidos de un equipo contra sí mismo")
    idx = np.concatenate([home, away])
    if idx.min() < 0 or idx.max() >= n_teams:
        raise ValueError("Índice de equipo fuera de rango")
    goals = np.concatenate([x, y])
    if not np.all(np.isfinite(goals)) or np.any(goals < 0) or np.any(goals % 1 != 0):
        raise ValueError("Los goles deben ser enteros no negativos")
    if not np.all(np.isin(s, [0, 1])):
        raise ValueError("sin_publico debe ser 0 o 1")
    if not np.all(np.isfinite(w)) or np.any(w < 0):
        raise ValueError("Los pesos deben ser finitos y no negativos")
    if np.any(np.bincount(idx, np.tile(w, 2), n_teams) == 0):
        raise ValueError("Hay equipos sin partidos con peso positivo")
