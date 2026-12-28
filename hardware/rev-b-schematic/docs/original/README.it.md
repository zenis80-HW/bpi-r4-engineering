# FanR4 Rev B — schema elettrico preliminare
Questo archivio contiene la revisione dello schema elettrico della scheda di espansione con innesto diretto CON2. **Non è un rilascio per la produzione PCB.** Il contorno e il routing dovranno essere definiti sulla foto e sulle misure del contenitore: sono disponibili 3 mm tra pettine e chassis, quindi i connettori a 90° dovranno guardare verso un'area libera (non verso lo chassis) e il PCB non deve coprire il dissipatore.

## Collegamenti
- J7: presa femmina 2×13, passo 2,54 mm sul lato inferiore. Pin 1 e 17 = 3,3 V BPI; pin 3 SDA GPIO18, pin 5 SCL GPIO17; pin 6, 9, 14, 20, 25 GND. Pin 2 e 4 (5 V) non collegati.
- J4/J5/J6: pin 1 = 3,3 V BPI, pin 2 SDA, pin 3 SCL, pin 4 GND. Un solo bus I2C. I connettori non sono polarizzati: verificare disposizione dei fili del display e dei moduli.
- J8: 1=3,3 V, 2=MOSI (CON2-19/GPIO30), 3=MISO (CON2-21/GPIO29), 4=SCLK (CON2-23/GPIO31), 5=CS0 (CON2-24/GPIO28), 6=GND.
- J9: 1=3,3 V, 2=GPIO62 (CON2-7), 3=GPIO81 (CON2-11), 4=GPIO80 (CON2-13), 5=GPIO50 (CON2-15), 6=GPIO53 (CON2-22), 7=GPIO52 (CON2-26), 8=GND. GPIO non bufferizzati: solo 3,3 V, nessun carico di potenza; verificare pinmux e conflitti con PWM/UART/PCM/SPI.
- J2/J3: 1=GND, 2=12 V sotto PTC, 3=TACH OC, 4=PWM OD. Header generici orizzontali 2,54 mm; usare adattatore polarizzato se necessario.
- J1: ingresso separato 12 V DC/GND, da derivazione protetta del connettore DC-IN del BPI-R4. Non collegare 12 V ai pin GPIO. Verificare che l'ingresso BPI sia effettivamente a 12 V (non 19/20 V) e che alimentatore, connettori e cablaggio sopportino carico totale e spunti. Fusibile sul ramo 12 V a monte della scheda; dimensionare in base alle ventole/cablaggio.

## Indirizzi I2C consigliati
OLED 0x3C (verificato in precedenza), EMC2302-1 0x2E, due TMP117 con ADD0 rispettivamente a GND (0x48) e V+ (0x49). Usare moduli con indirizzo selezionabile e livelli a 3,3 V. I pull-up R1/R2 sono opzionali, da montare dopo aver verificato i pull-up già presenti su BPI e moduli e i tempi di salita del bus.

## Stato
Schema ERC = 0 errori e 0 avvisi in KiCad 10.0.8. Verifica fisica e DRC del PCB finale non eseguite. La geometria preliminare studiata prima di ricevere il vincolo di spazio non viene inclusa per evitare una produzione errata. Il progetto precedente Rev A rimane invariato. La distinta BOM e i Gerber Rev B verranno generati dopo aver definito il contorno, le posizioni dei connettori e completato il routing/DRC.

Riferimenti: documentazione BPI-R4 Getting Started (CON2), Microchip EMC2302 DS20006532, Texas Instruments TMP117 SNOSD82, TPS7B69-Q1.
