# Banana Pi BPI-R4 Engineering Projects

A versioned collection of daughterboard designs, OpenWrt fan-control software,
SSD1306 OLED monitoring, and LuCI health-monitoring modules for the Banana Pi
BPI-R4. This repository reconstructs the development history from the saved
project snapshots, rather than claiming to contain the original development
commits. Each release directory is independently usable.

**Current recommended prototype:** [FanR4 Rev C](hardware/rev-c/README.md).
**Current monitoring releases:** [OLED v3 with LuCI and RPC fix](software/oled/v3-luci/README.md)
and [BPI-R4 Health Monitor v2 Advanced](software/health/v2-advanced/README.md).

> Hardware status: prototype only. The mechanical outline was accepted for the
> particular BPI-R4 chassis during the design process. No assembled board has
> been electrically or thermally qualified. Recheck fit, connector orientation,
> voltage and cooling before connecting or operating the daughterboard.

## Development track

| Snapshot | Git tag | Description |
|---|---|---|
| [Rev A](hardware/rev-a) | `hardware/rev-a` | Standalone dual 12 V PWM controller |
| [Rev B schematic](hardware/rev-b-schematic) | `hardware/rev-b-schematic` | Direct CON2 expansion, preliminary schematic only |
| [Rev B-L](hardware/rev-b-l) | `hardware/rev-b-l` | Shaped daughterboard, inward-facing connectors, external I2C sensors |
| [Rev B-L prototype](hardware/rev-b-l-prototype) | `hardware/rev-b-l-prototype` | Confirmed outline, two surface-coupled TMP117 sensors and independent curves |
| [Rev C](hardware/rev-c) | `hardware/rev-c` | Two I2C outputs, on-board ADS1115, two contact NTCs, FanR4 LuCI and assembly data |
| [OLED v3](software/oled/v3) | `oled/v3` | Multi-WAN, OpenConnect client, optical telemetry and display |
| [OLED ocserv add-on](software/oled/ocserv-addon) | `oled/ocserv-addon` | OpenConnect server sessions |
| [OLED LuCI](software/oled/v3-luci) | `oled/v3-luci-rpcfix` | LuCI control, new telemetry pages and corrected RPC handling |
| [Standalone OLED RPC hotfix](software/oled/rpc-hotfix) | `oled/rpc-hotfix` | Upgrade already-installed LuCI backend without reinstalling OLED |
| [Health Monitor v1](software/health/v1) | `health/v1` | System/network dashboard, RAM history and alarms |
| [Health Monitor v2 Advanced](software/health/v2-advanced) | `health/v2-advanced` | WAN probes, MLO/5G diagnostics, NVMe history and optional notifications |

## What should I install?

- OLED display: install OLED v3 first only if it is not already present; then the
  LuCI extension (the extension includes the ocserv add-on and RPC correction).
- Existing OLED LuCI with the session-metadata error: use the standalone hotfix,
  instead of reinstalling the base display service.
- Health Monitor v2: can run independently without the daughterboard. Its
  optional OLED bridge reuses telemetry; it does not take control of the modem.
- FanR4 Rev C: install **only** the controller from the matching hardware
  snapshot, after safe hardware commissioning. Do not mix Rev B-L TMP117
  configuration with Rev C NTC/ADC configuration.
- Inspect [integration and troubleshooting](docs/INTEGRATION.md),
  [hardware assembly and safety](docs/ASSEMBLY.md), and
  [Git import instructions](docs/GIT.md).

## Repository contents

Each hardware snapshot includes the available KiCad project and local symbol
library, drawings, original reports and manufacturing files, plus its matching
software where available. Rev B schematic is deliberately not a PCB release.
Rev C additionally includes JLCPCB BOM/CPL and NextPCB BOM. Software snapshots
contain the actual installers, procd services, JSON defaults, RPC methods, ACLs,
LuCI views and offline tests available at that release.

The principal documentation is in English. Original Italian text and drawings
are retained for traceability, with one personal attribution removed from the
legacy Health release notes. The installers and source code remain as
released, including historical UI strings. No runtime configuration from a
router, private credentials, or live telemetry is intended to be distributed.

## Local validation

Run on a desktop or CI runner with Python 3 and Node.js:

```sh
python3 scripts/validate_releases.py
sh scripts/test-offline.sh
```

These validate release consistency and exercise mock/software tests. They do
not install anything on OpenWrt, flash a board, operate a modem or certify
the PCB. The saved KiCad reports also list checks disabled in each source
project. See [validation notes](docs/VALIDATION.md).

## License and publication

A project license was not selected by the owner at packaging time.
See [NOTICE.md](NOTICE.md). Review rights and privacy before publishing.
