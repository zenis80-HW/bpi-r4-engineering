# FanR4 Rev C — BPI-R4 direct-plug fan and sensor daughterboard

**Latest hardware snapshot; prototype only.** A four-layer, shaped expansion
board maintaining the approved Rev B-L mechanical envelope (118.50 × 40.50 mm).
Direct downward J7 connection to the upward-facing CON2, with a separate
fused 12 V branch from the BPI-R4 input. Side-entry external connectors face
inward, keeping the heat-sink region open.

## Improvements over B-L
- Two external **passive contact NTC** probes in place of TMP117 breakout
  modules; ADS1115 16-bit I2C ADC on the daughterboard.
- Two, not three, external I2C headers: OLED and future expansion. Both share
  the bus with EMC2302 and ADS1115.
- Two independently controlled 12 V four-wire PWM fans, tachometer feedback,
  local regulator and protective devices.
- SPI1 and six digital GPIO at 3.3 V. No direct power loads or 5 V.
- LuCI service controller and sensor-offset calibration.
- JLCPCB/NextPCB BOM and JLCPCB Pick & Place (CPL) exports.

![Rev C PCB top](docs/PCB_TOP.png)

## Pinout

| Connector | Pin 1 -> last |
|---|---|
| J1 power | VIN 12 V DC, GND |
| J2/J3 fans | GND, protected 12 V, TACH, PWM |
| J4 OLED | BPI_3V3, SDA, SCL, GND |
| J5 AUX I2C | BPI_3V3, SDA, SCL, GND |
| J6/J10 contact sensors | NTC1 / NTC2, GND |
| J8 SPI1 | BPI_3V3, MOSI, MISO, SCLK, CS0, GND |
| J9 GPIO | BPI_3V3, GPIO62, GPIO81, GPIO80, GPIO50, GPIO53, GPIO52, GND |
| J7 bottom CON2 | 2×13 socket, refer to docs/Pinout.csv |

J1–J3 use JST XH 2.50 mm; J4–J6 and J8–J10 use JST PH 2.00 mm.
The fans need a correctly wired adapter, not a color-based assumption.
I2C addresses: OLED 0x3c, EMC2302 0x2e, ADS1115 0x48. Verify pinmux,
pull-ups, voltage, rise time and the BPI 3.3 V rail current budget.

## Hardware and manufacturing
Open `FanR4.kicad_pro` with KiCad 10. Board sources, drawings, scale template,
netlist and historical DRC/ERC reports are included. `production/Gerber/`
contains the four-layer fabrication exports and separate PTH/NPTH drills.
`production/BOM.csv` is the authoritative placement designator list;
`production/CPL_TOP.csv` is the original SMD coordinate export.

Read [supplier assembly data](production/JLCPCB/README.md) and the
[commissioning checklist](../../docs/ASSEMBLY.md). Confirm the bottom socket
body and height, actual 3 mm chassis allowance, solder tail and wired connectors;
do not change the outline without checking the fit. Four-layer FR4, 1.6 mm,
1 oz outer copper, minimum 0.15 mm clearance and 0.20 mm tracks are design
recommendations to verify with the fab. Do not order in volume before testing.

## Heat-sink measurement

Two Vishay NTCAFLEX05103GL flexible surface-temperature sensors are proposed:
10 kΩ at 25°C, R25 ±2%, B25/85 3435 K. Each is connected between NTCx and GND.
The on-board 10 kΩ 0.1% divider, 1 kΩ/100 nF input filter and ADS1115
provide the measurement; the third ADC channel measures the 3.3 V rail and
the fourth is grounded. No extra power is needed on the probe.

J6 = sensor 1, suggested main CPU heat sink; J10 = sensor 2, another heat sink,
e.g. Wi-Fi. Bond the flat sensitive area to the clean surface with a thin
electrically insulating thermal interface. Follow probe termination limits
and strain-relieve cables; do not obstruct airflow or place the sensor
between the chip and its heat sink. Check EMI with the fans at various speeds.

Approximate conversion:
```text
R_ntc = 10000 * V_ntc / (V_rail - V_ntc)
T_C   = 1 / (1/298.15 + ln(R_ntc/10000)/3435) - 273.15
```
Calibrate against a reference surface thermometer at multiple temperatures;
ADC resolution is not total accuracy. Use the manufacturer's R/T table for
higher accuracy. CPU thermal zone and heat-sink temperature are not equivalent.

## OpenWrt and LuCI
Follow [software installation](software/README.md). Never install Rev C
ADC software for a TMP117-based B-L board. The controller reads the two probe
temperatures and CPU zone; automatic/manual PWM and emergency behavior remain
independent from OLED/Health monitoring.

## References
- [Banana Pi BPI-R4](https://docs.banana-pi.org/en/BPI-R4/GettingStarted_BPI-R4)
- [EMC2302 datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/EMC2301-2-3-5-Data-Sheet-DS20006532A.pdf)
- [ADS1115 datasheet](https://www.ti.com/lit/ds/symlink/ads1115.pdf)
- [Vishay flexible NTC datasheet](https://www.vishay.com/docs/29132/ntcaflex05.pdf)
- [TPS7B69-Q1 datasheet](https://www.ti.com/lit/ds/symlink/tps7b69-q1.pdf)

Historical design documents and software reports are retained alongside the
sources. Current repository checks are offline only; electrical/thermal
performance and real LuCI installation remain to be tested.
