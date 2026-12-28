"""Backtest walk-forward de Dixon-Coles: cada fecha se predice solo con el pasado (D-006)."""

import numpy as np
import pandas as pd

from sincabala.models.data import sin_publico_flag
from sincabala.models.dixon_coles import fit
from sincabala.models.scores import expected_goals, markets, promoted_prior, score_matrix

# D-027
HALF_LIFE_DAYS = 730
RIDGE = 5.0


def _fit(
    data, ref_date=None, half_life=None, ridge=0.0, promoted=(), prior=(0.0, 0.0), use_delta=True
):
    teams = sorted(set(data.home_team_id) | set(data.away_team_id))
    index = {t: i for i, t in enumerate(teams)}
    weights = None
    if half_life is not None:
        age = (ref_date - data.match_date).dt.days.to_numpy()
        weights = 0.5 ** (age / half_life)
    # Sin ningún partido marcado, fit() no estima delta y lo deja en 0
    flags = sin_publico_flag(data.match_date) if use_delta else np.zeros(len(data), int)
    is_promoted = np.array([t in promoted for t in teams])
    params = fit(
        data.home_team_id.map(index),
        data.away_team_id.map(index),
        data.home_goals,
        data.away_goals,
        flags,
        n_teams=len(teams),
        weights=weights,
        ridge=ridge,
        attack_target=np.where(is_promoted, prior[0], 0.0),
        defense_target=np.where(is_promoted, prior[1], 0.0),
    )
    return params, index


def _season_prior(finished, season_teams, use_delta):
    """Prior de ascendidos, calculado solo con temporadas ya terminadas."""
    params, index = _fit(finished, use_delta=use_delta)
    if finished.season.nunique() > 1:
        return promoted_prior(
            params,
            finished.season,
            finished.home_team_id.map(index),
            finished.away_team_id.map(index),
        )
    # Con una sola temporada previa no hay ascendidos observados: se usan los descendidos
    relegated = [i for team, i in index.items() if team not in season_teams]
    return float(params.attack[relegated].mean()), float(params.defense[relegated].mean())


def walk_forward(
    df, eval_seasons, half_life=HALF_LIFE_DAYS, ridge=RIDGE, use_delta=True
) -> pd.DataFrame:
    """Predice `eval_seasons` reajustando antes de cada día con partidos.

    half_life en días (None = sin decaimiento). La lista de equipos de cada
    temporada se conoce antes de que empiece, así que usarla no es fuga.
    use_delta=False: análisis de sensibilidad sin δ (D-028).
    """
    seasons = sorted(df.season.unique())
    rows = []
    for season in sorted(eval_seasons):
        position = seasons.index(season)
        if position == 0:
            raise ValueError(f"{season} no tiene temporadas previas")
        current = df[df.season == season]
        previous = df[df.season == seasons[position - 1]]
        season_teams = set(current.home_team_id) | set(current.away_team_id)
        promoted = season_teams - (set(previous.home_team_id) | set(previous.away_team_id))
        prior = _season_prior(df[df.season < season], season_teams, use_delta)

        for date, matches in current.groupby("match_date"):
            past = df[df.match_date < date]
            params, index = _fit(past, date, half_life, ridge, promoted, prior, use_delta)
            for m in matches.itertuples():
                lam, mu = expected_goals(
                    params,
                    index.get(m.home_team_id),
                    index.get(m.away_team_id),
                    sin_publico=bool(sin_publico_flag(pd.Series([date]))[0]),
                    prior=prior,
                )
                rows.append(
                    {
                        "match_id": m.match_id,
                        "season": season,
                        "match_date": date,
                        "outcome": m.outcome,
                        "lam": lam,
                        "mu": mu,
                        **markets(score_matrix(lam, mu, params.rho)),
                    }
                )
    return pd.DataFrame(rows)
