# Sonde a contatto per dissipatori

2 × Vishay NTCAFLEX05103GL, sensore NTC flessibile da superficie,
10 kΩ a 25 °C, tolleranza R25 ±2%, B25/85 3435 K.
Riferimento produttore: https://www.vishay.com/docs/29132/ntcaflex05.pdf
ADC: TI ADS1115IDGSR, https://www.ti.com/lit/ds/symlink/ads1115.pdf

La Rev C integra l'ADC 16 bit sul bus I²C; J6 e J10 ricevono direttamente
le due sonde passive (non è richiesta alimentazione sulla sonda).
Ogni NTC è collegata fra ingresso NTCx e GND; il partitore sulla PCB
usa 10 kΩ 0,1%, filtro per ingresso ADC con 1 kΩ e 100 nF. Il terzo
canale ADC misura il 3V3 per compensare variazioni di tensione, il quarto
è a massa. Indirizzo 0x48.

- J6 = sonda 1, consigliata sul dissipatore principale CPU.
- J10 = sonda 2, sul secondo dissipatore da monitorare (ad esempio Wi-Fi).
- Montare la zona sensibile piatta contro il metallo, su superficie pulita,
  con fissaggio termico sottile e isolante compatibile con il produttore.
  Evitare che colla o nastro molto spesso creino isolamento termico.
- Non mettere il sensore tra SoC e dissipatore: potrebbe compromettere
  il contatto termico. Non attraversare le pale della ventola né
  ostruire la ventilazione.
- Realizzare i cavetti su misura con contatti JST PH 2 pin e opportuno
  scarico di trazione. Seguire le istruzioni di collegamento dei terminali
  del sensore flessibile, senza scaldarlo o piegarlo oltre i suoi limiti.
  Isolare elettricamente ogni contatto dal dissipatore metallico.
- Cavi corti, preferibilmente coppia ritorta, lontani dai cavi ventole
  e da sorgenti di disturbi. Controllare le letture con ventole a varie velocità.

Conversione di prima approssimazione:
Rntc = 10000 × Vntc / (Vrail − Vntc)
T(°C) = 1 / (1/298.15 + ln(Rntc/10000)/3435) − 273.15
La risoluzione ADC non è l'accuratezza del sistema. Confrontare con una
sonda di riferimento alla temperatura di lavoro, impostare gli offset
in LuCI e verificare almeno un altro punto. Per maggiore accuratezza
usare la tabella R/T del produttore; non assimilare la temperatura
del dissipatore alla temperatura interna del chip.
