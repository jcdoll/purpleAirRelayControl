# Status display utilities for ESP32 MicroPython
# Shared status printing and formatting functions


def print_sensor_status(outdoor_aqi: float, indoor_aqi: float, status: dict, outdoor: str, indoor: str) -> None:
    vent = "ON" if status["enabled"] else "OFF"
    print(
        f"Outdoor {format_aqi_value(outdoor_aqi)} ({outdoor}), indoor {format_aqi_value(indoor_aqi)} ({indoor})"
        f" | {status['mode']} {vent} | {status['reason']}"
    )


def print_system_info(wifi_manager=None, memory_info=True):
    print("--- System Status ---")

    if wifi_manager and wifi_manager.is_connected():
        print("  WiFi: Connected")
        print(f"    IP: {wifi_manager.get_ip()}")
        print(f"    Signal: {wifi_manager.get_rssi()} dBm")
    else:
        print("  WiFi: Disconnected")

    if memory_info:
        try:
            import gc

            gc.collect()
            free_mem = gc.mem_free()
            used_mem = gc.mem_alloc()
            print(f"  Memory: Free={free_mem/1024:.1f}KB, Used={used_mem/1024:.1f}KB")
        except Exception:
            print("  Memory: Information unavailable")


def format_aqi_value(aqi_value: float, decimal_places: int = 1) -> str:
    if aqi_value < 0:
        return "---"
    return ("%." + str(decimal_places) + "f") % aqi_value


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{int(seconds)}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        remaining_seconds = int(seconds % 60)
        return f"{minutes}m {remaining_seconds}s"
    else:
        hours = int(seconds // 3600)
        remaining_minutes = int((seconds % 3600) // 60)
        return f"{hours}h {remaining_minutes}m"


def print_startup_banner() -> None:
    print("=" * 40)
    print("Air Quality Relay Control - ESP32 MicroPython")
    print("=" * 40)


def print_separator(char: str = "-", length: int = 40) -> None:
    print(char * length)
