# System integration and OpenWrt service map

## Architecture

```text
BPI-R4 CON2 (3.3 V I2C, SPI, GPIO)
       | shared I2C
       +-- SSD1306 OLED 0x3c (external)
       +-- EMC2302 fan controller 0x2e (FanR4)
       +-- ADS1115 0x48 (Rev C board; two passive NTCs)
       +-- auxiliary I2C port (future expansion)

12 V DC input -- fused branch --> FanR4 power --> two 4-wire 12 V fans

FanR4 daemon --> /tmp/fanr4-status.json --> OLED and Health collectors (read only)
OLED daemon --> /tmp/oled-luci/status.json --> OLED LuCI preview/control
OLED optional bridge --> /tmp/bpi-health --> Health Monitor
Health daemon --> status / history / metrics (local) --> LuCI
```

B-L uses **external TMP117 modules** at 0x48 and 0x49 instead of the
on-board ADS1115. Never mix the two configurations. The BPI thermal zone is
the CPU/SoC temperature, not the physical heat-sink surface temperature.

| Service | LuCI menu | RPC object | Persistent config |
|---|---|---|---|
| FanR4 Rev C | Services > FanR4 | `fanr4` | `/etc/fanr4.json` |
| OLED LuCI | Services > OLED Monitor | `oled_luci` | `/etc/oled-luci.json`, `/etc/oled-monitor-v3.json` |
| Health Monitor | Status > BPI-R4 Health Monitor | `bpi_health` | `/etc/bpi-health.json` (+ v2 advanced/private configs) |

Target platform from the releases: OpenWrt 25.12 with LuCI/rpcd, Python 3,
ubus and procd. Dependencies vary by release and device; read that README.
Install from SSH after taking backups. There is no separate APK package build
in these snapshots. The installers use native files and init services.

## Diagnostics

```sh
i2cdetect -l
ls /dev/i2c-*
ubus -v list fanr4
ubus -v list oled_luci
ubus -v list bpi_health
logread -e fanr4
logread -e oled-monitor
logread -e bpi-health
```

If LuCI shows 404 at `/cgi-bin/luci/admin/status/bpi-health`, check the menu
file and ACL in `/usr/share/luci/menu.d` and `/usr/share/rpcd/acl.d`. During a
maintenance window restart rpcd, remove stale `/tmp/luci-indexcache` if
present, restart uhttpd if required, and log in again. Follow the installer
and ensure the backend is executable. A missing page may mean missing menu,
ACL or backend, not a broken board.

If OLED page navigation returns "Method or argument not allowed", the
standalone RPC fix or the included corrected LuCI release handles the
`ubus_rpc_session` metadata. Do not loosen ACLs or expose generic shell access.

## Privacy and external services

OLED public-IP lookup is enabled in the archived default config, to a
configurable HTTPS endpoint. It can disclose the WAN egress IP to the endpoint;
disable it by setting `public_ip_enabled` to false if not wanted. Monitoring
values are not end-to-end availability guarantees. Missing values are shown
as unavailable. Health v2 WAN pings, notifications, AT port access and NVMe
storage are opt-in. Avoid concurrent ownership of modem/QMI/AT or I2C devices.
No added HTTP listener is required. Restrict LuCI to authorized administrators.
