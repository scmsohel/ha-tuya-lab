"""Payload builders for Tuya IR/RF blasters (DP 201). Pure Python.

Formats taken from the Smart Life app traffic (Tuya IoT Platform device logs) and
from tinytuya's IRRemoteControlDevice (IR).
"""
from __future__ import annotations

import base64
import json
import struct
from typing import Any


def _dump(data: dict[str, Any]) -> str:
    return json.dumps(data, separators=(",", ":"))


def ir_send(code: str, delay: int = 300) -> str:
    """code = learned IR code as reported on DP 202 (base64)."""
    return key1_send("1" + code, delay)


def key1_send(key1: str, delay: int = 300) -> str:
    """key1 exactly as it appears in the Tuya device log (already has the '1')."""
    return _dump(
        {"control": "send_ir", "head": "", "key1": key1, "type": 0, "delay": delay}
    )


def rf_send(code: str, times: int = 6) -> str:
    """code = RF code as in the Tuya log: base64 of {"num":1,"ver":"2",...}."""
    return _dump(
        {
            "rf_type": "sub_2g",
            "mode": 0,
            "key1": {"times": times, "intervals": 0, "delay": 0, "code": code},
            "feq": 0,
            "rate": 0,
            "control": "rfstudy_send",
            "ver": "2",
        }
    )


def study_start(kind: str, freq: str = "433") -> str:
    if kind == "rf":
        return _dump(
            {"rf_type": "sub_2g", "control": "rf_study", "study_feq": freq, "ver": "2"}
        )
    return _dump({"control": "study"})


def study_stop(kind: str, freq: str = "433") -> str:
    if kind == "rf":
        return _dump(
            {"rf_type": "sub_2g", "control": "rfstudy_exit", "study_feq": freq, "ver": "2"}
        )
    return _dump({"control": "study_exit"})


def build_send(kind: str, code: str) -> str:
    """kind: 'ir' (learned code), 'key1' (raw key1) or 'rf'."""
    if kind == "rf":
        return rf_send(code)
    if kind == "key1":
        return key1_send(code)
    return ir_send(code)


def timings_to_code(timings: list[int]) -> str:
    """Signed microsecond timings (+mark, -space) -> Tuya IR code.

    Tuya's code is base64 of little-endian uint16 durations, alternating
    mark/space, starting with a mark (same as tinytuya's pulses_to_base64).
    """
    durations: list[int] = []
    last_sign = 0
    for raw in timings:
        value = int(raw)
        if value == 0:
            continue
        sign = 1 if value > 0 else -1
        if not durations and sign < 0:
            continue  # must start with a mark
        if durations and sign == last_sign:
            durations[-1] += abs(value)  # merge same-level neighbours
        else:
            durations.append(abs(value))
        last_sign = sign
    if not durations:
        raise ValueError("no timings")
    durations = [min(max(d, 1), 65535) for d in durations]
    return base64.b64encode(struct.pack(f"<{len(durations)}H", *durations)).decode("ascii")
