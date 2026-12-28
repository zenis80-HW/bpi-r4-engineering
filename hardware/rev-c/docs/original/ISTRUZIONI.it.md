# FanR4 Rev C: OpenWrt 25.12 + LuCI

**Installare soltanto con la scheda Rev C e due NTC 10k.**
Il controllo usa EMC2302 (0x2e) e ADS1115 (0x48) direttamente tramite
i2c-tools. Non usare simultaneamente un driver kernel che reclami
gli stessi indirizzi, né forzare l'accesso con -f. Il display OLED
già in uso con indirizzo 0x3c resta indipendente.

## Installazione
Copiare la cartella software estratta dallo ZIP su BPI-R4 (es. /tmp/fanr4).
Con LuCI già installato:
```sh
apk update
apk add python3 i2c-tools
cd /tmp/fanr4
sh install.sh
```
Lo script copia daemon, configurazione, servizio procd e pagina LuCI.
Se esiste un FanR4 precedente salva la configurazione e arresta il vecchio
servizio, migra la modalità auto e attiva le sonde NTC. Fare l'aggiornamento
durante manutenzione, con raffreddamento indipendente disponibile.
Al termine il servizio non viene avviato automaticamente.
Lo script riavvia rpcd: può servire un nuovo login alla GUI.

Identificare bus e thermal zone:
```sh
i2cdetect -l
for t in /sys/class/thermal/thermal_zone*; do
  echo "$t"; cat "$t/type" "$t/temp"
done
vi /etc/fanr4.json
```
Indicare il bus I²C dove è collegato l'OLED già funzionante e il percorso
CPU (thermal_path); non modificare alla cieca l'attuale Device Tree.
A servizio fermo:
```sh
python3 /usr/sbin/fanr4.py --probe
/etc/init.d/fanr4 enable
/etc/init.d/fanr4 start
ubus -v list fanr4
ubus call fanr4 status '{}'
logread -e fanr4
```
Se il probe fallisce, non procedere: controllare i cablaggi e i driver,
e mantenere il raffreddamento indipendente.

## Interfaccia LuCI
Aprire **Servizi > FanR4** (admin/services/fanr4).
- Stato CPU, dissipatore 1 e 2, PWM richiesto e RPM reali;
  aggiornamento circa ogni 2 s, indicatore dati non aggiornati.
- Modalità automatica: curve indipendenti, una per ogni sonda,
  interpolazione fra i punti temperatura/PWM.
- Modalità manuale: due PWM indipendenti 30–100%, protezioni attive.
- Pulsante entrambe al 100%, offset delle sonde, soglia termica comune,
  soglia RPM minimo, comandi avvio/riavvio e avvio automatico.
- ACL LuCI separa lettura e scrittura. Nessun endpoint HTTP anonimo.
  La password e gli accessi restano quelli di OpenWrt.

Curve iniziali (°C : PWM%): fan1 35:35,45:45,55:65,65:85,75:100;
fan2 35:30,45:40,55:60,65:80,75:100. Questi sono valori di partenza,
da tarare sul dissipatore e sull'effettiva velocità minima delle ventole.
Soglia d'emergenza predefinita 80 °C, 500 RPM sotto soglia: valori
da verificare sul prototipo; il limite CPU interno non sostituisce
eventuali limiti specifici dei chip raffreddati.

Le impostazioni delle curve vengono persistite in /etc/fanr4.json
e rilette dal daemon; cambi a bus, percorso termico e abilitazione ADC
richiedono riavvio del servizio. adc_enabled=false è riservato al
collaudo iniziale, non all'esercizio normale a due sonde.

## Protezioni e verifica
In modalità automatica o manuale, soglia d'emergenza CPU/NTC,
sonda assente, open/short o errori delle letture producono richiesta
di PWM 100%. La logica di tachimetro e watchdog EMC2302 è inclusa.
Queste funzioni vanno verificate con hardware reale per accertare
il comportamento anche quando il bus o il processo si interrompono.
Un comando PWM non garantisce di per sé la rotazione della ventola:
controllare sempre gli RPM. Lasciare la ventola originale del BPI in
funzione finché il prototipo non è stato collaudato.

Test disponibili: python3 -m unittest -v test_fanr4 test_luci,
node test_luci_view.js (ambiente simulato). Non è stata eseguita
un'installazione sul tuo router né una prova reale LuCI/I²C.
