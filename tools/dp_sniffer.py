"""Helper to discover a new device's DPs, for writing a profile.

  pip install tinytuya
  python tools/dp_sniffer.py HOST DEVICE_ID LOCAL_KEY 3.5
  python tools/dp_sniffer.py HOST DEVICE_ID LOCAL_KEY 3.5 --trigger 44=online

Prints the DP query result, then every DP the device pushes. Only DPs you
write with --trigger are ever sent; nothing else is set.
"""
import argparse
import json
import time

import tinytuya

p = argparse.ArgumentParser()
p.add_argument("host")
p.add_argument("device_id")
p.add_argument("local_key")
p.add_argument("version", type=float)
p.add_argument("--trigger", help="DP=value to write every 20s, e.g. 44=online")
a = p.parse_args()

d = tinytuya.Device(a.device_id, a.host, a.local_key, version=a.version)
d.set_socketPersistent(True)
print("STATUS:", json.dumps(d.status()))

trig = None
if a.trigger:
    dp, val = a.trigger.split("=", 1)
    val = {"true": True, "false": False}.get(val.lower(), val)
    try:
        val = int(val)
    except (ValueError, TypeError):
        pass
    trig = (int(dp), val)

last = 0.0
while True:
    if trig and time.time() - last > 20:
        d.set_value(trig[0], trig[1], nowait=True)
        last = time.time()
        print(time.strftime("%H:%M:%S"), ">>> trigger sent", trig)
    data = d.receive()
    if data:
        print(time.strftime("%H:%M:%S"), json.dumps(data.get("dps", data)))
