# Tuya Lab

Home Assistant custom integration for **local** Tuya devices, driven by **JSON profiles**.

You enter the device's IP, device ID, local key and protocol version, and pick a
**profile**. The profile describes which data points (DPs) to read, how to decode
them, and any "trigger" the device needs before it pushes data. Supporting a new
device means adding one JSON file, no Python.

## Included profiles

| Profile | Device |
|---|---|
| `yr_meter_dc` | YR-Meter DC solar monitor (Tuya `zndb`, product id `5nv95ncyon8cyuls`): voltage, current, power, total energy |

## Install (HACS)

1. HACS → ⋮ → **Custom repositories** → add this repo URL, category **Integration**.
2. Install **Tuya Lab**, restart Home Assistant.
3. Settings → Devices & services → **Add integration** → *Tuya Lab*.
4. Choose the profile, then enter IP, device ID, local key, protocol version.

The device needs a fixed IP (DHCP reservation). Change it later with **Reconfigure**.

Get the device ID, IP and protocol version with `python -m tinytuya scan`, and the
local key with `python -m tinytuya wizard` (needs a Tuya IoT Platform project).

> Many Tuya devices accept only **one** local connection. Close the Smart Life app
> while setting up, and don't run other local integrations on the same device.

## Add your own profile

Drop a `.json` file in `<config>/tuya_lab/profiles/` (or send a PR to
`custom_components/tuya_lab/profiles/`). Restart HA, it appears in the list.

```json
{
  "id": "my_device",
  "name": "My Device",
  "default_version": "3.4",
  "trigger": { "dp": 44, "value": "online", "interval": 20 },
  "stale_timeout": 90,
  "poll_interval": 300,
  "entities": [
    {
      "platform": "sensor",
      "key": "power",
      "name": "Power",
      "dp": 120,
      "decode": { "type": "base64", "offset": 6, "length": 3 },
      "multiplier": 0.1,
      "unit": "W",
      "device_class": "power",
      "state_class": "measurement",
      "precision": 1
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `trigger` | Optional. Writes `value` to `dp` every `interval` seconds. Some meters only push live data after this. |
| `stale_timeout` | Reconnect if no data at all for this many seconds. |
| `poll_interval` | Seconds between full DP queries (0 = never). |
| `dp` | Tuya DP id (number). |
| `decode` | Optional. `{"type":"base64","offset":N,"length":N,"signed":false}` reads big-endian bytes from a raw/base64 DP. |
| `multiplier` | Value × multiplier (so scale 2 in Tuya terms = `0.01`). |
| `unit`, `device_class`, `state_class`, `precision` | Standard HA sensor settings. |

Only `sensor` entities are supported for now.

### Finding the DPs of a new device

```
pip install tinytuya
python tools/dp_sniffer.py 192.168.1.50 DEVICE_ID LOCAL_KEY 3.5
```

It prints the DP query and everything the device pushes. Compare against the vendor
app's readings to work out the DP ids and scales. If data only appears while the app
is open, check Tuya IoT Platform → Cloud → Devices → Device Logs while opening the
app, to see what the app sends (the YR-Meter app writes `online_state = online`,
DP 44). Do **not** write DPs you don't understand: some meters have a `clear` DP that
resets the energy counter.

## Development

`python -m pytest tests` checks the decoder against real readings.
