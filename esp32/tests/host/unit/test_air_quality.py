import io
import json
import time
from datetime import datetime, timezone
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import config
import pytest
import urequests
from air_quality import AirQuality
from sensors import pm25_to_aqi

NOW = 1780315200  # 2026-06-01 12:00 UTC
HOME = "http://outdoor.test/measures/current"
NEIGHBOR = "https://map-data.airgradient.com/map/api/v1/locations/20/measures/current"


def response(data: object, status: int = 200) -> Mock:
    """Simulate the HTTP response methods used by the firmware."""
    result = Mock(status_code=status)
    result.json.return_value = data
    result.raw = io.BytesIO(json.dumps(data).encode())
    return result


def station(station_id: int, pm: float, age: int = 30, latitude: float = 37.01) -> dict:
    """Build a timestamped public outdoor observation."""
    return {
        "locationId": station_id,
        "pm25": pm,
        "measuredAt": datetime.fromtimestamp(NOW - age, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "latitude": latitude,
        "longitude": -122.0,
    }


@pytest.fixture
def http(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Start each case with a local AirGradient and no other stations."""
    monkeypatch.setattr(time, "time", lambda: NOW)
    monkeypatch.setattr(config, "AIRGRADIENT_OUTDOOR_HOST", "outdoor.test")
    monkeypatch.setattr(config, "AIRGRADIENT_INDOOR_HOST", "")
    monkeypatch.setattr(config, "LOCAL_OUTDOOR_SENSOR_IPS", [])
    monkeypatch.setattr(config, "LOCAL_INDOOR_SENSOR_IPS", [])
    monkeypatch.setattr(config, "OUTDOOR_SENSOR_IDS", [])
    monkeypatch.setattr(config, "INDOOR_SENSOR_IDS", [])
    monkeypatch.setattr(config, "AIRGRADIENT_FALLBACK_IDS", [])
    monkeypatch.setattr(config, "AIRGRADIENT_HOME_ID", None)
    monkeypatch.setattr(config, "NEARBY_CENTER", None)
    get = Mock()
    monkeypatch.setattr(urequests, "get", get)
    return get


@pytest.mark.parametrize(
    "pm, expected",
    [(0, 0), (12, 50), (35.4, 100), (55.4, 150), (150.4, 200), (250.4, 300), (350.4, 400), (500.4, 500), (800, 500)],
)
def test_controller_scale(pm: float, expected: int) -> None:
    """Check the scale already used by the relay thresholds."""
    assert pm25_to_aqi(pm) == pytest.approx(expected)


def test_mixed_local_sensors(http: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    """Compensation, a true zero and the indoor PurpleAir stay independent."""
    config.LOCAL_INDOOR_SENSOR_IPS = ["indoor.test"]
    endpoints = {
        HOME: {"pm02Compensated": 0, "pm02": 12},
        "http://indoor.test/json": {"pm2_5_atm": 35.4},
    }
    http.side_effect = lambda url, **kwargs: response(endpoints[url])
    outdoor = AirQuality(outdoor=True)
    assert outdoor.read() == 0
    assert AirQuality(outdoor=False).read() == 100
    endpoints[HOME] = {"pm02": 55.4}
    assert outdoor.read(force=True) == 150
    monkeypatch.setattr(config, "AIRGRADIENT_INDOOR_HOST", "indoor-ag.test")
    endpoints["http://indoor-ag.test/measures/current"] = {"pm02": 12}
    assert AirQuality(outdoor=False).read() == 50


@pytest.mark.parametrize("bad", [None, -1, False, "NaN", "inf", [], "broken"])
def test_invalid_primary_uses_configured_neighbor(http: Mock, bad: object) -> None:
    """A malformed PM reading must never represent clean air."""
    config.AIRGRADIENT_FALLBACK_IDS = [20]
    http.side_effect = [response({"pm02": bad}), response(station(20, 55.4))]
    outside = AirQuality(outdoor=True)
    assert outside.read() == 150
    assert outside.last_update == NOW - 30
    assert outside.source == "AirGradient map #20"
    assert http.call_args.args[0] == NEIGHBOR


def test_local_priority_failure_expiration_and_recovery(http: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    """Catch the prior one-second overwrite and indefinite last-good cache."""
    config.AIRGRADIENT_FALLBACK_IDS = [20]
    primary = response({"pm02": 12})
    broken = response({})
    broken.json.side_effect = ValueError("not JSON")
    backup = response(station(20, 55.4))
    http.side_effect = [primary, broken, backup, OSError(), response({}, 503), response({"pm02": 0})]
    outside = AirQuality(outdoor=True)
    assert outside.read() == 50
    monkeypatch.setattr(time, "time", lambda: NOW + 1)
    assert outside.read() == 50
    assert outside.last_update == NOW
    assert http.call_count == 1
    monkeypatch.setattr(time, "time", lambda: NOW + 60)
    assert outside.read() == 150
    for result in (primary, broken, backup):
        result.close.assert_called_once()
    monkeypatch.setattr(time, "time", lambda: NOW + 86400)
    assert outside.read() == -1
    assert outside.source == "Unavailable"
    assert outside.last_update == NOW - 30
    assert outside.read(force=True) == 0
    assert outside.source == "AirGradient local"


def test_nearest_valid_independent_station(http: Mock) -> None:
    """Reject home, stale, future, invalid and distant entries before ranking."""
    config.NEARBY_CENTER = (37, -122)
    config.AIRGRADIENT_HOME_ID = 1
    config.AIRGRADIENT_FALLBACK_IDS = [1, 20]
    rows = [
        station(9, 150.4, latitude=37.5),
        station(7, 12, latitude=37.07),
        station(1, 0),
        station(2, 0, age=901),
        station(3, -1),
        station(4, 0, age=-120),
        {"locationId": 5, "latitude": 37, "longitude": -122, "pm25": 0},
        station(6, 55.4, latitude=37.02),
    ]
    http.side_effect = [OSError(), response(station(20, 0, age=5000)), response({"data": rows})]
    outside = AirQuality(outdoor=True)
    assert outside.read() == 150
    assert outside.source == "AirGradient map #6"
    url = urlsplit(http.call_args.args[0])
    assert url.path == "/map/api/v1/measurements/current/area"
    query = parse_qs(url.query)
    assert query["measure"] == ["pm25"]
    assert float(query["xmin"][0]) < -122 < float(query["xmax"][0])
    assert float(query["ymin"][0]) < 37 < float(query["ymax"][0])
    assert "X-API-Key" not in http.call_args.kwargs["headers"]
    assert AirQuality(outdoor=False).read() == -1
    assert http.call_count == 3


def test_bounded_map_and_cache_age(http: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    """An almost-expired backup cannot be reused for a full polling interval."""
    config.NEARBY_CENTER = (37, -122)
    large = response({"data": [station(1, 0)], "padding": "x" * 20000})
    http.side_effect = [
        OSError(),
        response({"data": [station(10, 35.4, age=890)]}),
        large,
        OSError(),
        response({"data": [station(10, 0, latitude=37.2)]}),
    ]
    outside = AirQuality(outdoor=True)
    assert outside.read() == 100
    monkeypatch.setattr(time, "time", lambda: NOW + 10)
    assert outside.read() == -1
    large.close.assert_called_once()
    assert outside.read(force=True) == -1


def test_purpleair_local_to_api_and_back(http: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    """Existing local averages win over the paid API until every local fails."""
    config.AIRGRADIENT_OUTDOOR_HOST = ""
    config.LOCAL_OUTDOOR_SENSOR_IPS = ["first", "second"]
    config.OUTDOOR_SENSOR_IDS = [1, 2, 3, 4, 5]
    monkeypatch.setattr(config, "PURPLE_AIR_API_KEY", "test-key")
    payload = {
        "fields": ["sensor_index", "last_seen", "location_type", "pm2.5_10minute"],
        "data": [
            [1, NOW, 0, 30.8],
            [2, NOW - 30, 0, 40],
            [3, NOW, 1, 0],
            [4, NOW, 0, -1],
            [5, NOW - 4000, 0, 0],
            [6, NOW, 0, 0],
            None,
            [1],
        ],
    }
    http.side_effect = [
        response({"pm2_5_atm": "12"}),
        response({"pm2.5_aqi": 100}),
        OSError(),
        response({}, 500),
        response(payload),
        OSError(),
        OSError(),
        response({"pm2.5_aqi": 0}),
        OSError(),
    ]
    outside = AirQuality(outdoor=True)
    assert outside.read() == 75
    monkeypatch.setattr(time, "time", lambda: NOW + 60)
    assert outside.read() == pytest.approx(100)
    assert outside.source == "PurpleAir API"
    assert http.call_args.kwargs["headers"]["X-API-Key"] == "test-key"
    assert parse_qs(urlsplit(http.call_args.args[0]).query)["show_only"] == ["1,2,3,4,5"]
    monkeypatch.setattr(time, "time", lambda: NOW + 120)
    assert outside.read() == pytest.approx(100)
    assert outside.last_update == NOW - 30
    monkeypatch.setattr(time, "time", lambda: NOW + 180)
    assert outside.read() == 0
    assert outside.source == "PurpleAir local"


def test_frozen_counter_and_return_after_short_recovery(http: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    """A frozen monitor looks healthy over HTTP. A new outage must query the backup immediately."""
    config.AIRGRADIENT_FALLBACK_IDS = [20]
    frozen = response({"pm02": 12, "boot": 8})
    http.side_effect = [
        frozen,
        frozen,
        frozen,
        frozen,
        response(station(20, 55.4)),
        response({"pm02": 12, "boot": 9}),
        OSError(),
        response(station(20, 35.4)),
    ]
    outside = AirQuality(outdoor=True)
    for elapsed, expected in [(0, 50), (60, 50), (120, 50), (180, 150), (240, 50), (300, 100)]:
        monkeypatch.setattr(time, "time", lambda seconds=elapsed: NOW + seconds)
        assert outside.read() == expected


def test_unsynced_clock_keeps_local_only(http: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    """An unset clock cannot establish public reading freshness."""
    config.AIRGRADIENT_FALLBACK_IDS = [20]
    monkeypatch.setattr(time, "time", lambda: 50)
    http.side_effect = [OSError(), response({"pm02": 0})]
    outside = AirQuality(outdoor=True)
    assert outside.read() == -1
    assert outside.read(force=True) == 0
    assert all(call.args[0] == HOME for call in http.call_args_list)
