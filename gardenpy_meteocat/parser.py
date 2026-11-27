"""Parseo y agregación de datos de estación de Meteocat (XEMA).

La API de Meteocat devuelve los datos medidos de una estación con este formato:

    [
        {
            "codi": "D3",
            "variables": [
                {
                    "codi": 32,
                    "lectures": [
                        {"data": "2024-12-07T00:00Z", "valor": 12.3, "baseHoraria": "SH"},
                        ...
                    ]
                }
            ]
        }
    ]

Este módulo convierte ese JSON en series temporales por variable y calcula
los agregados diarios necesarios para estimar la evapotranspiración.
"""

import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .const import (
    HUMIDITY_CODES,
    MAX_HUMIDITY_CODES,
    MAX_TEMPERATURE_CODES,
    MIN_HUMIDITY_CODES,
    MIN_TEMPERATURE_CODES,
    TEMPERATURE_CODES,
    VARIABLE_SOLAR_RADIATION,
    WIND_10M_CODES,
    WIND_10M_HEIGHT,
    WIND_2M_CODES,
    WIND_2M_HEIGHT,
)
from .solar import day_of_year


def parse_station_data(raw_data) -> Dict[int, List[Tuple[datetime.datetime, float]]]:
    """Convierte el JSON de la estación en series temporales por variable.

    Returns:
        dict con la variable (código) como clave y una lista de tuplas
        (datetime en UTC, valor) como valor.
    """
    readings = {}
    if isinstance(raw_data, dict) and "data" in raw_data:
        raw_data = raw_data["data"]
    blocks = raw_data if isinstance(raw_data, list) else [raw_data]
    for block in blocks:
        if not isinstance(block, dict):
            continue
        for variable in block.get("variables", []):
            code = variable.get("codi")
            if code is None:
                continue
            series = readings.setdefault(code, [])
            for lecture in variable.get("lectures", []):
                try:
                    timestamp = datetime.datetime.fromisoformat(
                        lecture["data"].replace("Z", "+00:00")
                    )
                    value = float(lecture["valor"])
                except (KeyError, TypeError, ValueError):
                    continue
                series.append((timestamp, value))
    return readings


def _mean(values):
    return sum(values) / len(values) if values else None


def _min(values):
    return min(values) if values else None


def _max(values):
    return max(values) if values else None


def _pick_series(parsed, codes):
    """Devuelve la primera serie disponible entre los códigos dados."""
    for code in codes:
        if code in parsed and parsed[code]:
            return parsed[code]
    return None


def _values(series):
    return [value for _, value in series]


def hourly_series(series) -> List[Tuple[datetime.datetime, float]]:
    """Agrega lecturas (30 min) en medias horarias (UTC).

    Returns:
        Lista de tuplas (datetime de la hora, valor medio).
    """
    buckets = {}
    for timestamp, value in series:
        hour = timestamp.replace(minute=0, second=0, microsecond=0)
        buckets.setdefault(hour, []).append(value)
    return [(hour, _mean(values)) for hour, values in sorted(buckets.items())]


def hourly_mean(parsed, codes):
    """Devuelve la serie horaria media de la primera variable disponible."""
    series = _pick_series(parsed, codes)
    if not series:
        return []
    return hourly_series(series)


def _solar_radiation_daily(series) -> Optional[float]:
    """Integra la irradiancia (W/m2) del día en MJ/m2/día.

    Usa el intervalo entre lecturas consecutivas para estimar la energía.
    """
    if not series:
        return None
    readings = sorted(series)
    energy = 0.0
    for i, (_, value) in enumerate(readings):
        if i + 1 < len(readings):
            dt = (readings[i + 1][0] - readings[i][0]).total_seconds()
        elif i > 0:
            dt = (readings[i][0] - readings[i - 1][0]).total_seconds()
        else:
            dt = 3600.0
        energy += value * dt
    return energy / 1e6


def _wind_at_2m(series, height) -> Optional[float]:
    """Ajusta la velocidad del viento medida a una altura dada a 2 m (FAO-56, Ec. 47)."""
    from .eto import wind_height_adjustment

    mean = _mean(_values(series))
    if mean is None:
        return None
    if height == WIND_2M_HEIGHT:
        return mean
    return wind_height_adjustment(mean, height)


@dataclass
class DailyInputs:
    """Entradas meteorológicas diarias necesarias para estimar ETo."""

    tmax: Optional[float] = None
    tmin: Optional[float] = None
    tmean: Optional[float] = None
    rh_max: Optional[float] = None
    rh_min: Optional[float] = None
    rh_mean: Optional[float] = None
    u2: Optional[float] = None
    rs: Optional[float] = None
    rs_measured: bool = False

    @property
    def complete(self) -> bool:
        """Indica si están disponibles todos los datos para Penman-Monteith."""
        return (
            self.tmax is not None
            and self.tmin is not None
            and self.rh_mean is not None
            and self.u2 is not None
            and self.rs is not None
        )

    @property
    def complete_without_radiation(self) -> bool:
        """Indica si faltan solo los datos de radiación solar."""
        return (
            self.tmax is not None
            and self.tmin is not None
            and self.rh_mean is not None
            and self.u2 is not None
            and self.rs is None
        )


def daily_inputs(parsed) -> DailyInputs:
    """Calcula los agregados diarios a partir de las series parseadas.

    Args:
        parsed (dict): Resultado de :func:`parse_station_data`.

    Returns:
        Un objeto :class:`DailyInputs`.
    """
    inputs = DailyInputs()

    max_temp = _pick_series(parsed, MAX_TEMPERATURE_CODES)
    min_temp = _pick_series(parsed, MIN_TEMPERATURE_CODES)
    temperature = _pick_series(parsed, TEMPERATURE_CODES)

    if max_temp:
        inputs.tmax = _max(_values(max_temp))
    elif temperature:
        inputs.tmax = _max(_values(temperature))

    if min_temp:
        inputs.tmin = _min(_values(min_temp))
    elif temperature:
        inputs.tmin = _min(_values(temperature))

    if temperature:
        inputs.tmean = _mean(_values(temperature))
    elif inputs.tmax is not None and inputs.tmin is not None:
        inputs.tmean = (inputs.tmax + inputs.tmin) / 2.0

    max_rh = _pick_series(parsed, MAX_HUMIDITY_CODES)
    min_rh = _pick_series(parsed, MIN_HUMIDITY_CODES)
    humidity = _pick_series(parsed, HUMIDITY_CODES)

    if max_rh:
        inputs.rh_max = _max(_values(max_rh))
    elif humidity:
        inputs.rh_max = _max(_values(humidity))

    if min_rh:
        inputs.rh_min = _min(_values(min_rh))
    elif humidity:
        inputs.rh_min = _min(_values(humidity))

    if humidity:
        inputs.rh_mean = _mean(_values(humidity))
    elif inputs.rh_max is not None and inputs.rh_min is not None:
        inputs.rh_mean = (inputs.rh_max + inputs.rh_min) / 2.0

    wind_2m = _pick_series(parsed, WIND_2M_CODES)
    if wind_2m:
        inputs.u2 = _wind_at_2m(wind_2m, WIND_2M_HEIGHT)
    else:
        wind_10m = _pick_series(parsed, WIND_10M_CODES)
        if wind_10m:
            inputs.u2 = _wind_at_2m(wind_10m, WIND_10M_HEIGHT)

    solar = parsed.get(VARIABLE_SOLAR_RADIATION)
    if solar:
        inputs.rs = _solar_radiation_daily(solar)
        inputs.rs_measured = inputs.rs is not None

    return inputs


def reference_date(parsed, date=None) -> Optional[datetime.date]:
    """Return the reference date, which is a UTC date when deduced from data."""
    """Determina la fecha de referencia a partir de los datos o de un valor dado."""
    for series in parsed.values():
        for timestamp, _ in series:
            return timestamp.date()
    if date is not None:
        if isinstance(date, datetime.datetime):
            return date.date()
        return date
    return datetime.datetime.now(datetime.timezone.utc).date()
