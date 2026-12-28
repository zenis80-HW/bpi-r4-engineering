# Rev C / JLCPCB assembly package

Use the Rev C Gerber folder (ZIP its manufacturing files) together with:
- `FanR4_RevC_BOM_JLCSMT.xlsx`: 20 grouped lines, 33 PCB components
  (23 SMT and 10 THT). 17 exact manufacturer/catalog matches were identified.
- `FanR4_RevC_CPL_JLCSMT.csv` or the identical `.xlsx`: 33 placement rows,
  32 top / 1 bottom, matching the BOM reference designators.
- `FanR4_RevC_CPL_JLCSMT_mm.csv`: equivalent CSV using explicit "mm" coordinate
  suffixes like the supplied JLCPCB sample. Use one CPL file, not both.

Coordinates use the Gerber/KiCad origin in mm, not an independently shifted
origin. Negative Y is intentional. SMT positions retain the original KiCad
export; THT centers are derived from the fabrication-layer body outline,
instead of the pin-1 anchor. Rotations use the KiCad convention; review
pin 1 and polarity against the actual selected component in the factory's
assembly viewer. J7 is a bottom-side socket and requires suitable THT service
or manual assembly after fit checks.

Catalog code is intentionally blank for C1 EEE-FK1V101P, J8 S6B-PH-K (LF)(SN)
and J9 S8B-PH-K (LF)(SN); confirm or qualify equivalent parts before placing
an order. Do not assume JLCPCB stock or assembly availability. J7 Samtec
SSW-113-01-G-D was proposed: confirm height, mechanical mating and solder-tail
fit. External NTC probes and cable housings are not PCB assembly placements.
No holes/test pads are populated. The supplier export is a formatting
conversion, not an approved factory order or evidence of PCBA DFM.

The NextPCB BOM alternative is in the sibling `NextPCB` directory. Do not
mix supplier files or board revisions.
