# OLED Monitor v3 — BPI-R4 / OpenWrt / SSD1306 I2C

Base Python service for a 128×64 SSD1306 OLED at the configured I2C address
(default 0x3c). Provides a fixed cellular operator, RAT and signal header,
and rotates system temperature/CPU/RAM, disks, OpenVPN, WWAN, individual WLANs,
multi-WAN rates and IPv4, OpenConnect client, and optical diagnostics.

## Install on the router
Prerequisites: working I2C/SSD1306 on the BPI-R4; Python 3 standard library,
ubus/uci, iw or iwinfo/hostapd, and either uqmi or mmcli for modem telemetry.
curl/CA certificates and ethtool-full are optional for WAN and SFP.
Do not force a conflicting package or use uqmi concurrently with ModemManager.

Copy the complete folder to /tmp/oled-monitor-v3; back up router settings.
```sh
cd /tmp/oled-monitor-v3
sh install.sh
vi /etc/oled-monitor-v3.json
python3 /usr/local/bin/oled-monitor.py --diagnose
/etc/init.d/oled-monitor restart
logread -e oled-monitor
```
The installer backs up previous daemon and init/config files, migrates v1/v2
settings when appropriate and enables/starts oled-monitor. It does not change
bootloader, Device Tree, routing, firewall or VPN configuration. The diagnose
option can make public-IP HTTPS queries when enabled. Console test:
`python3 /usr/local/bin/oled-monitor.py --console`.

## Configuration
- `i2c_bus` and `address`: identify the actual bus and SSD1306 address.
  Page interval defaults to five seconds. Contrast and flip are configurable.
- `disk_paths`: automatic data mounts or explicit list such as /overlay and
  /mnt/nvme. WLAN traffic uses Linux interface-counter deltas, not PHY rates.
- `modem_backend`: auto, qmi or mm. Use the actual QMI device or MM modem ID.
  For MM extended signal, use `mmcli -m ID --signal-setup=15` only with the
  correct device and existing ownership. Pure MBIM and AT are not implemented.
- `wan_interfaces`: UCI logical names (e.g. wan, wan2, wwan). Otherwise inventory
  derives candidate WANs from firewall zones/default routes and modem devices.
  Rates can omit hardware-offloaded counters.
- `public_ip_enabled`: enabled in archived defaults. Requests are HTTPS,
  interface-bound, no unbound fallback. The default api.ipify.org endpoint
  sees the egress IP; disable or select an authorized endpoint. A result is
  egress IPv4 for that request, not proof of WAN routing policy.
- `optical_devices`: optionally map logical WAN names to the underlying
  interface(s) when auto-detection fails. DDM and negotiated speed depend on
  ethtool and the module/driver; absent reads are N/D.
- OpenConnect client pages use netifd state and tunnel IP. OpenVPN status
  and optional local management sockets must be configured by the operator.
  Process or link state does not establish end-to-end tunnel reachability.
  Do not open a TCP management listener or reuse a socket owned by another
  controller.

For server-side OpenConnect, use the [ocserv add-on](../ocserv-addon). For LuCI
controls, use [v3 LuCI](../v3-luci), which already includes that add-on.
To roll back the base service, restore its previous daemon and init file from
the backup path printed by the installer, then restart; keep the prior JSON.

Offline test: `python3 -m unittest -v test_monitor`.
