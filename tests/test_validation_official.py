"""Validación contra los datos oficiales de la API de Meteocat.

Usa los ficheros ``tests/files/station_d3_data.json`` y ``tests/files/eto_D3.json``
(estación D3, Vallirana, 2026-07-31). La API oficial de la variable 6006 es la
referencia: el cálculo local con gardenpy debe aproximarla estrechamente.

Estos ficheros fueron descargados directamente de
``https://api.meteo.cat/xema/v1/variables/cmv/6006/2026/07/31?codiEstacio=D3``.
"""

import json
import os

import pytest

from gardenpy_meteocat import Evapotranspiration
from gardenpy_meteocat.parser import parse_station_data


TESTS_FILES = os.path.join(os.path.dirname(__file__), "files")
STATION_FILE = os.path.join(TESTS_FILES, "station_d3_data.json")
OFFICIAL_ETO_FILE = os.path.join(TESTS_FILES, "eto_D3.json")

STATION_INFO = {"latitud": 41.38197, "longitud": 1.93564, "altitud": 252}


@pytest.mark.skipif(
    not (os.path.isfile(STATION_FILE) and os.path.isfile(OFFICIAL_ETO_FILE)),
    reason="datos oficiales de la API no disponibles",
)
def test_hourly_eto_matches_official_api():
    with open(STATION_FILE, encoding="utf-8") as fh:
        raw = json.load(fh)
    with open(OFFICIAL_ETO_FILE, encoding="utf-8") as fh:
        official = json.load(fh)

    parsed = parse_station_data(raw)
    assert {32, 33, 30, 36} <= set(parsed)

    et = Evapotranspiration(
        STATION_INFO["latitud"], STATION_INFO["longitud"], STATION_INFO["altitud"]
    )
    result = et.hourly(raw)
    mine = {lecture["data"][11:16]: lecture["valor"] for lecture in result["lectures"]}
    theirs = {lecture["data"][11:16]: lecture["valor"] for lecture in official["lectures"]}

    common = sorted(set(mine) & set(theirs))
    assert common, "no hay horas en común con la API oficial"

    # Comparación hora a hora con una tolerancia amplia (0.1 mm/h)
    for hour in common:
        assert mine[hour] == pytest.approx(theirs[hour], abs=0.1), (
            f"diferencia en hora {hour}: local={mine[hour]} oficial={theirs[hour]}"
        )

    # El acumulado de las horas comunes debe coincidir estrechamente
    total_mine = sum(mine[hour] for hour in common)
    total_theirs = sum(theirs[hour] for hour in common)
    assert total_mine == pytest.approx(total_theirs, abs=0.3)
