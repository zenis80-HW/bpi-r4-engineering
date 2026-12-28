# FanR4 Rev C — BPI-R4, prototipo a 4 strati

Scheda figlia della BPI-R4, con due ventole 12 V a quattro fili,
controller EMC2302, due sonde superficiali NTC e ADC ADS1115. Il perimetro
a L, 118,5 × 40,5 mm di ingombro massimo, la posizione di J7 e i due fori
sono quelli della Rev B-L approvata. Il lato aperto dei connettori esterni
è rivolto verso l'interno del router; J7 è l'unico connettore verticale,
sul lato inferiore. La scheda non deve occupare la zona dissipatore.

## Collegamenti — numeri di pin come sulla PCB

| Riferimento | Funzione | Pin 1 → ultimo |
|---|---|---|
| J1 | Ingresso 12 V | VIN, GND |
| J2 / J3 | Ventola 1 / 2 | GND, 12V_Fx, TACHx, PWMx |
| J4 | OLED I²C | 3V3 BPI, SDA, SCL, GND |
| J5 | Espansione I²C | 3V3 BPI, SDA, SCL, GND |
| J6 / J10 | NTC 1 / 2 | NTCx, GND |
| J8 | SPI1 | 3V3 BPI, MOSI, MISO, SCLK, CS0, GND |
| J9 | I/O digitali | 3V3 BPI, GPIO62, GPIO81, GPIO80, GPIO50, GPIO53, GPIO52, GND |
| J7 | CON2 BPI-R4 | 2×13 passo 2,54 mm, femmina inferiore; pinout in docs/Pinout.csv |

J4 e J5 sono **lo stesso bus**, non due bus distinti. Indirizzi:
OLED 0x3c (quello già utilizzato sul tuo router), EMC2302 0x2e,
ADS1115 0x48. L'ADC è integrato sulla scheda e non richiede un altro cavo I²C.
Gli I/O e SPI sono a 3,3 V, non tolleranti 5 V; pinmux e disponibilità
da controllare nel Device Tree per la configurazione effettiva del BPI-R4,
specialmente prima di abilitare SPI/GPIO. Non collegare alimentazioni
esterne a 3V3 o tensioni sui segnali. Valutare il budget di corrente
della 3,3 V del CON2 per eventuali espansioni. Verificare anche la
somma delle pull-up I²C presenti nei dispositivi esterni.

J1–J3 JST XH 2,5 mm; J4–J6, J8–J10 JST PH 2,0 mm.
Per ventole PC standard serve un cablaggio adattatore: non affidarsi
al colore dei fili, verificare sempre il pinout del produttore.
Usare due ventole 12 V, 4 fili PWM/tach, due impulsi tach per giro.
Non scollegare né sostituire la ventola originale del dissipatore
prima dell'esito positivo delle prove del prototipo.

## Alimentazione

Prelevare i 12 V dall'ingresso DC 12 V del BPI-R4 mediante derivazione
a Y con fusibile dedicato vicino alla sorgente, massa comune e cavo
dimensionato per corrente effettiva. Non prelevare 12 V dal CON2
e non usare la porta USB-C PD 20 V come ingresso della scheda.
Il circuito include protezione di polarità a MOSFET, TVS e PTC separato
per ciascuna ventola. Obiettivo progettuale: al massimo 1 A nominale
per ventola, da verificare con spunto, temperatura e cadute di tensione
in prototipo. L'alimentatore deve sostenere anche l'assorbimento del
BPI-R4 e delle sue altre periferiche. La rail BPI_3V3 alimenta ADC ed
espansioni; la 3V3 locale generata dal 12 V alimenta il controller fan.
Misurare e verificare condizioni di accensione/spegnimento di entrambe
le alimentazioni prima dell'uso continuativo.

## Documenti e fabbricazione

- Aprire FanR4.kicad_pro con KiCad 10; schematico e PCB modificabili,
  simboli di progetto inclusi.
- docs/Dima_FanR4_RevC_1a1.pdf: stampa al 100%, niente adattamento pagina;
  usare i riferimenti di scala. Pagina di contesto indicativa, non modello 3D.
- docs/Schema_FanR4_RevC.pdf, PCB_TOP.png, PCB_BOTTOM.png,
  Assemblaggio_TOP.pdf, Assemblaggio_BOTTOM.pdf, Pinout.csv.
- production/Gerber/: 4 rame, maschere, serigrafie, pasta top, contorno,
  fori PTH/NPTH. Impostazioni consigliate: FR4 1,6 mm, rame esterno 1 oz,
  4 strati, min clearance 0,15 mm e piste min 0,20 mm; concordare stack-up
  e capacità produttiva con il fabbricante. Piccolo lotto prototipo
  (ad esempio 5 PCB), non produzione in serie.
- production/BOM.csv: componenti, package e specifiche. Fori/testpoint
  non popolati; EXT1/EXT2 sonde esterne, non componenti SMT.
- production/CPL_TOP.csv e disegni di assemblaggio: verificare origine,
  orientamento pin 1, polarità e rotazioni con il servizio assemblaggio.
  J7 va montato sul lato inferiore; i connettori sono THT da montare
  manualmente se non compresi nel servizio.
- DRC.txt / ERC.txt: esito dei controlli configurati in KiCad; controlli
  ignorati elencati nei rapporti. Non costituiscono certificazione di
  fabbricabilità, affidabilità o sicurezza elettrica.

## Collaudo pre-produzione

1. Stampa 1:1 sovrapponibile alla dima approvata: verificare verso J7,
   tutti gli ingombri, altezza del socket, distanza dai componenti
   sottostanti e dai dissipatori; verificare anche con connettori e cavi
   realmente innestati e chassis chiuso. Mantenere i 3 mm verso lo chassis
   e non ostacolare il flusso della ventola CPU. Sostenere con distanziali
   idonei senza caricare il pettine né provocare corti.
2. Assemblare un prototipo, ispezionare polarità e pin 1. A scheda spenta
   controllare continuità GND e assenza di corto sulle alimentazioni.
   Prima accensione con sorgenti a corrente limitata, senza BPI né ventole,
   verificare rail locale e polarità.
3. Collegare a sistema spento il BPI e 12 V con fusibile. Verificare 3V3
   BPI e locale; controllo indirizzi I²C / identificazione controller,
   assenza di conflitti e segnali a 3,3 V.
4. Collegare le sonde, confrontare con termometro campione; verificare
   lettura ambiente e dissipatore, interruzione e cortocircuito della sonda.
5. Collegare le ventole: verificare full speed all'accensione, PWM open
   drain ~25–26 kHz con oscilloscopio, RPM e spunto; provare varie velocità.
6. Verificare arresto del daemon, perdita I²C, mancata lettura temperatura,
   tachimetro assente, sovratemperatura: entrambe le ventole devono passare
   a 100% in emergenza. Verificare realmente il watchdog hardware.
7. Test termico/elettrico a pieno carico, chassis chiuso, ispezione cablaggi.
   Solo dopo esito positivo consolidare la revisione per produzione.

## Software
Pacchetto nativo OpenWrt con daemon Python procd e pagina LuCI
(Servizi > FanR4): vedi software/ISTRUZIONI.md e
production/software_tests.txt. I test automatizzati sono simulati,
non sostituiscono il collaudo con hardware reale.
