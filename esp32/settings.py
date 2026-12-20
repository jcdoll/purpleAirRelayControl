# Persist the two Home Assistant sliders as one validated threshold pair.
import json
import sys

if sys.implementation.name != "micropython":
    from types import ModuleType

SETTINGS_FILE = "settings.json"
PERSISTED_KEYS = ("AQI_ENABLE_THRESHOLD", "AQI_DISABLE_THRESHOLD")


def _valid(data: dict) -> bool:
    # Both comparisons in automatic mode are inclusive. Overlap cycles the relay.
    enable, disable = (data[key] for key in PERSISTED_KEYS)
    if type(enable) is int and type(disable) is int and 0 <= enable < disable <= 500:
        return True
    print("Ignoring thresholds: expected 0 <= enable < disable <= 500")
    return False


def load(config_module: "ModuleType") -> None:
    # Validate partial settings from earlier firmware against the active defaults.
    try:
        with open(SETTINGS_FILE) as f:
            data = json.load(f)
    except OSError:
        return
    except ValueError:
        print("Ignoring unreadable settings")
        return
    if not isinstance(data, dict):
        print("Ignoring invalid settings")
        return
    pair = {key: data.get(key, getattr(config_module, key)) for key in PERSISTED_KEYS}
    if _valid(pair):
        for key, value in pair.items():
            setattr(config_module, key, value)


def save(name: str, value: int, config_module: "ModuleType") -> bool:
    if name not in PERSISTED_KEYS:
        return False
    pair = {key: getattr(config_module, key) for key in PERSISTED_KEYS}
    pair[name] = value
    if not _valid(pair):
        return False
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(pair, f)
    except OSError as exc:
        print(f"Settings save error: {exc}")
        return False
    setattr(config_module, name, value)
    print(f"Saved {name} = {value}")
    return True
