# Hardware manufacturing and commissioning

Choose exactly one revision. Never mix Gerbers, boards, BOM, CPL, firmware
or pinout from different releases. Rev B schematic has no PCB or order data.
The default manufacturing reference is Rev C; older snapshots are archived
for engineering traceability.

## Board preparation
- Open `FanR4.kicad_pro` using KiCad 10 with standard footprints installed.
  The local symbol library is included. Review ERC/DRC reports and all ignored
  checks. Correct/qualify any remaining mechanical, electrical or DFM issue
  before volume production.
- In the selected `production/Gerber` directory, ZIP the Gerber copper,
  solder mask, silkscreen, paste, edge profile and PTH/NPTH drill files
  (do not use drill-map PDFs as drill data). Use the factory's viewer and DFM.
- Four copper layers, FR4, proposed 1.6 mm thickness, 1 oz outer copper;
  nominal min copper clearance 0.15 mm and signal track 0.20 mm. Agree the
  actual stack-up with the fabricator. Start with a small prototype lot.
- For Rev B-L / C, verify the 118.5 × 40.5 mm maximum shaped outline,
  front/back orientation, connector body clearance and the 3 mm chassis
  allowance. Print the PDF template at 100%, check the scale mark, align it
  with the specific CON2 header, and check that heat sink and fan remain clear.
- Bottom-facing 2×13 female J7 requires the right height and socket fit. The
  pin 1 orientation was confirmed during the B-L prototype design; confirm
  again on the actual assembly while powered off. Neither M3 support hole is
  guaranteed to match a motherboard mounting point.
- Verify every real part package and orientation. The Rev C supplier BOM has
  three unresolved catalog mappings; check availability, THT support, and
  verify the assembly preview. Do not substitute a part solely on value.

## Power and connection safety
Use a regulated 12 V DC source and a protected parallel branch from the BPI-R4
12 V input for the daughterboard. Never route 12 V through CON2; neither the
USB-C 20 V PD input nor 5 V is the correct source. Size the PSU, fuse, cable
and connectors for the combined system plus both fans and their start-up
surge. The proposed continuous target is up to 1 A per fan for B-L/C, pending
thermal qualification. Keep common ground, separate the on-board and BPI 3.3 V
rails as designed, and check power sequencing and backfeeding.

GPIO, SPI and I2C are 3.3 V signals; no 5 V, no direct power loads. Check actual
pinmux and rail budget. JST fan-control headers need verified adapters to a
PC fan; never rely only on wire color. Mount temperature probes with electrically
insulating thermal contact and strain relief away from spinning blades.

## Bring-up
1. Inspect bare and assembled boards, PTH alignment, solder joints, polarity
   and IC pin 1. Measure continuity and absence of shorts between each supply
   and ground with power off.
2. Power the daughterboard from a current-limited 12 V bench supply, without
   BPI-R4, external sensors or fans. Check current, polarity and the local 3.3 V
   rail. Stop on abnormal current or heating.
3. Verify both fan branches, pinout, start current and power sequencing. Turn
   off before installing the daughterboard. Confirm J7 orientation, vertical
   clearance, insulating supports, and freedom of the heat sink and cables.
4. Verify I2C bus, addresses, thermal readings, and correct controller ID with
   the matching release and safe cooling. Do not force I2C access or use a
   competing kernel driver for the same device.
5. Start with fans at 100%. Measure PWM frequency and tachometer feedback,
   minimum reliable speed, startup, both channels and temperature response.
6. Simulate sensor loss and communication faults under controlled conditions;
   verify watchdog behavior and real fan movement. Do not assume a PWM request
   is proof of cooling. Leave the original CPU fan in service.
7. Perform thermal/electrical tests under actual combined load in the closed
   chassis. Only after successful bench and installed-system qualification
   consider production use.

This checklist is a prototype commissioning guide, not a certificate of safety.
