import os
import re
import sys
from typing import Tuple

IS_WINDOWS = sys.platform.startswith("win")

SETTINGS_MAP = {
    "settings": "",
    "windows settings": "",
    "wifi": "network-wifi",
    "network": "network-status",
    "internet": "network-status",
    "ethernet": "network-ethernet",
    "vpn": "network-vpn",
    "bluetooth": "bluetooth",
    "devices": "connecteddevices",
    "printers": "printers",
    "mouse": "mousetouchpad",
    "display": "display",
    "screen": "display",
    "sound": "sound",
    "volume": "sound",
    "notifications": "notifications",
    "battery": "batterysaver",
    "power": "powersleep",
    "storage": "storagesense",
    "apps": "appsfeatures",
    "installed apps": "appsfeatures",
    "time": "dateandtime",
    "date": "dateandtime",
    "language": "regionlanguage",
    "privacy": "privacy",
    "camera": "privacy-webcam",
    "microphone": "privacy-microphone",
    "update": "windowsupdate",
    "windows update": "windowsupdate",
    "task manager": "taskmgr",
}


def open_settings_page(page: str) -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows Settings are only supported on Windows"

    clean = re.sub(r"\b(settings?|windows)\b", "", page.lower()).strip()
    if not clean or clean in ("main", "home"):
        try:
            os.startfile("ms-settings:")
            return True, "Opened Windows Settings"
        except Exception as e:
            return False, f"Could not open Windows Settings: {e}"

    uri = SETTINGS_MAP.get(clean)
    if uri is None:
        # Check partial containment
        for k, v in SETTINGS_MAP.items():
            if clean in k or k in clean:
                uri = v
                clean = k
                break

    if uri is None:
        return False, f"Settings page '{page}' not recognized"

    try:
        os.startfile("ms-settings:" + uri)
        return True, f"Opened {clean} settings"
    except Exception as e:
        return False, f"Failed to open settings for {clean}: {e}"
