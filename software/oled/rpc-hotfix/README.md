# OLED LuCI RPC hotfix

Standalone upgrade for an already-installed older OLED LuCI module that
rejects the `ubus_rpc_session` metadata added by LuCI. It accepts that known
session field with the correct type while leaving application argument checks
and access-control rules intact. This is included in the corrected v3 LuCI
snapshot; it is not a new base monitor.

Copy `oled-luci-rpc-hotfix.py` to /tmp on the router. Run as root only after
taking a backup:
```sh
python3 /tmp/oled-luci-rpc-hotfix.py --check
python3 /tmp/oled-luci-rpc-hotfix.py
```
Check succeeds only for the expected backend. Follow the backup path printed
by the script. It restarts rpcd, so log in to LuCI again. The existing display
settings and main monitor should remain unchanged. Test previous/next page,
resume rotation, save and service status without loosening ACLs. If the check
rejects a customized backend, stop and inspect the actual version.
