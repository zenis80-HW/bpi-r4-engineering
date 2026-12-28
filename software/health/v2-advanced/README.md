# BPI-R4 Health Monitor v2.0.0 Advanced — OpenWrt / LuCI

Latest recovered health-monitoring release. Extends v1 without replacing
FanR4 or OLED. Native Python/procd and LuCI/rpcd; no anonymous HTTP listener.
Does not change network policy, firewall, boot configuration or modem
configuration and does not send cooling/GPIO/I2C commands.

## Installation and upgrade
Copy the complete folder via SCP/SFTP to /tmp/BPI_R4_Health_Monitor.
Requires OpenWrt 25.12 with LuCI/rpcd, Python 3 standard library, ubus, procd.
Optional installed tools provide additional features: iw/iwinfo, ethtool-full,
mmcli, wg, occtl, mwan3, sms_tool (opt-in AT only), msmtp (opt-in email only).
Do not force tool conflicts. Back up previous files, use a maintenance window.
```sh
cd /tmp/BPI_R4_Health_Monitor
python3 --version
sh install.sh --check
sh install.sh
/etc/init.d/bpi-health status
ubus -v list bpi_health
ubus call bpi_health status '{}'
ubus call bpi_health history '{"hours":1,"series":"[\"cpu.temp_c\",\"fan.ntc1_c\"]"}'
logread -e bpi-health
```
Only proceed after successful check. The installer preserves existing base
configuration, backs up its own files, starts/enables the daemon and restarts
rpcd/uhttpd. A new LuCI login may be required. Wait for slow collectors to
produce data. It does not restart the router, FanR4 or OLED by default.

Open **Status > BPI-R4 Health Monitor** (`admin/status/bpi-health`).

## Eight sections
| Section | Contents |
|---|---|
| Overview | CPU/core usage and clocks, thermal zones, RAM/load, conntrack, disks, NVMe hwmon, FanR4 |
| Network and SFP | netifd logical networks, negotiated speed, RX/TX, cumulative errors, optical DDM |
| 5G and Wi-Fi | signal and RAT, Wi-Fi per-radio/interface data, optional MLO detail |
| VPN | OpenVPN, OpenConnect in/out, WireGuard peer and recent handshake counts |
| History | 1/6/24 h RAM plots, optional 7/30 day NVMe plots |
| Alarms | Debounced diagnostic thresholds and transitions to syslog |
| Settings | Thresholds, watched WANs, SFP interfaces, MM ID, expected FanR4 |
| Advanced | WAN probes, extended radio/modem, NVMe and notification status |

Counters may overlap on VLAN/bridge/physical devices; link flags do not
prove end-to-end connectivity. Monitor usage of the CPU thermal zone is not
a heat-sink measurement. Not every driver/module exposes MLO, DDM or signals.
Missing data remains unavailable rather than becoming zero.

## New advanced features

**WAN reachability:** disabled until real logical WAN names are explicitly
selected (up to 4). Configure up to 3 authorized IPv4 ICMP targets, for example
1.1.1.1 or 9.9.9.9. Each cycle (30–300 s) uses at most 3 probes per target/WAN,
verifies the device-bound route and invokes ping bound to that device. It
does not fall back to unbound ping or change routes/failover. If two WANs
share a device, they are not considered distinguishable. Measures mean RTT,
loss and successive RTT variation, not one-way jitter. ICMP filtering can
look like a fault. Validate policy/VRF paths manually where applicable.

**Wi-Fi 7 / MLO:** passive driver-reported EHT, MLO link IDs, width, RSSI,
rate and cumulative retries/failures. No client MACs in dashboard. Interface
association counts are not unique people or stations.

**Modem:** uses existing ModemManager and/or read-only OLED bridge. No direct
QMI access. Optional AT diagnostic polling for Quectel RM502Q-GL is disabled
by default. Use solely a verified unused dedicated AT port and sms_tool:
`/etc/bpi-health-at.json` (root-only 0600; empty port disables).
Supported queries are AT+QENG="servingcell", AT+QCAINFO and AT+QCFG="ims".
Example configuration (only if the port is really free):
```json
{"port":"/dev/ttyUSB3","interval":120}
```
Do not activate when ModemManager, SMS/USSD or another service owns the port.
Process and lock checks are best effort, not exclusive ownership guarantees.
Firmware output is parsed only where recognized. No secret modem identifiers
are transmitted to external recipients by the module.

**NVMe history:** disabled unless exact RW NVMe mount is selected. Verify
/proc/mounts and df; supported ext4/f2fs/xfs device nodes /dev/nvmeXnY[pZ].
No formatting or mounting is performed. No fallback to SD if the disk is
missing. Writes its private bpi-health directory, 5 minute aggregates,
up to 288 records/day, 4 MiB daily file limit, own-file retention 30 days.
No bind/LVM/Btrfs mount support. RAM history remains about 24 hours.
The summary uses available sample means rather than instantaneous peaks.

**Notifications:** default off. Edit local root-only
/etc/bpi-health-notify.json over SSH, not through LuCI. Example structure:
```json
{"telegram_token":"","telegram_chat":"","email_to":"","minimum_level":"critical","recoveries":true}
```
Use authorized token/chat and configured msmtp/TLS/CA. Never commit secrets.
Events are batched in RAM with max one attempt per minute; no delivery
guarantee or persistent queue. Total WAN failure may prevent notifications.
Remote syslog uses the router's existing setup. The local Prometheus format
file /tmp/bpi-health/metrics.prom is root-only; no exporter or listener added.

## Optional OLED integration
```sh
sh install.sh --oled-bridge
sh install.sh --oled-pages
```
The bridge preserves earlier compatible data reuse and is idempotent.
Additional pages show health and WAN RTT/loss/variation in the uptime/load
group. Existing page order and FanR4 priority settings are unchanged.
Known source anchors are required; if a customized OLED fails the check,
do not force the patch. The bridge does not add direct modem or I2C reads.

## Configuration and monitoring paths
- /etc/bpi-health.json: base persistent configuration.
- /etc/bpi-health-advanced.json: advanced non-secret configuration.
- /etc/bpi-health-notify.json, /etc/bpi-health-at.json: private root-only files.
- /tmp/bpi-health/status.json, history.jsonl, metrics.prom: local volatile data.
- Alarms use diagnostic default warning/critical thresholds and debounce;
  tune to real hardware limits. FanR4's separate protections are unchanged.
- Under defaults, no external probe/notification traffic or continuous SD
  history writes. The OLED base public-IP service, if enabled, is separate.

## Rollback and verification
Remove the new OLED pages first, then use the exact printed backup directory:
```sh
sh install.sh --remove-oled-pages
sh install.sh --rollback /root/bpi-health-backup-XXXXXXXX
```
A pre-existing bridge remains if it was present before upgrade. Preserve
private backup files; the NVMe history is not deleted. Temporary service stop:
`/etc/init.d/bpi-health stop`.

Offline tests (Python fixtures and simulated LuCI):
```sh
PYTHONPATH=root/usr/local/bin python3 -m unittest discover -s tests -p 'test_*.py' -v
node tests/test_view.js
```
The archived release recorded 41 Python tests and one JS mock plus isolated
Linux smoke testing. Real router installation, wireless/optical/modem
drivers, actual NVMe, Telegram/email and thermal performance require user
acceptance/bench testing. No hardware testing is implied.

Roadmap (not implemented): full NVMe SMART health, per-module optical alarm
thresholds and more hardware power/sensor telemetry (INA226/INA238).
