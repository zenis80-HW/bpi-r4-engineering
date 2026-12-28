# FanR4 Rev B-L — prototype release with TMP117 contact sensors

This release retains the identical PCB and Gerber geometry from Rev B-L.
The 1:1 outline and pin-1 location (top, inner row towards CPU) were confirmed
in the design conversation on 27 December 2026. Height and actual mating
connector fit still need validation. The prototype was not assembled or tested
on real hardware.

## Changes
- Two external, address-selectable TMP117 modules thermally coupled to the
  heat sinks; TEMP1 at 0x48 and TEMP2 at 0x49.
- Each fan follows its own sensor, with the CPU temperature as a common
  emergency input. Missing or implausible readings request both fans at 100%.
- Keeps three same-bus I2C connectors (J4 OLED; J5 TEMP1; J6 TEMP2),
  SPI1, six GPIO and 12 V branch input. See `docs/Pinout.csv`.

## Manufacturing
Four-layer FR4, 118.50 × 40.50 mm envelope, 1.6 mm thickness and 1 oz outer
copper proposed. Start with five bare prototypes or a similarly small lot;
ENIG or lead-free HASL subject to DFM. All 15 SMD parts are on the top side;
nine connectors are THT, J7 bottom. Check J7 height, 3 mm chassis allowance,
actual cable bend radii and heat-sink access. Use `production/Gerber`,
`BOM.csv` and `CPL_TOP.csv`; do not reorder the B-L design once moving to Rev C.
Follow the [commissioning guide](../../docs/ASSEMBLY.md).

## Surface sensors

J5 and J6 have pins 3.3 V, SDA, SCL and GND. Set TMP117 ADD0 to GND for
0x48 and V+ for 0x49, confirm independently. Mount each small module onto a
clean, flat heat-sink surface near the heat source using a thin thermally
conductive, electrically insulating interface. Keep exposed solder pads
isolated from the metal. Do not insert anything between SoC and cooler or
obstruct the fan. Secure the wire. The sensor measures its die temperature;
validate against a reference thermometer under load and airflow.

## OpenWrt
```sh
apk update
apk add python3 i2c-tools
i2cdetect -l
cd /tmp/fanr4                 # copied software directory
sh install.sh
vi /etc/fanr4.json
python3 /usr/sbin/fanr4.py --probe
/etc/init.d/fanr4 enable
/etc/init.d/fanr4 start
cat /tmp/fanr4-status.json
logread -e fanr4
```
Set the real bus and CPU thermal path, and
`"external_sensors": ["0x48","0x49"]`. For supervised CPU-only initial
testing, use an empty array, then restore both sensors before normal use.
The curves, 80°C emergency and 500 RPM threshold are initial parameters,
not qualified hardware limits. Fan1 and Fan2 follow their own surfaces.
Manual mode does not bypass protections. Do not force I2C reads or share
device address with another driver.

The controller publishes CPU and external readings, requested PWM, RPM,
warnings and timestamp in `/tmp/fanr4-status.json`. Treat readings older
than 5 s as stale. Offline tests: `cd software && python3 -m unittest -v test_fanr4`.
Original reports and translated release notes do not certify the physical
watchdog, thermal response or real fan behavior.
