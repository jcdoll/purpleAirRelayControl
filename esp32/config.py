# Configuration for PurpleAir Relay Control System
# ESP32-S3 MicroPython Implementation

# Import secrets from separate file (not in git)
try:
    import secrets as _secrets
except ImportError:
    print("Copy secrets_template.py to secrets.py and add your credentials")
    _secrets = None

WIFI_SSID = getattr(_secrets, "WIFI_SSID", "")
WIFI_PASSWORD = getattr(_secrets, "WIFI_PASSWORD", "")
PURPLE_AIR_API_KEY = getattr(_secrets, "PURPLE_AIR_API_KEY", "")
OUTDOOR_SENSOR_IDS = getattr(_secrets, "OUTDOOR_SENSOR_IDS", [])
INDOOR_SENSOR_IDS = getattr(_secrets, "INDOOR_SENSOR_IDS", [])
LOCAL_OUTDOOR_SENSOR_IPS = getattr(_secrets, "LOCAL_OUTDOOR_SENSOR_IPS", [])
LOCAL_INDOOR_SENSOR_IPS = getattr(_secrets, "LOCAL_INDOOR_SENSOR_IPS", [])
AIRGRADIENT_OUTDOOR_HOST = getattr(_secrets, "AIRGRADIENT_OUTDOOR_HOST", "")
AIRGRADIENT_INDOOR_HOST = getattr(_secrets, "AIRGRADIENT_INDOOR_HOST", "")
AIRGRADIENT_FALLBACK_IDS = getattr(_secrets, "AIRGRADIENT_FALLBACK_IDS", [])
AIRGRADIENT_HOME_ID = getattr(_secrets, "AIRGRADIENT_HOME_ID", None)
NEARBY_CENTER = getattr(_secrets, "NEARBY_CENTER", None)
NEARBY_RADIUS_KM = getattr(_secrets, "NEARBY_RADIUS_KM", 10)
GOOGLE_FORMS_URL = getattr(_secrets, "GOOGLE_FORMS_URL", "")
GOOGLE_FORMS_ENABLED = getattr(_secrets, "GOOGLE_FORMS_ENABLED", False)
MQTT_BROKER = getattr(_secrets, "MQTT_BROKER", "")
MQTT_PORT = getattr(_secrets, "MQTT_PORT", 1883)
MQTT_USER = getattr(_secrets, "MQTT_USER", "")
MQTT_PASSWORD = getattr(_secrets, "MQTT_PASSWORD", "")

WIFI_TIMEOUT = 30
USE_LOCAL_SENSORS = True
LOCAL_POLL_INTERVAL = 60
LOCAL_MAX_AGE = 3 * LOCAL_POLL_INTERVAL  # Maximum time with a frozen measurement counter
LOCAL_TIMEOUT = 3
API_TIMEOUT = 8

# PurpleAir paid API and public AirGradient outdoor map, in seconds.
API_BASE_URL = "https://api.purpleair.com/v1/sensors"
API_POLL_INTERVAL = 1800
API_MAX_AGE = 3600
MAP_BASE_URL = "https://map-data.airgradient.com/map/api/v1"
MAP_POLL_INTERVAL = 300
MAP_MAX_AGE = 900
MAP_MAX_BYTES = 16384

# Ventilation Control
AQI_ENABLE_THRESHOLD = 120  # Enable ventilation below this AQI
AQI_DISABLE_THRESHOLD = 130  # Disable ventilation above this AQI
DEFAULT_STATE = False  # Default relay state on startup
RELAY_MIN_AUTO_SWITCH_INTERVAL = 120  # 2 minutes between automatic state changes

# Hardware Pins (ESP32-S3 Reverse TFT Feather)
# Adafruit Power Relay FeatherWing on A0 (GPIO 18 on this board)
# Note: A0 != GPIO 8 on the Reverse TFT Feather. A0=GPIO18, A1=17, A2=16,
# A3=15, A4=14, A5=GPIO8. If you bridge a different solder jumper on the
# wing, change RELAY_PIN to match.
RELAY_PIN = 18
SWITCH_PIN = 9
BUTTON_D0 = 0  # BOOT button (pulled HIGH, active LOW)
BUTTON_D1 = 1  # Pulled LOW, active HIGH
BUTTON_D2 = 2  # Pulled LOW, active HIGH

# NeoPixel Configuration (Adafruit ESP32-S3 Reverse TFT Feather specific)
# Note: Pin assignments are specific to this Adafruit board, not generic ESP32-S3
NEOPIXEL_PIN = 33  # Built-in NeoPixel data pin (Adafruit ESP32-S3 Reverse TFT Feather)
NEOPIXEL_POWER_PIN = 21  # NeoPixel power enable (must be HIGH) - WORKING, DON'T CHANGE

# Display Configuration (ST7789 - Adafruit official pins from pinout diagram)
# https://learn.adafruit.com/esp32-s3-reverse-tft-feather/pinouts
TFT_CS = 42  # GPIO42 per official pinout
TFT_RST = 41  # GPIO41 per official pinout
TFT_DC = 40  # GPIO40 per official pinout
TFT_MOSI = 35  # SPI MOSI
TFT_SCLK = 36  # SPI SCLK
TFT_BACKLIGHT = 45  # GPIO45 per official pinout
TFT_I2C_POWER = 7  # GPIO7 per official pinout - I2C and TFT power enable
TFT_WIDTH = 135  # Display width (landscape orientation)
TFT_HEIGHT = 240  # Display height (landscape orientation)
TFT_ROTATION = 1  # Landscape mode (matches original HARDWARE.md)

# Google Forms Logging
LOG_INTERVAL = 900  # 15 minutes in seconds

# System Configuration
# Default watchdog = 16000, disabled (0) to avoid breaking serial transfer during dev
WATCHDOG_TIMEOUT = 0
DEBUG_MODE = False
MEMORY_DEBUG = False
