import numpy as np
import pytest

from sincabala.models.bootstrap import calibration_bias, date_bootstrap


def test_diferencia_constante_da_intervalo_degenerado():
    mean, low, high = date_bootstrap(np.full(9, -0.01), np.repeat([1, 2, 3], 3), n_boot=500)
    np.testing.assert_allclose([mean, low, high], -0.01)


def test_remuestrea_fechas_enteras():
    # Con una sola fecha, todos los remuestreos son la muestra completa
    values = np.array([0.0, 1.0, 2.0, 3.0])
    mean, low, high = date_bootstrap(values, np.zeros(4), n_boot=200)
    np.testing.assert_allclose([mean, low, high], 1.5)


def test_rechaza_nan():
    with pytest.raises(ValueError):
        date_bootstrap([0.1, np.nan], [1, 2])


def test_regla_de_calibracion():
    dates = np.arange(3000)
    outcomes = dates % 3  # frecuencia observada: 1/3 cada clase
    ok = calibration_bias(np.full((3000, 3), 1 / 3), outcomes, dates, n_boot=1000)
    assert not ok.sesgo.any()

    biased = calibration_bias(np.tile([0.5, 0.25, 0.25], (3000, 1)), outcomes, dates, n_boot=1000)
    assert biased.sesgo.tolist() == [True, True, True]
    np.testing.assert_allclose(biased.d, [0.5 - 1 / 3, 0.25 - 1 / 3, 0.25 - 1 / 3])
