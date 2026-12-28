#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -c 'import fcntl,json,subprocess,threading,math,shlex,socket,stat' || { echo 'Installare python3 (o i moduli standard mancanti)'; exit 1; }
python3 -m py_compile oled-monitor.py
backup=/root/oled-monitor-backup-$(date +%Y%m%d-%H%M%S)
mkdir -p "$backup" /usr/local/bin
for f in /usr/local/bin/oled-monitor.py /etc/oled-monitor.json /etc/oled-monitor-v2.json /etc/oled-monitor-v3.json /etc/init.d/oled-monitor; do
    [ ! -f "$f" ] || cp "$f" "$backup/$(basename "$f")"
done
if [ ! -f /etc/oled-monitor-v3.json ]; then
    python3 - <<'PY'
import os,json
with open('oled-monitor.json') as f: new=json.load(f)
for path in ('/etc/oled-monitor-v2.json','/etc/oled-monitor.json'):
    if not os.path.isfile(path): continue
    with open(path) as f: old=json.load(f)
    for k in new:
        if k in old: new[k]=old[k]
    if path.endswith('/oled-monitor.json') and old.get('disk_path') not in (None,'','/overlay','/'):
        new['disk_paths']=['/overlay',old['disk_path']]
    if path.endswith('/oled-monitor.json') and old.get('wan_interface','auto')!='auto':
        new['wan_interfaces']=[old['wan_interface']]
    break
with open('/etc/oled-monitor-v3.json','w') as f: json.dump(new,f,indent=2); f.write('\n')
PY
fi
[ ! -x /etc/init.d/oled-monitor ] || /etc/init.d/oled-monitor stop
cp oled-monitor.py /usr/local/bin/oled-monitor.py
chmod 755 /usr/local/bin/oled-monitor.py
cp oled-monitor.init /etc/init.d/oled-monitor
chmod 755 /etc/init.d/oled-monitor
/etc/init.d/oled-monitor enable
/etc/init.d/oled-monitor start
echo "Backup versione precedente: $backup"
echo 'Configurazione: /etc/oled-monitor-v3.json'
echo 'Log: logread -e oled-monitor'
command -v curl >/dev/null || echo 'Opzionale per IP pubblico: apk add curl ca-bundle'
command -v ethtool >/dev/null || echo 'Opzionale per diagnostica ottica: apk add ethtool-full'
