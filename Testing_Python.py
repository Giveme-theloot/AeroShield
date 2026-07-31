"""
AeroShield — Environmental Risk Tracker
=========================================

Given a US zip code, this module:
  1. Geocodes the zip code to latitude/longitude (Zippopotam.us — free, no API key)
  2. Pulls current weather conditions (Open-Meteo — free, no API key)
  3. Pulls current air quality + US AQI (Open-Meteo Air Quality API — free, no API key)
  4. Attempts to pull pollen data (see IMPORTANT NOTE below)
  5. Combines everything into a single asthma-relevant risk score + plain-language warnings

Dependencies:
    pip install requests

IMPORTANT NOTE ON POLLEN DATA:
    Open-Meteo's pollen variables (grass/tree/weed pollen) are ONLY available for
    locations in Europe — there is currently no free, no-key pollen API with good
    US zip-code coverage. For US pollen data, the team will need to sign up for a
    keyed provider such as:
        - Google Maps Platform Pollen API (https://developers.google.com/maps/documentation/pollen)
        - Ambee Pollen API (https://www.getambee.com/api/pollen)
        - Pollen.com / IQVIA (unofficial, frequently used by weather apps)
    To keep this module usable right now, `get_pollen_data()` below is written as a
    pluggable stub: it returns a clearly-labeled placeholder result, and is designed
    to be swapped out for a real API call once the team picks a provider and gets a
    key. Everything else (weather + air quality + risk scoring) works today with NO
    API key required.

Usage as a script:
    python environmental_risk_tracker.py 90210
    python environmental_risk_tracker.py 90210 --json

Usage as a library:
    from environmental_risk_tracker import get_full_risk_report
    report = get_full_risk_report("90210")
    print(report["risk_level"], report["warnings"])
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from typing import Optional

import requests

ZIPPOPOTAM_URL = "https://api.zippopotam.us/us/{zip_code}"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

REQUEST_TIMEOUT_SECONDS = 10


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class RiskTrackerError(Exception):
    """Base exception for this module."""


class InvalidZipCodeError(RiskTrackerError):
    """Raised when a zip code can't be geocoded."""


class UpstreamAPIError(RiskTrackerError):
    """Raised when a weather/air-quality provider fails or times out."""


# ---------------------------------------------------------------------------
# Step 1: Geocoding
# ---------------------------------------------------------------------------

@dataclass
class Location:
    zip_code: str
    city: str
    state: str
    latitude: float
    longitude: float


def geocode_zip(zip_code: str) -> Location:
    """Convert a US zip code into lat/lon + city/state using Zippopotam.us (no API key)."""
    zip_code = zip_code.strip()
    url = ZIPPOPOTAM_URL.format(zip_code=zip_code)
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise UpstreamAPIError(f"Could not reach geocoding service: {exc}") from exc

    if response.status_code == 404:
        raise InvalidZipCodeError(f"'{zip_code}' doesn't look like a valid US zip code.")
    if not response.ok:
        raise UpstreamAPIError(f"Geocoding service returned HTTP {response.status_code}.")

    data = response.json()
    place = data["places"][0]
    return Location(
        zip_code=zip_code,
        city=place["place name"],
        state=place["state abbreviation"],
        latitude=float(place["latitude"]),
        longitude=float(place["longitude"]),
    )


# ---------------------------------------------------------------------------
# Step 2: Weather
# ---------------------------------------------------------------------------

@dataclass
class WeatherSnapshot:
    temperature_f: float
    relative_humidity_pct: float
    wind_speed_mph: float
    precipitation_in: float
    is_thunderstorm: bool


def get_weather(location: Location) -> WeatherSnapshot:
    """Fetch current weather conditions from Open-Meteo (no API key required)."""
    params = {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,weather_code",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "auto",
    }
    try:
        response = requests.get(OPEN_METEO_FORECAST_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise UpstreamAPIError(f"Could not reach weather service: {exc}") from exc

    if not response.ok:
        raise UpstreamAPIError(f"Weather service returned HTTP {response.status_code}.")

    current = response.json()["current"]
    # WMO weather codes 95, 96, 99 = thunderstorm (relevant for "thunderstorm asthma" risk)
    is_thunderstorm = current.get("weather_code") in (95, 96, 99)

    return WeatherSnapshot(
        temperature_f=current["temperature_2m"],
        relative_humidity_pct=current["relative_humidity_2m"],
        wind_speed_mph=current["wind_speed_10m"],
        precipitation_in=current["precipitation"],
        is_thunderstorm=is_thunderstorm,
    )


# ---------------------------------------------------------------------------
# Step 3: Air quality (US AQI)
# ---------------------------------------------------------------------------

@dataclass
class AirQualitySnapshot:
    us_aqi: Optional[int]
    pm2_5: Optional[float]
    pm10: Optional[float]
    ozone: Optional[float]


def get_air_quality(location: Location) -> AirQualitySnapshot:
    """Fetch current US AQI + key pollutants from Open-Meteo Air Quality API (no API key)."""
    params = {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "current": "us_aqi,pm2_5,pm10,ozone",
        "timezone": "auto",
    }
    try:
        response = requests.get(OPEN_METEO_AIR_QUALITY_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise UpstreamAPIError(f"Could not reach air quality service: {exc}") from exc

    if not response.ok:
        raise UpstreamAPIError(f"Air quality service returned HTTP {response.status_code}.")

    current = response.json()["current"]
    return AirQualitySnapshot(
        us_aqi=current.get("us_aqi"),
        pm2_5=current.get("pm2_5"),
        pm10=current.get("pm10"),
        ozone=current.get("ozone"),
    )


# ---------------------------------------------------------------------------
# Step 4: Pollen (STUB — see note at top of file)
# ---------------------------------------------------------------------------

@dataclass
class PollenSnapshot:
    available: bool
    tree_pollen_level: Optional[str] = None   # e.g. "low" / "moderate" / "high" / "very high"
    grass_pollen_level: Optional[str] = None
    weed_pollen_level: Optional[str] = None
    note: str = ""


def get_pollen_data(location: Location) -> PollenSnapshot:
    """
    PLACEHOLDER — swap this out once the team has a real US pollen API key.

    Right now this always returns available=False so the risk scorer below knows
    to skip pollen scoring rather than silently treating "no data" as "no pollen."

    To wire up a real provider (example shape for Google Pollen API):
        response = requests.get(
            "https://pollen.googleapis.com/v1/forecast:lookup",
            params={"key": API_KEY, "location.longitude": location.longitude,
                    "location.latitude": location.latitude, "days": 1},
        )
        # then map response fields into tree/grass/weed levels below
    """
    return PollenSnapshot(
        available=False,
        note="Pollen data not yet connected — requires a keyed provider (see module docstring).",
    )


# ---------------------------------------------------------------------------
# Step 5: Combine into a risk report
# ---------------------------------------------------------------------------

RISK_LEVELS = ["Low", "Moderate", "High", "Very High"]


@dataclass
class RiskReport:
    location: Location
    weather: WeatherSnapshot
    air_quality: AirQualitySnapshot
    pollen: PollenSnapshot
    risk_score: int  # 0-100
    risk_level: str
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "location": {
                "zip_code": self.location.zip_code,
                "city": self.location.city,
                "state": self.location.state,
            },
            "weather": {
                "temperature_f": self.weather.temperature_f,
                "relative_humidity_pct": self.weather.relative_humidity_pct,
                "wind_speed_mph": self.weather.wind_speed_mph,
                "precipitation_in": self.weather.precipitation_in,
                "is_thunderstorm": self.weather.is_thunderstorm,
            },
            "air_quality": {
                "us_aqi": self.air_quality.us_aqi,
                "pm2_5": self.air_quality.pm2_5,
                "pm10": self.air_quality.pm10,
                "ozone": self.air_quality.ozone,
            },
            "pollen": {
                "available": self.pollen.available,
                "tree_pollen_level": self.pollen.tree_pollen_level,
                "grass_pollen_level": self.pollen.grass_pollen_level,
                "weed_pollen_level": self.pollen.weed_pollen_level,
                "note": self.pollen.note,
            },
            "risk_score": self.risk_score,
            "risk_level": self.risk_level,
            "warnings": self.warnings,
        }


def _score_air_quality(aqi: AirQualitySnapshot, warnings: list[str]) -> int:
    """EPA US AQI bands: 0-50 good, 51-100 moderate, 101-150 unhealthy for sensitive
    groups (this includes most asthma patients), 151-200 unhealthy, 201-300 very
    unhealthy, 301+ hazardous."""
    if aqi.us_aqi is None:
        return 0

    if aqi.us_aqi <= 50:
        return 0
    elif aqi.us_aqi <= 100:
        warnings.append(f"Air quality is Moderate (US AQI {aqi.us_aqi}). Sensitive individuals should watch for symptoms.")
        return 20
    elif aqi.us_aqi <= 150:
        warnings.append(f"Air quality is Unhealthy for Sensitive Groups (US AQI {aqi.us_aqi}) — this includes most asthma patients. Consider limiting prolonged outdoor exertion.")
        return 45
    elif aqi.us_aqi <= 200:
        warnings.append(f"Air quality is Unhealthy (US AQI {aqi.us_aqi}). Reduce outdoor activity and keep rescue medication on hand.")
        return 65
    elif aqi.us_aqi <= 300:
        warnings.append(f"Air quality is Very Unhealthy (US AQI {aqi.us_aqi}). Avoid outdoor exertion.")
        return 85
    else:
        warnings.append(f"Air quality is Hazardous (US AQI {aqi.us_aqi}). Stay indoors with windows closed.")
        return 100


def _score_ozone(aqi: AirQualitySnapshot, warnings: list[str]) -> int:
    """Ozone is a well-documented asthma trigger, especially on hot, still, sunny days."""
    if aqi.ozone is None:
        return 0
    if aqi.ozone > 160:  # µg/m³, roughly EPA "unhealthy for sensitive groups" territory
        warnings.append(f"Ozone levels are elevated ({aqi.ozone:.0f} µg/m³) — a common trigger for airway irritation.")
        return 15
    return 0


def _score_weather(weather: WeatherSnapshot, warnings: list[str]) -> int:
    score = 0
    if weather.is_thunderstorm and weather.wind_speed_mph > 10:
        warnings.append("Thunderstorm with wind detected — this combination is linked to 'thunderstorm asthma,' where pollen fragments concentrate near the ground.")
        score += 20
    if weather.relative_humidity_pct >= 85:
        warnings.append(f"High humidity ({weather.relative_humidity_pct:.0f}%) — can make breathing feel harder and worsen airway inflammation.")
        score += 10
    if weather.temperature_f <= 32:
        warnings.append(f"Cold air ({weather.temperature_f:.0f}°F) — cold, dry air is a common asthma trigger.")
        score += 10
    if weather.wind_speed_mph >= 20:
        warnings.append(f"High winds ({weather.wind_speed_mph:.0f} mph) can stir up pollen and dust.")
        score += 10
    return score


def _score_pollen(pollen: PollenSnapshot, warnings: list[str]) -> int:
    if not pollen.available:
        return 0  # No data — don't guess, just skip (see get_pollen_data docstring)
    score = 0
    high_levels = {"high", "very high"}
    for label, level in (
        ("Tree", pollen.tree_pollen_level),
        ("Grass", pollen.grass_pollen_level),
        ("Weed", pollen.weed_pollen_level),
    ):
        if level and level.lower() in high_levels:
            warnings.append(f"{label} pollen is {level} today.")
            score += 15
    return score


def compute_risk(
    location: Location,
    weather: WeatherSnapshot,
    air_quality: AirQualitySnapshot,
    pollen: PollenSnapshot,
) -> tuple[int, str, list[str]]:
    """Combine all signals into a single 0-100 risk score + plain-language warnings."""
    warnings: list[str] = []
    score = 0
    score += _score_air_quality(air_quality, warnings)
    score += _score_ozone(air_quality, warnings)
    score += _score_weather(weather, warnings)
    score += _score_pollen(pollen, warnings)
    score = min(score, 100)

    if score < 20:
        level = "Low"
    elif score < 45:
        level = "Moderate"
    elif score < 70:
        level = "High"
    else:
        level = "Very High"

    if not warnings:
        warnings.append("No significant asthma triggers detected right now.")

    return score, level, warnings


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def get_full_risk_report(zip_code: str) -> dict:
    """Main function teammates will likely call: zip code in, full risk report out."""
    location = geocode_zip(zip_code)
    weather = get_weather(location)
    air_quality = get_air_quality(location)
    pollen = get_pollen_data(location)

    score, level, warnings = compute_risk(location, weather, air_quality, pollen)

    report = RiskReport(
        location=location,
        weather=weather,
        air_quality=air_quality,
        pollen=pollen,
        risk_score=score,
        risk_level=level,
        warnings=warnings,
    )
    return report.to_dict()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_human_readable(report: dict) -> None:
    loc = report["location"]
    print(f"\nAsthma Risk Report — {loc['city']}, {loc['state']} ({loc['zip_code']})")
    print("=" * 60)
    print(f"Risk Level: {report['risk_level']}  (score: {report['risk_score']}/100)\n")

    w = report["weather"]
    print(f"Weather:  {w['temperature_f']:.0f}°F, {w['relative_humidity_pct']:.0f}% humidity, "
          f"{w['wind_speed_mph']:.0f} mph wind" + (", thunderstorm" if w["is_thunderstorm"] else ""))

    aq = report["air_quality"]
    aqi_str = aq["us_aqi"] if aq["us_aqi"] is not None else "n/a"
    print(f"Air Quality:  US AQI {aqi_str} | PM2.5 {aq['pm2_5']} | PM10 {aq['pm10']} | Ozone {aq['ozone']}")

    pollen = report["pollen"]
    if pollen["available"]:
        print(f"Pollen:  Tree={pollen['tree_pollen_level']}, Grass={pollen['grass_pollen_level']}, Weed={pollen['weed_pollen_level']}")
    else:
        print(f"Pollen:  (unavailable — {pollen['note']})")

    print("\nWarnings:")
    for warning in report["warnings"]:
        print(f"  - {warning}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="AeroShield environmental asthma risk tracker")
    parser.add_argument("zip_code", nargs="?", default=None, help="US zip code, e.g. 90210")
    parser.add_argument("--json", action="store_true", help="Print raw JSON instead of a human-readable summary")
    args = parser.parse_args()

    # ------------------------------------------------------------------
    # EASY MODE: if you just hit "Run" in Visual Studio with no arguments
    # typed in, it'll use this zip code instead. Change it to whatever
    # you want to test, then just press F5 / the Run button.
    # ------------------------------------------------------------------
    zip_code = args.zip_code or "90210"

    try:
        report = get_full_risk_report(zip_code)
    except RiskTrackerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_human_readable(report)


if __name__ == "__main__":
    main()
    input("\nPress Enter to close...")  # keeps the window open so you can read the output