"""Tests de la geometría solar y radiación (gardenpy.solar).

Los valores de referencia provienen de los ejemplos resueltos de la FAO-56
(Chapters 3 y 4) y de validación cruzada con la librería independiente pyet
(https://pyet.readthedocs.io). pyet no es necesaria para ejecutar estos tests.
"""

import datetime
import math

import pytest

from gardenpy_meteocat.solar import (
    clear_sky_radiation,
    daylight_hours,
    day_of_year,
    extraterrestrial_radiation,
    hourly_extraterrestrial_radiation,
    inverse_relative_distance,
    seasonal_correction,
    solar_declination,
    solar_time_angle,
    sunset_hour_angle,
)


def test_day_of_year():
    assert day_of_year(datetime.date(2024, 12, 7)) == 342
    assert day_of_year(datetime.date(2019, 9, 3)) == 246
    assert day_of_year(datetime.datetime(2020, 9, 3, 12, 0)) == 247
    assert day_of_year(datetime.date(2024, 1, 1)) == 1


def test_solar_declination_example_19():
    # FAO-56 Example 19: J=274 -> delta = -0.0753 rad
    assert solar_declination(274) == pytest.approx(-0.0753, abs=1e-3)


def test_inverse_relative_distance_example_19():
    # FAO-56 Example 19: J=274 -> dr = 1.0001
    assert inverse_relative_distance(274) == pytest.approx(1.0001, abs=1e-3)


def test_seasonal_correction_example_19():
    # FAO-56 Example 19: J=274 -> Sc = 0.1889 hours
    assert seasonal_correction(274) == pytest.approx(0.1889, abs=1e-3)


def test_sunset_hour_angle():
    # ws = N * pi / 24 (por definición de daylight_hours)
    ws = sunset_hour_angle(50.8, 246)
    assert ws == pytest.approx(daylight_hours(50.8, 246) * math.pi / 24, rel=1e-9)
    # En el ecuador ws = pi/2
    assert sunset_hour_angle(0.0, 172) == pytest.approx(math.pi / 2, abs=1e-6)


def test_daylight_hours_reference():
    # FAO-56 Example 8: 50.8N, J=246 -> N = 13.13 h
    assert daylight_hours(50.8, 246) == pytest.approx(13.13, abs=0.01)
    # FAO-56 Example 9: 50.8N, J=187 -> N = 16.1 h
    assert daylight_hours(50.8, 187) == pytest.approx(16.1, abs=0.05)
    # Validación cruzada pyet (estación D3, 2024-12-07, J=342)
    assert daylight_hours(41.38197, 342) == pytest.approx(9.0876, abs=1e-3)
    assert daylight_hours(41.38197, 172) == pytest.approx(14.9934, abs=1e-3)


def test_extraterrestrial_radiation_reference():
    # FAO-56 Example 8: 50.8N, J=246 -> Ra = 28.86 MJ/m2/dia
    assert extraterrestrial_radiation(50.8, 246) == pytest.approx(28.8593, abs=0.01)
    # FAO-56 Example 18: 50.8N, J=187 -> Ra = 41.09
    assert extraterrestrial_radiation(50.8, 187) == pytest.approx(41.09, abs=0.01)
    # Validación cruzada pyet
    assert extraterrestrial_radiation(41.38197, 342) == pytest.approx(13.0004, abs=1e-3)
    assert extraterrestrial_radiation(41.38197, 172) == pytest.approx(41.9023, abs=1e-3)


def test_clear_sky_radiation_reference():
    # FAO-56 Example 18: Rso = (0.75 + 2*100/100000) * 41.09 = 30.90
    assert clear_sky_radiation(50.8, 187, 100) == pytest.approx(30.90, abs=0.01)
    # FAO-56 Example 19: elev 8 -> Rso = 2.658 MJ/m2/h a partir de Ra=3.543
    rso_h = (0.75 + 2e-5 * 8) * hourly_extraterrestrial_radiation(16.22, 274, 14, 1.25)
    assert rso_h == pytest.approx(2.658, abs=1e-3)


def test_solar_time_angle_example_19():
    # FAO-56 Example 19, 14-15h: t=14.5, Lz=15, Lm=16.25 -> w = 0.682 rad
    # Con Lz=0 (UTC) equivale a pasar lon = +1.25 grados
    w = solar_time_angle(274, 14.5, 1.25)
    assert w == pytest.approx(0.682, abs=1e-3)


def test_hourly_extraterrestrial_radiation_example_19():
    # FAO-56 Example 19, 14-15h: Ra = 3.543 MJ/m2/h
    ra = hourly_extraterrestrial_radiation(16.22, 274, 14, 1.25)
    assert ra == pytest.approx(3.543, abs=1e-3)
    # 02-03h: noche, Ra <= 0
    ra_night = hourly_extraterrestrial_radiation(16.22, 274, 2, 1.25)
    assert ra_night <= 0


def test_day_length_seconds():
    from gardenpy_meteocat.solar import day_length_seconds

    assert day_length_seconds(50.8, 246) == pytest.approx(13.1303 * 3600, abs=1)
