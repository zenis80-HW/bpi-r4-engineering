# FanR4 Rev B — preliminary electrical schematic

**Not for PCB production.** This snapshot ends at the schematic stage. It
does not include a routed board, Gerbers or CPL. It records planned direct
connection to the BPI-R4 CON2 header, a 12 V input branch, 3 I2C connectors,
SPI and 6 digital GPIO signals.

## Electrical interface
| Connector | Pin sequence (1 -> n) |
|---|---|
| J1 | 12 V DC, GND |
| J2 / J3 | GND, PTC-protected 12 V, TACH, PWM |
| J4 / J5 / J6 | BPI 3.3 V, SDA, SCL, GND (same I2C bus) |
| J8 | 3.3 V, MOSI, MISO, SCLK, CS0, GND |
| J9 | 3.3 V, GPIO62, GPIO81, GPIO80, GPIO50, GPIO53, GPIO52, GND |
| J7 | Bottom female 2×13, 2.54 mm, CON2 |

CON2 3.3 V pins 1/17; SDA pin 3 GPIO18; SCL pin 5 GPIO17; GND pins
6/9/14/20/25. Pins 2/4 (5 V) are unconnected. SPI pins 19, 21, 23, 24
and the listed GPIO must have the appropriate device-tree pinmux and no
conflict with other functions. Signals are unbuffered 3.3 V, not 5 V tolerant.

Proposed I2C devices: SSD1306 OLED 0x3c, EMC2302 0x2e, two address-selectable
TMP117s at 0x48/0x49. Fit pull-ups only after checking existing bus pull-ups
and rise times.

The mechanical constraint was 3 mm to the chassis from the upward-facing
header. The PCB should avoid the CPU heat sink and use inward-facing
right-angle connectors. Board geometry was not released here.

Open the KiCad project and review `Schema_FanR4_RevB_preliminare.pdf` and
`ERC.txt`. ERC reported zero errors/warnings under the configured checks.
Proceed to [Rev B-L](../rev-b-l/README.md) for laid-out hardware.
