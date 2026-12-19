import time

import config
import urequests as requests


def _encode(value: str) -> str:
    # MicroPython requests writes data directly to the socket.
    return "".join(chr(b) if 48 <= b <= 57 or 65 <= b <= 90 or 97 <= b <= 122 else "%%%02X" % b for b in value.encode())


class GoogleFormsLogger:
    def __init__(self) -> None:
        self.last_attempt = None

    def log(self, outdoor_aqi: float, indoor_aqi: float, switch_state: str, vent_state: bool, reason: str) -> bool:
        # Use the current setting so the board's D2 toggle takes effect.
        if not config.GOOGLE_FORMS_ENABLED or not config.GOOGLE_FORMS_URL:
            return False

        now = time.time()
        if self.last_attempt is not None and 0 <= now - self.last_attempt < config.LOG_INTERVAL:
            return False
        self.last_attempt = now
        fields = (
            ("1205406470", str(int(outdoor_aqi)) if outdoor_aqi >= 0 else "N/A"),
            ("1516636704", str(int(indoor_aqi)) if indoor_aqi >= 0 else "N/A"),
            ("937873384", switch_state),
            ("1558449802", "ON" if vent_state else "OFF"),
            ("589349670", reason),
        )
        body = "&".join(f"entry.{field}={_encode(value)}" for field, value in fields)
        try:
            response = requests.post(
                config.GOOGLE_FORMS_URL,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data=body.encode(),
                timeout=10,
            )
            try:
                if response.status_code in (200, 302):
                    return True
                print(f"Google Forms HTTP {response.status_code}")
            finally:
                response.close()
        except Exception as exc:
            print(f"Google Forms error ({type(exc).__name__})")
        return False
