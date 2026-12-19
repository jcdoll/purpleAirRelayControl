# HTTP readers return a validated AQI, observation time and non-private source label.
import json
import math
import sys
import time

import config
import urequests as requests

if sys.implementation.name == "micropython":
    # ESP32 runs in UTC and accepts the CPython 9-element time tuple.
    from time import mktime as utc_seconds
else:
    from calendar import timegm as utc_seconds
    from typing import Optional


class Reading:
    def __init__(self, aqi: float, measured_at: int, source: str) -> None:
        self.aqi = aqi
        self.measured_at = measured_at
        self.source = source


def pm25_to_aqi(pm25: float) -> float:
    # Retain the controller's original PM2.5 scale and interpolation.
    for low, high, first, last in (
        (350.5, 500.4, 401, 500),
        (250.5, 350.4, 301, 400),
        (150.5, 250.4, 201, 300),
        (55.5, 150.4, 151, 200),
        (35.5, 55.4, 101, 150),
        (12.1, 35.4, 51, 100),
        (0, 12, 0, 50),
    ):
        if pm25 > low:
            return first + (min(pm25, 500.4) - low) * (last - first) / (high - low)
    return 0


def _value(value: object) -> "Optional[float]":
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if number >= 0 and math.isfinite(number) else None


def _get(url: str, timeout: int, headers: "Optional[dict]" = None, limit: int = 0) -> dict:
    try:
        response = requests.get(url, headers=headers or {}, timeout=timeout)
        try:
            if response.status_code != 200:
                return {}
            if limit:
                # The outdoor area endpoint has no pagination. Bound its body
                # before parsing so a dense area cannot exhaust the board heap.
                body = bytearray()
                while len(body) <= limit:
                    block = response.raw.read(1024)
                    if not block:
                        break
                    body.extend(block)
                if len(body) > limit:
                    print("Map response too large. Reduce NEARBY_RADIUS_KM.")
                    return {}
                data = json.loads(body)
            else:
                data = response.json()
            return data if isinstance(data, dict) else {}
        finally:
            response.close()
    except Exception as exc:
        # Never log a URL (may contain coordinates), credentials or the payload.
        if config.DEBUG_MODE:
            print(f"Sensor request failed ({type(exc).__name__})")
        return {}


class LocalSensors:
    def __init__(self) -> None:
        self.counters = {}

    def _observed_at(self, host: str, counter: object) -> int:
        # A responding web server can keep serving a frozen measurement.
        # Equal concentrations alone are normal, so use only device counters.
        now = int(time.time())
        if not isinstance(counter, int):
            return now
        prior = self.counters.get(host)
        if prior and counter == prior[0] and prior[1] <= now:
            return prior[1]
        self.counters[host] = (counter, now)
        return now

    def airgradient(self, host: str) -> "Optional[Reading]":
        data = _get(f"http://{host}/measures/current", config.LOCAL_TIMEOUT)
        pm = _value(data.get("pm02Compensated"))
        if pm is None:
            pm = _value(data.get("pm02"))
        if pm is None:
            return None
        timestamp = self._observed_at(host, data.get("boot", data.get("bootCount")))
        return Reading(round(pm25_to_aqi(pm)), timestamp, "AirGradient local")

    def purpleair(self, ips: list) -> "Optional[Reading]":
        values = []
        oldest = None
        for host in ips:
            data = _get(f"http://{host}/json", config.LOCAL_TIMEOUT)
            timestamp = self._observed_at(host, data.get("uptime"))
            if time.time() - timestamp >= config.LOCAL_MAX_AGE:
                continue
            pm = _value(data.get("pm2_5_atm"))
            if pm is not None:
                values.append(round(pm25_to_aqi(pm)))
            else:
                aqi = _value(data.get("pm2.5_aqi"))
                if aqi is None or aqi > 500:
                    continue
                values.append(int(aqi))
            oldest = timestamp if oldest is None else min(oldest, timestamp)
        if oldest is None:
            return None
        return Reading(sum(values) / len(values), oldest, "PurpleAir local")


def purpleair_api(ids: list, outdoor: bool) -> "Optional[Reading]":
    if time.gmtime(int(time.time()))[0] < 2024:
        return None
    station_ids = [str(station) for station in ids]
    stations = "%2C".join(station_ids)
    data = _get(
        f"{config.API_BASE_URL}?fields=pm2.5_10minute,last_seen,location_type&show_only={stations}&max_age={config.API_MAX_AGE}",
        config.API_TIMEOUT,
        {"X-API-Key": config.PURPLE_AIR_API_KEY},
    )
    fields = data.get("fields")
    rows = data.get("data")
    if not isinstance(fields, list) or not isinstance(rows, list):
        return None
    try:
        station = fields.index("sensor_index")
        measurement = fields.index("pm2.5_10minute")
        seen = fields.index("last_seen")
        location = fields.index("location_type")
    except ValueError:
        return None

    # last_seen is Unix time, even when MicroPython uses a 2000 epoch.
    offset = 946684800 if time.gmtime(0)[0] == 2000 else 0
    now = int(time.time())
    oldest = now
    values = []
    for row in rows:
        if not isinstance(row, list) or len(row) < len(fields):
            continue
        if str(row[station]) not in station_ids or row[location] != (0 if outdoor else 1):
            continue
        pm = _value(row[measurement])
        if pm is None or not isinstance(row[seen], int):
            continue
        timestamp = row[seen] - offset
        if 0 <= now - timestamp < config.API_MAX_AGE:
            values.append(pm)
            oldest = min(oldest, timestamp)
    if not values:
        return None
    return Reading(pm25_to_aqi(sum(values) / len(values)), oldest, "PurpleAir API")


def _map_reading(row: dict) -> "Optional[Reading]":
    station = row.get("locationId")
    if not isinstance(station, int) or station <= 0 or station == config.AIRGRADIENT_HOME_ID:
        return None
    pm = _value(row.get("pm25"))
    stamp = row.get("measuredAt")
    if pm is None or not isinstance(stamp, str) or not stamp.endswith("Z"):
        return None
    try:
        day, clock = stamp[:-1].split("T")
        hour, minute, second = clock.split(".")[0].split(":")
        year, month, date = day.split("-")
        parts = (int(year), int(month), int(date), int(hour), int(minute), int(second))
        if not 2024 <= parts[0] <= 2100 or not 1 <= parts[1] <= 12 or not 1 <= parts[2] <= 31:
            return None
        timestamp = int(utc_seconds(parts + (0, 0, 0)))
        if time.gmtime(timestamp)[:6] != parts or not 0 <= time.time() - timestamp < config.MAP_MAX_AGE:
            return None
    except (ValueError, OverflowError, OSError):
        return None
    return Reading(round(pm25_to_aqi(pm)), timestamp, f"AirGradient map #{station}")


def outdoor_backup() -> "Optional[Reading]":
    if time.gmtime(int(time.time()))[0] < 2024:
        return None
    for station in config.AIRGRADIENT_FALLBACK_IDS:
        if station == config.AIRGRADIENT_HOME_ID:
            continue
        data = _get(f"{config.MAP_BASE_URL}/locations/{station}/measures/current", config.API_TIMEOUT)
        if data.get("locationId") == station:
            reading = _map_reading(data)
            if reading is not None:
                return reading

    if not config.NEARBY_CENTER:
        return None
    lat, lon = config.NEARBY_CENTER
    radius = config.NEARBY_RADIUS_KM
    if not (-90 < lat < 90 and -180 <= lon <= 180 and 0 < radius <= 50):
        return None
    # Local equirectangular distance in km. Also check actual distance because
    # the map search area includes corners outside the requested radius.
    km_per_degree = 111.195
    lon_scale = km_per_degree * math.cos(math.radians(lat))
    dx = radius / lon_scale
    dy = radius / km_per_degree
    area = _get(
        f"{config.MAP_BASE_URL}/measurements/current/area?measure=pm25&zoom=17"
        f"&xmin={lon-dx:.5f}&ymin={lat-dy:.5f}&xmax={lon+dx:.5f}&ymax={lat+dy:.5f}",
        config.API_TIMEOUT,
        limit=config.MAP_MAX_BYTES,
    )
    rows = area.get("data")
    if not isinstance(rows, list):
        return None
    nearest = None
    best = radius * radius
    for row in rows:
        if not isinstance(row, dict):
            continue
        x, y = row.get("longitude"), row.get("latitude")
        if not isinstance(x, (float, int)) or not isinstance(y, (float, int)):
            continue
        distance = ((x - lon) * lon_scale) ** 2 + ((y - lat) * km_per_degree) ** 2
        if distance <= best:
            reading = _map_reading(row)
            if reading is not None:
                nearest, best = reading, distance
    return nearest
