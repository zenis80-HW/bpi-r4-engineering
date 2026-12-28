#!/bin/sh
# Execute tests only; never run router installers.
set -eu
cd "$(dirname "$0")/.."
ROOT=$(pwd)
export PYTHONDONTWRITEBYTECODE=1
for d in rev-a rev-b-l rev-b-l-prototype; do
  echo "=== FanR4 $d ==="
  (cd "$ROOT/hardware/$d/software"; python3 -m unittest -v test_fanr4)
done
echo "=== FanR4 Rev C ==="
(cd "$ROOT/hardware/rev-c/software"; python3 -m unittest -v test_fanr4 test_luci; node test_luci_view.js)
echo "=== OLED v3 ==="
(cd "$ROOT/software/oled/v3"; python3 -m unittest -v test_monitor)
echo "=== OLED v3 LuCI ==="
(cd "$ROOT/software/oled/v3-luci"; PYTHONPATH=. python3 -m unittest discover -s tests -p 'test_*.py' -v; node tests/test_view.js)
for d in v1 v2-advanced; do
  echo "=== Health Monitor $d ==="
  (cd "$ROOT/software/health/$d"; PYTHONPATH=root/usr/local/bin python3 -m unittest discover -s tests -p 'test_*.py' -v; node tests/test_view.js)
done
