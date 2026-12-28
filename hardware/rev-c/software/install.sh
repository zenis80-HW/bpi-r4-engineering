#!/bin/sh
set -eu
cd "$(dirname "$0")"
for c in python3 i2cget i2cset ubus; do
    command -v "$c" >/dev/null || { echo "Installare python3 i2c-tools e LuCI/rpcd: manca $c"; exit 1; }
done
[ -d /etc/init.d ] && [ -f /etc/openwrt_release ] || { echo 'Solo OpenWrt'; exit 1; }
[ -d /www/luci-static/resources ] && [ -x /etc/init.d/rpcd ] || { echo 'Installare LuCI e rpcd'; exit 1; }
[ ! -e /etc/init.d/fanr4 ] || /etc/init.d/fanr4 stop
mkdir -p /usr/sbin /usr/libexec/rpcd /usr/share/rpcd/acl.d /usr/share/luci/menu.d /www/luci-static/resources/view/fanr4
cp fanr4.py fanr4_config.py /usr/sbin/
chmod 0755 /usr/sbin/fanr4.py
chmod 0644 /usr/sbin/fanr4_config.py
if [ -e /etc/fanr4.json ]; then
    cp -p /etc/fanr4.json "/etc/fanr4.json.bak.$(date +%Y%m%d-%H%M%S)"
    python3 - <<'PY'
import os,json,tempfile
p='/etc/fanr4.json'
c=json.load(open(p))
c.pop('external_sensors',None)
# Rev C always starts in auto, with both NTC enabled.
c.update({'adc_enabled':True,'mode':'auto','manual_pwm':[100,100],'status_file':'/tmp/fanr4-status.json'})
c.setdefault('ntc_offsets_c',[0,0])
fd,tmp=tempfile.mkstemp(prefix='.fanr4-',dir='/etc')
with os.fdopen(fd,'w') as f:json.dump(c,f,indent=2);f.write('\n')
os.chmod(tmp,0o600);os.replace(tmp,p)
PY
else
    cp fanr4.json /etc/fanr4.json
    chmod 0600 /etc/fanr4.json
fi
cp fanr4.init /etc/init.d/fanr4
chmod 0755 /etc/init.d/fanr4
cp luci/root/usr/libexec/rpcd/fanr4 /usr/libexec/rpcd/
chmod 0755 /usr/libexec/rpcd/fanr4
cp luci/root/usr/share/rpcd/acl.d/luci-app-fanr4.json /usr/share/rpcd/acl.d/
cp luci/root/usr/share/luci/menu.d/luci-app-fanr4.json /usr/share/luci/menu.d/
cp luci/root/www/luci-static/resources/view/fanr4/control.js /www/luci-static/resources/view/fanr4/
# Clear only LuCI menu/index cache files.
rm -f /tmp/luci-indexcache /tmp/luci-indexcache.*
/etc/init.d/rpcd restart
echo 'Installato. Servizio fanr4 NON ancora avviato; l’eventuale sessione LuCI può richiedere un nuovo login.'
echo 'Imposta bus e thermal_path in /etc/fanr4.json; controlla due NTC e ADC 0x48.'
echo 'Verifica: python3 /usr/sbin/fanr4.py --probe'
echo 'Poi: /etc/init.d/fanr4 enable; /etc/init.d/fanr4 start'
echo 'LuCI > Servizi > FanR4'
