# OLED v3 — OpenConnect server (ocserv) add-on

A reversible patch for an existing compatible OLED v3. Uses local
`occtl --json --no-pager show users` to show connected server sessions, a
summary and per-client pages. Retains the fixed WWAN header. No changes to
ocserv, VPN, network, firewall, the web server or OLED settings.

Copy only this script to /tmp and verify before changing the router:
```sh
python3 /tmp/oled-ocserv-update.py --check
python3 /tmp/oled-ocserv-update.py
python3 /usr/local/bin/oled-monitor.py --ocserv-diagnose
```
If the expected anchors are absent, do not force the patch. It creates a
backup and restarts the display service as needed.
Removal: `python3 /tmp/oled-ocserv-update.py --remove`.

The OLED LuCI release already integrates this add-on. Do not apply twice.
The displayed session username and assigned IP may be private. No full
session cookies, remote public peer IPs or credentials are retained.
