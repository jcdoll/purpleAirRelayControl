# One independent poll schedule for each indoor or outdoor source.
import sys
import time

import config
import sensors

if sys.implementation.name != "micropython":
    from typing import Callable, Optional


class Source:
    def __init__(self, fetch: "Callable[[], Optional[sensors.Reading]]", interval: int, max_age: int) -> None:
        self.fetch = fetch
        self.interval = interval
        self.max_age = max_age
        self.reset()

    def reset(self) -> None:
        self.last_poll = None
        self.reading = None

    def poll(self, force: bool) -> "Optional[sensors.Reading]":
        now = time.time()
        # Retry early if an observation expires between scheduled polls.
        expired = self.reading is not None and not 0 <= now - self.reading.measured_at < self.max_age
        if force or expired or self.last_poll is None or not 0 <= now - self.last_poll < self.interval:
            try:
                self.reading = self.fetch()
            except Exception as exc:
                # A malformed response or setting must not block the next source.
                print(f"Sensor unavailable ({type(exc).__name__})")
                self.reading = None
            self.last_poll = time.time()
            if self.reading is not None and not 0 <= self.last_poll - self.reading.measured_at < self.max_age:
                self.reading = None
        return self.reading


class AirQuality:
    def __init__(self, outdoor: bool) -> None:
        host = config.AIRGRADIENT_OUTDOOR_HOST if outdoor else config.AIRGRADIENT_INDOOR_HOST
        ips = config.LOCAL_OUTDOOR_SENSOR_IPS if outdoor else config.LOCAL_INDOOR_SENSOR_IPS
        ids = config.OUTDOOR_SENSOR_IDS if outdoor else config.INDOOR_SENSOR_IDS
        self.sources = []
        local = sensors.LocalSensors()
        if config.USE_LOCAL_SENSORS and host:
            self.sources.append(
                Source(lambda: local.airgradient(host), config.LOCAL_POLL_INTERVAL, config.LOCAL_MAX_AGE)
            )
        if config.USE_LOCAL_SENSORS and ips:
            self.sources.append(Source(lambda: local.purpleair(ips), config.LOCAL_POLL_INTERVAL, config.LOCAL_MAX_AGE))
        if outdoor and (config.AIRGRADIENT_FALLBACK_IDS or config.NEARBY_CENTER):
            self.sources.append(Source(sensors.outdoor_backup, config.MAP_POLL_INTERVAL, config.MAP_MAX_AGE))
        if ids and config.PURPLE_AIR_API_KEY.strip():
            self.sources.append(
                Source(lambda: sensors.purpleair_api(ids, outdoor), config.API_POLL_INTERVAL, config.API_MAX_AGE)
            )
        self.source = "Unavailable"
        self.last_update = None

    def read(self, force: bool = False) -> float:
        # A cached higher-priority reading still wins. As soon as a poll fails,
        # discard it and try the next source within the same control cycle.
        for index, source in enumerate(self.sources):
            reading = source.poll(force)
            if reading is not None:
                if self.source != reading.source:
                    # A new outage must not inherit a prior outage's backoff.
                    for backup in self.sources[index + 1 :]:
                        backup.reset()
                self.source = reading.source
                self.last_update = reading.measured_at
                return reading.aqi
        self.source = "Unavailable"
        return -1
