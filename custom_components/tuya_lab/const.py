"""Constants for Tuya Lab."""
from __future__ import annotations

DOMAIN = "tuya_lab"

CONF_PROFILE = "profile"
CONF_DEVICE_ID = "device_id"
CONF_LOCAL_KEY = "local_key"
CONF_PROTOCOL_VERSION = "protocol_version"

PROTOCOL_VERSIONS = ["3.1", "3.2", "3.3", "3.4", "3.5"]
DEFAULT_PROTOCOL_VERSION = "3.5"

CONF_UPDATE_INTERVAL = "update_interval"
# value (seconds, as string for the selector) -> label. 0 = real-time.
UPDATE_INTERVAL_OPTIONS = [
    ("0", "Real-time (as fast as the device reports)"),
    ("30", "30 seconds"),
    ("60", "1 minute"),
    ("120", "2 minutes"),
    ("300", "5 minutes"),
    ("600", "10 minutes"),
]
