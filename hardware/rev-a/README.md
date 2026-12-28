# FanR4 Rev A — dual fan controller

**Status:** archived standalone prototype; predecessor of the direct-plug
daughterboard. 63 × 47 mm, four copper layers; EMC2302-1 SMBus/I2C address
0x2e with two independent open-drain PWM outputs (nominal 26 kHz) and tach inputs.

## Hardware
| Connector | Wiring by pin number |
|---|---|
| J1 | Regulated 12 V DC, GND |
| J2 / J3 | GND, 12 V, TACH, PWM |
| J4 | BPI 3.3 V (I2C pull-ups), SDA, SCL, GND |
| BPI CON2 | J4 corresponds to CON2 pins 1, 3, 5, 6 |

This design is cable-connected, not a direct-plug hat. The generic,
unshrouded 2.54 mm fan headers do not guarantee PC fan mechanical compatibility;
use known keyed adapters with verified pinouts. Never use 5 V or a 19/20 V
source. A regulated 12 V supply with appropriately sized input fuse and wiring
is required. Preserve independent cooling during bring-up.

## Design and verification
Open `FanR4.kicad_pro` with KiCad 10 and matching standard footprints.
`production/` contains Gerber X2, PTH/NPTH drills, BOM, SMD CPL and historical
ERC/DRC/netlist verification. SMD placement is top only; J1–J4 are manual
THT, test pads and mounting holes are not parts. DRC and ERC report zero
violations in the configured checks. Some checks were ignored; no physical
board has been tested. See the [common safety checklist](../../docs/ASSEMBLY.md).

## OpenWrt
Use the actual enabled I2C bus, not an assumed bus number.
```sh
apk update
apk add python3 i2c-tools
i2cdetect -l
# On the router, after copying this release's software folder:
cd /tmp/fanr4
sh install.sh
vi /etc/fanr4.json
python3 /usr/sbin/fanr4.py --probe
/etc/init.d/fanr4 enable
/etc/init.d/fanr4 start
cat /tmp/fanr4-status.json
logread -e fanr4
```
Identify the CPU thermal zone in /sys/class/thermal. The EMC ID registers
0xfd and 0xfe should report 0x36 and 0x5d when probed. Do not force i2c-tools
or use a kernel driver for the same address. Confirm the watchdog and both
tachometers in a supervised bench test. The status JSON is atomic and volatile;
data older than 5 seconds should be marked stale.

At service stop, a supervised manual test is available using
`python3 /usr/sbin/fanr4.py --manual 40 70`; Ctrl+C requests 100%.
Safety logic remains active, but actual fail-safe behavior needs physical tests.
Restart the service when done. Test locally: `cd software && python3 -m unittest -v test_fanr4`.

Original schematic, assembly drawings and guide are in `docs/`. See the
datasheet links retained in the historical README under `docs/original/`.
