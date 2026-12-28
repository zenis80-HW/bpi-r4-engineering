# R4 Fan Controller — Rev A
Progetto prototipo per Banana Pi BPI-R4 / OpenWrt. PCB 63 × 47 mm, 4 strati, due ventole 12 V a 4 fili. EMC2302-1 I²C 0x2E, due PWM open drain indipendenti a 26 kHz e tachimetri.

**STATO:** Prototipo da collaudare. ERC/DRC/parità schema-PCB KiCad 10: 0 errori/avvisi, 0 collegamenti mancanti. Test software su mock 4/4; nessuna prova effettuata sulla scheda fisica. Gerber per un piccolo lotto di prototipi, non per produzione in serie senza collaudo.

- Aprire `FanR4.kicad_pro` in KiCad 10. Symbol library locale inclusa. Footprint standard KiCad.
- Leggere `docs/Guida_FanR4.pdf` prima di collegare o ordinare.
- `production/Gerber`: file Gerber X2 e forature PTH/NPTH.
- `production/BOM.csv`: distinta; `CPL_top.csv`: coordinate SMD KiCad in mm (Y negativa e rotazioni KiCad, verificare anteprima dell'assemblatore).
- `production/ERC.txt`, `DRC_parity.txt`, `Netlist_check.txt` e `software_tests.txt`: risultati verifica.
- `docs/Schema_FanR4.pdf`, `Assemblaggio_TOP.pdf`, `PCB_top.png`: riferimenti visivi.
- `software/`: script servizio procd, installatore, configurazione, test.

## Connessioni
J1 pin 1 +12 V regolati, pin 2 GND. Alimentatore SELV 12 V 4 A proposto, fusibile di ingresso esterno 4 A adeguato alla sezione e allo spunto. Non collegare 19 V dal BPI. J2/J3: 1 GND, 2 12V, 3 TACH, 4 PWM. J4: 1 3V3 del BPI (solo pull-up I2C), 2 SDA, 3 SCL, 4 GND. Banana Pi CON2: 1, 3, 5, 6 rispettivamente. Usare cavi corti con GND comune. Non usare il 5V.

**J2 e J3 hanno header generici 2,54 mm non polarizzati:** utilizzare un adattatore/pigtail polarizzato con corrispondenza pin. Non assumere compatibilità meccanica diretta con Molex 47053 (ha un perno di centraggio non presente nel footprint Rev A). Verificare fisicamente prima di ordinare. Non scambiare pin 2 e 3.

## Software
Su OpenWrt 25.12 con I2C già abilitato (ad esempio per OLED 0x3c):
```sh
apk update
apk add python3 i2c-tools
i2cdetect -l
ls /dev/i2c-*
for p in /sys/class/thermal/thermal_zone*; do echo "$p $(cat "$p/type") $(cat "$p/temp")"; done
# determinare N manualmente, con il controller collegato e acceso
i2cget -y N 0x2e 0xfd b  # atteso 0x36
i2cget -y N 0x2e 0xfe b  # atteso 0x5d
cd software
sh install.sh
vi /etc/fanr4.json
python3 /usr/sbin/fanr4.py --probe
/etc/init.d/fanr4 enable
/etc/init.d/fanr4 start
cat /tmp/fanr4-status.json
logread -e fanr4
```
Modificare N e il sensore termico nella configurazione, non assumere i2c-1. Installare kmod-i2c-dev soltanto se necessario e compatibile con il kernel in uso. Non caricare driver emc2305/hwmon sullo stesso indirizzo mentre è in uso il servizio. Non usare -f. Il JSON è scritto atomicamente e può essere letto dal monitor OLED: temperatura, percentuali PWM, RPM, warning, timestamp. Considerare dati più vecchi di 5 secondi come non aggiornati.

Test manuale con il servizio fermo:
```sh
/etc/init.d/fanr4 stop
python3 /usr/sbin/fanr4.py --manual 40 70
# Ctrl+C, entrambe al 100%
/etc/init.d/fanr4 start
```
Le protezioni software (sensore guasto, temperatura >=80°C, tachimetro assente) restano attive anche in manuale. Test watchdog con SIGSTOP al processo durante il collaudo controllato (non usare i2cget sullo stesso chip, ogni accesso riavvia watchdog); atteso 100% circa 4 s dall'ultimo accesso. Riprendere con SIGCONT oppure terminare e riavviare il servizio. La protezione non copre guasti elettrici, un ventilatore fisicamente bloccato o un processo che continua a comunicare con il chip.

## Fonti tecniche
- Microchip EMC2301/2/3/5 DS20006532A: https://ww1.microchip.com/downloads/en/DeviceDoc/EMC2301-2-3-5-Data-Sheet-DS20006532A.pdf
- Reference circuit EMC2302: https://ww1.microchip.com/downloads/en/DeviceDoc/emc2302refsch.pdf
- Banana Pi BPI-R4, CON2: https://docs.banana-pi.org/en/BPI-R4/GettingStarted_BPI-R4
- TI TPS7B69-Q1: https://www.ti.com/lit/ds/symlink/tps7b69-q1.pdf
- AO4407A: https://www.aosmd.com/sites/default/files/res/datasheets/AO4407A.pdf
- Intel 4-wire PWM fan spec: https://www.mikrocontroller.net/attachment/625147/intel-4wire-pwm-fans-specs.pdf
- Molex 47053 drawing (reference for future keyed connector): https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/470/47053/470531000_sd.pdf
