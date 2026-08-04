"""
Environment-data lookup for asthma-support prototype.

Services:
- Zippopotam.us: ZIP code to coordinates
- Open-Meteo: weather
- Open-Meteo: air quality and pollen

This is an educational prototype and does not provide medical
diagnosis or personalized treatment advice.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import requests


REQUEST_TIMEOUT_SECONDS = 10


class EnvironmentLookupError(RuntimeError):
    """Raised when an external environment service fails."""


def validate_us_zipcode(zipcode: str) -> str:
    """Validate a five-digit U.S. ZIP code."""

    normalized = zipcode.strip()

    if not re.fullmatch(r"\d{5}", normalized):
        raise ValueError(
            "ZIP code must contain exactly five digits."
        )

    return normalized


def get_json(
    url: str,
    params: dict[str, Any] | None = None,
    service_name: str = "API",
) -> Any:
    """Send a GET request and return parsed JSON."""

    try:
        response = requests.get(
            url,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()

    except requests.Timeout as exc:
        raise EnvironmentLookupError(
            f"{service_name} request timed out."
        ) from exc

    except requests.HTTPError as exc:
        status_code = (
            exc.response.status_code
            if exc.response is not None
            else "unknown"
        )

        raise EnvironmentLookupError(
            f"{service_name} returned HTTP {status_code}."
        ) from exc

    except requests.RequestException as exc:
        raise EnvironmentLookupError(
            f"Could not connect to {service_name}."
        ) from exc

    try:
        return response.json()

    except ValueError as exc:
        raise EnvironmentLookupError(
            f"{service_name} returned invalid JSON."
        ) from exc


# ============================================================
# 1. ZIP CODE TO COORDINATES
# ============================================================

def get_location_from_zipcode(
    zipcode: str,
) -> dict[str, Any]:
    """
    Convert a U.S. ZIP code to a city, state, latitude,
    and longitude using Zippopotam.us.
    """

    zipcode = validate_us_zipcode(zipcode)

    url = f"https://api.zippopotam.us/us/{zipcode}"

    data = get_json(
        url=url,
        service_name="Zippopotam.us",
    )

    places = data.get("places", [])

    if not places:
        raise EnvironmentLookupError(
            "No location was found for that ZIP code."
        )

    place = places[0]

    return {
        "zipcode": zipcode,
        "city": place.get("place name"),
        "state": place.get("state"),
        "state_abbreviation": place.get(
            "state abbreviation"
        ),
        "latitude": float(place["latitude"]),
        "longitude": float(place["longitude"]),
        "source": "Zippopotam.us",
    }


# ============================================================
# 2. WEATHER
# ============================================================

def get_weather(
    latitude: float,
    longitude: float,
) -> dict[str, Any]:
    """
    Retrieve current weather using Open-Meteo.
    """

    url = "https://api.open-meteo.com/v1/forecast"

    data = get_json(
        url=url,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": ",".join(
                [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "apparent_temperature",
                    "precipitation",
                    "weather_code",
                    "wind_speed_10m",
                ]
            ),
            "temperature_unit": "fahrenheit",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "auto",
        },
        service_name="Open-Meteo Weather",
    )

    current = data.get("current", {})

    return {
        "temperature_f": current.get("temperature_2m"),
        "apparent_temperature_f": current.get(
            "apparent_temperature"
        ),
        "relative_humidity_percent": current.get(
            "relative_humidity_2m"
        ),
        "precipitation_inches": current.get(
            "precipitation"
        ),
        "wind_speed_mph": current.get(
            "wind_speed_10m"
        ),
        "weather_code": current.get("weather_code"),
        "observed_at": current.get("time"),
        "timezone": data.get("timezone"),
        "source": "Open-Meteo Weather API",
    }


# ============================================================
# 3. AIR QUALITY AND POLLEN
# ============================================================

def get_air_quality(
    latitude: float,
    longitude: float,
) -> dict[str, Any]:
    """
    Retrieve current pollution and pollen estimates using
    Open-Meteo's Air Quality API.
    """

    url = (
        "https://air-quality-api.open-meteo.com/"
        "v1/air-quality"
    )

    requested_variables = [
        "us_aqi",
        "pm10",
        "pm2_5",
        "carbon_monoxide",
        "nitrogen_dioxide",
        "sulphur_dioxide",
        "ozone",
        "alder_pollen",
        "birch_pollen",
        "grass_pollen",
        "mugwort_pollen",
        "ragweed_pollen",
    ]

    data = get_json(
        url=url,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": ",".join(requested_variables),
            "timezone": "auto",
        },
        service_name="Open-Meteo Air Quality",
    )

    current = data.get("current", {})

    return {
        "us_aqi": current.get("us_aqi"),
        "pm10": current.get("pm10"),
        "pm2_5": current.get("pm2_5"),
        "carbon_monoxide": current.get(
            "carbon_monoxide"
        ),
        "nitrogen_dioxide": current.get(
            "nitrogen_dioxide"
        ),
        "sulphur_dioxide": current.get(
            "sulphur_dioxide"
        ),
        "ozone": current.get("ozone"),
        "pollen": {
            "alder": current.get("alder_pollen"),
            "birch": current.get("birch_pollen"),
            "grass": current.get("grass_pollen"),
            "mugwort": current.get(
                "mugwort_pollen"
            ),
            "ragweed": current.get(
                "ragweed_pollen"
            ),
        },
        "observed_at": current.get("time"),
        "timezone": data.get("timezone"),
        "source": "Open-Meteo Air Quality API",
        "data_note": (
            "Values are model-based estimates and forecasts, "
            "not direct measurements from the user's home."
        ),
    }


# ============================================================
# 4. CREATE STRUCTURED ENVIRONMENT FLAGS
# ============================================================

def get_us_aqi_category(
    aqi: float | int | None,
) -> str | None:
    """Return the standard U.S. AQI category."""

    if aqi is None:
        return None

    if aqi <= 50:
        return "Good"

    if aqi <= 100:
        return "Moderate"

    if aqi <= 150:
        return "Unhealthy for sensitive groups"

    if aqi <= 200:
        return "Unhealthy"

    if aqi <= 300:
        return "Very unhealthy"

    return "Hazardous"


def create_environment_flags(
    weather: dict[str, Any],
    air_quality: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Apply simple deterministic rules.

    These flags are sent to the language model. The model should
    explain the flags rather than invent its own thresholds.
    """

    flags: list[dict[str, Any]] = []

    # Air quality
    aqi = air_quality.get("us_aqi")
    aqi_category = get_us_aqi_category(aqi)

    if isinstance(aqi, (int, float)) and aqi > 100:
        flags.append(
            {
                "factor_id": "environment_aqi",
                "factor_name": "Elevated outdoor AQI",
                "factor_type": "air_quality",
                "value": aqi,
                "category": aqi_category,
                "reason": (
                    "The U.S. AQI is above 100."
                ),
                "source": air_quality["source"],
            }
        )

    # Fine particulate matter
    pm25 = air_quality.get("pm2_5")

    if isinstance(pm25, (int, float)) and pm25 > 35:
        flags.append(
            {
                "factor_id": "environment_pm25",
                "factor_name": "Elevated PM2.5",
                "factor_type": "air_quality",
                "value": pm25,
                "unit": "µg/m³",
                "reason": (
                    "The PM2.5 estimate is above the "
                    "prototype monitoring threshold."
                ),
                "source": air_quality["source"],
            }
        )

    # Humidity
    humidity = weather.get(
        "relative_humidity_percent"
    )

    if (
        isinstance(humidity, (int, float))
        and humidity > 60
    ):
        flags.append(
            {
                "factor_id": "environment_humidity",
                "factor_name": "Elevated outdoor humidity",
                "factor_type": "weather",
                "value": humidity,
                "unit": "%",
                "reason": (
                    "Outdoor relative humidity is above 60%."
                ),
                "source": weather["source"],
            }
        )

    # Cold air
    temperature = weather.get("temperature_f")

    if (
        isinstance(temperature, (int, float))
        and temperature < 40
    ):
        flags.append(
            {
                "factor_id": "environment_cold_air",
                "factor_name": "Cold outdoor air",
                "factor_type": "weather",
                "value": temperature,
                "unit": "°F",
                "reason": (
                    "The outdoor temperature is below 40°F."
                ),
                "source": weather["source"],
            }
        )

    # Pollen
    pollen_values = air_quality.get("pollen", {})

    for pollen_name, value in pollen_values.items():
        if isinstance(value, (int, float)) and value > 0:
            flags.append(
                {
                    "factor_id": (
                        f"environment_pollen_{pollen_name}"
                    ),
                    "factor_name": (
                        f"{pollen_name.title()} pollen"
                    ),
                    "factor_type": "pollen",
                    "value": value,
                    "unit": "grains/m³",
                    "reason": (
                        f"{pollen_name.title()} pollen was "
                        "reported in the forecast data."
                    ),
                    "source": air_quality["source"],
                }
            )

    return flags


# ============================================================
# 5. COMPLETE ENVIRONMENT ANALYSIS
# ============================================================

def analyze_environment(
    zipcode: str,
) -> dict[str, Any]:
    """Run the complete ZIP-code environment pipeline."""

    location = get_location_from_zipcode(zipcode)

    latitude = location["latitude"]
    longitude = location["longitude"]

    weather = get_weather(
        latitude=latitude,
        longitude=longitude,
    )

    air_quality = get_air_quality(
        latitude=latitude,
        longitude=longitude,
    )

    environment_flags = create_environment_flags(
        weather=weather,
        air_quality=air_quality,
    )

    return {
        "zipcode": location["zipcode"],
        "location": location,
        "weather": weather,
        "air_quality": air_quality,
        "environment_flags": environment_flags,
        "retrieved_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
    }


# ============================================================
# 6. TEST IT
# ============================================================

if __name__ == "__main__":
    import json

    entered_zipcode = input(
        "Enter a five-digit U.S. ZIP code: "
    )

    try:
        result = analyze_environment(
            entered_zipcode
        )

        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False,
            )
        )

    except (
        ValueError,
        EnvironmentLookupError,
    ) as error:
        print(f"Environment lookup failed: {error}")