# OLED Monitor v3 LuCI — corrected RPC release

Native LuCI control module for an already-working OLED v3 service. Contains
the Python control/patch layer, LuCI view, rpcd executable and read/write ACLs.
No second process writes to the panel, no new HTTP port, and no bootloader,
Device Tree, I2C address, modem, VPN/firewall or existing web-port changes
are intentionally made. The installer refuses an unrecognized customized
base rather than overwrite it blindly.

## Install / upgrade
Make a backup and copy this complete directory to /tmp/OLED_LuCI on OpenWrt.
```sh
cd /tmp/OLED_LuCI
sh install.sh --check
sh install.sh
ubus -v list oled_luci
ubus call oled_luci status '{}'
/etc/init.d/oled-monitor status
logread -e oled-monitor
```
Proceed only if the check says OK. Installation retains base
/etc/oled-monitor-v3.json, creates a private /root/oled-luci-backup-...,
adds the compatible ocserv patch if missing, and restarts rpcd and the OLED
service only if it was active. A fresh LuCI login may be needed. No FanR4 restart.

Open **Services > OLED Monitor**. Controls include OLED power (not router power),
contrast, 180° flip, auto/fixed page, groups/order, page and refresh times,
previous/next and resume rotation. The preview refreshes roughly every 2 s
and represents the intended framebuffer, not measured physical pixels.
Persistent control settings: /etc/oled-luci.json. If a fixed page disappears,
the monitor falls back to another page and returns when it becomes available.

## Information
Retains the earlier display pages, including server/client VPN, WAN/public
IPv4/rates, disk, wireless station count and SFP diagnostics. Adds uptime,
load, CPU frequency, individual thermal zones, available cellular metrics,
WAN errors/drops, SFP temperature/voltage/bias, WireGuard peers/handshakes,
and two FanR4 pages if /tmp/fanr4-status.json exists. Optional FanR4 alarm
priority changes display rotation only, **not cooling behavior**.
Missing values show N/D; counters are not necessarily full hardware totals.
The state/preview is volatile /tmp/oled-luci/status.json.

## RPC correction
The corrected backend recognizes LuCI's `ubus_rpc_session` metadata and
discards it after type validation; application parameters and ACLs remain
strict. The old backend could reject manual rotation and writes with
"Method or argument not allowed". For an already deployed earlier LuCI
module, use the [standalone hotfix](../rpc-hotfix) rather than reinstalling
the base daemon. This snapshot includes the corrected backend.

## Rollback and test
```sh
sh install.sh --rollback /root/oled-luci-backup-XXXXXXXX
```
Replace the example with the exact printed backup path. The installer restores
its former files/services, removes only its additions and keeps the base v3 JSON.
For testing on a desktop:
```sh
PYTHONPATH=. python3 -m unittest discover -s tests -p 'test_*.py' -v
node tests/test_view.js
```
Tests use mocks; actual OLED and rpcd compatibility should be verified on
OpenWrt. Use LuCI only inside a trusted admin network. Display data may expose
usernames, SSIDs and IP addresses; no new public IP requests are introduced
beyond the base v3 configured behavior.
