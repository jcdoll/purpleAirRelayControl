# PurpleAir Relay Control System

The only supported controller is the [ESP32-S3 Reverse TFT Feather running MicroPython](esp32/README.md).
It uses outdoor PM2.5 readings from AirGradient or PurpleAir to control ventilation,
tracks indoor air quality separately, and supports manual override.

## Set up the controller

1. Follow the [hardware guide](esp32/docs/hardware.md) and [wiring guide](esp32/docs/wiring.md).
   The [wall plate](case/README.md) is optional.
2. For a new board, follow the [MicroPython setup guide](esp32/docs/setup.md).
3. Configure WiFi, indoor and outdoor monitors, and [outdoor fallback stations](esp32/docs/setup.md#air-quality-sources)
   in `esp32/secrets.py`. For a new setup, start from [secrets_template.py](esp32/secrets_template.py).
4. [Deploy from the esp32 directory](esp32/docs/setup.md#step-9-deploy-project-code)
   and [verify the readings](esp32/docs/setup.md#verify-the-readings).

## Optional integrations

- [Home Assistant](esp32/docs/home_assistant.md) uses MQTT for monitoring and control.
- [Google Forms logging](esp32/docs/setup.md#optional-google-forms-logging) sends readings to Google Sheets.
  The [React dashboard](dashboard/README.md) displays trends from published CSV data.
  See the [live dashboard](https://jcdoll.github.io/purpleAirRelayControl).
- [Filter efficiency analysis](scripts/filter_efficiency_analysis/README.md) estimates how well the system filters outdoor particles.

## License

[MIT](LICENSE)
