"""Tests del cálculo de ETo (gardenpy.eto).

Los valores de referencia corresponden a los ejemplos resueltos de la FAO-56:

- Example 18 (diario, Uccle/Bruselas, 50.80N, 100 m, J=187): ETo = 3.88 mm/dia.
- Example 19 (horario, N'Diaye/Senegal, 16.22N, 8 m, J=274): ETo = 0.00 y 0.63 mm/h.
- Validación cruzada del Penman-Monteith diario con pyet: 3.9298 mm/dia.
"""

import pytest

from gardenpy_meteocat.eto import (
    Evapotranspiration,
    actual_vapor_pressure,
    distribute_daily_eto_hourly,
    estimated_solar_radiation,
    hargreaves_samani,
    penman_monteith_daily,
    penman_monteith_hourly,
    psychrometric_constant,
    saturation_vapor_pressure,
    slope_vapor_pressure_curve,
    wind_height_adjustment,
)
from gardenpy_meteocat.solar import extraterrestrial_radiation

# Datos del ejemplo 19 de la FAO-56 (horario)
LAT19, ELEV19, JDAY19 = 16.22, 8.0, 274
# Longitud equivalente a Lz=15, Lm=16.25 del ejemplo usando Lz=0 (UTC)
LON19 = 1.25


def test_saturation_vapor_pressure_example_19():
    # FAO-56 Example 19: e°(28) = 3.780 kPa, e°(38) = 6.625 kPa
    assert saturation_vapor_pressure(28) == pytest.approx(3.780, abs=0.005)
    assert saturation_vapor_pressure(38) == pytest.approx(6.625, abs=0.005)


def test_slope_vapor_pressure_curve_example_19():
    # FAO-56 Example 19: D = 0.220 (28C) y 0.358 (38C)
    assert slope_vapor_pressure_curve(28) == pytest.approx(0.220, abs=0.005)
    assert slope_vapor_pressure_curve(38) == pytest.approx(0.358, abs=0.005)


def test_psychrometric_constant_example_19():
    # FAO-56 Example 19 (elev 8 m): gamma = 0.0673 kPa/C
    assert psychrometric_constant(8.0) == pytest.approx(0.0673, abs=0.001)
    # FAO-56 Example 17 (elev 2 m): gamma = 0.0674
    assert psychrometric_constant(2.0) == pytest.approx(0.0674, abs=0.001)


def test_actual_vapor_pressure_example_18():
    # FAO-56 Example 18: ea = [1.431*0.84 + 2.564*0.63]/2 = 1.409 kPa
    assert actual_vapor_pressure(21.5, 12.3, 84, 63) == pytest.approx(1.409, abs=0.005)


def test_wind_height_adjustment_example_18():
    # FAO-56 Example 18: uz=2.78 m/s a 10 m -> u2 = 2.078 m/s
    assert wind_height_adjustment(2.78, 10.0) == pytest.approx(2.078, abs=0.005)


def test_penman_monteith_daily_fao_example_18():
    # FAO-56 Example 18 (Uccle, Brussels): ETo = 3.88 mm/dia
    eto = penman_monteith_daily(21.5, 12.3, 84, 63, 2.078, 22.07, 50.8, 187, elevation=100.0)
    assert eto == pytest.approx(3.88, abs=0.02)


def test_penman_monteith_daily_pyet_crosscheck():
    # Validación cruzada con pyet pm_fao56 (FAO-56 Example 19 inputs diarios)
    eto = penman_monteith_daily(25.1, 19.1, 84, 63, 2.0, 22.07, 50.8, 246, elevation=100.0)
    assert eto == pytest.approx(3.9298, abs=0.001)


def test_penman_monteith_hourly_fao_example_19():
    # FAO-56 Example 19: 14-15h, Rs = 2.450 MJ/m2/h = 680.6 W/m2
    rs_w = 2.450 * 1e6 / 3600.0
    eto = penman_monteith_hourly(38, 52, 3.3, rs_w, LAT19, JDAY19, 14, LON19, elevation=ELEV19)
    assert eto == pytest.approx(0.63, abs=0.01)


def test_penman_monteith_hourly_night_fao_example_19():
    # FAO-56 Example 19: 02-03h (noche, Rs=0) -> ETo = 0.00 mm/h
    eto = penman_monteith_hourly(28, 90, 1.9, 0.0, LAT19, JDAY19, 2, LON19, elevation=ELEV19)
    assert eto == pytest.approx(0.00, abs=1e-6)


def test_hargreaves_samani():
    # Ejemplo de referencia habitual (lat 50.8, J=246, Tmax 25.1, Tmin 19.1)
    assert hargreaves_samani(25.1, 19.1, 50.8, 246) == pytest.approx(6.49, abs=0.01)


def test_estimated_solar_radiation():
    rs = estimated_solar_radiation(25.1, 19.1, 50.8, 246)
    assert rs == pytest.approx(11.31, abs=0.02)
    # Debe ser una fracción de Ra (krs=0.16, 0 < rs < Ra)
    assert 0 < rs < extraterrestrial_radiation(50.8, 246)


def test_distribute_daily_eto_hourly_conserves_total():
    from gardenpy_meteocat.solar import day_length_seconds

    eto_daily = 5.0
    weights = distribute_daily_eto_hourly(eto_daily, 41.38197, 342, 1.93564)
    total = sum(weights.values())
    assert total == pytest.approx(eto_daily, abs=0.01)
    # De noche debe ser cero
    night = [v for h, v in weights.items() if h < 7 or h > 17]
    assert all(v == 0.0 for v in night)
    assert day_length_seconds(41.38197, 342) > 0


def test_distribute_daily_eto_hourly_zero():
    weights = distribute_daily_eto_hourly(0.0, 41.38197, 342, 1.93564)
    assert all(v == 0.0 for v in weights.values())


def test_distribute_daily_eto_hourly_polar_night():
    # En el polo norte en invierno (J=350) no hay horas de sol: todo cero
    weights = distribute_daily_eto_hourly(4.0, 75.0, 350, 0.0)
    assert sum(weights.values()) == 0.0


def test_hourly_fallback_assigns_per_hour_timestamps():
    # Sin datos horarios de viento/humedad/radiacion se usa el camino de
    # distribucion diaria: cada lectura debe llevar el timestamp de su hora.
    station = [
        {
            "codi": "D3",
            "variables": [
                {
                    "codi": 32,
                    "lectures": [
                        {"data": "2024-12-07T00:00Z", "valor": 12.0, "baseHoraria": "SH"},
                        {"data": "2024-12-07T12:00Z", "valor": 18.0, "baseHoraria": "SH"},
                    ],
                }
            ],
        }
    ]
    result = Evapotranspiration(41.38197, 1.93564, 252).hourly(station)
    assert result["lectures"]
    for hour, lecture in enumerate(result["lectures"]):
        assert lecture["data"] == f"2024-12-07T{hour:02d}:00Z", lecture["data"]
    assert result["eto_daily_mm"] >= 0
