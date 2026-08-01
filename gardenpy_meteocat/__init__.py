"""GARDENPY.

Python Package to compute reference evapotranspiration (ETo) from Meteocat
station data to interact with Meteocat Home Assistant Integration
SPDX-License-Identifier: Apache-2.0

For more details about this package, please refer to the documentation at
https://github.com/figorr/gardenpy-meteocat
"""

# gardenpy_meteocat/__init__.py
from .version import __version__
from .eto import (
    Evapotranspiration,
    penman_monteith_daily,
    penman_monteith_hourly,
    hargreaves_samani,
    estimated_solar_radiation,
)
from .solar import (
    extraterrestrial_radiation,
    daylight_hours,
    clear_sky_radiation,
    hourly_extraterrestrial_radiation,
)
from .parser import parse_station_data, daily_inputs, hourly_series

__all__ = [
    "Evapotranspiration",
    "penman_monteith_daily",
    "penman_monteith_hourly",
    "hargreaves_samani",
    "estimated_solar_radiation",
    "extraterrestrial_radiation",
    "daylight_hours",
    "clear_sky_radiation",
    "hourly_extraterrestrial_radiation",
    "parse_station_data",
    "daily_inputs",
    "hourly_series",
    "__version__",
]
