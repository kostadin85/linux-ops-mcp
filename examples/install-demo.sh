#!/usr/bin/env bash
# Installs a deliberately broken service for the demo.
# Run on the Linux host:  sudo ./examples/install-demo.sh
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"

install -D -m 0644 "$here/demo-app/demo_app.py" /opt/demo-app/demo_app.py
install -D -m 0644 "$here/demo-app/demo-app.service" /etc/systemd/system/demo-app.service
rm -f /etc/demo-app/config.json   # the fault the agent should find

systemctl daemon-reload
systemctl reset-failed demo-app.service 2>/dev/null || true
systemctl restart demo-app.service || true

echo "demo-app installed. It fails until /etc/demo-app/config.json exists."
