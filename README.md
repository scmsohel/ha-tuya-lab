# Tuya Lab

<p align="center">
  <strong>Bring unsupported Tuya devices into Home Assistant.</strong>
</p>

<p align="center">
  A profile-driven local Tuya integration for inspecting, decoding and integrating devices that expose incomplete or missing entities through existing integrations.
</p>

<p align="center">
  <a href="https://github.com/scmsohel/ha-tuya-lab">Repository</a> ·
  <a href="https://github.com/scmsohel/ha-tuya-lab/issues">Issues</a> ·
  <a href="https://github.com/scmsohel/ha-tuya-lab/discussions">Discussions</a>
</p>

---

## Overview

Tuya Lab is a custom Home Assistant integration for working with Tuya devices over the local network.

Some Tuya devices expose incomplete, undocumented or missing entities through existing integrations. Tuya Lab provides a profile-based approach to inspect their Data Points (DPs), decode raw values and expose useful entities in Home Assistant.

Instead of writing a separate Python integration for every device, you can describe supported device behaviour with a JSON profile.

### Features

- Local device communication powered by TinyTuya.
- JSON-based device profiles.
- Custom DP decoding and value scaling.
- Configurable polling and live-data triggers.
- Connection monitoring and automatic reconnect handling.
- Reconfigure device connection details from Home Assistant.
- Custom profiles without modifying the integration source code.
- Profile-defined sensors, binary sensors, buttons and remote controls.
- IR/RF blaster support through compatible profiles.

## Installation

### Via HACS (Recommended)

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=scmsohel&repository=ha-tuya-lab&category=integration">
    <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open Tuya Lab in HACS">
  </a>
</p>

1. Click the button above to open Tuya Lab in your Home Assistant instance.
2. If prompted, add the repository to HACS.
3. Open the Tuya Lab repository and select **Download**.
4. Restart Home Assistant.

### Add through HACS manually

1. Open **HACS → Integrations**.
2. Select the three-dot menu (⋮) in the top-right corner.
3. Choose **Custom repositories**.
4. Add this repository URL:

   `https://github.com/scmsohel/ha-tuya-lab`

5. Select **Integration** as the category and click **Add**.
6. Find **Tuya Lab** in HACS and install it.
7. Restart Home Assistant.

### Manual installation

1. Download or clone this repository.
2. Copy the `custom_components/tuya_lab/` directory into your Home Assistant configuration directory:

   `config/custom_components/tuya_lab/`

3. Restart Home Assistant.

## Configuration

After restarting Home Assistant:

1. Go to **Settings → Devices & services**.
2. Select **Add integration**.
3. Search for **Tuya Lab**.
4. Enter the device connection details.
5. Tuya Lab will test the local connection.
6. Select the matching device profile.
7. Complete the setup.

### Connection details

| Field | Description |
| --- | --- |
| Device name | Friendly name shown in Home Assistant |
| Host | Local IP address of the Tuya device |
| Device ID | Tuya device identifier |
| Local key | Local encryption key for the device |
| Protocol version | Tuya local protocol version |
| Profile | JSON profile describing the device and its entities |

**Tip:** Create a DHCP reservation for the device so its IP address remains stable. You can update the host, local key and protocol version later using the integration's **Reconfigure** option.

### Find your device credentials

Install TinyTuya on a computer that can access your local network:

```bash
pip install tinytuya
```

Scan for Tuya devices:

```bash
python -m tinytuya scan
```

Run the wizard to retrieve device details and help obtain the local key:

```bash
python -m tinytuya wizard
```

A Tuya IoT Platform account and project may be required to retrieve the local key.

## Included device profiles

Tuya Lab currently ships with five JSON profile files covering three device families.

| Profile ID | Device | Main entities and functions |
| --- | --- | --- |
| `yr_meter_dc` | YR-Meter DC Solar Monitor | Voltage, current, power, total energy and diagnostic thresholds |
| `breaker_1p` | Tuya single-phase metering breaker | Voltage, current, power, power factor, frequency, total energy and diagnostic values |
| `dlq_breaker_1p` | Tuya single-phase leakage breaker | Voltage, current, power, power factor, frequency, total energy and diagnostic values |
| `ir_rf_blaster` | Tuya IR + RF universal blaster | Online status, learn/send IR, learn/send RF, infrared emitter and optional remote |
| `ir_rf_blaster_201` | Tuya WNYKQ IR + RF blaster | Online status, learn/send IR and RF, and optional named-command remote |

### 1. YR-Meter DC Solar Monitor — `yr_meter_dc`

- **Product ID:** `5nv95ncyon8cyuls`
- **Category:** `zndb`
- **Live measurements:** Voltage, current and power decoded from DP 120.
- **Energy:** Total energy from DP 1.
- **Diagnostics:** Overvoltage, undervoltage, overcurrent and overpower thresholds, plus meter type.
- **Live-data trigger:** Writes `online` to DP 44 periodically so the meter pushes live readings.

### 2. Single-phase metering breaker — `breaker_1p`

- **Product ID:** `u0cxoxtfelys3ufx`
- **Category:** `dlq`
- **Measurements:** Voltage, current, power, power factor, frequency and total energy.
- **Diagnostics:** Leakage current and breaker ID.
- **Live-data trigger:** Writes `true` to DP 106 to request refreshed readings.
- **Safety:** This profile does not operate the breaker switch (DP 16) or any clear/reset DP.

### 3. Single-phase leakage breaker — `dlq_breaker_1p`

- **Product ID:** `u0cxoxtfelys3ufx`
- **Category:** `dlq`
- **Measurements:** Voltage, current, power, power factor, frequency and total energy.
- **Diagnostics:** Leakage current and breaker ID.
- **Live-data trigger:** Writes `true` to DP 106 to request refreshed readings.
- **Safety:** This profile does not operate the breaker switch (DP 16) or any clear/reset DP.

The `breaker_1p` profile also declares `dlq_breaker_1p` as an alias. Both profile IDs are included for compatibility with existing configurations.

### 4. IR + RF universal blaster — `ir_rf_blaster`

- **Product ID:** `x0lyfgjuguuh1vof`
- **Blaster data points:** DP 201 for sending and DP 202 for learned codes.
- **Functions:** Online status, Learn IR, Send IR, Learn RF and Send RF.
- **Infrared:** Provides a native Home Assistant infrared emitter on supported Home Assistant versions.
- **Remote:** An optional named-command remote entity, disabled by default.
- **RF frequency:** 433 MHz.

### 5. Tuya WNYKQ IR + RF blaster — `ir_rf_blaster_201`

- **Product ID:** `x0lyfgjuguuh1vof`
- **Blaster data points:** DP 201 for sending and DP 202 for learned codes.
- **Functions:** Online status, Learn IR, Send IR, Learn RF and Send RF.
- **Remote:** An optional named-command remote entity, disabled by default.
- **RF frequency:** 433 MHz.

The `ir_rf_blaster` profile declares `ir_rf_blaster_201` as an alias. The WNYKQ-specific profile is also shipped separately for compatibility.

**Important:** Profile availability does not guarantee compatibility with every device carrying a similar product name. Confirm the product ID, DP behaviour and protocol version before selecting a profile.

The profile library can grow as more devices are inspected, tested and contributed.

## Discover and debug Data Points

When a device is not yet supported, first inspect the values it exposes over the local connection.

Install TinyTuya:

```bash
pip install tinytuya
```

Run the DP sniffer included in this repository:

```bash
python tools/dp_sniffer.py 192.168.1.50 DEVICE_ID LOCAL_KEY 3.5
```

Replace the example IP address, device ID, local key and protocol version with your own device details.

The sniffer helps you inspect:

- Available Data Points (DPs).
- Raw values reported by the device.
- Updates pushed while the device is operating.
- Values that may correspond to controls or measurements in the vendor app.

Compare the output with the values shown in the manufacturer's app to identify DP IDs, data formats and scaling.

**Safety note:** Do not write to unknown DPs. Some devices expose DPs that can perform destructive actions, such as resetting an energy counter.

## Create a custom device profile

Profiles are JSON files describing how Tuya Lab should interpret a device's DPs and expose entities.

You can add your own profiles in:

```text
/config/tuya_lab/profiles/
```

Example profile:

```json
{
  "id": "my_device",
  "name": "My Tuya Device",
  "default_version": "3.4",
  "trigger": {
    "dp": 44,
    "value": "online",
    "interval": 20
  },
  "stale_timeout": 90,
  "poll_interval": 300,
  "entities": [
    {
      "platform": "sensor",
      "key": "power",
      "name": "Power",
      "dp": 120,
      "multiplier": 0.1,
      "unit": "W",
      "device_class": "power",
      "state_class": "measurement",
      "precision": 1
    }
  ]
}
```

Restart Home Assistant after adding a profile. The profile will then be available during integration setup.

You can also contribute a profile by adding its JSON file under:

`custom_components/tuya_lab/profiles/`

### Profile fields

| Field | Description |
| --- | --- |
| `id` | Unique profile identifier |
| `name` | Profile display name |
| `description` | Optional description of the device |
| `default_version` | Suggested Tuya protocol version |
| `trigger` | Optional periodic DP write used by some devices to enable live updates |
| `stale_timeout` | Reconnect threshold when no data is received |
| `poll_interval` | Seconds between full DP queries; `0` disables polling |
| `live_dps` | DPs used to identify live updates |
| `entities` | Entity definitions exposed by the profile |

### DP decoding

A profile can expose a raw DP directly or decode a portion of a Base64-encoded value.

Example:

```json
{
  "platform": "sensor",
  "key": "voltage",
  "name": "Voltage",
  "dp": 120,
  "decode": {
    "type": "base64",
    "offset": 1,
    "length": 2,
    "signed": false
  },
  "multiplier": 0.1,
  "unit": "V",
  "device_class": "voltage",
  "state_class": "measurement",
  "precision": 1
}
```

| Setting | Description |
| --- | --- |
| `dp` | Tuya Data Point ID |
| `decode.type` | Decoder type; currently `base64` |
| `decode.offset` | Starting byte position |
| `decode.length` | Number of bytes to read |
| `decode.signed` | Interpret the decoded integer as signed when true |
| `multiplier` | Multiply the decoded value by this number |
| `unit` | Home Assistant unit of measurement |
| `device_class` | Home Assistant device class |
| `state_class` | Home Assistant state class |
| `precision` | Suggested display precision |

Only add DPs and decoding rules after confirming their meaning and format.

### Entity platforms

Tuya Lab currently supports profile-defined entities on these platforms:

- **Sensor** — measurements and diagnostic values.
- **Binary sensor** — device connection status or other profile-defined binary entities.
- **Button** — supported IR/RF blaster actions.
- **Remote** — named IR/RF commands.
- **Infrared** — native Home Assistant infrared emitter support on Home Assistant 2026.4 and later, when available.

The entities and actions created for a device depend on its profile.

## Troubleshooting

### Cannot connect to the device

- Confirm the device IP address and that it has not changed.
- Check the device ID and local key.
- Verify the protocol version.
- Make sure Home Assistant can reach the device over the local network.
- Check whether another application is already using the device's local connection.

### Device connects but entities are missing

- Confirm that you selected the correct profile.
- Inspect the device's DPs with the DP sniffer.
- Check that the profile contains the correct DP IDs and entity definitions.
- Review Home Assistant logs for profile loading errors.

### Live data does not update

- Check whether the device requires a trigger DP.
- Review the profile's `trigger`, `live_dps`, `stale_timeout` and `poll_interval` settings.
- Compare the device's raw DP updates with the profile configuration.

### Local connection conflicts

Many Tuya devices accept only one active local connection. Close the Smart Life app and stop other local Tuya integrations temporarily while testing.

## Roadmap

The following are possible future development directions. They are planned ideas, not features currently guaranteed to be available.

- [ ] Expand the library of tested device profiles.
- [ ] Guided DP discovery and device diagnostics.
- [ ] Easier profile creation and validation tools.
- [ ] Improved debugging for undocumented or missing DPs.
- [ ] More configurable entity types and device controls.
- [ ] Better connection diagnostics and compatibility reporting.
- [ ] Community-contributed device profiles.

## Contributing

Have a Tuya device that is not supported yet? Contributions are welcome.

You can help by submitting:

- Tested JSON device profiles.
- DP mappings and decoding details.
- Bug reports and compatibility findings.
- Feature requests and documentation improvements.

Before sharing diagnostic output, remove local keys, credentials and other private information.

- [Report a bug or request a feature](https://github.com/scmsohel/ha-tuya-lab/issues)
- [Explore the repository](https://github.com/scmsohel/ha-tuya-lab)

## Development

Run the decoder tests with:

```bash
python -m pytest tests
```

## License

See the repository for license information.

---

<p align="center">
  Made for the Home Assistant community.
</p>
