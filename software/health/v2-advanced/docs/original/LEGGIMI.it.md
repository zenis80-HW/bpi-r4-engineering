# BPI-R4 Health Monitor v2.0.0 Advanced — OpenWrt 25.12 / LuCI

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
bridge OLED. Il servizio non avvia ModemManager e non utilizza uqmi. AT e porte
seriali sono disabilitati per impostazione predefinita; vedere la sezione avanzata. WireGuard richiede wg, ocserv richiede occtl. Gli strumenti non
disponibili producono N/D, non risultati fittizi.

L'installer fa backup dei propri file e preserva /etc/bpi-health.json esistente;
avvia e abilita bpi-health e riavvia rpcd e uhttpd, quindi può essere necessario un nuovo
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
RAM privata /tmp/bpi-health. Il bridge non conserva IP pubblici, dati utente ocserv,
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

## Funzioni delle otto sezioni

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
8. **Impostazioni avanzate**: probe WAN, diagnostica radio, mount NVMe e stato notifiche. Vedere la sezione novità v2.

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
Con le impostazioni predefinite, solo impostazioni/installazione scrivono su storage persistente.
Probe ICMP, storico NVMe e notifiche esterne sono opzionali e disabilitati. Le ACL rpcd distinguono lettura e scrittura; gestire
via account amministrativi e non esporre LuCI sulla WAN. La configurazione
RPC con metadato ubus_rpc_session è testata per evitare l'errore precedente.

## Collaudo

Test inclusi:
    PYTHONPATH=root/usr/local/bin python3 -m unittest discover -s tests -p 'test_*.py' -v
    node tests/test_view.js

Test offline (non sul BPI-R4): 41 Python e simulazione LuCI (8 sezioni,
grafico, polling, salvataggio). Sorgenti e test-results.txt inclusi. Provare
sul BPI-R4 reale: aprire tutte le schermate, verificare valori con
/proc e comandi CLI, attendere almeno due campioni storici, provare
salvataggio e ruolo LuCI, controllare logread. In particolare verificare
Wi-Fi 7, DDM e modem usando il bridge. Non modificare la rete per provocare
allarmi durante l'uso; si possono provare soglie diagnostiche in manutenzione.

## Rollback

L'installer stampa il percorso esatto del backup /root/bpi-health-backup-...
Prima rimuovere le nuove pagine OLED, se installate. Se il bridge non era presente prima dell'upgrade, rimuoverlo soltanto se richiesto dallo script.

    sh install.sh --remove-oled-pages
    sh install.sh --rollback /root/bpi-health-backup-XXXXXXXX

Usare il percorso effettivamente stampato. Ferma e disabilita il modulo
nuovo, ripristina i file precedenti e stato servizio precedente, riavvia rpcd.
La telemetria volatile resta fino al riavvio. Non elimina file di altri
progetti. Per fermare temporaneamente soltanto Health Monitor:
    /etc/init.d/bpi-health stop

## Ulteriori evoluzioni hardware e software (non incluse)

- SMART NVMe completo (health, percentage used, media errors) tramite nvme-cli.
- Soglie DDM specifiche del modulo e allarme per errori di rete in aumento.
- Test di raggiungibilità specifici per VRF/policy, non dedotti da semplici route.
- INA226/INA238 e monitoraggio V/A/W richiedono hardware aggiuntivo; non presente nella Rev C.

## Novità v2: Impostazioni avanzate

L'aggiornamento mantiene la configurazione /etc/bpi-health.json. Crea inoltre:
- /etc/bpi-health-advanced.json: impostazioni non segrete, modificabili in LuCI.
- /etc/bpi-health-notify.json: segreti e policy notifiche (root: 0600).
- /etc/bpi-health-at.json: porta AT dedicata, vuota per default (root: 0600).
- /tmp/bpi-health/metrics.prom: esportazione Prometheus locale, root-only.
  Non viene attivata una porta HTTP, né viene installato un exporter.
- /tmp/bpi-health/status.json: snapshot JSON per integrazioni locali.

Collector base 10 s; polling LuCI 5 s; i worker limitano i comandi e
raccolgono in modo indipendente. L'installazione non cambia firewall,
routing, configurazione dei modem, VPN, I2C, PWM o servizi radio.

### WAN e failover

Da LuCI > Stato > BPI-R4 Health Monitor > Impostazioni avanzate inserire
i nomi logici reali delle WAN (esempio wan, wwan; max 4). Verificarli con:

    ubus call network.interface dump
    ip -4 route show default
    mwan3 status

Configurare uno o più IP di controllo, ad esempio 1.1.1.1 e 9.9.9.9.
I target devono essere raggiungibili e accettare ICMP. Nessun ping parte
finché la lista WAN è vuota. Massimo 3 target, 3 pacchetti per target
e WAN ogni 30–300 s. Il collector verifica ip route get ... oif DEVICE
e usa ping -I DEVICE; non ripiega su un ping non vincolato. Se due WAN
condividono lo stesso device non le considera distinguibili. Per policy,
VRF o routing particolari, verificare manualmente l'effettivo percorso.
Statistiche IPv4: media RTT, perdita e variazione media fra RTT successivi
(non jitter one-way). Lo stato e le policy IPv4 di mwan3 sono letti
passivamente se disponibili. Non viene gestito il failover.
Una soglia superata per più cicli distinti genera un evento; 100% di
perdita verso tutti i target misurati è critico, ma può essere filtraggio
ICMP. Un risultato parziale non è prova di guasto di una WAN. Un
guasto di netifd è rilevato anche dalla sorveglianza v1, se configurata.
Non vengono eseguiti speedtest, cambi di route o riconnessioni.

### Wi-Fi 7 / modem

Con iw disponibile vengono lette informazioni radio e station dump:
modalità EHT dove riportata, link ID MLO riportati dal driver, larghezza,
RSSI medio, rate PHY RX/TX, retry e fallimenti cumulativi. Non vengono
esposti MAC dei client. Conteggio interfacce/link non equivale a numero
di utenti unici. Dati non esposti dal driver sono N/D. Le statistiche
aggiuntive possono essere disabilitate da LuCI.
ModemManager, se già installato e attivo, espone modello/firmware, bande,
tecnologie e stato. Il bridge OLED continua a fornire il segnale già
disponibile. Non si apre QMI direttamente.

Per RM502Q-GL solo dopo aver verificato una porta AT dedicata e libera,
opzionalmente:

    cat /etc/bpi-health-at.json
    vi /etc/bpi-health-at.json
    chmod 600 /etc/bpi-health-at.json

Esempio (NON copiare se ttyUSB3 è usata da altri servizi):

    {"port":"/dev/ttyUSB3","interval":120}

Richiede sms_tool già installato. I soli comandi sono AT+QENG="servingcell",
AT+QCAINFO e AT+QCFG="ims" (interrogazioni). Il collector verifica
best-effort che ModemManager non sia in esecuzione e che la porta non
risulti aperta da un processo; il lock è solo interno, non garantisce
esclusività contro software terzo. Non usare durante operazioni SMS,
USSD o altra gestione AT; non attivare se non si dispone di porta
dedicata. Ripristinare port="" per disabilitare. I layout QENG dipendono
dal firmware. Il parser mostra RAT SA/NSA/LTE, PCI, ARFCN, Cell ID,
banda, carrier e alcuni valori di segnale quando il formato è riconosciuto;
le larghezze e lo stato IMS rimangono codici firmware, non interpretazioni
arbitrarie. Non invia a terzi Cell ID, IMEI, IMSI o ICCID.
Il polling AT usa l'intervallo impostato (120–1800 s).

### Storico NVMe

Verificare il mount effettivo con:

    cat /proc/mounts | grep nvme
    df -h

Inserire il punto di mount esatto, ad esempio /mnt/nvme, nella pagina
Impostazioni avanzate. Deve essere un filesystem ext4, f2fs o xfs su
/dev/nvmeXnY[pZ], montato RW. Non sono supportati bind mount, LVM,
Btrfs o mount indiretti in questa revisione. Non viene montato,
formattato o modificato alcun disco automaticamente. Il servizio
verifica dispositivo e mount con file descriptor della directory:
se assente non scrive sulla SD. Crea solo la propria directory privata
bpi-health sul NVMe. Un campione aggregato per 5 min dai campioni RAM
effettivi; massimo 288 righe/giorno, limite per file 4 MiB, eliminazione
dei soli file giornalieri propri oltre 30 giorni (giornate UTC).
I range 1/6/24 ore usano RAM, 7/30 giorni usano NVMe. I grafici limitano
l'output a circa 240 punti aggregati; i buchi restano senza misura.
Alcune misure lente vengono mantenute fino alla scadenza dello snapshot;
le medie sono media dei campioni disponibili, non statistiche a pacchetto.
Lo storico esistente non viene cancellato dal rollback.

### Notifiche Telegram, email e syslog

Default: nessun traffico di notifica esterno. Configurazione privata
accessibile solo via SSH, non tramite RPC/LuCI. Usare un bot e una chat
autorizzati; digitare il token in un editor locale, non in chat.
Esempio della struttura (valori vuoti disattivano i rispettivi canali):

    {
      "telegram_token":"",
      "telegram_chat":"",
      "email_to":"",
      "minimum_level":"critical",
      "recoveries":true
    }

Modificare /etc/bpi-health-notify.json e mantenere chmod 600.
Email richiede msmtp già configurato (SMTP autenticato, TLS secondo
la configurazione locale). Telegram richiede TLS Python, CA e DNS funzionanti.
Se manca ssl/urllib o msmtp, la pagina indica errore d'invio; il collector
rimane operativo. Nessuna credenziale compare negli snapshot o nei log.
Gli eventi sono accodati in RAM, notificati in batch con massimo un tentativo
al minuto, errori visibili nelle impostazioni avanzate; non è una coda
persistente né una garanzia di consegna. Per un fault totale di tutte le
WAN, il router non può notificare in quel momento. Al riavvio non vengono
reinviati eventi già presenti nel file degli eventi; allarmi ricostruiti
dopo riavvio del daemon possono essere nuovamente generati. Le notifiche
includono soltanto livello e descrizione dell'allarme.
Per il syslog remoto usare la configurazione OpenWrt esistente. Tutti gli
eventi sono già inviati a logger -t bpi-health, senza invii remoti automatici.

### Pagine OLED aggiuntive

Dopo aggiornamento, se si desidera:

    sh install.sh --oled-bridge
    sh install.sh --oled-pages

La prima opzione è idempotente e conserva il bridge v1 già installato.
La seconda aggiunge una pagina Health Monitor e pagine RTT/perdita/jitter
delle WAN al gruppo "Uptime e carico"; non cambia configurazione di rotazione
o priorità allarme FanR4. L'installer riconosce il codice OLED v3 archiviato,
crea backup e riavvia soltanto OLED se era attivo. Se il codice non
corrisponde, non modifica nulla.
Rimuovere le nuove pagine prima del rollback:

    sh install.sh --remove-oled-pages
    sh install.sh --rollback /root/bpi-health-backup-XXXXXXXX

Usare esattamente il percorso stampato durante l'installazione.
L'eventuale bridge v1 resta operativo se era già installato prima
dell'upgrade. I due file avanzati privati e la configurazione vengono
ripristinati allo stato precedente al backup. Non inviare i backup
contenenti segreti a terzi.

### Verifiche svolte

41 test Python (validazione, RPC sessione e ACL, parser, mount non NVMe,
aggregazione, de-duplica, debounce, assenza azioni non configurate,
compatibilità hook OLED) e test mock JS LuCI (8 sezioni). La parte
hardware, i servizi reali, il funzionamento dei driver MLO, il
firmware Quectel, l'invio Telegram/email e la compatibilità concreta
del filesystem sono da collaudare sul tuo BPI-R4. Nessuna prova fisica
sul FanR4, né installazione remota, è stata eseguita.

Riferimenti tecnici:
- Quectel RG50xQ/RM5xxQ AT Commands Manual v1.2:
  https://quectel.com/content/uploads/2024/05/Quectel_RG50xQRM5xxQ_Series_AT_Commands_Manual_V1.2.pdf
- BusyBox ping: https://www.busybox.net/downloads/BusyBox.html
- Telegram Bot API: https://core.telegram.org/bots/api
