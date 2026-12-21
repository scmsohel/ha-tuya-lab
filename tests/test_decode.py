import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent / "custom_components" / "tuya_lab"
spec = importlib.util.spec_from_file_location("profile", ROOT / "profile.py")
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)

P = json.loads((ROOT / "profiles" / "yr_meter_dc.json").read_text())
E = {e["key"]: e for e in P["entities"]}


def test_real_samples():
    # (payload, volts, amps, watts) verified against the Smart Life app
    cases = [
        ("AgIrAAAwAAEKAgoAAA==", 55.5, 0.48, 26.6),
        ("AgNYAAAhAAEcAgoAAA==", 85.6, 0.33, 28.4),
        ("AgL7AAPBAByuAgoAAA==", 76.3, 9.61, 734.2),
    ]
    for raw, v, a, w in cases:
        assert profile.decode_value(raw, E["voltage"]) == v
        assert profile.decode_value(raw, E["current"]) == a
        assert profile.decode_value(raw, E["power"]) == w


def test_energy_and_bad_input():
    assert profile.decode_value(3080, E["energy"]) == 30.8
    assert profile.decode_value(None, E["voltage"]) is None
    assert profile.decode_value("AQ==", E["power"]) is None


def test_loader():
    assert "yr_meter_dc" in profile.load_profiles()
