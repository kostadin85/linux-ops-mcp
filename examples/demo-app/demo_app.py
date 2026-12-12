"""A tiny service that fails until its config file exists: the fault the agent should find."""

import json
import time

CONFIG = "/etc/demo-app/config.json"

with open(CONFIG, encoding="utf-8") as handle:
    config = json.load(handle)

while True:
    print(f"demo-app running, port {config['port']}", flush=True)
    time.sleep(30)
