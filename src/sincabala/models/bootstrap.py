"""Bootstrap por fecha y regla de calibración (D-028, D-030).

Se remuestrean FECHAS enteras: los partidos de un mismo día comparten ajuste.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

N_BOOT = 10_000
SEED = 2026
MAX_BIAS = 0.02  # D-030
CLASSES = ("local", "empate", "visitante")


def date_bootstrap(values, dates, n_boot: int = N_BOOT, seed: int = SEED):
    """Media por partido de `values` (n,) o (n, k) con IC 95% por percentiles.

    Para comparar dos modelos, `values` es la diferencia partido a partido.
    Devuelve (media, límite inferior, límite superior), cada uno de largo k.
    """
    v = np.asarray(values, dtype=float)
    if v.ndim == 1:
        v = v[:, None]
    if len(v) != len(dates) or not np.isfinite(v).all():
        raise ValueError("values y dates deben tener el mismo largo, sin NaN")

    codes, uniques = pd.factorize(np.asarray(dates))
    n_dates = len(uniques)
    sums = np.zeros((n_dates, v.shape[1]))
    np.add.at(sums, codes, v)
    counts = np.bincount(codes, minlength=n_dates)

    idx = np.random.default_rng(seed).integers(0, n_dates, size=(n_boot, n_dates))
    n = counts[idx].sum(axis=1)
    boot = np.stack([sums[:, j][idx].sum(axis=1) / n for j in range(v.shape[1])], axis=1)
    low, high = np.percentile(boot, [2.5, 97.5], axis=0)
    return v.mean(axis=0), low, high


def calibration_bias(probs, outcomes, dates, **kwargs) -> pd.DataFrame:
    """D-030: d = prob. media − frecuencia observada, por clase.

    Hay sesgo si el IC 95% excluye el 0 Y |d| > MAX_BIAS.
    """
    p = np.asarray(probs, dtype=float)
    observed = np.eye(3)[np.asarray(outcomes, dtype=int)]
    d, low, high = date_bootstrap(p - observed, dates, **kwargs)
    return pd.DataFrame(
        {
            "clase": CLASSES,
            "predicha": p.mean(axis=0),
            "observada": observed.mean(axis=0),
            "d": d,
            "ic_bajo": low,
            "ic_alto": high,
            "sesgo": ((low > 0) | (high < 0)) & (np.abs(d) > MAX_BIAS),
        }
    )
