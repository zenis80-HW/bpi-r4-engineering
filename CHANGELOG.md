# Changelog

This log describes the recovered releases (not newly implemented features).
The Git tags identify reconstructed snapshot imports.

## Hardware
- **Rev A** — standalone EMC2302 dual PWM/tach controller, 63 × 47 mm four-layer PCB.
- **Rev B schematic** — direct 26-pin CON2 socket, 3 I2C breakouts, SPI and GPIO.
  Schematic only, awaiting mechanical/layout work.
- **Rev B-L** — shaped 118.50 × 40.50 mm footprint around the heat sink,
  inward-facing side-entry connectors, bottom CON2 socket.
- **Rev B-L prototype** — outline/pin-1 confirmation, unchanged PCB/Gerbers,
  TMP117 surface monitoring and two temperature-based fan curves.
- **Rev C** — changes from TMP117 modules to two flexible passive NTC probes,
  on-board ADS1115, two I2C outputs, gain/reference compensation, LuCI controls.
  Assembly data converted for JLCPCB and NextPCB.

## OLED
- **v3** — rotating system/disk/WLAN/OpenVPN/WWAN pages, multi-WAN IPv4/rates,
  OpenConnect client and SFP optical link/DDM.
- **ocserv add-on** — server session summary and per-client details.
- **v3 LuCI** — native LuCI control, preview, OLED power/contrast, page order,
  navigation, FanR4 read-only telemetry, improved system/radio/VPN pages.
- **RPC hotfix** — handles `ubus_rpc_session` metadata without weakening
  application argument validation. Already integrated in v3 LuCI snapshot.

## Health Monitor
- **v1** — independent dashboard, read-only collectors, RAM history and alarm log,
  optional OLED bridge. Seven UI sections.
- **v2 Advanced** — eight UI sections, interface-bound WAN ICMP probes, MLO/5G
  diagnostics, local Prometheus format, optional NVMe aggregation, Telegram/email
  notifications, and optional additional OLED pages. Enhanced settings.
