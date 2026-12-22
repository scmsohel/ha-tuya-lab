"""Profile loading and DP decoding. Pure Python, no Home Assistant imports."""
from __future__ import annotations

import base64
import json
import logging
from pathlib import Path
from typing import Any

_LOGGER = logging.getLogger(__name__)

BUILTIN_DIR = Path(__file__).parent / "profiles"


def _valid(data: Any, file: Path) -> bool:
    if not isinstance(data, dict):
        return False
    for key in ("id", "name", "entities"):
        if key not in data:
            _LOGGER.warning("Profile %s ignored: missing '%s'", file.name, key)
            return False
    for ent in data["entities"]:
        needed = ["key", "name"]
        if ent.get("platform", "sensor") in ("sensor", "remote"):
            needed.append("dp")
        for key in needed:
            if key not in ent:
                _LOGGER.warning(
                    "Profile %s ignored: entity missing '%s'", file.name, key
                )
                return False
    return True


def load_profiles(extra_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    """Load built-in profiles plus any user profiles from extra_dir."""
    profiles: dict[str, dict[str, Any]] = {}
    for directory in (BUILTIN_DIR, extra_dir):
        if directory is None or not directory.is_dir():
            continue
        for file in sorted(directory.glob("*.json")):
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
            except (OSError, ValueError) as err:
                _LOGGER.warning("Cannot read profile %s: %s", file.name, err)
                continue
            if _valid(data, file):
                profiles[data["id"]] = data
    return profiles


def decode_value(raw: Any, entity: dict[str, Any]) -> Any:
    """Turn a raw DP value into the entity value using the profile spec."""
    if raw is None:
        return None
    value = raw
    dec = entity.get("decode")
    if dec and dec.get("type") == "base64":
        try:
            data = base64.b64decode(raw)
        except (ValueError, TypeError):
            return None
        offset, length = int(dec["offset"]), int(dec["length"])
        chunk = data[offset : offset + length]
        if len(chunk) != length:
            return None
        value = int.from_bytes(chunk, "big", signed=bool(dec.get("signed", False)))
    mult = entity.get("multiplier")
    if mult is not None and isinstance(value, (int, float)) and not isinstance(value, bool):
        value = round(value * mult, 6)
    return value


def find_profile(profiles: dict[str, dict[str, Any]], profile_id: str) -> dict[str, Any] | None:
    """Look a profile up by id, falling back to its old names (aliases)."""
    if profile_id in profiles:
        return profiles[profile_id]
    for prof in profiles.values():
        if profile_id in prof.get("aliases", []):
            return prof
    return None
