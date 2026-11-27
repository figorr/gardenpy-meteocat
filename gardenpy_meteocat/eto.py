"""Cálculo de evapotranspiración de referencia (ETo) según FAO-56.

Métodos implementados:

- FAO-56 Penman-Monteith (diario y horario), el estándar de la FAO y el
  método de referencia usado por Meteocat para su variable 6006.
- Hargreaves-Samani, como método simplificado cuando faltan datos de
  humedad, viento o radiación.
"""

from math import exp, log, pi, sin, sqrt

from .const import (
    ALBEDO,
    SIGMA,
    HUMIDITY_CODES,
    TEMPERATURE_CODES,
    WIND_10M_CODES,
    WIND_10M_HEIGHT,
    WIND_2M_CODES,
    WIND_2M_HEIGHT,
)
from .solar import (
    clear_sky_radiation,
    daylight_hours,
    day_of_year,
    extraterrestrial_radiation,
    hourly_extraterrestrial_radiation,
    solar_time_angle,
    sunset_hour_angle,
)
from .parser import (
    _pick_series,
    daily_inputs,
    hourly_mean,
    hourly_series,
    parse_station_data,
    reference_date,
)


def saturation_vapor_pressure(t):
    """Presión de vapor de saturación es en kPa (FAO-56, Ec. 11)."""
    return 0.6108 * exp((17.27 * t) / (t + 237.3))


def slope_vapor_pressure_curve(t):
    """Pendiente de la curva de presión de vapor Δ en kPa/°C (FAO-56, Ec. 13)."""
    es = saturation_vapor_pressure(t)
    return 4098.0 * es / (t + 237.3) ** 2


def actual_vapor_pressure(tmax, tmin, rh_max, rh_min):
    """Presión de vapor real ea en kPa (FAO-56, Ec. 17)."""
    return (
        saturation_vapor_pressure(tmin) * rh_max / 100.0
        + saturation_vapor_pressure(tmax) * rh_min / 100.0
    ) / 2.0


def psychrometric_constant(elevation):
    """Constante psicrométrica γ en kPa/°C (FAO-56, Ec. 8)."""
    p = 101.3 * ((293.0 - 0.0065 * elevation) / 293.0) ** 5.26
    return 0.665e-3 * p


def wind_height_adjustment(u_z, height):
    """Ajusta la velocidad del viento medida a una altura a 2 m (FAO-56, Ec. 47).

    Args:
        u_z (float): Velocidad del viento medida (m/s).
        height (float): Altura de medición (m).
    """
    return u_z * 4.87 / log(67.8 * height - 5.42)


def penman_monteith_daily(
    tmax,
    tmin,
    rh_max,
    rh_min,
    u2,
    rs,
    latitude,
    jday,
    elevation=0.0,
    tmean=None,
):
    """Evapotranspiración de referencia diaria ETo en mm/día (FAO-56, Ec. 6)."""
    tmean = tmean if tmean is not None else (tmax + tmin) / 2.0
    es = (saturation_vapor_pressure(tmax) + saturation_vapor_pressure(tmin)) / 2.0
    ea = actual_vapor_pressure(tmax, tmin, rh_max, rh_min)
    delta = slope_vapor_pressure_curve(tmean)
    gamma = psychrometric_constant(elevation)

    rso = clear_sky_radiation(latitude, jday, elevation)
    rs_ratio = min(rs / rso, 1.0) if rso > 0 else 1.0
    rns = (1.0 - ALBEDO) * rs

    tmax_k = tmax + 273.16
    tmin_k = tmin + 273.16
    rnl = (
        SIGMA
        * (tmax_k ** 4 + tmin_k ** 4)
        / 2.0
        * (0.34 - 0.14 * sqrt(ea))
        * (1.35 * rs_ratio - 0.35)
    )
    rn = rns - rnl

    g = 0.0
    numerator = 0.408 * delta * (rn - g) + gamma * (900.0 / (tmean + 273.0)) * u2 * (
        es - ea
    )
    denominator = delta + gamma * (1.0 + 0.34 * u2)
    return max(0.0, numerator / denominator)


def penman_monteith_hourly(
    t,
    rh,
    u2,
    rs,
    latitude,
    jday,
    hour,
    longitude,
    elevation=0.0,
    rs_daily=None,
    rso_daily=None,
    ea_daily=None,
):
    """Evapotranspiración de referencia horaria ETo en mm/h (FAO-56, Ec. 53).

    Args:
        t (float): Temperatura media horaria (°C).
        rh (float): Humedad relativa horaria (%).
        u2 (float): Velocidad del viento a 2 m (m/s).
        rs (float): Radiación solar horaria (W/m2).
        latitude (float): Latitud (grados).
        jday (int): Día del año.
        hour (int): Hora UTC entera (0-23).
        longitude (float): Longitud (grados, positiva hacia el Este).
        elevation (float): Altitud (m).
        rs_daily (float|None): Radiación solar diaria (MJ/m2/día), para Rnl.
        rso_daily (float|None): Radiación de cielo despejado diaria (MJ/m2/día).
        ea_daily (float|None): Presión de vapor real diaria (kPa), para Rnl.
    """
    es = saturation_vapor_pressure(t)
    delta = slope_vapor_pressure_curve(t)
    gamma = psychrometric_constant(elevation)
    ea = ea_daily if ea_daily is not None else es * rh / 100.0

    rs_mj = rs * 3600.0 / 1e6
    rns = (1.0 - ALBEDO) * rs_mj

    ra_h = max(0.0, hourly_extraterrestrial_radiation(latitude, jday, hour, longitude))
    rso_h = (0.75 + 2e-5 * elevation) * ra_h

    if rs_daily is not None and rso_daily is not None and rso_daily > 0:
        rs_ratio = min(rs_daily / rso_daily, 1.0)
    else:
        rs_ratio = min(rs_mj / rso_h, 1.0) if rso_h > 0 else 1.0

    t_k = t + 273.16
    rnl = (
        SIGMA
        / 24.0
        * t_k ** 4
        * (0.34 - 0.14 * sqrt(ea))
        * (1.35 * rs_ratio - 0.35)
    )
    rn = rns - rnl

    g = 0.1 * rn if rn > 0 else 0.5 * rn
    numerator = 0.408 * delta * (rn - g) + gamma * (37.0 / (t + 273.0)) * u2 * (
        es - ea
    )
    denominator = delta + gamma * (1.0 + 0.34 * u2)
    return max(0.0, numerator / denominator)


def hargreaves_samani(tmax, tmin, latitude, jday, coefficient=0.0023):
    """ETo diaria en mm/día por el método de Hargreaves-Samani (FAO-56, Ec. 55)."""
    tmean = (tmax + tmin) / 2.0
    ra = extraterrestrial_radiation(latitude, jday)
    return max(0.0, coefficient * (tmean + 17.8) * sqrt(tmax - tmin) * ra)


def estimated_solar_radiation(tmax, tmin, latitude, jday, krs=0.16):
    """Radiación solar estimada Rs en MJ/m2/día (FAO-56, Ec. 50)."""
    ra = extraterrestrial_radiation(latitude, jday)
    return krs * sqrt(tmax - tmin) * ra


def distribute_daily_eto_hourly(eto_daily, latitude, jday, longitude, hours=None):
    """Distribuye la ETo diaria en valores horarios con una curva seno.

    La energía se reparte entre la salida y la puesta del sol siguiendo una
    curva seno con máximo en el mediodía solar (método habitual en
    programadores de riego).
    """
    hours = hours if hours is not None else range(24)
    if eto_daily <= 0:
        return {h: 0.0 for h in hours}

    ws = sunset_hour_angle(latitude, jday)
    n_hours = daylight_hours(latitude, jday)
    if ws <= 0 or n_hours <= 0:
        return {h: 0.0 for h in hours}

    weights = {}
    for h in hours:
        w = solar_time_angle(jday, h + 0.5, longitude)
        if -ws < w < ws:
            fraction = (w + ws) / (2.0 * ws)
            weights[h] = (pi / (2.0 * n_hours)) * sin(pi * fraction)
        else:
            weights[h] = 0.0

    total = sum(weights.values())
    if total <= 0:
        return {h: 0.0 for h in hours}

    return {h: eto_daily * weight / total for h, weight in weights.items()}


def _round(value, decimals):
    return round(value, decimals) if value is not None else None


class Evapotranspiration:
    """Calcula la ETo a partir de los datos de una estación de Meteocat.

    Consume el mismo JSON devuelto por ``MeteocatStationData.get_station_data``
    para no realizar llamadas adicionales a la API de Meteocat.

    All timestamps are interpreted as UTC and the daily aggregates use the UTC
    day. Callers that need a local-day total should group the hourly lectures
    in their own timezone.
    """

    def __init__(self, latitude, longitude, elevation=0.0):
        """
        Args:
            latitude (float): Latitud de la estación (grados).
            longitude (float): Longitud de la estación (grados).
            elevation (float): Altitud de la estación (m).
        """
        self.latitude = latitude
        self.longitude = longitude
        self.elevation = elevation

    def _compute_daily_value(self, inputs, jday):
        """Selecciona el método y calcula la ETo diaria (mm/día)."""
        if inputs.tmax is None or inputs.tmin is None:
            raise ValueError(
                "Se necesitan datos de temperatura (Tmax/Tmin) para estimar la ETo."
            )
        if inputs.complete:
            return "penman_monteith", penman_monteith_daily(
                inputs.tmax,
                inputs.tmin,
                inputs.rh_max,
                inputs.rh_min,
                inputs.u2,
                inputs.rs,
                self.latitude,
                jday,
                elevation=self.elevation,
                tmean=inputs.tmean,
            )
        if inputs.complete_without_radiation:
            rs = estimated_solar_radiation(
                inputs.tmax, inputs.tmin, self.latitude, jday
            )
            return "penman_monteith_radiation_estimate", penman_monteith_daily(
                inputs.tmax,
                inputs.tmin,
                inputs.rh_max,
                inputs.rh_min,
                inputs.u2,
                rs,
                self.latitude,
                jday,
                elevation=self.elevation,
                tmean=inputs.tmean,
            )
        return "hargreaves_samani", hargreaves_samani(
            inputs.tmax, inputs.tmin, self.latitude, jday
        )

    def _hourly_wind(self, parsed):
        """Serie horaria de velocidad del viento a 2 m (m/s)."""
        wind_2m = _pick_series(parsed, WIND_2M_CODES)
        if wind_2m:
            adjusted = [
                (ts, wind_height_adjustment(value, WIND_2M_HEIGHT))
                for ts, value in wind_2m
            ]
            return hourly_series(adjusted)
        wind_10m = _pick_series(parsed, WIND_10M_CODES)
        if wind_10m:
            adjusted = [
                (ts, wind_height_adjustment(value, WIND_10M_HEIGHT))
                for ts, value in wind_10m
            ]
            return hourly_series(adjusted)
        return []

    def daily(self, station_data, date=None):
        """ETo diaria (mm/día) a partir del JSON de la estación.

        Args:
            station_data (list|dict): JSON devuelto por ``get_station_data``.
            date (date|None): Fecha de referencia; si es None se deduce de los datos.

        Returns:
            dict con ``date``, ``method``, ``eto_mm`` e ``inputs``.
            ``date`` is the UTC date derived from the station readings.
        """
        parsed = parse_station_data(station_data)
        inputs = daily_inputs(parsed)
        ref_date = reference_date(parsed, date)
        jday = day_of_year(ref_date)

        method, eto = self._compute_daily_value(inputs, jday)

        return {
            "date": ref_date.isoformat(),
            "method": method,
            "eto_mm": round(eto, 2),
            "inputs": {
                "tmax": _round(inputs.tmax, 1),
                "tmin": _round(inputs.tmin, 1),
                "tmean": _round(inputs.tmean, 1),
                "rh_max": _round(inputs.rh_max, 0),
                "rh_min": _round(inputs.rh_min, 0),
                "rh_mean": _round(inputs.rh_mean, 0),
                "u2": _round(inputs.u2, 1),
                "rs": _round(inputs.rs, 2),
                "rs_measured": inputs.rs_measured,
                "latitude": self.latitude,
                "longitude": self.longitude,
                "elevation": self.elevation,
                "jday": jday,
            },
        }

    def hourly(self, station_data, date=None):
        """ETo horaria (mm/h) + acumulado diario a partir del JSON de la estación.

        Devuelve un diccionario con el mismo formato que la variable 6006 de la
        API de Meteocat (``baseHoraria`` HO), de modo que pueda usarse como
        sustituto sin consumir cuota XEMA.

        Args:
            station_data (list|dict): JSON devuelto por ``get_station_data``.
            date (date|None): Fecha de referencia; si es None se deduce de los datos.

        Returns:
            dict con ``date``, ``method``, ``eto_daily_mm``, ``codi`` y
            ``lectures``. ``eto_daily_mm`` is the sum of the hourly values
            available for the UTC day, not a local-day total.
        """
        parsed = parse_station_data(station_data)
        ref_date = reference_date(parsed, date)
        jday = day_of_year(ref_date)

        hourly_t = hourly_mean(parsed, TEMPERATURE_CODES)
        hourly_rh = hourly_mean(parsed, HUMIDITY_CODES)
        hourly_rs = hourly_mean(parsed, (36,))
        hourly_u2 = self._hourly_wind(parsed)

        max_hour = max(
            (ts.hour for series in parsed.values() for ts, _ in series), default=23
        )

        if hourly_t and hourly_rh and hourly_rs and hourly_u2:
            method = "penman_monteith"
            inputs = daily_inputs(parsed)
            ea_daily = actual_vapor_pressure(
                inputs.tmax, inputs.tmin, inputs.rh_max, inputs.rh_min
            )
            rso_daily = clear_sky_radiation(self.latitude, jday, self.elevation)

            t_map = dict(hourly_t)
            rh_map = dict(hourly_rh)
            rs_map = dict(hourly_rs)
            u2_map = dict(hourly_u2)
            hours = sorted(
                set(t_map) & set(rh_map) & set(rs_map) & set(u2_map)
            )

            lectures = []
            for hour_ts in hours:
                eto_h = penman_monteith_hourly(
                    t_map[hour_ts],
                    rh_map[hour_ts],
                    u2_map[hour_ts],
                    rs_map[hour_ts],
                    self.latitude,
                    jday,
                    hour_ts.hour,
                    self.longitude,
                    elevation=self.elevation,
                    rs_daily=inputs.rs,
                    rso_daily=rso_daily,
                    ea_daily=ea_daily,
                )
                lectures.append(
                    {
                        "data": hour_ts.strftime("%Y-%m-%dT%H:%MZ"),
                        "valor": round(eto_h, 2),
                        "baseHoraria": "HO",
                    }
                )
            eto_daily = sum(l["valor"] for l in lectures)
        else:
            inputs = daily_inputs(parsed)
            method, eto_daily_value = self._compute_daily_value(inputs, jday)
            weights = distribute_daily_eto_hourly(
                eto_daily_value, self.latitude, jday, self.longitude
            )
            lectures = [
                {
                    "data": f"{ref_date.isoformat()}T{h:02d}:00Z",
                    "valor": round(weights.get(h, 0.0), 2),
                    "baseHoraria": "HO",
                }
                for h in range(min(max_hour, 23) + 1)
            ]
            eto_daily = eto_daily_value

        return {
            "date": ref_date.isoformat(),
            "method": method,
            "eto_daily_mm": round(eto_daily, 2),
            "codi": 6006,
            "lectures": lectures,
        }
