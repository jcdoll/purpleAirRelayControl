# PurpleAir Relay Control System

This project controls ventilation from outdoor air quality, tracks indoor readings and optionally logs to Google Sheets for a web dashboard.

## Controllers

- [ESP32-S3 Reverse TFT Feather](esp32/README.md) runs MicroPython. It supports AirGradient and PurpleAir, automatic outdoor fallback, and Home Assistant via MQTT. Start with the [sensor configuration](esp32/docs/setup.md#air-quality-sources).
- [Arduino MKR WiFi 1010](arduino/README.md) runs the original PurpleAir sketch.

## Components

### 1. Arduino Relay Control (`/arduino`)
- Monitors PurpleAir sensor data (local sensor or API access)
- Indoor and outdoor station support
- Controls ventilation based on configurable air quality thresholds
- Logs data to Google Sheets
- Manual override capability

### 2. Web Dashboard (`/dashboard`)
- Interactive visualization of air quality trends
- Identifies spike times and trends
- Real-time updates from Google Sheets

**Live Demo:** [https://jcdoll.github.io/purpleAirRelayControl](https://jcdoll.github.io/purpleAirRelayControl)

## Quick Start

### Arduino Setup
- Configure WiFi credentials and PurpleAir sensor IDs
- Upload sketch to Arduino using Arduino IDE

### Dashboard Setup
```bash
cd dashboard
npm install
npm start  # Run locally
npm run deploy  # Deploy to GitHub Pages
```

## Data Flow

1. **AirGradient or PurpleAir** -> Measures PM2.5 levels
2. **ESP32 or Arduino** -> Reads sensor data and controls relay
3. **Google Sheets** -> Logs all measurements
4. **Web Dashboard** -> Visualizes patterns and trends

## Configuration

### Arduino Configuration
- Set WiFi credentials in the sketch
- Configure PurpleAir sensor IDs
- Adjust relay control thresholds

### Dashboard Configuration
- Update Google Sheets CSV URL in `dashboard/src/App.js`
- Customize visualization preferences

## Hardware Requirements

- ESP32-S3 Reverse TFT Feather or Arduino MKR WiFi 1010
- Relay module
- AirGradient (ESP32 only) or PurpleAir sensor
- Ventilation system connection know how

## Software Requirements

- MicroPython for ESP32 or Arduino IDE for the MKR
- Google account for spreadsheet logging
- Node.js and npm (for dashboard)

## License

This project is licensed under the MIT License - see the LICENSE file for details.
