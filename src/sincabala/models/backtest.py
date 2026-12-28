"""Backtest walk-forward de Dixon-Coles: cada fecha se predice solo con el pasado (D-006)."""

import numpy as np
import pandas as pd

from sincabala.models.dixon_coles import fit
from sincabala.models.scores import expected_goals, markets, promoted_prior, score_matrix

# D-023
SIN_PUBLICO_DESDE, SIN_PUBLICO_HASTA = "2020-06-17", "2021-05-23"


# D-027
HALF_LIFE_DAYS = 730
RIDGE = 5.0


def sin_publico_flag(dates: pd.Series) -> np.ndarray:
    return dates.between(SIN_PUBLICO_DESDE, SIN_PUBLICO_HASTA).to_numpy().astype(int)


def _fit(data, ref_date=None, half_life=None, ridge=0.0, promoted=(), prior=(0.0, 0.0)):
    teams = sorted(set(data.home_team_id) | set(data.away_team_id))
    index = {t: i for i, t in enumerate(teams)}
    weights = None
    if half_life is not None:
        age = (ref_date - data.match_date).dt.days.to_numpy()
        weights = 0.5 ** (age / half_life)
    is_promoted = np.array([t in promoted for t in teams])
    params = fit(
        data.home_team_id.map(index),
        data.away_team_id.map(index),
        data.home_goals,
        data.away_goals,
        sin_publico_flag(data.match_date),
        n_teams=len(teams),
        weights=weights,
        ridge=ridge,
        attack_target=np.where(is_promoted, prior[0], 0.0),
        defense_target=np.where(is_promoted, prior[1], 0.0),
    )
    return params, index


def _season_prior(finished, season_teams):
    """Prior de ascendidos, calculado solo con temporadas ya terminadas."""
    params, index = _fit(finished)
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


def walk_forward(df, eval_seasons, half_life=HALF_LIFE_DAYS, ridge=RIDGE) -> pd.DataFrame:
    """Predice `eval_seasons` reajustando antes de cada día con partidos.

    half_life en días (None = sin decaimiento). La lista de equipos de cada
    temporada se conoce antes de que empiece, así que usarla no es fuga.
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
        prior = _season_prior(df[df.season < season], season_teams)

        for date, matches in current.groupby("match_date"):
            past = df[df.match_date < date]
            params, index = _fit(past, date, half_life, ridge, promoted, prior)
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
