# Snapshot provenance

The repository is a reconstruction from supplied/saved project releases,
not a recovered original .git directory. Historical tags identify the
import of each snapshot. Git author metadata and commit times identify the
repository assembly, not original code authorship or release creation dates.

| Release directory | Source artifact |
|---|---|
| hardware/rev-a | FanR4_Controller_RevA_KiCad.zip |
| hardware/rev-b-schematic | FanR4_RevB_schema_preliminare.zip / matching workspace snapshot |
| hardware/rev-b-l | FanR4_RevB_L_KiCad.zip / matching workspace snapshot |
| hardware/rev-b-l-prototype | FanR4_RevBL_Prototipo_KiCad.zip |
| hardware/rev-c | FanR4_RevC_KiCad.zip / recovered workspace snapshot |
| hardware/rev-c/production/JLCPCB | FanR4_RevC_BOM_JLCSMT.xlsx and FanR4_RevC_CPL_JLCSMT.csv/.xlsx |
| hardware/rev-c/production/NextPCB | FanR4_RevC_BOM_NextPCB.xlsx |
| software/oled/v3 | oled-monitor-v3-openwrt.tar.gz |
| software/oled/ocserv-addon | oled-ocserv-update.py |
| software/oled/v3-luci | OLED_Monitor_v3_LuCI.zip (corrected version) |
| software/oled/rpc-hotfix | oled-luci-rpc-hotfix.py (also in corrected LuCI release) |
| software/health/v1 | BPI_R4_Health_Monitor_v1_LuCI.zip |
| software/health/v2-advanced | BPI_R4_Health_Monitor_v2_Advanced.zip / matching workspace snapshot |

Changes in this repository assembly: placement in release-specific
directories, new English primary documentation and repository tooling, a
single personal attribution removed from two legacy Health documents,
discarded local KiCad preferences/caches/intermediate routing logs, retained
archived source reports, added equivalent explicit-mm JLCPCB CPL CSV
matching the supplied latest template. Core source, PCB, schematic,
manufacturing geometry and released installers remain unchanged.
A separate Git history is constructed; older releases are preserved rather
than overwritten. No missing earlier OLED v1/v2 standalone packages have been
invented; the v3 installer documents its migration support.
