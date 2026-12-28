# BPI-R4 Health Monitor v1.0.0 — OpenWrt 25.12 / LuCI

Modulo indipendente, con servizio procd e pagina **Stato > BPI-R4 Health Monitor**.
Compatibile dal punto di vista del formato dati con FanR4 Rev C e OLED Monitor v3 LuCI
(revisione con hotfix RPC). Non modifica i due servizi per impostazione
predefinita. Il collegamento opzionale OLED è descritto sotto. L'app non controlla
PWM, GPIO, I2C, modem, routing, firewall o VPN. Nessuna nuova porta HTTP.

## Installazione

Estrarre tutto lo ZIP, poi trasferire la directory BPI_R4_Health_Monitor con
SCP/SFTP sul router, ad esempio in /tmp/BPI_R4_Health_Monitor. Eseguire come root:

    cd /tmp/BPI_R4_Health_Monitor
    python3 --version
    sh install.sh --check
    sh install.sh

Prerequisiti: OpenWrt con LuCI/rpcd, Python 3 con libreria standard (già usato dai
precedenti moduli), ubus e procd. Le funzioni opzionali usano strumenti già
installati, senza installare/aggiornare pacchetti automaticamente. Se Python
manca su 25.12: apk update; apk add python3. Per Wi-Fi: iwinfo tramite ubus
oppure iw; per SFP: ethtool-full se supportato, senza forzare conflitti con
versioni esistenti. ModemManager/mmcli non è indispensabile se è attivo il
bridge OLED. Il servizio non avvia ModemManager e non utilizza uqmi, AT o porte
seriali. WireGuard richiede wg, ocserv richiede occtl. Gli strumenti non
disponibili producono N/D, non risultati fittizi.

L'installer fa backup dei propri file e preserva /etc/bpi-health.json esistente;
avvia e abilita bpi-health e riavvia rpcd, quindi può essere necessario un nuovo
login su LuCI. Non riavvia il router, né OLED o FanR4 in questa fase. Dopo 10–60 s
le informazioni appaiono progressivamente; le sottosezioni con più radio
possono impiegare più tempo. Lo script non richiede un account esterno.

    /etc/init.d/bpi-health status
    ubus -v list bpi_health
    ubus call bpi_health status '{}'
    ubus call bpi_health history '{"hours":1,"series":"[\"cpu.temp_c\",\"fan.ntc1_c\"]"}'
    logread -e bpi-health

### Collegamento opzionale all'OLED per il tuo modem QMI

Con il monitor OLED v3 LuCI già funzionante, consiglio questo comando dopo
l'installazione di Health Monitor:

    cd /tmp/BPI_R4_Health_Monitor
    sh install.sh --oled-bridge

Verifica un punto noto della versione di oled_control.py, ne conserva un backup
privato e inserisce un piccolo collegamento di sola lettura dei dati già
acquisiti dal monitor. Riavvia solo oled-monitor se era in esecuzione. Il hook
non effettua letture I2C, QMI o AT, né duplica le misure ethtool. Ogni 10 s
pubblica il solo snapshot di segnale/ottica già in memoria nella directory
RAM privata /tmp/bpi-health. Non conserva IP pubblici, dati utente ocserv,
credenziali, payload di modem o interi dump. L'età dello snapshot è l'età
della pubblicazione, non necessariamente della singola lettura hardware,
che dipende dagli intervalli del monitor OLED. Se il monitor locale è
personalizzato e l'ancora non corrisponde l'installer si ferma senza modifiche.
Il bridge è stato verificato offline sulla revisione OLED archiviata e non
richiede il nuovo PCB.

    sh install.sh --remove-oled-bridge

Rimuove soltanto l'hook conosciuto, mantenendo il resto del monitor.
Se il bridge è assente o non fresco, Health Monitor usa solo ModemManager
in lettura, se disponibile, e nessun accesso QMI diretto. Se esistono più
modem selezionare ID MM nella pagina Impostazioni (auto solo con un modem).

## Funzioni delle sette sezioni

1. **Panoramica**: CPU totale e per core (differenza contatori), frequenze,
   RAM disponibile e utilizzo, load 1/5/15, uptime, uso conntrack, temperature
   Linux, sensori NVMe hwmon, dischi e spazio disponibile, FanR4 due NTC,
   RPM, PWM richiesto, modalità e avvisi. Temperature CPU solo da thermal
   zone il cui tipo identifica CPU/SoC; le altre zone restano in tabella.
2. **Rete e SFP**: interfacce logiche netifd, stato UP/DOWN/PENDING,
   IPv4/IPv6, indicazione route di default dichiarata da netifd, device,
   RX/TX Mb/s calcolati sui contatori Linux, carrier e velocità del link
   quando esposti, errori/scarti cumulativi. Più interfacce possono
   contare lo stesso transito (VLAN/bridge/porte); i rate non sono sommati.
   SFP: dBm, temperatura, Vcc e bias quando disponibili tramite bridge;
   in alternativa configurare porte Linux specifiche (es. eth2, eth3 se
   corrette) per ethtool -m. Nessun valore per moduli senza DDM.
3. **5G e Wi-Fi**: operatore, tecnologia, qualità, RSRP/RSSI/RSRQ/SINR/SNR
   se esposti. Il bridge OLED riusa la misura selezionata dal monitor,
   ModemManager può riportare più tecnologie. Wi-Fi: SSID, radio,
   canale/frequenza/banda, larghezza e modalità PHY esposte, conteggio
   associazioni, media RSSI, RX/TX per interfaccia. La BE14 dipende dalle
   informazioni esposte da driver/iwinfo: non si presume disponibilità
   di MLO. Conteggi per interfaccia, non client unici.
4. **VPN**: conteggio sessioni ocserv connesse, OpenVPN processi,
   OpenConnect client netifd, WireGuard numero peer e handshake recenti.
   Nessuna chiave, nome utente o indirizzo remoto è conservato dal modulo.
   Tutti gli stati sono locali, non sono verifiche di connettività end-to-end.
5. **Storico**: selezione 1h / 6h / 24h, grafici di temperatura CPU/NTC,
   CPU/RAM/conntrack, RPM/PWM, RSRP/RSSI e RSRQ/SINR e RX/TX per device.
   Campione ogni 30 s; a intervalli lunghi medie sui bucket, non picchi
   istantanei. Il grafico non sostituisce la verifica dei limiti termici.
   I dati mancanti non vengono trasformati in zero.
6. **Allarmi**: soglia avviso/critico CPU e NTC, utilizzo RAM, conntrack,
   spazio disco, RPM sotto soglia PWM, warning FanR4, monitoraggio FanR4
   assente se attivato, WAN logiche selezionate esplicitamente. Il valore
   predefinito è 3 campioni consecutivi da 10 s (WAN può aggiornare ogni
   30 s); vale anche per rientro e cambio livello. Gli allarmi già attivi
   con dati mancanti vengono marcati non verificati, non rientrati.
   Transizioni in syslog e ultimi 120 eventi in RAM; se syslog remoto
   configurato da OpenWrt, possono essere raccolte esternamente.
7. **Impostazioni**: soglie e lista WAN, abilitazione allarme FanR4 assente,
   porte SFP opzionali e ID modem MM. Salvataggio persistente in
   /etc/bpi-health.json. Nessuna scrittura su I2C o configurazione FanR4.

Soglie iniziali puramente diagnostiche: CPU avviso 75 / critico 85 °C;
NTC avviso 65 / critico 75 °C, RAM 90%, conntrack 85%, spazio disco 90%,
RPM min 500 con PWM almeno 35%, debounce 3 campioni. Tararle secondo hardware
e ventilazione reali. FanR4 mantiene le proprie protezioni, indipendenti.
La scheda Rev C non è necessaria per il monitoraggio Linux/rete. Attivare
"Segnala FanR4 assente" soltanto quando il servizio reale è operativo.
Le WAN non vengono sorvegliate per allarme fino a quando nominate.

## Risorse e privacy

Raccolta veloce ogni 10 s; worker autonomi per rete (30 s), modem (30 s),
Wi-Fi (60 s), VPN (45 s), SFP (60 s). Le richieste hanno timeout e si
eseguono fuori dal ciclo veloce, una per worker. Dati lenti con timestamp;
in assenza di aggiornamenti entro la finestra vengono marcati obsoleti.
Le letture locali possono mancare per differenze di versione/driver.
Lo storico è NDJSON in /tmp/bpi-health/history.jsonl (tmpfs su OpenWrt),
limitato a circa 24 h/2900 campioni, con compattazione periodica e soglia
di dimensione 8 MiB. Si perde al reboot; il riavvio del solo servizio
mantiene i campioni in RAM, ma ricomincia il debounce/registro eventi.
Solo impostazioni/installazione scrivono su storage persistente. Nessuna
telefonata esterna, ping, query IP pubblico, upload, inoltro di telemetria
o connessione a cloud. Le ACL rpcd distinguono lettura e scrittura; gestire
via account amministrativi e non esporre LuCI sulla WAN. La configurazione
RPC con metadato ubus_rpc_session è testata per evitare l'errore precedente.

## Collaudo

Test inclusi:
    PYTHONPATH=root/usr/local/bin python3 -m unittest discover -s tests -p 'test_*.py' -v
    node tests/test_view.js

Test offline (non sul BPI-R4): 23 Python e simulazione LuCI (7 sezioni,
grafico, polling, salvataggio). Sorgenti e test-results.txt inclusi. Provare
sul BPI-R4 reale: aprire tutte le schermate, verificare valori con
/proc e comandi CLI, attendere almeno due campioni storici, provare
salvataggio e ruolo LuCI, controllare logread. In particolare verificare
Wi-Fi 7, DDM e modem usando il bridge. Non modificare la rete per provocare
allarmi durante l'uso; si possono provare soglie diagnostiche in manutenzione.

## Rollback

L'installer stampa il percorso esatto del backup /root/bpi-health-backup-...
Prima rimuovere l'eventuale bridge:

    sh install.sh --remove-oled-bridge
    sh install.sh --rollback /root/bpi-health-backup-XXXXXXXX

Usare il percorso effettivamente stampato. Ferma e disabilita il modulo
nuovo, ripristina i file precedenti e stato servizio precedente, riavvia rpcd.
La telemetria volatile resta fino al riavvio. Non elimina file di altri
progetti. Per fermare temporaneamente soltanto Health Monitor:
    /etc/init.d/bpi-health stop

## Prossime integrazioni, NON implementate in v1

- Storico persistente 7/30 giorni via server Prometheus/Grafana o collectd/RRD
  su NVMe dedicato, evitando scritture costanti su SD; export e notifiche remote.
- Multi-WAN policy-specifica / mwan3 con RTT e loss mediante probe per singolo
  percorso e sorgente configurata; non dedurre WAN attiva dalla sola default.
- Dettagli Quectel RM502Q-GL SA/NSA, bande PCC/SCC, ARFCN/PCI, CA e IMS:
  richiede API modem/driver esplicita, senza contendere QMI/AT all'OLED.
- MLO, airtime, statistiche PHY per singola stazione, livelli DDM per soglie
  specifiche del modulo e allarme per errori in aumento.
- SMART NVMe completo (health, percentage used, media errors) tramite
  nvme-cli; in v1 si legge solo temperatura hwmon.
- INA226/INA238 e monitoraggio V/A/W dopo eventuale revisione hardware;
  sensoristica ambiente e protezioni di alimentazione.
