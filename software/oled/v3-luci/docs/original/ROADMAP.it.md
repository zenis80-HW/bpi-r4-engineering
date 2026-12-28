# Proposta evoluzione del BPI-R4 / FanR4

## Priorità 1 — un unico pannello di monitoraggio (software, nessuna nuova PCB)
- OLED compatto: header WWAN fisso come richiesto, pagine selettive,
  modalità allarme e rotazione. LuCI resta il pannello dettagliato.
- Aggiungere una vista riepilogativa separata, "Salute del router",
  leggendo il daemon FanR4 e il monitor OLED, senza duplicare i client
  I²C. CPU, NTC 1/2, RPM/PWM, link WAN, uplink attivo, client WLAN,
  connessioni VPN, storage e uptime.
- Metriche storiche (RRD/collectd o Prometheus su server esterno).
  Memorizzazione su NVMe o server, non scrittura ogni secondo su SD.
  Grafici 1h/24h/7g, min/max/media e confronto temperatura/RPM.
- Controlli individuali con rate limit, isteresi, tempi di permanenza
  e distinzione avviso/critico (non cambiare firmware fan prima di
  collaudare il watchdog e la stabilità).
- Allarmi persistenti con syslog remoto/SNMPv3 o webhook protetto,
  debounce e ripristino, notifiche solo su transizioni
  anziché ogni rilevazione. Nessuna credenziale sul display.

## Priorità 2 — rete e radio (software, acquisizione read-only)
- Multi-WAN: stato lecito da mwan3 se installato/compatibile, route
  predefinita, interfaccia attiva, failover e ultimo cambio; test distinti
  gateway, Internet e DNS con sorgente/routing corretti. Ping RTT e
  packet loss verso target scelti dall'utente, intervalli prudenti.
  Indicare CGNAT come confronto fra IP assegnato e IP pubblico, non
  prova certa di NAT senza ulteriore evidenza.
- IPv6: prefix delegation, IPv6 WAN e route; eventuale pagina IP
  spezzata su più righe. DHCP leases, conteggi (non nomi personali).
- Wi-Fi 7 BE14: SSID/banda/canale, larghezza canale, client,
  byte rate effettivo, RSSI per client e PHY rate distinti; MLO/6 GHz
  solo se driver/firmware espone i dati. Utilizzo airtime e retry
  se presenti, non ricavare numeri non esposti.
- Modem Quectel RM502Q-GL: 4G/5G SA/NSA, bande/PCC/SCC, CA,
  PCI/ARFCN, cell ID, temperature modem e IMS se API supporta.
  Usare backend QMI/MM o comandi AT di sola lettura schedulati
  senza interferire con ModemManager, seriale o rete.
- VPN OpenVPN/ocserv/WireGuard: peer, stato, età handshake,
  client aggregati, byte e ultimo evento. Configurazioni e segreti
  restano fuori dalle API di monitoraggio.
- SFP/SFP+: velocità/link, TX/RX dBm e temperatura/Vcc/bias,
  soglie di allarme DDM del singolo modulo se esposte, errori,
  CRC e flap; DAC/moduli senza DDM marcati N/D.
- Sistemistica: frequenze per core, load 1/5/15, RAM, swap,
  thermal throttling (se esposto), uptime, NTP sync, spazio e
  stato mount. NVMe SMART: temperatura, percentuale usata,
  media errors, spare, wear; dipende da nvme-cli/smartmontools e media.
- Conntrack occupazione/max, contatori firewall aggregati, drop;
  syslog remoto e watchdog per servizi critici. Evitare scansioni
  o cattura continua sul router senza necessità.

## Priorità 3 — evoluzione hardware, da valutare solo dopo Rev C
- Telemetria alimentazione: INA226 o INA238 high-side sul ramo 12V
  (non sui pin 3V3 del CON2); misura V, A, W, min/max e soglie,
  shunt Kelvin e dimensionamento specifico su corrente di spunto,
  caduta, dissipazione, precisione, budget alimentatore. Per misurare
  tutto il router il sensore va sul ramo di ingresso prima della Y.
  Per misura ventole soltanto, un ramo dedicato dopo la Y.
  Verificare indirizzo I²C indipendente da 0x3c, 0x2e e 0x48.
  Non collegare 12 V a ADS1115. Gli ingressi dell'ADC Rev C sono
  già assegnati: AIN0/1 NTC, AIN2 rail 3V3, AIN3 GND.
- Sensore ambiente interno (TMP117 o SHT4x su seconda I²C):
  separare temperatura aria da quelle a contatto; un sensore
  vicino al dissipatore non rappresenta l'ambiente. Involucro,
  posizionamento e condensa vanno considerati.
- Espansione GPIO con MCP23017, ingressi protetti per pulsante
  pagina/silenziamento locale, LED stato, allarme acustico con
  transistor; nessun carico pilotato direttamente dai GPIO 3,3 V.
  Eventuale ingresso contatto/chassis con pull e protezioni.
- Più sicurezza: controllo ingresso e caduta 12V, eFuse se
  appropriato, filtraggio EMI, verifica transienti, separazione
  potenza/analogico, test pad, connettori con chiave e
  arresto meccanico cavi. Collaudo watchdog/fail-open ventole.
- Alternativa display 2,42" 128x64 (migliore leggibilità ma stesso
  numero pixel) oppure TFT SPI con controller compatibile,
  più risoluzione e informazioni simultanee; serve valutare
  driver, consumo 3V3 e pinmux SPI sul BPI-R4. Nessuna modifica
  al PCB attuale finché non è stata verificata la dima.
- Secondo microcontroller dedicato (es. STM32/ATtiny/ESP32) solo
  se serve autonomia completa anche a Linux bloccato; valutare
  supervisione indipendente da I²C e comportamento fail-safe.
  Non duplicare il controller EMC2302 senza motivazione.
