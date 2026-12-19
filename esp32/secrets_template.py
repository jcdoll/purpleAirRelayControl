# Copy this file to secrets.py and fill in your values
# DO NOT COMMIT YOUR PERSONALIZED COPY OF THIS FILE

# WiFi Configuration
WIFI_SSID = ""  # "YOUR_WIFI_SSID"
WIFI_PASSWORD = ""  # "YOUR_WIFI_PASSWORD"

# Local AirGradient monitors: enter LAN IPs or hostnames without http://.
AIRGRADIENT_OUTDOOR_HOST = ""  # e.g. "192.168.1.100"
AIRGRADIENT_INDOOR_HOST = ""

# Optional outdoor backups. Public AirGradient Map location IDs, in priority order.
AIRGRADIENT_FALLBACK_IDS = []  # e.g. [123, 456]
AIRGRADIENT_HOME_ID = None  # Your own public map location ID, excluded from backup
# Optional discovery: sends a search box to AirGradient only during fallback.
NEARBY_CENTER = None  # (latitude, longitude) near the house
NEARBY_RADIUS_KM = 10

# Local PurpleAir monitors. These still work without a key.
LOCAL_OUTDOOR_SENSOR_IPS = []
LOCAL_INDOOR_SENSOR_IPS = []

# Optional PurpleAir API. Use working, independent neighbors for outdoor backup.
PURPLE_AIR_API_KEY = ""
OUTDOOR_SENSOR_IDS = []
INDOOR_SENSOR_IDS = []

# Google Forms (optional)
GOOGLE_FORMS_URL = ""  # Your Google Forms submission URL
GOOGLE_FORMS_ENABLED = False

# MQTT / Home Assistant (optional)
# Leave MQTT_BROKER blank to disable. See esp32/docs/home_assistant.md.
MQTT_BROKER = ""  # Broker host or IP, e.g. "192.168.1.10"
MQTT_PORT = 1883
MQTT_USER = ""  # Blank for anonymous
MQTT_PASSWORD = ""  # Blank for anonymous
