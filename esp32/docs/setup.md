# MicroPython Setup Guide

## Overview

This guide covers setting up the ESP32-S3 Reverse TFT Feather with MicroPython for the PurpleAir Relay Control project.

## Why MicroPython?

After evaluating Arduino IDE, CircuitPython, and MicroPython, MicroPython is the chosen platform because:

1. Learning Opportunity: Excellent way to learn MicroPython with a real-world project
2. Rapid Development: No compile step, REPL debugging, faster iteration
3. Code Readability: Python syntax is clear and maintainable
4. Excellent Hardware Support: All required components are well-supported
5. Rich Ecosystem: Mature libraries for display, touch, networking, and sensors
6. Easy Debugging: Interactive REPL makes troubleshooting straightforward

## Prerequisites

### Hardware Required
- ESP32-S3 Reverse TFT Feather (Adafruit #5691)
- USB-C cable for programming
- Computer with USB port

### Software Required
- Python 3.7+ installed
- Terminal/Command Prompt access

## Step 1: Prepare Development Environment

### Create Virtual Environment (Recommended)

Linux/Mac:
```bash
python3 -m venv venv
source venv/bin/activate
```

Windows:
```bash
python -m venv venv
venv\Scripts\activate
```

### Install Required Tools
```bash
pip install esptool mpremote
```

## Step 2: Find Your ESP32 Port

### Windows
```powershell
# Method 1: PowerShell command
Get-WmiObject Win32_SerialPort | Select-Object Name, DeviceID, Description

# Method 2: Device Manager
# 1. Press Win+X and select Device Manager
# 2. Expand "Ports (COM & LPT)"
# 3. Look for "USB Serial Device" or "CP210x" or "CH340"
# Common ports: COM3, COM4, COM5
```

### Linux
```bash
ls /dev/ttyUSB* /dev/ttyACM*
# Common ports: /dev/ttyUSB0, /dev/ttyACM0
```

### Mac
```bash
ls /dev/tty.usbserial* /dev/tty.usbmodem*
# Common ports: /dev/tty.usbserial-0001, /dev/tty.usbmodem14101
```

### WSL (Windows Subsystem for Linux)
WSL doesn't have direct USB access. Use Windows COM port from Device Manager and access as `/dev/ttyS3` (for COM3), etc.

## Step 3: Download MicroPython Firmware

### For Adafruit ESP32-S3 TFT Feather with TinyUF2 Bootloader
```bash
# Download UF2 firmware file
wget https://micropython.org/resources/firmware/ESP32_GENERIC_S3-20250415-v1.25.0.uf2
```

### For Generic ESP32-S3 Boards
```bash
# Download BIN firmware file
wget https://micropython.org/resources/firmware/ESP32_GENERIC_S3-20250415-v1.25.0.bin
```

## Step 4: Ensure Correct Bootloader (Adafruit Boards Only)

CRITICAL: Before flashing MicroPython, verify you have the correct TinyUF2 bootloader version.

### Check Bootloader Version
1. Hold BOOT button (D0) and press RESET
2. If `FTHRS3BOOT` drive appears, check bootloader version
3. For MicroPython, you need the single partition bootloader

### Install Correct Bootloader if Needed
If you need to update the bootloader, follow the [Adafruit Factory Reset Guide](https://learn.adafruit.com/esp32-s3-reverse-tft-feather/factory-reset):

Download the correct bootloader:
- For MicroPython: Use `ESP32-S3 Reverse TFT Feather UF2 bootloader 0.33.0 combined.bin` 
- This provides a single 2.8MB firmware partition (required for MicroPython)
- NOT the `combined-ota.bin` version (that's for CircuitPython dual-bank)

Flash bootloader using esptool:
```bash
# Enter ROM bootloader mode first:
# 1. Hold BOOT button and press RESET
# 2. Release RESET, keep holding BOOT until connected
# 3. Release BOOT

# Erase and flash bootloader
esptool --chip esp32s3 --port COM3 erase_flash
esptool --chip esp32s3 --port COM3 write_flash 0x0 tinyuf2-adafruit_feather_esp32s3_tft-0.33.0-combined.bin
```

## Step 5: Flash MicroPython Firmware

### Method A: Using TinyUF2 Bootloader (Adafruit Boards)

After confirming correct bootloader is installed:
1. Hold BOOT button (D0) and press RESET
2. A `FTHRS3BOOT` drive should appear
3. Drag the `.uf2` file onto the drive
4. Board auto-flashes and reboots with MicroPython
5. Press RESET (without BOOT) to exit bootloader mode

### Method B: Using esptool (All Boards)

Erase existing firmware:
```bash
# Linux/Mac
esptool.py --chip esp32s3 --port /dev/ttyUSB0 erase_flash

# Windows
esptool --chip esp32s3 --port COM3 erase_flash
```

Flash MicroPython:
```bash
# For boards WITHOUT bootloader (flash at 0x0)
esptool.py --chip esp32s3 --port /dev/ttyUSB0 write_flash 0x0 ESP32_GENERIC_S3-20250415-v1.25.0.bin

# For boards WITH TinyUF2 bootloader (flash at 0x10000)  
esptool --chip esp32s3 --port COM3 write_flash 0x10000 ESP32_GENERIC_S3-20250415-v1.25.0.bin
```

### Troubleshooting Flash Issues

Connection Problems:
- Hold BOOT button (D0) while running esptool commands
- Keep holding until you see "Connecting..." then release
- Try different baudrates: add `--baud 115200` to esptool command

Flash Size Errors:
- If you see "partition 3 invalid - exceeds flash chip size"
- You have wrong firmware! Generic version is for 8MB flash
- Adafruit ESP32-S3 TFT Feather has 4MB flash - use TinyUF2 method

## Step 6: Verify Installation

### Test MicroPython REPL
```bash
# Connect to board
mpremote connect auto

# Should see MicroPython prompt:
# MicroPython v1.25.0 on 2024-04-15; ESP32-S3 module with ESP32S3
# Type "help()" for more information.
# >>>

# Test basic functionality
>>> print("Hello MicroPython!")
>>> import machine
>>> machine.freq()

# Exit REPL with Ctrl+X
```

## Step 7: Install Required Libraries

### Display Driver
```bash
# Method 1: Using mip (on device)
mpremote exec "import mip; mip.install('github:russhughes/st7789s3_mpy')"

# Method 2: Manual installation (download and copy files)
# Download st7789.py from the repository and copy to /lib/
```

Test Display:
```python
# Quick test script (save as test_display.py)
from machine import Pin, SPI
import st7789
import config

# Configure SPI for display (see hardware.md for pin details)
spi = SPI(1, baudrate=40000000, polarity=0, phase=0, 
          sck=Pin(config.TFT_SCLK), mosi=Pin(config.TFT_MOSI))
display = st7789.ST7789(spi, config.TFT_HEIGHT, config.TFT_WIDTH, 
                       reset=Pin(config.TFT_RST), dc=Pin(config.TFT_DC), cs=Pin(config.TFT_CS))

display.init()
display.fill(st7789.RED)
display.text("Setup Complete!", 10, 10, st7789.WHITE)
```

### Test Hardware Components

For specific pin assignments and hardware details, see [Hardware Documentation](hardware.md).

Hardware test scripts use config.py constants - see [Hardware Documentation](hardware.md) for all pin details.

## Step 8: Configure the controller

Use your existing `esp32/secrets.py` when upgrading. For a new setup only, copy `esp32/secrets_template.py` to `esp32/secrets.py`. Set WiFi credentials and the sources below before deploying. Keep this file out of Git.

### Air quality sources

For an outdoor AirGradient Open Air and an indoor PurpleAir, edit your private `esp32/secrets.py` before deployment. Substitute your LAN addresses and select real public station IDs or a search center. The examples are placeholders.

```python
AIRGRADIENT_OUTDOOR_HOST = "192.0.2.10"
LOCAL_OUTDOOR_SENSOR_IPS = []  # Remove the retired outdoor PurpleAir
LOCAL_INDOOR_SENSOR_IPS = ["192.0.2.11"]
AIRGRADIENT_HOME_ID = 1234  # Exclude your own public map station
AIRGRADIENT_FALLBACK_IDS = [5678, 9012]
NEARBY_CENTER = (37.77, -122.42)  # Optional approximate latitude, longitude
NEARBY_RADIUS_KM = 10
```

- Use a reserved LAN IP or a hostname the board can resolve. The [AirGradient local API](https://github.com/Open-Air-Foundation/firmware-one-openair/blob/master/docs/local-server.md) needs no token. Check `http://YOUR_HOST/measures/current` for `pm02Compensated` (preferred) or `pm02`. Leave cloud uploads and public sharing enabled for Paku. The controller works independently of those settings.
- For indoor AirGradient use `AIRGRADIENT_INDOOR_HOST`. Existing PurpleAir IP lists and API settings still work. The project keeps its historical PM2.5 to AQI conversion and thresholds. Readings may differ from Paku because corrections, averaging and AQI scales vary.
- For backup use the numeric `locationId` from the [public AirGradient Map](https://www.airgradient.com/map/) or its [outdoor API](https://www.airgradient.com/air-quality-api). This differs from the monitor serial number. Use independent outdoor stations and set `AIRGRADIENT_HOME_ID` if your own monitor is public. Leave the favorites list empty for discovery alone.
- Setting `NEARBY_CENTER` sends a search box to the map service when needed. Leave it `None` to avoid location queries. Use a radius above 0 and up to 50 km. The closest fresh station inside that radius wins. Responses above 16 KiB are skipped to protect ESP32 memory. Use a smaller radius or specific IDs in dense areas.
- For PurpleAir cloud backup configure `PURPLE_AIR_API_KEY` and `OUTDOOR_SENSOR_IDS` with working nearby outdoor sensors. Remove the dead sensor's ID. PurpleAir API requests cost points. AirGradient needs no PurpleAir key.

Each zone uses its local AirGradient first, then the average of reachable local PurpleAir sensors. On failure the controller tries backups in the same cycle. Outdoors it tries AirGradient favorites in order, then nearby discovery, then configured PurpleAir API stations. Indoors only the configured indoor PurpleAir IDs can serve as cloud backup. Without a list or a center, there is no remote lookup.

Local sources are checked every minute and automatically take priority again on recovery. A frozen counter (AirGradient `boot` or PurpleAir `uptime`) expires after three minutes. Without a counter, a valid local response counts as current. Public backups require a synced clock. Map observations must be under 15 minutes old and refresh every five minutes. PurpleAir uses the 10-minute mean, a 30-minute poll interval and a one-hour age limit. Expired readings trigger a new check. A failed poll discards that source's previous value.

If all outdoor sources fail, the controller reports `Unavailable` and holds the current relay state, including ON. Indoor data never drives the relay. Manual modes and the two-minute automatic switching delay still apply.

### Optional Google Forms logging

Check `GOOGLE_FORMS_ENABLED` and `GOOGLE_FORMS_URL` in `secrets.py` before upgrading. Older firmware accidentally ignored both settings. D2 toggles logging for the current session. The existing form field IDs and 15-minute interval are preserved, including after a failed post. A zero reading is logged as 0 and missing readings as N/A.

## Step 9: Deploy Project Code

From the `esp32` directory, run `python deploy.py` with the intended board connected. The manifest includes both `air_quality.py` and `sensors.py`. For manual file transfer see the [Development Guidelines](development.md).

### Verify the readings

Check the console or Home Assistant Outdoor Source and Last AQI Update. The [Home Assistant refresh button](home_assistant.md#force-an-aqi-refresh) rechecks the primary immediately. A successful local read should show `AirGradient local`. The automated host tests simulate outages without disconnecting the live monitor.

## Step 10: Run Project

### Start Main Application
```bash
# Run main application
mpremote run main.py

# Or start with REPL access
mpremote exec "exec(open('main.py').read())"
```

### Expected Behavior
1. WiFi connection established
2. Display shows startup message
3. NeoPixel LED shows status
4. Air quality data retrieved and displayed
5. Ventilation control active based on AQI thresholds

## Development Tools

See [Development Guidelines](development.md) for detailed development workflow and advanced commands.

## Common Issues

### WiFi Connection Problems
- Verify SSID and password in `secrets.py`
- Check signal strength
- Try 2.4GHz network (5GHz not supported)

### Display Not Working
- See [Hardware Documentation](hardware.md) for troubleshooting details

### Memory Issues
- MicroPython has limited RAM
- Use `gc.collect()` periodically
- Avoid large string concatenations
- Check memory usage with `gc.mem_free()`

### Import Errors
- Verify files are uploaded to device
- Check file names match import statements
- Ensure library files are in `/lib/` directory

## Next Steps

After successful setup:
1. Review [Development Guidelines](development.md)
2. Check [Hardware Documentation](hardware.md)
3. Explore the code in the main project files
4. Consider contributing improvements or reporting issues
