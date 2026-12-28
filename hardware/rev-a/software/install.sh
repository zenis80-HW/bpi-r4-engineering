#!/bin/sh
set -eu
cd "$(dirname "$0")"
for c in python3 i2cget i2cset; do command -v "$c" >/dev/null || { echo "Installare python3 e i2c-tools: manca $c"; exit 1; };done
[ -d /etc/init.d ] || { echo 'Solo OpenWrt'; exit 1; }
[ ! -e /etc/init.d/fanr4 ] || /etc/init.d/fanr4 stop
cp fanr4.py /usr/sbin/fanr4.py
chmod 0755 /usr/sbin/fanr4.py
[ -e /etc/fanr4.json ] || cp fanr4.json /etc/fanr4.json
cp fanr4.init /etc/init.d/fanr4
chmod 0755 /etc/init.d/fanr4
echo 'Installato, non ancora avviato. Imposta bus e thermal_path in /etc/fanr4.json.'
echo 'Verifica: python3 /usr/sbin/fanr4.py --probe'
echo 'Poi: /etc/init.d/fanr4 enable; /etc/init.d/fanr4 start'
