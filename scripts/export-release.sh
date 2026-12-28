#!/bin/sh
# Make a standalone snapshot ZIP for one of the directories in the release index.
set -eu
cd "$(dirname "$0")/.."
case "${1-}" in
  hardware/rev-a|hardware/rev-b-schematic|hardware/rev-b-l|hardware/rev-b-l-prototype|hardware/rev-c|software/oled/v3|software/oled/ocserv-addon|software/oled/v3-luci|software/oled/rpc-hotfix|software/health/v1|software/health/v2-advanced) ;;
  *) echo "Usage: $0 <release directory from README.md>" >&2; exit 2 ;;
esac
mkdir -p dist
python3 - "$1" <<'PY'
from pathlib import Path
import sys, zipfile
release=Path(sys.argv[1])
output=Path('dist')/('-'.join(release.parts)+'.zip')
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(release.rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith(('.pyc','.kicad_prl')):
            z.write(p,p.as_posix())
    for p in sorted(Path('docs').glob('*.md')):
        z.write(p,p.as_posix())
    for p in (Path('NOTICE.md'),Path('.gitignore'),Path('.gitattributes'),Path('SECURITY.md')):
        z.write(p,p.as_posix())
    z.writestr('README.md',f'# BPI-R4 snapshot: {release.as_posix()}\n\n'
        f'Open the [release documentation]({release.as_posix()}/README.md) for sources, setup and limitations. '
        'This standalone export includes only the named release and common project guides. Other release links '
        'refer to the consolidated repository. Choose a license before publishing.\n')
print(output)
PY
