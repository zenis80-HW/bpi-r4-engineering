# OLED Monitor LuCI — BPI-R4 / OpenWrt 25.12

Modulo aggiuntivo per oled-monitor v3 (SSD1306 I²C 128×64) e l'addon
ocserv già realizzato. Non è un APK: contiene un installer e i sorgenti
della view LuCI, ACL e backend rpcd. Non serve un secondo processo
che scriva sul display. Non modifica OpenWrt, Device Tree, U-Boot,
I²C bus/address, routing, firewall, VPN, modem o le impostazioni del
precedente server web 9090.

Il codice archivato v3 è compatibile; il router reale potrebbe avere
una versione personalizzata, quindi eseguire il controllo PRIMA
dell'installazione. L'installer non sostituisce alla cieca il monitor:
integra il controllo con una patch a punti di inserimento riconosciuti,
e include l'addon server OpenConnect se non già presente. Se un punto
non corrisponde, interrompe senza modificare i file. Il precedente
archivio v3 recuperato non contiene il server web 9090: non viene
sostituito o riconfigurato, ma non ne è stata verificata la compatibilità
con eventuali modifiche locali al codice. La nuova anteprima LuCI non
richiede il vecchio frame.bin o la porta 9090.

## Correzione RPC LuCI (revisione 1)
OpenWrt aggiunge il metadato ubus_rpc_session alle chiamate inviate
via LuCI. Il backend precedente rifiutava tale campo, causando errore
"Metodo o argomenti non consentiti" alla rotazione, salvataggio o
gestione servizio. Questa revisione scarta solo il metadato di sessione
dopo il controllo del tipo, lasciando intatte le ACL e il controllo
dei parametri applicativi. Per chi aveva già installato il modulo,
copiare oled-luci-rpc-hotfix.py sul router ed eseguire:
    python3 /tmp/oled-luci-rpc-hotfix.py --check
    python3 /tmp/oled-luci-rpc-hotfix.py
Non reinstallare il monitor esistente. Il fix riavvia soltanto rpcd;
effettuare un nuovo login. Le configurazioni OLED rimangono inalterate.

## Installazione su OpenWrt

Trasferire lo ZIP sul PC, estrarre, poi copiare la directory OLED_LuCI
sul router (SCP/SFTP), per esempio in /tmp/OLED_LuCI. In SSH come root:

    cd /tmp/OLED_LuCI
    sh install.sh --check
    sh install.sh

Solo se il controllo termina con "OK". Se il controllo fallisce, inviare
la versione di /usr/local/bin/oled-monitor.py effettivamente installata
e, se necessario, lo script del servizio/web (senza password o token).
Lo script salva i file toccati in una nuova directory privata /root/
oled-luci-backup-... e mantiene /etc/oled-monitor-v3.json immutato.
Riavvia il servizio OLED se era in esecuzione e rpcd per registrare il
modulo; può essere necessario un nuovo login su LuCI.
Un servizio precedentemente fermo non viene avviato automaticamente.
Non modifica né riavvia FanR4.

    ubus -v list oled_luci
    ubus call oled_luci status '{}'
    /etc/init.d/oled-monitor status
    logread -e oled-monitor

Aprire **Servizi > OLED Monitor**. L'anteprima si aggiorna ogni 2 s
e mostra il framebuffer previsto, non una misura dei pixel fisici.
I controlli accensione, contrasto, rotazione 180°, modalità automatica
o pagina fissa, gruppi/ordine e tempo pagina/aggiornamento vengono salvati
in /etc/oled-luci.json e riletti a ogni ciclo. Le impostazioni originarie
di contrasto/flip/tempi sono importate nei limiti previsti alla prima
installazione. Per selezionare una pagina fissa occorre abilitarne il
gruppo; in assenza della pagina (dispositivo scollegato) il display
ripiega sulla prima pagina disponibile e ritorna a quella richiesta
quando ricompare. Avanti/indietro e Riprendi rotazione salvano anche
eventuali altre modifiche ancora aperte in pagina. Spegnere l'OLED
non arresta il servizio, non spegne il router e non cambia FanR4.
La richiesta di accensione viene applicata dall'unico processo OLED;
un display assente o guasto non impedisce l'anteprima.
L'intestazione WWAN (operatore/tecnologia e segnale) resta fissa.

ACL RPC separate per lettura/scrittura (utente LuCI abilitato);
nessuna porta HTTP aggiunta, nessun accesso file o shell generico.
Lo stato e il framebuffer sono mantenuti in /tmp/oled-luci/status.json
privato, volatile, non in flash. I dati possono mostrare nomi SSID,
indirizzi IP locali/pubblici, utenti ocserv, nomi dispositivi: non
esporre LuCI all'esterno e concedere l'ACL solo agli amministratori
o utenti di monitoraggio autorizzati. Le richieste IP pubblico già
configurate in v3 rimangono invariate (servizio esterno, se abilitato).
Le nuove pagine non effettuano nuove richieste Internet.

## Pagine
Mantiene: sistema, dischi, OpenVPN, OpenConnect client/server (ocserv),
WAN/WWAN con IP pubblico e RX/TX, ottica TX/RX dBm e velocità, Wi-Fi
con client e rate. Tutte le pagine dinamiche sono ordinate per gruppi.

Aggiunge:
- uptime, load average 1 min e frequenza CPU0, se esposta;
- singole thermal zone Linux, tipo e temperatura;
- RSRP/RSSI, RSRQ, SINR/SNR nella misura disponibile dal modem;
- FanR4: due pagine NTC, PWM richiesto, RPM, modalità; usa
  /tmp/fanr4-status.json prodotto da FanR4 Rev C, solo in lettura.
  Dati non aggiornati o collegamento in errore sono segnalati;
  se viene ricevuto un avviso FanR4, è possibile dare priorità alla
  schermata allarme. Nessun comando di raffreddamento è inviato
  dall'OLED (anche con display spento, FanR4 opera autonomamente).
  Se FanR4 non ha mai pubblicato il file, le sue pagine non appaiono.
- statistiche cumulative RX/TX errors e drops di interfacce WAN
  (non tassi, né contatori necessariamente di ogni porta hardware);
- DDM SFP: temperatura, Vcc e corrente bias del primo canale
  quando esposti da ethtool -m, senza usare soglie generiche;
- WireGuard: numero peer, handshake entro 3 minuti, età dell'ultimo
  handshake, se wg disponibile; non indica la raggiungibilità del tunnel.

Informazioni mancanti N/D; nessun valore inventato. Il controller
aggiorna la configurazione ogni ciclo; il frame ha limitazioni fisiche
di 21 caratteri per riga e il pannello usa pagine da 4 righe di dettaglio.
Non è una console di sicurezza o un sistema di allarme certificato.

## Rollback
Il comando stampa il percorso esatto del backup durante installazione.
Da SSH con i sorgenti del pacchetto:

    cd /tmp/OLED_LuCI
    sh install.sh --rollback /root/oled-luci-backup-XXXXXXXX

Usare il percorso reale. Ripristina i file precedenti e rimuove solo
quelli aggiunti dal modulo, riavviando il servizio se era attivo e rpcd.
La config v3 non viene toccata. Un'installazione già applicata viene
rifiutata da --check, per evitare una doppia trasformazione.

## Verifica offline inclusa
    PYTHONPATH=. python3 -m unittest discover -s tests -p 'test_*.py' -v
    node tests/test_view.js

22 test Python e un test JS simulato, inclusi regressioni della v3,
patch con/senza ocserv, selezione pagine e priorità allarme, preview,
spegnimento/accensione simulati, stale, parsing DDM, RPC status.
Effettuati senza accesso al BPI-R4 reale. Il modulo non è stato installato
sul router; verificare I²C e LuCI, provare spegnimento, rotazione,
pagina fissa, riavvio e FanR4. L'installazione è indipendente dai
Gerber della Rev C; funziona anche senza FanR4, senza le sue pagine.
