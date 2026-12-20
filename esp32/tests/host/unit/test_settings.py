import importlib
import sys
import time
from pathlib import Path
from unittest.mock import Mock

import config
import pytest
import settings
from ventilation import VentilationController


@pytest.fixture(autouse=True)
def isolate_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give each simulated boot its own filesystem and initial settings."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "AQI_ENABLE_THRESHOLD", 120)
    monkeypatch.setattr(config, "AQI_DISABLE_THRESHOLD", 130)


def test_mqtt_slider_values(monkeypatch: pytest.MonkeyPatch) -> None:
    """Accept whole decimal payloads, but never truncate a fractional edit."""
    broker = Mock()
    monkeypatch.setitem(sys.modules, "umqtt.simple", Mock())
    mqtt = importlib.import_module("mqtt_client")
    monkeypatch.setattr(mqtt, "MQTTClient", Mock(return_value=broker))
    monkeypatch.setattr(config, "MQTT_BROKER", "test")
    manager = mqtt.MQTTManager(threshold_callback=lambda key, value: settings.save(key, value, config))
    assert manager.connect()
    receive = broker.set_callback.call_args.args[0]
    receive(b"purpleair/threshold_enable/set", b"100.0")
    receive(b"purpleair/threshold_disable/set", b"140")
    receive(b"purpleair/threshold_enable/set", b"-0.5")
    receive(b"purpleair/threshold_disable/set", b"500.9")
    receive(b"purpleair/threshold_enable/set", b"140")
    assert (config.AQI_ENABLE_THRESHOLD, config.AQI_DISABLE_THRESHOLD) == (100, 140)


@pytest.mark.parametrize("enable", [130, 135])
def test_overlapping_sliders_cannot_cycle_relay(enable: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """At a steady AQI the relay must stay off even after the timer expires."""
    assert not settings.save("AQI_ENABLE_THRESHOLD", enable, config)
    settings.load(config)
    controller = VentilationController()
    now = 1000
    monkeypatch.setattr(time, "time", lambda: now)
    for _ in range(4):
        controller.update(130)
        assert not controller.get_status()["enabled"]
        now += 120


@pytest.mark.parametrize(
    "saved",
    [
        "null",
        "[]",
        "{",
        '{"AQI_DISABLE_THRESHOLD":false}',
        '{"AQI_ENABLE_THRESHOLD":"90"}',
        '{"AQI_ENABLE_THRESHOLD":-1}',
        '{"AQI_DISABLE_THRESHOLD":501}',
        '{"AQI_ENABLE_THRESHOLD":105,"AQI_DISABLE_THRESHOLD":100}',
    ],
)
def test_bad_settings_leave_both_defaults(saved: str) -> None:
    """A damaged file or invalid pair must not prevent boot or apply half a change."""
    Path("settings.json").write_text(saved)
    settings.load(config)
    assert (config.AQI_ENABLE_THRESHOLD, config.AQI_DISABLE_THRESHOLD) == (120, 130)


def test_update_legacy_settings_and_reboot() -> None:
    """A rejected edit leaves the previously saved pair intact across reboot."""
    Path("settings.json").write_text('{"AQI_ENABLE_THRESHOLD":0}')
    settings.load(config)
    assert settings.save("AQI_DISABLE_THRESHOLD", 500, config)
    assert not settings.save("AQI_DISABLE_THRESHOLD", 0, config)
    config.AQI_ENABLE_THRESHOLD, config.AQI_DISABLE_THRESHOLD = 120, 130
    settings.load(config)
    assert (config.AQI_ENABLE_THRESHOLD, config.AQI_DISABLE_THRESHOLD) == (0, 500)


def test_write_failure_keeps_active_settings() -> None:
    """An unavailable settings file must not silently change the running relay."""
    Path("settings.json").mkdir()
    assert not settings.save("AQI_ENABLE_THRESHOLD", 90, config)
    assert config.AQI_ENABLE_THRESHOLD == 120
