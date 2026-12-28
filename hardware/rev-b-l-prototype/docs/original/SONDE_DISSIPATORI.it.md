# Due sonde di temperatura a contatto con i dissipatori

Le due misure richieste sono temperature superficiali dei dissipatori, non temperature dell'aria interna. La CPU del BPI-R4 fornisce inoltre la propria temperatura tramite OpenWrt, distinta dalle temperature misurate sui dissipatori.

## Moduli esterni
- J5 TEMP1: modulo TMP117 3,3 V, indirizzo 0x48 (ADD0 a GND), montato sul dissipatore 1.
- J6 TEMP2: modulo TMP117 3,3 V, indirizzo 0x49 (ADD0 a V+), montato sul dissipatore 2.
- J4 OLED: 0x3c.
- Entrambi i cavi sensore: pin 1 3V3, 2 SDA, 3 SCL, 4 GND. Un unico bus I2C, non tre bus. Non collegare direttamente PT100, NTC o sonde DS18B20: protocolli diversi.
- Preferire un modulo piccolo e sottile con superficie termicamente accoppiata sotto il chip, preferibilmente con piano/area di rame inferiore vicino al sensore. Scegliere moduli con indirizzo impostabile e verificare la tensione e i pin.
- Collegare con cavi corti con GND comune; iniziare a 100 kHz e verificare segnali, pull-up e capacità del cablaggio.

## Montaggio
1. Spegnere l'intero sistema. Scegliere una zona piana alla base del dissipatore, vicino alla sorgente termica, compatibile con le alette, non sopra le parti in movimento e non tra dissipatore e processore.
2. Pulire e asciugare la superficie. Posare un pad sottile termicamente conduttivo e **elettricamente isolante**, adeguato alla temperatura prevista, tra il modulo (sotto il sensore) e il dissipatore metallico; verificare isolamento di tutti i pad e contatti. Non appoggiare rame esposto, saldature o piste sull'alluminio.
3. Fissare con un piccolo supporto o nastro resistente al calore, senza deformare il PCB o esercitare pressione sul chip. Non usare adesivo termico elettricamente conduttivo. Non compromettere la ventilazione.
4. Schermare localmente il sensore dall'aria in movimento con una piccola copertura termicamente isolante e resistente al calore, solo se la copertura non ostruisce il dissipatore, e lasciare libero il cavo.
5. Fermare il cavo al telaio con scarico di trazione, lontano dalle ventole. Controllare isolamento, comportamento termico e posizione con il dissipatore montato.

Il TMP117 misura la temperatura del proprio die: il buon contatto termico fa sì che segua la temperatura della superficie. Non è automaticamente equivalente alla temperatura del chip o a quella di tutta la base; confronto a regime con un termometro di riferimento e collaudo in transitorio sono necessari. La posizione e lo spessore dell'interfaccia determinano ritardo/errore, specialmente sotto ventilazione. 

## Controllo
- FAN1 segue TEMP1 (dissipatore 1); FAN2 segue TEMP2 (dissipatore 2). Nessuna scelta di posizione specifica dei due dissipatori è presunta.
- CPU monitorata separatamente, come emergenza generale. Se un sensore configurato manca, la CPU non è disponibile o una delle temperature raggiunge la soglia di emergenza, software richiede il 100% a entrambe.
- Esempio iniziale non calibrato, soglie modificabili su /etc/fanr4.json: FAN1 35 °C→35%, 45→45%, 55→65%, 65→85%, 75→100%; FAN2 35→30%, 45→40%, 55→60%, 65→80%, 75→100%. Non considerare tali soglie limiti di sicurezza dei dispositivi.
- Verificare su hardware col termometro di riferimento; non usare un prototipo in esercizio non presidiato prima di validare la risposta termica, le soglie e il fail-safe.

Riferimenti Texas Instruments: datasheet TMP117, sez. 10 (layout per misura di superficie); application note SNOA986A, cap. 3: 
https://www.ti.com/lit/ds/symlink/tmp117.pdf
https://www.ti.com/lit/an/snoa986a/snoa986a.pdf
