# OpenWrt: servizio FanR4
Usare OpenWrt con i2c-dev e le periferiche abilitate nel device tree. Non utilizzare i2c-tools con -f o contemporaneamente a un driver hwmon/kernel sullo stesso indirizzo. 
```sh
apk update
apk add python3 i2c-tools
i2cdetect -l
ls /dev/i2c-*
for p in /sys/class/thermal/thermal_zone*; do echo "$p $(cat "$p/type") $(cat "$p/temp")"; done
sh install.sh
vi /etc/fanr4.json
python3 /usr/sbin/fanr4.py --probe
/etc/init.d/fanr4 enable
/etc/init.d/fanr4 start
cat /tmp/fanr4-status.json
logread -e fanr4
```
Il BUS 1 e thermal_zone0 sono valori provvisori: verificare quelli del BPI reale. L'installatore conserva un'eventuale configurazione esistente: aggiungere manualmente external_sensors se non presente.
- `"external_sensors": ["0x48","0x49"]` abilita due moduli TMP117; per prove solo CPU impostare `[]`.
- TMP117 0x48 ADD0 a GND, TMP117 0x49 ADD0 a V+. Per entrambi verificare l'indirizzo effettivo del modulo, tensione 3,3 V e collegamento corretto. La lettura non modifica registri.
- FAN1 segue TEMP1 sul dissipatore 1, FAN2 segue TEMP2 sul dissipatore 2; la temperatura CPU funge da soglia di emergenza per entrambe. In modalità CPU-only entrambe seguono la CPU. Le curve predefinite, soglia emergenza 80 °C e min_rpm 500 sono soltanto valori iniziali: regolare secondo la posizione dei sensori e specifiche delle ventole.
- Se un sensore configurato non risponde o supera la soglia, entrambe al 100%; la velocità manuale non disattiva le protezioni.
- Il JSON conserva temperature_c CPU, rpm, pwm_percent, timestamp, connected; aggiunge external_temperatures_c (mappa per indirizzo). Considerare non aggiornati dati più vecchi di 5 secondi. OLED esistente non modificato.
- Test manuale a servizio fermo: `python3 /usr/sbin/fanr4.py --manual 100 100`. Ctrl+C e riavvio del servizio. Non attendersi corretta misura RPM se il tipo di ventola non coincide con le ipotesi 2 impulsi/giro. 
- Testare watchdog, alimentazione, frequenza PWM e tachimetri su hardware: i test 7/7 sono software con mock, senza dispositivi reali.
