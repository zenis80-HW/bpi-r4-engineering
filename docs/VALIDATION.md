# Repository validation

Repackaging check performed on the consolidated source tree, using the
archived project files and offline/mock tests. No installer was run on a
router. No hardware was connected. The original DRC/ERC and software test
reports are preserved in their respective releases.

| Suite | Python tests passed | JavaScript LuCI mock |
|---|---:|---|
| FanR4 Rev A | 4 | N/A |
| FanR4 Rev B-L | 4 | N/A |
| FanR4 Rev B-L prototype | 7 | N/A |
| FanR4 Rev C | 11 | Pass |
| OLED v3 base | 6 | N/A |
| OLED v3 LuCI with hotfix | 22 | Pass |
| Health Monitor v1 | 23 | Pass |
| Health Monitor v2 Advanced | 41 | Pass |
| Total | 118 | 4 passed |

The tests are independent mocked or offline runs across snapshots, including
some intentionally repeated regression cases. They are not 118 unique
hardware tests. STDOUT/stderr from the rerun is in `offline-test-results.txt`.

`scripts/validate_releases.py` also verifies required KiCad/Gerber files,
absence of PCB order data in preliminary Rev B, B-L and B-L prototype board
and Gerber byte-for-byte identity, BOM/CPL references and mounting layer for
Rev C, matching CSV/XLSX data, explicit-mm variant, NextPCB BOM references and
JSON syntax.

The release reports describe DRC/ERC configurations at the time of generation.
These were not rerun by this packaging process. They list excluded checks;
zero configured violations do not certify manufacturing, power, mechanical
or thermal safety. Factory import previews, socket height, probe calibration,
actual PWM, watchdog behavior and live LuCI deployment still require testing.
The standalone ocserv add-on and RPC hotfix are covered by the LuCI regression
suite; no patch was applied to a live router during packaging.
