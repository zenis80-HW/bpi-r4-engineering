# Security and safe deployment

Deploy only through authenticated SSH/LuCI on a trusted administration network.
Do not expose LuCI, rpcd, OLED previews or local telemetry directly to the WAN.
Keep read/write ACLs separate; use least privilege. Treat status JSON, VPN
session names, IPs, Wi-Fi details, notification secrets and backup directories
as private. Store secrets only in local root-only configuration files; never
commit them. Report vulnerabilities privately to the repository maintainer.

Do not run the archived installer or test scripts on a production router merely
to inspect them. Inspect first, back up, use a planned maintenance window,
verify versions and follow the corresponding release README. Keep independent
cooling during all FanR4 work; do not rely on an untested software fail-safe.
