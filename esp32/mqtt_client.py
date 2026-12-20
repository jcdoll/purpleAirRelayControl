# MQTT client for Home Assistant integration
#
# Publish changes and listen for commands. Retry broker failures while local control continues.
#
# See esp32/docs/home_assistant.md for setup + usage.

import json
import time

import config
from umqtt.simple import MQTTClient

DEVICE_ID = "purpleair_relay"
DEVICE_NAME = "PurpleAir Relay"
DISCOVERY_PREFIX = "homeassistant"

STATE_TOPIC = "purpleair/state"
AVAILABILITY_TOPIC = "purpleair/availability"

CMD_MODE_TOPIC = "purpleair/mode/set"
CMD_REFRESH_TOPIC = "purpleair/refresh/press"
CMD_THR_ENABLE_TOPIC = "purpleair/threshold_enable/set"
CMD_THR_DISABLE_TOPIC = "purpleair/threshold_disable/set"

VALID_MODES = ("OFF", "ON", "PURPLEAIR")
RECONNECT_INTERVAL_S = 30
KEEPALIVE_S = 60


class MQTTManager:
    def __init__(self, mode_callback=None, threshold_callback=None, refresh_callback=None):
        # Callbacks (all optional):
        #   mode_callback(mode_str)             -- new mode requested
        #   threshold_callback(name, int_value) -- threshold change requested
        #   refresh_callback()                  -- force-refresh button pressed
        self.mode_callback = mode_callback
        self.threshold_callback = threshold_callback
        self.refresh_callback = refresh_callback
        self.client: MQTTClient | None = None
        self.connected = False
        self.last_connect_attempt = 0
        self.last_sent = 0

    def is_enabled(self):
        return bool(getattr(config, "MQTT_BROKER", ""))

    def _build_client(self):
        user = getattr(config, "MQTT_USER", "") or None
        password = getattr(config, "MQTT_PASSWORD", "") or None
        return MQTTClient(
            client_id=DEVICE_ID,
            server=config.MQTT_BROKER,
            port=getattr(config, "MQTT_PORT", 1883),
            user=user,
            password=password,
            keepalive=KEEPALIVE_S,
        )

    def _on_message(self, topic, msg):
        try:
            topic_str = topic.decode() if isinstance(topic, (bytes, bytearray)) else topic
            msg_str = msg.decode() if isinstance(msg, (bytes, bytearray)) else msg
            msg_str = msg_str.strip()

            if topic_str == CMD_MODE_TOPIC:
                mode = msg_str.upper()
                if mode in VALID_MODES and self.mode_callback:
                    self.mode_callback(mode)
                    print(f"MQTT cmd: mode -> {mode}")
            elif topic_str in (CMD_THR_ENABLE_TOPIC, CMD_THR_DISABLE_TOPIC) and self.threshold_callback:
                number = float(msg_str)
                value = int(number)
                if number != value:
                    print("Ignoring fractional AQI threshold")
                    return
                key = "AQI_ENABLE_THRESHOLD" if topic_str == CMD_THR_ENABLE_TOPIC else "AQI_DISABLE_THRESHOLD"
                self.threshold_callback(key, value)
            elif topic_str == CMD_REFRESH_TOPIC and self.refresh_callback:
                self.refresh_callback()
                print("MQTT cmd: refresh")
            else:
                print(f"MQTT msg ignored: topic={topic_str} msg={msg_str}")
        except Exception as e:
            print(f"MQTT message handler error: {type(e).__name__}: {e}")

    def connect(self):
        if not self.is_enabled():
            return False
        try:
            self.client = self._build_client()
            self.client.set_last_will(AVAILABILITY_TOPIC, b"offline", retain=True, qos=0)
            self.client.set_callback(self._on_message)
            self.client.connect()
            for topic in (CMD_MODE_TOPIC, CMD_THR_ENABLE_TOPIC, CMD_THR_DISABLE_TOPIC, CMD_REFRESH_TOPIC):
                self.client.subscribe(topic)
            self.client.publish(AVAILABILITY_TOPIC, b"online", retain=True, qos=0)
            self.last_sent = time.time()
            self.connected = True
            print(f"MQTT connected to {config.MQTT_BROKER}:{getattr(config, 'MQTT_PORT', 1883)}")
            self._publish_discovery()
            return True
        except Exception as e:
            print(f"MQTT connect failed: {type(e).__name__}: {e}")
            self.connected = False
            self.client = None
            return False

    def _publish_discovery(self) -> None:
        if self.client is None:
            return
        device = {
            "identifiers": [DEVICE_ID],
            "name": DEVICE_NAME,
            "model": "ESP32-S3 Reverse TFT Feather",
            "manufacturer": "DIY",
        }
        entities = (
            (
                "select",
                "mode",
                "Mode",
                {"command_topic": CMD_MODE_TOPIC, "options": list(VALID_MODES), "icon": "mdi:fan"},
            ),
            (
                "binary_sensor",
                "vent",
                "Ventilation",
                {"payload_on": "ON", "payload_off": "OFF", "device_class": "running"},
            ),
            ("sensor", "outdoor_aqi", "Outdoor AQI", {"icon": "mdi:weather-windy"}),
            ("sensor", "indoor_aqi", "Indoor AQI", {"icon": "mdi:home-thermometer"}),
            ("sensor", "reason", "Reason", {"icon": "mdi:information-outline"}),
            ("sensor", "outdoor_source", "Outdoor Source", {"entity_category": "diagnostic"}),
            (
                "sensor",
                "last_update",
                "Last AQI Update",
                {"device_class": "timestamp", "entity_category": "diagnostic"},
            ),
            (
                "number",
                "threshold_enable",
                "AQI Enable Threshold",
                {"command_topic": CMD_THR_ENABLE_TOPIC, "icon": "mdi:fan-plus"},
            ),
            (
                "number",
                "threshold_disable",
                "AQI Disable Threshold",
                {"command_topic": CMD_THR_DISABLE_TOPIC, "icon": "mdi:fan-off"},
            ),
            (
                "button",
                "refresh",
                "Refresh AQI",
                {"command_topic": CMD_REFRESH_TOPIC, "icon": "mdi:refresh", "entity_category": "config"},
            ),
        )
        for component, slug, name, options in entities:
            payload = {
                "name": name,
                "unique_id": DEVICE_ID + "_" + slug,
                "availability_topic": AVAILABILITY_TOPIC,
                "device": device,
            }
            payload.update(options)
            if component != "button":
                field = {
                    "threshold_enable": "aqi_enable_threshold",
                    "threshold_disable": "aqi_disable_threshold",
                }.get(slug, slug)
                payload["state_topic"] = STATE_TOPIC
                payload["value_template"] = "{{ value_json." + field + " }}"
            if slug in ("outdoor_aqi", "indoor_aqi"):
                payload.update(state_class="measurement", device_class="aqi", unit_of_measurement="AQI")
            if component == "number":
                payload.update(
                    min=0,
                    max=500,
                    step=5,
                    mode="slider",
                    device_class="aqi",
                    unit_of_measurement="AQI",
                    entity_category="config",
                )
            topic = f"{DISCOVERY_PREFIX}/{component}/{DEVICE_ID}/{slug}/config"
            try:
                self.client.publish(topic, json.dumps(payload).encode(), retain=True, qos=0)
            except Exception as e:
                print(f"MQTT discovery publish failed for {slug}: {type(e).__name__}: {e}")
                self.connected = False
                return
        print("MQTT discovery published")

    def publish_state(
        self,
        mode: str,
        vent_enabled: bool,
        outdoor_aqi: float,
        indoor_aqi: float,
        reason: str,
        aqi_enable_threshold: int | None = None,
        aqi_disable_threshold: int | None = None,
        last_update: str | None = None,
        outdoor_source: str = "Unavailable",
    ) -> None:
        if not self.connected or self.client is None:
            return
        payload = {
            "mode": mode,
            "vent": "ON" if vent_enabled else "OFF",
            "outdoor_aqi": int(outdoor_aqi) if outdoor_aqi is not None and outdoor_aqi >= 0 else None,
            "indoor_aqi": int(indoor_aqi) if indoor_aqi is not None and indoor_aqi >= 0 else None,
            "reason": reason,
            "aqi_enable_threshold": aqi_enable_threshold,
            "aqi_disable_threshold": aqi_disable_threshold,
            "last_update": last_update,
            "outdoor_source": outdoor_source,
        }
        try:
            self.client.publish(STATE_TOPIC, json.dumps(payload).encode(), retain=True, qos=0)
            self.last_sent = time.time()
        except Exception as e:
            print(f"MQTT publish failed: {type(e).__name__}: {e}")
            self.connected = False

    def check_messages(self) -> None:
        if not self.is_enabled():
            return
        if not self.connected or self.client is None:
            now = time.time()
            if now - self.last_connect_attempt >= RECONNECT_INTERVAL_S:
                self.last_connect_attempt = now
                self.connect()
            return
        try:
            # Remote backups can stay unchanged for many keepalive intervals.
            now = time.time()
            if not 0 <= now - self.last_sent < KEEPALIVE_S // 2:
                self.client.ping()
                self.last_sent = now
            self.client.check_msg()
        except Exception as e:
            print(f"MQTT check_msg failed: {type(e).__name__}: {e}")
            self.connected = False
