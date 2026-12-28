# FanR4 Rev B-L — shaped mechanical prototype

**Status:** preliminary routed prototype prior to the documented
mechanical confirmation. Use the subsequent [B-L prototype release](../rev-b-l-prototype)
for the approved outline and matching TMP117 control software.

The shaped board is 118.50 × 40.50 mm maximum envelope, four-layer FR4, proposed
1.6 mm / 1 oz outer copper. A narrow arm and crosspiece leave the heat sink
open. J7 female 2×13 at 2.54 mm pitch mates vertically from the bottom. Design
assumption at this stage: pin 1 at the top, inner row towards the CPU.
The right edge extends 1.86 mm beyond the outer row's center. Confirm
vertical clearance, chassis clearance, cable routing, support and actual pin 1.

| Connector | Wiring |
|---|---|
| J1 | Fused branch from regulated BPI 12 V DC input, GND |
| J2/J3 | GND, protected 12 V, TACH, PWM (JST XH, 2.50 mm) |
| J4/J5/J6 | 3.3 V, SDA, SCL, GND (JST PH, 2.00 mm) |
| J8 | 3.3 V, MOSI, MISO, SCLK, CS0, GND |
| J9 | 3.3 V, GPIO62, GPIO81, GPIO80, GPIO50, GPIO53, GPIO52, GND |
| J7 | CON2, see docs/Pinout.csv |

OLED 0x3c, EMC2302 0x2e, proposed TMP117 0x48/0x49 on the same I2C bus.
I/O is 3.3 V only. The included original CPU-only controller software does
**not** yet read the external TMP117 modules. For this snapshot, follow the
Rev A software process (see [Rev A](../rev-a/README.md#openwrt)); upgrade
to the B-L prototype code for TMP117 surface-temperature control. Do not
put 12 V on CON2. Verify branch fuse, adapters, fan start-up current and
absence of backfeed.

The drawings in `docs/` include a scale 1:1 mechanical template and top/bottom
assembly views. `production/` includes BOM, SMD CPL (native KiCad coordinates
in mm), Gerbers and tests. Connectors are THT (J7 bottom).
KiCad 10 ERC/DRC reports are archived; zero configured violations are not
a physical validation. Verify DFM and rehearse the
[commissioning checklist](../../docs/ASSEMBLY.md). Run mocked tests:
`cd software && python3 -m unittest -v test_fanr4`.
