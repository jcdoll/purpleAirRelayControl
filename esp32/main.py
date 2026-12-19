import time

import config
import machine
import settings
from air_quality import AirQuality
from display_manager import DisplayManager
from google_logger import GoogleFormsLogger
from led_manager import LEDManager
from machine import WDT
from mqtt_client import MQTTManager
from ventilation import VentilationController
from wifi_manager import WiFiManager

from utils.error_handling import print_exception
from utils.status_display import print_sensor_status, print_startup_banner, print_system_info


def iso_utc(timestamp: int | None) -> str | None:
    # Avoid inventing a timestamp before the ESP32 has a clock.
    if timestamp is None:
        return None
    t = time.gmtime(timestamp)
    if t[0] < 2024:
        return None
    return f"{t[0]:04d}-{t[1]:02d}-{t[2]:02d}T{t[3]:02d}:{t[4]:02d}:{t[5]:02d}+00:00"


def sync_ntp() -> None:
    try:
        import ntptime

        ntptime.settime()
        print(f"NTP sync ok: {iso_utc(int(time.time()))}")
    except Exception as e:
        print(f"NTP sync failed: {type(e).__name__}")


def initialize_components() -> tuple[DisplayManager, LEDManager, WiFiManager]:
    print_startup_banner()
    settings.load(config)
    display = DisplayManager()
    led = LEDManager()
    display.show_message("Starting up...")
    led.set_status_led("wifi_connecting")
    wifi = WiFiManager()
    if not wifi.connect():
        display.show_error("WiFi Failed!")
        led.set_status_led("error")
        time.sleep(5)
        machine.reset()
    led.set_status_led("wifi_connected")
    sync_ntp()
    return display, led, wifi


def main() -> None:
    wdt = WDT(timeout=config.WATCHDOG_TIMEOUT) if config.WATCHDOG_TIMEOUT > 0 else None
    display, led, wifi = initialize_components()
    ventilation = VentilationController()
    outdoor = AirQuality(outdoor=True)
    indoor = AirQuality(outdoor=False)
    logger = GoogleFormsLogger()

    refresh_requested = False

    def on_refresh() -> None:
        nonlocal refresh_requested
        refresh_requested = True

    mqtt = MQTTManager(
        mode_callback=ventilation.set_mode,
        threshold_callback=lambda name, value: settings.save(name, value, config),
        refresh_callback=on_refresh,
    )
    error_count = 0
    last_memory_check = 0
    last_sync_attempt = time.time()
    prev_status = None
    last_published = None

    while True:
        try:
            if wdt is not None:
                wdt.feed()

            if not wifi.is_connected():
                led.set_status_led("wifi_connecting")
                wifi.reconnect()
                led.set_status_led("wifi_connected" if wifi.is_connected() else "error")

            # Public station freshness needs UTC. Retry after a failed boot sync.
            if time.gmtime()[0] < 2024 and time.time() - last_sync_attempt >= config.MAP_POLL_INTERVAL:
                sync_ntp()
                last_sync_attempt = time.time()

            mqtt.check_messages()
            if not mqtt.connected:
                last_published = None

            force = refresh_requested
            refresh_requested = False
            outdoor_aqi = outdoor.read(force)
            indoor_aqi = indoor.read(force)
            ventilation.update(outdoor_aqi, indoor_aqi)
            status = ventilation.get_status()
            current = (
                outdoor_aqi,
                indoor_aqi,
                outdoor.source,
                indoor.source,
                status["mode"],
                status["enabled"],
                status["reason"],
            )
            if current != prev_status:
                print_sensor_status(outdoor_aqi, indoor_aqi, status, outdoor.source, indoor.source)
                prev_status = current

            state = (current, outdoor.last_update, config.AQI_ENABLE_THRESHOLD, config.AQI_DISABLE_THRESHOLD)
            if mqtt.connected and state != last_published:
                mqtt.publish_state(
                    status["mode"],
                    status["enabled"],
                    outdoor_aqi,
                    indoor_aqi,
                    status["reason"],
                    aqi_enable_threshold=config.AQI_ENABLE_THRESHOLD,
                    aqi_disable_threshold=config.AQI_DISABLE_THRESHOLD,
                    last_update=iso_utc(outdoor.last_update),
                    outdoor_source=outdoor.source,
                )
                last_published = state if mqtt.connected else None

            display.update_display(outdoor_aqi, indoor_aqi, ventilation, wifi)
            led.set_status_led("vent_on" if status["enabled"] else "vent_off")
            logger.log(outdoor_aqi, indoor_aqi, status["mode"], status["enabled"], status["reason"])

            if config.MEMORY_DEBUG and time.time() - last_memory_check > 60:
                last_memory_check = time.time()
                print_system_info(wifi)

            error_count = 0
            time.sleep(1)

        except KeyboardInterrupt:
            print("\nShutdown requested")
            display.show_message("Shutting down...")
            led.set_status_led("off")
            break

        except Exception as e:
            error_count += 1
            print_exception(e, "Main loop")

            display.show_error("System Error")

            if error_count > 10:
                print("Too many errors, resetting...")
                time.sleep(5)
                machine.reset()

            time.sleep(1)


# Run main application
if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Fatal error: {e}")
        machine.reset()
