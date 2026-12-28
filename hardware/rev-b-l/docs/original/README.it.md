# FanR4 — Rev B-L (prototipo meccanico da confermare)

Scheda figlia per BPI-R4 con EMC2302-1 (I²C 0x2E), due ventole 12 V a quattro fili, tre uscite I²C sullo stesso bus, SPI1 e sei GPIO. Revisione sagomata in base alla fotografia fornita. **NON inviare in produzione o innestare prima della verifica meccanica ed elettrica sul BPI-R4 specifico.**

## Meccanica
- PCB 118,50 × 40,50 mm (ingombro massimo), FR-4 1,6 mm, 4 strati, rame esterno 35 µm proposto; forma a U aperta verso il dissipatore, con braccio destro 20 mm e traversa 17 mm.
- J7: presa femmina 2×13 passo 2,54 mm sul lato inferiore, innesto verticale sul CON2. **Ipotesi di orientamento: pin 1 in alto, fila interna verso CPU**, vista dall'alto come in foto. Confermare fisicamente e con serigrafia/documentazione e multimetro a scheda disalimentata; non collegare se diverso.
- Bordo destro CAD 1,86 mm oltre centro fila esterna CON2; foto non calibrata, dimensioni di riferimento BPI stimate. Dima PDF in scala 1:1: ritagliare, allineare, verificare spazio orizzontale e verticale, cavi, SIM/SD, interruttori, spazio del telaio (3 mm indicati) e dissipatore. I due fori M3 sono per sostegni isolanti custom, non corrispondenze verificate con fori BPI.
- J1/J2/J3 connettori JST XH 2,50 mm con uscita laterale, J4/J5/J6/J8/J9 JST PH 2,00 mm laterali; montati sopra. J7 fa eccezione: montato sotto. Verificare anche la lunghezza reale dei connettori maschi/femmina e il raggio di curvatura dei cavi.
- Scegliere l'altezza della femmina/distanziatore solo dopo misura delle parti sotto la figlia (SIM, SD, induttori, ecc.); non esercitare carico meccanico sul pettine. Collegare/scollegare ad alimentazione spenta.

## Pinout
| Rif. | Funzione | Pin in ordine (1 → n) |
|---|---|---|
| J1 | 12 V IN | +12V, GND |
| J2/J3 | ventole 1/2 | GND, +12V protetti PTC, TACH, PWM |
| J4/J5/J6 | OLED / TEMP1 / TEMP2 I2C | 3V3_BPI, SDA, SCL, GND |
| J8 | SPI1 | 3V3_BPI, MOSI, MISO, SCLK, CS0, GND |
| J9 | GPIO | 3V3_BPI, GPIO62, GPIO81, GPIO80, GPIO50, GPIO53, GPIO52, GND |
| J7 | CON2 | vedere Pinout.csv e schema |

I pin J2/J3 non sono meccanicamente il classico connettore PC a 4 pin: preparare un cavetto adattatore XH ↔ fan, verificare l'ordine dei pin e la polarità. GPIO e SPI a 3,3 V, non 5 V tolerant; non collegare carichi direttamente. Attivare SPI1 e configurare il pinmux GPIO nel device tree OpenWrt, controllando eventuali funzioni in conflitto con altri periferici. Rispettare la corrente disponibile della 3V3 sul CON2.
 
## Alimentazione
Prelevare **12 V DC regolati** e GND con derivazione cablata dall'ingresso DC12V del BPI-R4 al J1, non dal CON2. Non usare l'ingresso PD 20 V o un alimentatore diverso da 12 V per alimentare direttamente le ventole. Dimensionare alimentatore complessivo BPI/modem/Wi-Fi/ventole, cavi e fusibile di ramo vicino alla sorgente. Q1 protezione inversione, D1 TVS, F1/F2 PTC 1,5 A; obiettivo massimo 1 A continuo per ventola da validare sul prototipo, inclusi spunto, cadute di tensione e riscaldamento. La regolazione locale a 3V3 alimenta EMC2302; la 3V3 del BPI alimenta moduli e pull-up del bus, senza unire le due uscite di regolatori. Alimentare simultaneamente; verificare sequenza accensione/spegnimento e assenza di retroalimentazione in caso di un ramo privo di tensione.
 
## I2C e OpenWrt
Bus comune; indirizzi proposti: OLED SSD1306 0x3c, EMC2302 0x2e, sensori TMP117 su moduli esterni 0x48 e 0x49 (configurare ADD0 in modo appropriato, rispettivamente GND e V+). Moduli a 3,3 V, verificare ordine pin. R1/R2 10k pull-up; eventuali pull-up sui moduli in parallelo vanno valutati con la capacità del bus e il tempo di salita, usare inizialmente 100 kHz e cavi corti. Tutte le periferiche sul bus devono avere indirizzi distinti.
Il software Rev A qui incluso controlla due ventole dalla temperatura CPU e pubblica RPM, percentuali PWM e stato in /tmp/fanr4-status.json. È una base già testata con mock; non esegue ancora la lettura dei due moduli esterni. Per il primo collaudo, individuare il BUS del tuo OLED già funzionante con i2cdetect -l, verificare indirizzi, quindi leggere l'identificativo EMC (0xfd=0x36 e 0xfe=0x5d) senza forzare l'accesso. Configurare il servizio /etc/fanr4.json, verificare temperatura CPU. Non usare insieme il driver hwmon sullo stesso indirizzo. Testare velocità a 100% e watchdog prima di affidarsi alla regolazione. Per i moduli TMP117, utilizzare lettura del registro 0x00, parola big-endian signed, valore /128 in °C; non definire curve termiche finché non è nota la collocazione dei sensori. Testare anche l'assenza del singolo sensore.
 
## Fabbricazione e controlli
Aprire FanR4.kicad_pro con KiCad 10. Symbol library locale inclusa, footprint standard KiCad. Schema PCB instradato a quattro strati: F.Cu, In1.Cu, In2.Cu, B.Cu.
- docs: schema PDF, dima 1:1, render CAD senza modelli 3D dei componenti, pinout e tavola di montaggio.
- production: Gerber, forature PTH/NPTH, BOM, CPL SMD (coordinate native KiCad, Y negativa; verificare l'importazione presso assemblatore e orientamento diodi/IC). Connettori THT montaggio manuale; J7 lato inferiore.
- ERC.txt, DRC.txt: 0 violazioni segnalate e nessun pad non collegato; parità schema-PCB controllata. I report elencano i controlli disattivati nelle impostazioni del progetto (es. alcuni filtri footprint, courtyard assente); non equivalgono a certificazione fisica o termica.
- Il CAD e i Gerber sono pronti per verifica prototipale ma non validati su hardware. Dopo conferma dima/pin 1: verificare BOM e librerie, DFM del fabbricante, ordinare un piccolo lotto, misurare assenza corti, effettuare prima accensione con alimentatore limitato in corrente senza BPI e senza ventole, poi validare progressivamente.
 
Fonti tecniche:
- BPI-R4 CON2: https://docs.banana-pi.org/en/BPI-R4/GettingStarted_BPI-R4
- EMC2302: https://ww1.microchip.com/downloads/en/DeviceDoc/EMC2301-2-3-5-Data-Sheet-DS20006532A.pdf
- TPS7B69-Q1: https://www.ti.com/lit/ds/symlink/tps7b69-q1.pdf
- TMP117: https://www.ti.com/lit/ds/symlink/tmp117.pdf
