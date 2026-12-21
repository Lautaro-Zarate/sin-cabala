import pytest

from sincabala.db.session import engine
from sincabala.models.data import load_finished_matches
from sincabala.models.elo import _prepare, _simulate, fit_elo
from sincabala.models.metrics import log_loss_1x2

TRAIN = ["2016/17", "2017/18", "2018/19"]


@pytest.fixture(scope="module")
def elo_train():
    try:
        df = load_finished_matches(engine, league="EPL")
    except Exception as exc:  # sin base disponible
        pytest.skip(f"sin base de datos: {exc}")
    fit = fit_elo(df, TRAIN, burn_in_seasons=1)
    d, days, tbs = _prepare(df[df.season.isin(TRAIN)])
    scored = ~d.season.eq("2016/17").to_numpy()
    probs = _simulate(d, days, tbs, fit.params)[0]
    return fit, probs[scored], d.outcome.to_numpy()[scored]


def test_metrics_log_loss_matches_elo_internal(elo_train):
    """metrics.py y el _mean_log_loss del ajuste deben dar lo mismo."""
    fit, probs, y = elo_train
    assert log_loss_1x2(probs, y) == pytest.approx(fit.log_loss, abs=1e-9)
    assert len(y) == fit.n_scored
