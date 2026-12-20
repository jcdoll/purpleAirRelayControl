import importlib
import json
import sys
import time
from unittest.mock import Mock
from urllib.parse import parse_qs

import config
import machine
import pytest
import urequests
from google_logger import GoogleFormsLogger
from ventilation import VentilationController


def test_end_to_end_decision() -> None:
    """High AQI keeps the relay off, and clean air enables it."""
    controller = VentilationController()
    controller.update(outdoor_aqi=150)
    assert controller.ventilation_enabled is False
    controller.update(outdoor_aqi=50)
    assert controller.ventilation_enabled is True


def test_station_outage_and_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run the actual control loop and MQTT publisher with simulated devices and clock."""
    start = 1780315200  # 2026-06-01 noon UTC
    tick = 0
    monkeypatch.setattr(time, "time", lambda: start + tick)
    broker = Mock()
    monkeypatch.setattr(machine, "WDT", Mock(), raising=False)
    monkeypatch.setitem(sys.modules, "umqtt.simple", Mock())
    monkeypatch.setattr(importlib.import_module("mqtt_client"), "MQTTClient", Mock(return_value=broker))
    monkeypatch.setattr(config, "MQTT_BROKER", "mqtt.test")
    monkeypatch.setattr(config, "GOOGLE_FORMS_ENABLED", False)
    monkeypatch.setattr(config, "AIRGRADIENT_OUTDOOR_HOST", "outside.test")
    monkeypatch.setattr(config, "AIRGRADIENT_FALLBACK_IDS", [55])
    monkeypatch.setattr(config, "AIRGRADIENT_HOME_ID", None)
    monkeypatch.setattr(config, "NEARBY_CENTER", None)
    monkeypatch.setattr(config, "LOCAL_OUTDOOR_SENSOR_IPS", [])
    monkeypatch.setattr(config, "OUTDOOR_SENSOR_IDS", [])
    monkeypatch.setattr(config, "AIRGRADIENT_INDOOR_HOST", "")
    monkeypatch.setattr(config, "LOCAL_INDOOR_SENSOR_IPS", ["inside.test"])

    def get(url: str, **kwargs: object) -> Mock:
        """Simulate clean air, sensor failure, wildfire smoke, complete outage, recovery."""
        result = Mock(status_code=200)
        if url == "http://inside.test/json":
            result.json.return_value = {"pm2_5_atm": 0 if tick < 480 else 12}
        elif url == "http://outside.test/measures/current":
            if 60 <= tick < 600:
                raise OSError("offline")
            result.json.return_value = {"pm02": 12}
        elif url.endswith("/locations/55/measures/current"):
            if tick >= 420:
                raise OSError("offline")
            result.json.return_value = {
                "locationId": 55,
                "pm25": 12 if tick < 110 else 55.4,
                "measuredAt": "2026-06-01T12:00:00.000Z" if tick < 110 else "2026-06-01T12:01:45.000Z",
            }
        else:
            raise AssertionError(url)
        return result

    monkeypatch.setattr(urequests, "get", get)
    app = importlib.import_module("main")
    display = Mock()
    monkeypatch.setattr(app, "initialize_components", lambda: (display, Mock(), Mock()))
    elapsed = iter([1, 60, 110, 120, 420, 480, 600, 660])

    def advance(seconds: float) -> None:
        """Request a refresh during failover, then simulate the next scheduled polls."""
        nonlocal tick
        tick = next(elapsed, -1)
        if tick < 0:
            raise KeyboardInterrupt
        if tick == 110:
            broker.set_callback.call_args.args[0](b"purpleair/refresh/press", b"PRESS")

    monkeypatch.setattr(time, "sleep", advance)
    app.main()
    display.show_error.assert_not_called()
    states = [json.loads(call.args[1]) for call in broker.publish.call_args_list if call.args[0] == "purpleair/state"]
    assert any(s["outdoor_source"] == "AirGradient map #55" and s["outdoor_aqi"] == 50 for s in states)
    smoke = [s for s in states if s["outdoor_aqi"] == 150]
    assert [s["vent"] for s in smoke] == ["ON", "OFF"]
    assert smoke[0]["last_update"] == "2026-06-01T12:01:45+00:00"
    missing = [s for s in states if s["outdoor_aqi"] is None]
    assert [s["indoor_aqi"] for s in missing] == [0, 50]
    assert all(s["last_update"] == smoke[0]["last_update"] and s["vent"] == "OFF" for s in missing)
    assert states[-1]["outdoor_source"] == "AirGradient local"
    assert states[-1]["vent"] == "ON"
    assert states[-1]["last_update"] == "2026-06-01T12:11:00+00:00"


def test_forms_toggle_zero_and_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    """D2 controls the existing logger. Even failed posts obey the logging interval."""
    controller = VentilationController()
    monkeypatch.setattr(config, "GOOGLE_FORMS_ENABLED", False)
    monkeypatch.setattr(config, "GOOGLE_FORMS_URL", "https://forms.test/example")
    post = Mock(return_value=Mock(status_code=503))
    monkeypatch.setattr(urequests, "post", post, raising=False)
    logger = GoogleFormsLogger()
    assert not logger.log(0, -1, "PURPLEAIR", True, "Clean & dry")
    post.assert_not_called()
    controller.button_flags[2] = True
    controller.update(0)
    assert not logger.log(0, -1, "PURPLEAIR", True, "Clean & dry")
    post.return_value.close.assert_called_once()
    fields = parse_qs(post.call_args.kwargs["data"].decode())
    assert fields["entry.1205406470"] == ["0"]
    assert fields["entry.1516636704"] == ["N/A"]
    assert fields["entry.589349670"] == ["Clean & dry"]
    assert not logger.log(0, -1, "PURPLEAIR", True, "Clean & dry")
    post.assert_called_once()
    later = time.time() + config.LOG_INTERVAL
    monkeypatch.setattr(time, "time", lambda: later)
    post.return_value.status_code = 200
    assert logger.log(0, -1, "PURPLEAIR", True, "Clean & dry")


def test_mqtt_idle_backup_and_reconnect(monkeypatch: pytest.MonkeyPatch) -> None:
    """An unchanged station must not leave the broker idle past its keepalive."""
    monkeypatch.setitem(sys.modules, "umqtt.simple", Mock())
    mqtt = importlib.import_module("mqtt_client")
    monkeypatch.setattr(config, "MQTT_BROKER", "mqtt.test")
    client = Mock()
    factory = Mock(return_value=client)
    monkeypatch.setattr(mqtt, "MQTTClient", factory)
    clock = 1000
    monkeypatch.setattr(time, "time", lambda: clock)
    manager = mqtt.MQTTManager()
    assert manager.connect()
    interval = factory.call_args.kwargs["keepalive"]
    last_ping = clock
    sent = client.publish.call_count
    for clock in range(1001, 1301):
        manager.check_messages()
        if client.ping.called:
            last_ping = clock
            client.ping.reset_mock()
        assert clock - last_ping < interval
    assert client.publish.call_count == sent
    client.ping.side_effect = OSError()
    clock += interval
    manager.check_messages()
    assert not manager.connected
    clock += 30
    manager.check_messages()
    assert manager.connected
    assert client.connect.call_count == 2
