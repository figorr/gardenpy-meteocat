"""Geometría solar y radiación (FAO-56).

Conjunto de funciones para calcular parámetros astronómicos y de radiación
necesarios para estimar la evapotranspiración de referencia (ETo) siguiendo
la metodología FAO-56.
"""

import datetime
from math import acos, cos, pi, radians, sin, tan

from .const import GSC


def _clamp(value, minimum=-1.0, maximum=1.0):
    """Limita un valor dentro de un intervalo."""
    return max(minimum, min(value, maximum))


def day_of_year(date):
    """Devuelve el día del año (1-366) para una fecha dada."""
    if isinstance(date, datetime.datetime):
        date = date.date()
    return date.timetuple().tm_yday


def solar_declination(jday):
    """Declinación solar en radianes (FAO-56, Ec. 24)."""
    return 0.409 * sin(2 * pi * jday / 365 - 1.39)


def inverse_relative_distance(jday):
    """Distancia relativa inversa Tierra-Sol (FAO-56, Ec. 23)."""
    return 1 + 0.033 * cos(2 * pi * jday / 365)


def sunset_hour_angle(latitude, jday):
    """Ángulo horario de la puesta del sol en radianes (FAO-56, Ec. 25)."""
    phi = radians(latitude)
    delta = solar_declination(jday)
    return acos(_clamp(-tan(phi) * tan(delta)))


def daylight_hours(latitude, jday):
    """Número de horas de sol N (FAO-56, Ec. 34)."""
    return (24 / pi) * sunset_hour_angle(latitude, jday)


def extraterrestrial_radiation(latitude, jday):
    """Radiación extraterrestre Ra en MJ/m2/día (FAO-56, Ec. 21)."""
    phi = radians(latitude)
    ws = sunset_hour_angle(latitude, jday)
    dr = inverse_relative_distance(jday)
    delta = solar_declination(jday)
    return (24 * 60 / pi) * GSC * dr * (
        ws * sin(phi) * sin(delta) + cos(phi) * cos(delta) * sin(ws)
    )


def clear_sky_radiation(latitude, jday, elevation=0.0):
    """Radiación de cielo despejado Rso en MJ/m2/día (FAO-56, Ec. 37)."""
    ra = extraterrestrial_radiation(latitude, jday)
    return (0.75 + 2e-5 * elevation) * ra


def seasonal_correction(jday):
    """Corrección estacional del tiempo solar en horas (FAO-56, Ec. 33)."""
    b = 2 * pi * (jday - 81) / 364
    return 0.1645 * sin(2 * b) - 0.1255 * cos(b) - 0.025 * sin(b)


def solar_time_angle(jday, hour, longitude):
    """Ángulo horario solar en radianes en el punto medio de la hora (FAO-56, Ec. 31-32).

    Args:
        jday (int): Día del año.
        hour (float): Hora en tiempo universal (UTC) en el punto medio del período.
        longitude (float): Longitud del lugar en grados (positiva hacia el Este).
    """
    lz = 0.0  # Meridiano estándar del huso horario (UTC)
    lm = longitude
    sc = seasonal_correction(jday)
    t_solar = hour + 0.06667 * (lz - lm) + sc
    return (pi / 12) * (t_solar - 12)


def hourly_extraterrestrial_radiation(latitude, jday, hour, longitude):
    """Radiación extraterrestre horaria Ra en MJ/m2/h (FAO-56, Ec. 28).

    Args:
        latitude (float): Latitud en grados.
        jday (int): Día del año.
        hour (int): Hora entera en tiempo universal (UTC), 0-23.
        longitude (float): Longitud en grados (positiva hacia el Este).
    """
    phi = radians(latitude)
    dr = inverse_relative_distance(jday)
    delta = solar_declination(jday)
    w_mid = solar_time_angle(jday, hour + 0.5, longitude)
    w1 = w_mid - pi / 24
    w2 = w_mid + pi / 24
    return (12 * 60 / pi) * GSC * dr * (
        (w2 - w1) * sin(phi) * sin(delta)
        + cos(phi) * cos(delta) * (sin(w2) - sin(w1))
    )


def day_length_seconds(latitude, jday):
    """Duración del día en segundos."""
    return daylight_hours(latitude, jday) * 3600
