"""gardenpy constants."""

# Constantes físicas (FAO-56)
GSC = 0.0820  # Constante solar (MJ m-2 min-1)
SIGMA = 4.903e-9  # Constante de Stefan-Boltzmann (MJ K-4 m-2 day-1)
ALBEDO = 0.23  # Albedo del cultivo de referencia

# Códigos de variables de la API de Meteocat (XEMA)
VARIABLE_MAX_PRESSURE = 1  # Pressió atmosfèrica màxima (hPa)
VARIABLE_MIN_PRESSURE = 2  # Pressió atmosfèrica mínima (hPa)
VARIABLE_MAX_HUMIDITY = 3  # Humitat relativa màxima (%)
VARIABLE_WIND_10M_VECTOR = 20  # Velocitat del vent a 10 m, vectorial (m/s)
VARIABLE_WIND_2M_VECTOR = 26  # Velocitat del vent a 2 m, vectorial (m/s)
VARIABLE_WIND_10M = 30  # Velocitat del vent a 10 m, escalar (m/s)
VARIABLE_TEMPERATURE = 32  # Temperatura (°C)
VARIABLE_HUMIDITY = 33  # Humitat relativa (%)
VARIABLE_PRESSURE = 34  # Pressió atmosfèrica (hPa)
VARIABLE_PRECIPITATION = 35  # Precipitació (mm)
VARIABLE_SOLAR_RADIATION = 36  # Irradiància solar global (W/m2)
VARIABLE_MAX_TEMPERATURE = 40  # Temperatura màxima (°C)
VARIABLE_MIN_TEMPERATURE = 42  # Temperatura mínima (°C)
VARIABLE_MIN_HUMIDITY = 44  # Humitat relativa mínima (%)
VARIABLE_WIND_2M = 46  # Velocitat del vent a 2 m, escalar (m/s)

# Variables necesarias para el cálculo de ETo
TEMPERATURE_CODES = (VARIABLE_TEMPERATURE,)
MAX_TEMPERATURE_CODES = (VARIABLE_MAX_TEMPERATURE, VARIABLE_TEMPERATURE)
MIN_TEMPERATURE_CODES = (VARIABLE_MIN_TEMPERATURE, VARIABLE_TEMPERATURE)
HUMIDITY_CODES = (VARIABLE_HUMIDITY,)
MAX_HUMIDITY_CODES = (VARIABLE_MAX_HUMIDITY, VARIABLE_HUMIDITY)
MIN_HUMIDITY_CODES = (VARIABLE_MIN_HUMIDITY, VARIABLE_HUMIDITY)
WIND_2M_CODES = (VARIABLE_WIND_2M, VARIABLE_WIND_2M_VECTOR)
WIND_10M_CODES = (VARIABLE_WIND_10M, VARIABLE_WIND_10M_VECTOR)

# Altura de medición del viento (m) según la variable
WIND_10M_HEIGHT = 10.0
WIND_2M_HEIGHT = 2.0
