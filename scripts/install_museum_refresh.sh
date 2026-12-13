#!/bin/bash
# Run as the SSH deployment user on the museum host. Only this project is changed.
set -euo pipefail
archive=${1:?Pass the runtime archive}
runtime=/opt/moscow-museums-refresh
site=/var/www/moscow-museums
service_user=museum-refresh
test -L "$site/current"
if ! id "$service_user" >/dev/null 2>&1; then
    sudo useradd --system --no-create-home --shell /usr/sbin/nologin "$service_user"
fi
sudo install -d -o "$service_user" -g "$service_user" -m 755 "$runtime"
sudo tar --no-same-owner -xzf "$archive" -C "$runtime"
sudo chown -R "$service_user:$service_user" "$runtime"
sudo -u "$service_user" python3 -m venv "$runtime/.venv"
sudo -u "$service_user" "$runtime/.venv/bin/python" -m pip install 'requests>=2.32,<3' 'beautifulsoup4>=4.12,<5'
sudo chown "$service_user:$service_user" "$site" "$site/releases"
sudo install -m 644 "$runtime/scripts/museum-refresh.service" "$runtime/scripts/museum-refresh.timer" /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/museum-refresh.service /etc/systemd/system/museum-refresh.timer
sudo systemctl daemon-reload
sudo systemctl enable --now museum-refresh.timer
sudo systemctl start --no-block museum-refresh.service
systemctl list-timers museum-refresh.timer --no-pager
