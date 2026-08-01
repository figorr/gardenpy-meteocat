"""Tests del parser y de la clase Evapotranspiration (gardenpy).

Incluye una validación end-to-end con datos reales de la estación D3
(Vallirana) si está disponible el fichero de datos en disco.
"""

import datetime
import json
import os

import pytest

from gardenpy_meteocat import Evapotranspiration
from gardenpy_meteocat.parser import (
    DailyInputs,
    _pick_series,
    _solar_radiation_daily,
    daily_inputs,
    hourly_mean,
    hourly_series,
    parse_station_data,
    reference_date,
)
from gardenpy_meteocat.solar import day_of_year


STATION_INFO = {"latitud": 41.38197, "longitud": 1.93564, "altitud": 252}


def _reading(ts, value):
    return {"data": ts.strftime("%Y-%m-%dT%H:%MZ"), "valor": value}


def _block(code, lectures):
    return {"codi": str(code), "variables": [{"codi": code, "lectures": lectures}]}


def test_parse_station_data_list():
    raw = [
        _block(
            32,
            [_reading(datetime.datetime(2024, 12, 7, 0, 0), 10.0)],
        )
    ]
    parsed = parse_station_data(raw)
    assert 32 in parsed
    assert parsed[32][0] == (
        datetime.datetime(2024, 12, 7, 0, 0, tzinfo=datetime.timezone.utc),
        10.0,
    )


def test_parse_station_data_wrapper():
    raw = {
        "actualitzat": {"dataUpdate": "2024-12-07T12:00:00+01:00"},
        "data": [
            _block(
                32,
                [_reading(datetime.datetime(2024, 12, 7, 0, 0), 10.0)],
            )
        ],
    }
    parsed = parse_station_data(raw)
    assert 32 in parsed
    assert parsed[32][0][1] == 10.0


def test_parse_station_data_single_block():
    parsed = parse_station_data(
        _block(32, [_reading(datetime.datetime(2024, 12, 7, 0, 0), 5.0)])
    )
    assert parsed[32][0][1] == 5.0


def test_parse_station_data_ignores_invalid():
    raw = [_block(32, [{"data": "invalid", "valor": "x"}])]
    parsed = parse_station_data(raw)
    assert parsed.get(32) == []


def test_hourly_series():
    series = [
        (datetime.datetime(2024, 12, 7, 0, 0), 10.0),
        (datetime.datetime(2024, 12, 7, 0, 30), 14.0),
        (datetime.datetime(2024, 12, 7, 1, 0), 12.0),
    ]
    hourly = hourly_series(series)
    assert hourly[0] == (datetime.datetime(2024, 12, 7, 0, 0), 12.0)
    assert hourly[1] == (datetime.datetime(2024, 12, 7, 1, 0), 12.0)


def test_hourly_mean_picks_first_available():
    parsed = {
        32: [(datetime.datetime(2024, 12, 7, 0, 0), 8.0)],
        40: [(datetime.datetime(2024, 12, 7, 0, 0), 9.0)],
    }
    assert hourly_mean(parsed, (40, 32))[0][1] == 9.0


def test_solar_radiation_daily_integration():
    # 48 lecturas de 500 W/m2 cada 30 min -> 43.2 MJ/m2/dia
    series = [
        (datetime.datetime(2024, 12, 7, 0, 0) + datetime.timedelta(minutes=30 * i), 500.0)
        for i in range(48)
    ]
    assert _solar_radiation_daily(series) == pytest.approx(43.2, abs=0.1)


def test_wind_height_adjustment_in_daily_inputs():
    # u10 = 2.78 -> u2 = 2.08 (FAO-56 Example 18)
    parsed = {30: [(datetime.datetime(2024, 12, 7, h), 2.78) for h in range(24)]}
    assert daily_inputs(parsed).u2 == pytest.approx(2.078, abs=0.01)


def test_daily_inputs_full():
    parsed = {
        40: [(datetime.datetime(2024, 12, 7, h), 20.0) for h in range(24)],
        42: [(datetime.datetime(2024, 12, 7, h), 10.0) for h in range(24)],
        3: [(datetime.datetime(2024, 12, 7, h), 90.0) for h in range(24)],
        44: [(datetime.datetime(2024, 12, 7, h), 40.0) for h in range(24)],
        30: [(datetime.datetime(2024, 12, 7, h), 3.0) for h in range(24)],
        36: [
            (
                datetime.datetime(2024, 12, 7, 0, 0) + datetime.timedelta(minutes=30 * i),
                200.0,
            )
            for i in range(48)
        ],
    }
    inputs = daily_inputs(parsed)
    assert isinstance(inputs, DailyInputs)
    assert inputs.tmax == 20.0
    assert inputs.tmin == 10.0
    # Sin variable de humedad media (33), se promedian RHmax y RHmin
    assert inputs.rh_mean == 65.0
    assert inputs.u2 is not None
    assert inputs.rs == pytest.approx(17.28, abs=0.1)
    assert inputs.rs_measured is True
    assert inputs.complete is True


def test_daily_inputs_missing_radiation():
    parsed = {
        40: [(datetime.datetime(2024, 12, 7, h), 20.0) for h in range(24)],
        42: [(datetime.datetime(2024, 12, 7, h), 10.0) for h in range(24)],
        3: [(datetime.datetime(2024, 12, 7, h), 90.0) for h in range(24)],
        44: [(datetime.datetime(2024, 12, 7, h), 40.0) for h in range(24)],
        30: [(datetime.datetime(2024, 12, 7, h), 3.0) for h in range(24)],
    }
    inputs = daily_inputs(parsed)
    assert inputs.rs is None
    assert inputs.complete_without_radiation is True


def test_reference_date():
    parsed = {32: [(datetime.datetime(2024, 12, 7, 0, 0), 1.0)]}
    assert reference_date(parsed) == datetime.date(2024, 12, 7)
    assert reference_date({}, datetime.date(2024, 1, 1)) == datetime.date(2024, 1, 1)


def _real_station_file():
    path = os.environ.get(
        "METEO_TEST_FILES",
        os.path.join(os.path.dirname(__file__), "files", "station_d3_data.json"),
    )
    if os.path.isfile(path):
        return path
    return None


def test_evapotranspiration_daily_method_selection():
    et = Evapotranspiration(41.38197, 1.93564, 252)
    base = [
        (datetime.datetime(2024, 12, 7, h), 20.0 if h < 12 else 12.0)
        for h in range(24)
    ]
    temp_block = _block(32, [_reading(ts, v) for ts, v in base])
    # Solo temperatura -> Hargreaves-Samani
    res = et.daily([temp_block])
    assert res["method"] == "hargreaves_samani"
    assert res["eto_mm"] > 0

    # Con humedad y viento pero sin radiación -> PM con Rs estimada
    parsed = {
        40: base,
        42: base,
        3: [(ts, 90.0) for ts, _ in base],
        44: [(ts, 40.0) for ts, _ in base],
        30: [(ts, 3.0) for ts, _ in base],
    }
    res = et.daily(_merge_blocks(parsed))
    assert res["method"] == "penman_monteith_radiation_estimate"


def _merge_blocks(parsed):
    return [_block(code, [_reading(ts, v) for ts, v in series]) for code, series in parsed.items()]


def test_evapotranspiration_hourly_format():
    et = Evapotranspiration(41.38197, 1.93564, 252)
    parsed = {
        32: [
            (datetime.datetime(2024, 12, 7, h), 15.0)
            for h in range(24)
        ],
        33: [(datetime.datetime(2024, 12, 7, h), 70.0) for h in range(24)],
        36: [
            (
                datetime.datetime(2024, 12, 7, 0, 0) + datetime.timedelta(minutes=30 * i),
                300.0 if 7 <= i // 2 <= 16 else 0.0,
            )
            for i in range(48)
        ],
        30: [(datetime.datetime(2024, 12, 7, h), 2.0) for h in range(24)],
    }
    result = et.hourly(_merge_blocks(parsed))
    assert result["codi"] == 6006
    assert result["eto_daily_mm"] > 0
    assert result["lectures"]
    for lecture in result["lectures"]:
        assert lecture["baseHoraria"] == "HO"
        assert "valor" in lecture
        assert lecture["data"].endswith("Z")


@pytest.mark.skipif(
    _real_station_file() is None, reason="datos reales de estacion no disponibles"
)
def test_evapotranspiration_real_station_data():
    import json

    with open(_real_station_file(), encoding="utf-8") as fh:
        raw = json.load(fh)

    et = Evapotranspiration(
        STATION_INFO["latitud"], STATION_INFO["longitud"], STATION_INFO["altitud"]
    )
    parsed = parse_station_data(raw)
    # La estacion tiene temperatura, humedad, viento y radiacion
    assert {32, 33, 30, 36} <= set(parsed)

    daily = et.daily(raw)
    assert daily["method"] in {"penman_monteith", "penman_monteith_radiation_estimate"}
    assert daily["eto_mm"] > 0

    hourly = et.hourly(raw)
    assert hourly["codi"] == 6006
    assert hourly["eto_daily_mm"] > 0
    assert hourly["lectures"]
    for lecture in hourly["lectures"]:
        assert lecture["baseHoraria"] == "HO"


def test_day_of_year_reference():
    assert day_of_year(datetime.date(2024, 12, 7)) == 342


def test_pick_series():
    parsed = {32: [], 33: [(datetime.datetime(2024, 12, 7), 1.0)]}
    assert _pick_series(parsed, (32, 33))[0][1] == 1.0
    assert _pick_series(parsed, (40, 42)) is None
