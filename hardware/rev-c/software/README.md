# FanR4 Rev C — native OpenWrt / LuCI installation

Install only with Rev C hardware and the two passive 10 kΩ NTC probes. The
software owns EMC2302 (0x2e) and ADS1115 (0x48) through i2c-tools. Do not use
another driver or force I2C access. OLED on 0x3c remains independent.

Copy this complete directory to a router using SCP/SFTP, e.g. /tmp/fanr4.
Maintain independent cooling and backup existing configuration.
```sh
apk update
apk add python3 i2c-tools
cd /tmp/fanr4
sh install.sh
i2cdetect -l
for t in /sys/class/thermal/thermal_zone*; do
  echo "$t"; cat "$t/type" "$t/temp"
done
vi /etc/fanr4.json
python3 /usr/sbin/fanr4.py --probe
/etc/init.d/fanr4 enable
/etc/init.d/fanr4 start
ubus -v list fanr4
ubus call fanr4 status '{}'
logread -e fanr4
```
The installer stops an older service, backs up/migrates configuration and
registers procd and LuCI; it does not automatically start the service.
Identify the actual bus and CPU thermal path, and probe with service stopped.
If the probe fails, do not proceed. It restarts rpcd; log in again if required.

Open **Services > FanR4** at `admin/services/fanr4`: CPU and two heat-sink
temperatures, requested PWM and measured RPM, freshness warning, automatic
independent fan curves, manual 30–100% control with safeguards, 100% button,
probe offsets, emergency threshold, minimum RPM, start/restart/autostart.

Initial curve points (°C: %):
- Fan 1: 35:35, 45:45, 55:65, 65:85, 75:100
- Fan 2: 35:30, 45:40, 55:60, 65:80, 75:100

The 80°C emergency and 500 RPM thresholds are provisional. Calibrate to the
actual device and minimum fan speed. The settings file is `/etc/fanr4.json`.
Changes to bus, thermal path or ADC enabled status require service restart.
Disabling ADC is for supervised initial tests only. Missing/implausible
temperature, configured alarm conditions or read errors request 100%;
hardware watchdog and tach logic must be physically validated. A PWM request
does not establish that a failed fan is turning.

Run without hardware on your PC:
```sh
python3 -m unittest -v test_fanr4 test_luci
node test_luci_view.js
```
This snapshot contains installer and sources, not a compiled APK.
