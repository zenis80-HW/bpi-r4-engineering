# BPI-R4 Health Monitor v1.0.0 — OpenWrt / LuCI

Independent procd collector/dashboard. Works even without a FanR4 board. Reads
system, network and optional existing FanR4/OLED data; does not control cooling,
GPIO, I2C, AT, modem, firewall, routes or VPN. No new HTTP port.

## Install
Copy the complete folder to /tmp/BPI_R4_Health_Monitor. Requires OpenWrt
25.12 with LuCI/rpcd, Python 3 standard library, ubus/procd. Optional
iwinfo/iw, ethtool-full, mmcli, wg and occtl provide more information; missing
tools yield N/D. The installer does not install packages automatically.
```sh
cd /tmp/BPI_R4_Health_Monitor
python3 --version
sh install.sh --check
sh install.sh
/etc/init.d/bpi-health status
ubus -v list bpi_health
ubus call bpi_health status '{}'
logread -e bpi-health
```
Only proceed on successful check. The installer backs up its files and
preserves /etc/bpi-health.json, starts/enables bpi-health, restarts rpcd.
Log in again if required. Wait for 10–60 seconds for slow collectors.

Open **Status > BPI-R4 Health Monitor** (`admin/status/bpi-health`). Seven
sections: Overview, Network/SFP, 5G/Wi-Fi, VPN, History, Alarms, Settings.
CPU/core frequencies/temperature, RAM/load/uptime/conntrack/storage,
FanR4 sensor/RPM/PWM data when fresh; netifd link/traffic/error details,
SFP DDM where available; wireless associations and cellular signal; VPN
session/peer/process counts. Interface totals may overlap, and VPN/link
state is not a reachability test. No session names, remote IPs or keys are
retained by Health VPN collector.

## History, alarms and bridge
Fast sampling 10 s; independent worker intervals for slow data. RAM history
around 30 s per sample, up to 24 h / approximately 2900 samples and 8 MiB.
1/6/24 h views aggregate available values; missing values are not zero.
Alarm debounce defaults to three consecutive samples, applies to recovery,
and marks missing active alarms unverified. Events go to syslog and a
bounded RAM log. Thresholds are diagnostic suggestions, not thermally
qualified limits. Watch named WANs only; expect FanR4 only when installed.

With compatible OLED v3 LuCI, optional read-only bridge:
```sh
sh install.sh --oled-bridge
# Remove only the bridge hook:
sh install.sh --remove-oled-bridge
```
The installer verifies known source anchors and backs up the old OLED
module. Reuses its signal and SFP measurements, not QMI, AT or I2C access.
If absent, Health uses existing ModemManager data when available, never
direct QMI/AT. Snapshots are kept in private RAM.

## Rollback and testing
```sh
sh install.sh --remove-oled-bridge
sh install.sh --rollback /root/bpi-health-backup-XXXXXXXX
```
Use actual printed backup directory. Restore previous module/config/service.
For temporary stop: `/etc/init.d/bpi-health stop`.
Desktop checks:
```sh
PYTHONPATH=root/usr/local/bin python3 -m unittest discover -s tests -p 'test_*.py' -v
node tests/test_view.js
```
The archived tests are simulated. No physical PCB, device-driver or real
router behavior was validated. See original release notes for exact legacy
diagnostic details and [v2 Advanced](../v2-advanced) for the later features.
