OLED Monitor v3 - OpenWrt / BPI-R4 / SSD1306 128x64 I2C

Installazione (root SSH):
  cd /tmp
  tar -xzf oled-monitor-v3-openwrt.tar.gz
  cd oled-monitor-v3
  sh install.sh

Il servizio sostituisce oled-monitor, salva i vecchi file e conserva il
vecchio JSON. La nuova configurazione e /etc/oled-monitor-v3.json.
Non modifica U-Boot, Device Tree, firewall, modem o configurazioni VPN.

Dipendenze: Python3 con libreria standard completa; ubus, uci, iw o
rpcd-mod-iwinfo/hostapd per la WLAN; uqmi oppure mmcli per il modem.
Con ModemManager, se le metriche avanzate non sono abilitate:
  mmcli -L
  mmcli -m 0 --signal-setup=15
Sostituire 0 con il modem corretto. Non usare uqmi contemporaneamente a MM.

Header fisso: operatore, tecnologia e RSRP/RSSI (o qualita %), 5 tacche.
Pagine ogni 5 secondi: sistema, dischi (2 per pagina), OpenVPN (2 per
pagina), WWAN, ciascuna WLAN attiva (una per ifname, anche stesso SSID).
Il traffico e la differenza dei contatori Linux in bit/s, non il PHY rate.
Per WLAN in STA, PEER indica il collegamento verso AP (0/1).
Dischi: automatico /overlay e altri filesystem dati montati, senza doppioni;
oppure disk_paths esplicito, ad es. ["/overlay", "/mnt/nvme"].
WWAN: solo interfacce cellulari; per forzare impostare wwan_interface
(nome logico UCI) oppure wwan_device (ifname Linux). N/D se non identificata.
QMI: auto solo se un modem netifd QMI identificato; per forzare usare
modem_backend=qmi e qmi_device=/dev/cdc-wdm0 (o device reale).
ModemManager: modem_backend=mm; modem_id=auto se un solo modem.
operator_override permette un nome manuale (vuoto = rilevamento automatico).
MBIM puro e comandi AT non implementati per il segnale/operatore.

VPN: istanze procd e processi openvpn, RUN/STOP = stato del processo.
File status server v1/v2/v3: numero client; file P2P: STAT OK = statistiche
recenti, NON prova di tunnel connesso. STALE = file vecchio; N/D = non
verificabile. Il monitor non abilita autonomamente i file di stato.
Esempio configurazione OpenVPN (nel relativo file .conf):
  status /var/run/openvpn-mia-vpn.status 10
  status-version 2
Associare manualmente se necessario: "vpn_status_files":
  {"mia-vpn": "/var/run/openvpn-mia-vpn.status"}
L'identificativo deve coincidere con il nome dell'istanza procd.
Per client P2P: opzionale socket management locale dedicato, da configurare
manualmente (solo se non gia gestito da un altro controller):
  management /var/run/openvpn-mia-vpn.sock unix
  management-client-user root
Impostare nel JSON:
  "vpn_management_sockets": {"mia-vpn": "/var/run/openvpn-mia-vpn.sock"}
Il monitor interroga solo il comando state. UP = CONNECTED,SUCCESS;
non e un test di raggiungibilita end-to-end. Nessuna porta TCP aperta.
Non attivare management-client, management-hold o management-query-passwords
per questo monitor. Non usare un socket gia occupato da altri gestori.
La modifica del file OpenVPN richiede il riavvio controllato della VPN.

Diagnostica:
  python3 /usr/local/bin/oled-monitor.py --diagnose
  python3 /usr/local/bin/oled-monitor.py --console
  /etc/init.d/oled-monitor restart
  logread -e oled-monitor
CTRL+C interrompe solo la modalita console. Il servizio non cambia.

NOVITA V3: MULTI-WAN, OPENCONNECT, OTTICA
Installazione da SSH:
  cd /tmp
  tar -xzf oled-monitor-v3-openwrt.tar.gz
  cd oled-monitor-v3
  sh install.sh
La configurazione precedente viene migrata da v2 (o v1); gli originali
rimangono intatti. Modificare /etc/oled-monitor-v3.json.
La libreria unicodedata e ora opzionale.
Per le nuove funzionalita:
  apk update
  apk add curl ca-bundle ethtool-full
Se ethtool ridotto e gia installato, controllare il conflitto prima di
sostituirlo con ethtool-full; non forzare l'installazione.
L'installer non modifica pacchetti, configurazioni WAN, VPN o bootloader.

WAN: riconoscimento automatico delle reti nelle zone firewall elencate
in wan_zones, delle interfacce con route di default, delle WAN per nome
e delle connessioni cellulari. Overlay VPN esclusi in automatico. Gli
alias senza IPv4 con lo stesso device di una WAN IPv4 sono deduplicati.
Per selezionare le connessioni (nomi logici UCI, non necessariamente ifname):
  "wan_interfaces": ["wan", "wan2", "wwan"]
Una pagina per WAN, stato netifd, IP pubblico IPv4 e RX/TX in bit/s.
I contatori hardware offloaded potrebbero non essere visibili.
L'IP pubblico e verificato via HTTPS con curl vincolato all'interfaccia
L3, senza proxy ne fallback non vincolato; un'ulteriore pagina indica
l'IPv4 locale se il pubblico non e verificato. Il servizio esterno
predefinito e https://api.ipify.org, contattato ogni 300 secondi per WAN.
Quel servizio vede l'indirizzo di uscita della richiesta; disabilitare
con "public_ip_enabled": false o scegliere un proprio endpoint HTTPS
che restituisca solo IPv4. Nessuna modifica al routing. In presenza di
mwan3, VPN, CGNAT o policy routing il risultato e l'IP di uscita della
richiesta vincolata; se questa fallisce, mostra N/D anziche l'IP di
un'altra WAN. Non include IPv6 pubblico. DNS segue il resolver di sistema.

OpenConnect: ogni interfaccia netifd proto openconnect ha una pagina con
nome, UP/DOWN/CONNECTING e indirizzo IPv4 tunnel. UP indica lo stato
netifd, non garantisce la raggiungibilita remota. Per processi standalone
non gestiti da netifd, RUN N/D indica soltanto processo presente (se non
esistono istanze netifd); non vengono letti parametri o credenziali.

Ottica: usa ethtool sulla porta sottostante alla WAN, anche per VLAN
quando la relazione lower_* e presente. Legge velocita negoziata e DDM
TX/RX (dBm; RX OMA se riportato come OMA). Non inventa livelli se
ethtool -m non li espone. Moduli multicanale: una pagina per canale.
Per forzare la porta fisica quando il rilevamento PPPoE/VLAN/bridge non
basta, ad esempio:
  "optical_devices": {"wan2": "eth2"}
Il valore puo anche essere una lista di porte. Usare nomi reali:
  ip -br link
  ethtool eth2
  ethtool -m eth2
Moduli DAC o moduli senza DOM possono mostrare N/D per la potenza.
Le letture ottiche vengono aggiornate ogni 30 secondi, l'IP pubblico
ogni 300 secondi, entrambi in thread separati dal display.

Diagnostica: python3 /usr/local/bin/oled-monitor.py --diagnose
Il test puo eseguire le richieste HTTPS pubbliche se abilitate.
Riavvio del solo servizio dopo modifica JSON:
  /etc/init.d/oled-monitor restart
Rollback: copiare oled-monitor.py e oled-monitor dal backup indicato
dallo script rispettivamente in /usr/local/bin/oled-monitor.py e
/etc/init.d/oled-monitor, poi riavviare il servizio. Il vecchio JSON
e rimasto al suo percorso originale.
