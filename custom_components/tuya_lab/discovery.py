"""LAN discovery of Tuya devices (UDP broadcasts, via tinytuya's scanner)."""
from __future__ import annotations

import logging
from typing import Any

import tinytuya
from tinytuya import scanner

from .const import DEFAULT_PROTOCOL_VERSION, PROTOCOL_VERSIONS

_LOGGER = logging.getLogger(__name__)


def scan_devices(
    scantime: float | None = None, device_ids: list[str] | None = None
) -> dict[str, dict[str, Any]]:
    """Blocking. Listen for Tuya broadcasts; returns {device_id: info}.

    info = {"ip", "version", "product_id"}. With device_ids the scan stops as soon
    as all of them were heard. Never raises: returns {} when scanning isn't possible.
    """
    try:
        found = scanner.devices(
            verbose=False,
            scantime=scantime,
            color=False,
            poll=False,  # no TCP connections, we have no keys yet
            byID=True,
            wantids=device_ids or None,
            tuyadevices=[{}],  # stops tinytuya reading devices.json from disk
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Tuya network scan failed: %s", err)
        return {}
    result: dict[str, dict[str, Any]] = {}
    for dev_id, item in (found or {}).items():
        if not isinstance(item, dict) or not item.get("ip"):
            continue
        version = str(item.get("version") or "")
        if version not in PROTOCOL_VERSIONS:
            version = DEFAULT_PROTOCOL_VERSION
        result[str(item.get("gwId") or dev_id)] = {
            "ip": item["ip"],
            "version": version,
            "product_id": item.get("productKey") or "",
        }
    return result


def match_profile(profiles: dict[str, dict[str, Any]], product_id: str) -> dict[str, Any] | None:
    """The profile that lists this Tuya product id, if any."""
    if not product_id:
        return None
    for prof in profiles.values():
        if product_id in prof.get("product_ids", []):
            return prof
    return None
