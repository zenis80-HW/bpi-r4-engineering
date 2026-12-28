# FanR4 Rev B-L — rilascio del 27 dicembre 2026

**Stato:** dima approvata, pin 1 in alto nella fila interna confermato. Stesso CAD e stessa geometria Gerber della dima. Eseguiti nuovamente ERC e DRC con parità schema/PCB (KiCad 10.0.8), nessuna violazione segnalata, nessun pad non collegato. Vedere i report anche per l'elenco di controlli ignorati. Non ancora collaudato su hardware.

## Ordine consigliato per il primo lotto
| Parametro | Valore |
|---|---|
| Quantità | 5 PCB nudi (proposta) |
| Misure nominali da Edge.Cuts | 118,50 × 40,50 mm, sagoma non rettangolare |
| Materiale | FR-4 |
| Strati | 4 |
| Spessore | 1,6 mm |
| Rame esterno | 35 µm (1 oz) |
| Rame interno | stack standard del fabbricante, preferire 35 µm se disponibile |
| Finitura | ENIG consigliata; HASL lead-free possibile |
| Maschera / serigrafia | verde / bianca, entrambi i lati |
| Larghezza minima pista di progetto | 0,20 mm |
| Distanza minima rame di progetto | 0,15 mm |
| Foro minimo metallizzato di progetto | 0,30 mm |
| Via tipica | 0,65 mm, trapano 0,30 mm |
| Fori non metallizzati | due fori M3 di 3,2 mm |
| Impedenza controllata | non richiesta |
| Profilo | fresatura su Edge.Cuts; non un rettangolo e non V-cut |

Caricare lo ZIP Gerber come PCB a quattro strati e controllare l'anteprima, incluse due forature PTH/NPTH, sagoma, posizione CON2 (26 fori) e orientamento. Il file gbrjob può riportare 118,55 × 40,55 a causa dello spessore del tratto del contorno, usare il profilo Edge.Cuts come riferimento. Il fornitore deve confermare DFM; non si assume compatibilità di pannellizzazione o magazzino. Scegliere impilaggio standard compatibile, senza cambiare la sagoma. Non procedere con produzione in serie.

## Assemblaggio
- BOM e CPL nella cartella production. Tutti gli SMD (15) sul lato superiore. Le coordinate CPL sono native KiCad in mm con Y negativa; verificare l'orientamento e l'offset in anteprima. I CSV non includono codici di magazzino specifici del produttore: verificare prezzi e disponibilità. 
- Saldare manualmente i nove connettori THT. J1/J2/J3 XH 2,50 mm, J4/J5/J6/J8/J9 PH 2,00 mm, J7 femmina 2×13 passo 2,54 mm sul lato inferiore. Verificare altezza e larghezza del corpo J7 con il proprio pettine e lo chassis; selezionare part number e altezza prima di ordinare i connettori, non serve cambiare circuito se il footprint resta identico.
- Assemblare a scheda disalimentata. Non innestare finché non è stata verificata la corrispondenza pin a pin, inclusi GND, 3V3, 5V NC, SDA, SCL.
- I sensori TMP117 a contatto con i dissipatori e l'OLED sono moduli esterni; seguire docs/SONDE_DISSIPATORI.md per il montaggio termico, l'isolamento e il collaudo. Utilizzare cavetti assemblati secondo Pinout.csv, senza affidarsi ai colori. Adattatori XH verso ventole PC a quattro fili; 1 GND, 2 12V, 3 TACH, 4 PWM.

## Primo avvio
1. Ispezione visiva: polarità Q1, D1, C1, U1/U2, saldature MSOP, J7. Controllare continuità e assenza di corti fra 12V/GND e 3V3/GND.
2. Prima accensione con alimentatore da banco 12 V regolati e limitazione di corrente, senza BPI, sensori o ventole. Controllare polarità, assorbimento e regolatore 3,3 V (TP2 rispetto a TP1). Interrompere se corrente anomala o surriscaldamento.
3. Collegare un solo ramo 12V a una ventola a quattro fili tramite cavetto verificato. Controllare tensione e massa; misurare assorbimento e spunto. Ripetere per l'altra. Non superare 1 A continuo per canale senza riqualifica termica; questa soglia non è stata verificata sperimentalmente.
4. Spegnere tutto. Innestare il J7 soltanto dopo aver accertato cablaggio, ingombri verticali e verso. Collegare J1 derivando 12 V regolati e GND dall'ingresso DC12V (non USB-C PD o tensione da CON2); predisporre fusibile dedicato e alimentatore adeguati al carico totale. Controllare che non vi sia retroalimentazione della 3V3 a uno dei rami spento.
5. Con OpenWrt verificare I²C (BUS già usato per OLED), EMC2302 0x2e, poi TMP117 0x48/49 in ordine. Collegarli spento e verificare indipendentemente.
6. Misurare PWM 26 kHz e RPM: iniziare a 100% e ridurre a piccoli passi per verificare polarità, frequenza, startup, soglia minima reale, arresto e recupero; testare entrambi i canali. Non usare il sistema senza aver verificato ventilazione sufficiente.
7. Test fail-safe: simulare assenza di un sensore e perdita di comunicazione/processo, controllare che le ventole vadano al massimo; testare watchdog fisicamente (senza altre letture all'indirizzo 0x2e) e valutare limiti termici. Nessun controllo software sostituisce una verifica di ventilazione reale.
8. Verificare SPI e GPIO a 3,3 V con pinmux corretto, poi test termico complessivo sotto carico BPI, modem e Wi-Fi.

**Non modificare la sagoma già approvata.** L'altezza del connettore e i supporti M3, gli ingombri dei cablaggi, le prestazioni elettriche e termiche devono ancora essere qualificati.
