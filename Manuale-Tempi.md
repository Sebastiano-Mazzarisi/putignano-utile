# Manuale d'uso — Tempi di permanenza (Putignano Utile)

## Cosa fa
Il sito misura, per ogni dispositivo, quanto tempo l'utente resta su ciascuna videata:

- **Inizio**: la videata principale, compreso il tempo passato su PDF, QRCode, Condividi e sugli altri pulsanti della videata principale;
- **un cronometro per ogni servizio** (Emergenze, Farmacie, …, Notizie, Impostazioni).

Quando l'utente apre un servizio, il cronometro di "Inizio" si ferma e parte quello del servizio. Quando torna alla videata principale riparte "Inizio", e così via. Il tempo conta solo quando il sito è davvero visibile sullo schermo: se il telefono si blocca o l'utente passa a un'altra app, i cronometri si fermano.

## Sessioni e visite
- Una **sessione** inizia quando il sito viene aperto.
- Se l'utente esce e torna **entro 30 minuti**, la sessione continua; dopo 30 minuti ne inizia una nuova.
- Una sessione viene registrata, e conta come **visita**, solo se l'utente è rimasto **almeno 5 secondi** su una videata.
- Il contatore totale delle visite è nel database alla voce `sessioni`. Ogni dispositivo tiene anche il proprio numero progressivo di sessione.

## Quando vengono salvati i dati
Ogni 15 secondi mentre il sito è aperto e ogni volta che l'utente esce (chiude, cambia app, blocca il telefono). Così, anche se il telefono chiude il sito di colpo, si perdono al massimo pochi secondi.

## Dove sono i dati
Database Firebase `imt-menu`, ramo `putignano-utile`:
- `tempi/<sessione>`: data, ora, codice, dispositivo, numero di sessione del dispositivo, durate in secondi per videata;
- `tempi_colonne`: l'elenco delle videate nell'ordine del sito;
- `sessioni`: numero totale delle visite.

## Creare Tempi.csv e Tempi.html
Il modo più semplice: **doppio clic su `Tempi.bat`**. Scarica i dati, crea `Tempi.csv` e `Tempi.html` e apre la tabella nel browser.

In alternativa, dal prompt:

```
cd C:\Dropbox\Prog\Servizi
python Tempi.py
```

Crea (o riscrive) `Tempi.csv` nella stessa cartella, una riga per sessione, dalla più vecchia alla più recente:

`Data;Ora;Inizio;Emergenze;Farmacie;...;Notizie;Impostazioni;Codice;Dispositivo`

- **Data, Ora**: inizio della sessione (ora italiana);
- **colonne delle videate**: secondi passati su ciascuna;
- **Codice**: codice univoco che Putignano Utile assegna al dispositivo;
- **Dispositivo**: Windows, iOS (iPhone), iPad, Android, Mac, Altro.

## Tempi.html
Tabella con una riga per sessione e le stesse colonne del CSV, più la colonna **Totale** (tempo complessivo della sessione).
- Clic su un'intestazione: ordina per quella colonna; un secondo clic inverte l'ordine (▲ crescente, ▼ decrescente). All'apertura le sessioni più recenti sono in alto.
- I tempi sono mostrati come minuti:secondi (ore:minuti:secondi oltre l'ora); cella vuota = 0. L'ordinamento usa i secondi.
- In fondo: totali e media per sessione di ogni videata. In alto: numero di sessioni, dispositivi diversi, tempo totale e sessioni per tipo di dispositivo.
- Il codice è abbreviato ai primi 8 caratteri: passa il mouse sopra per vederlo intero.

Opzioni di Tempi.py:
- `--solo-html`: rifà `Tempi.html` dal `Tempi.csv` già presente, senza scaricare;
- `--out percorso\file.csv`: crea il file in un'altra posizione;
- `--sep ,`: usa la virgola come separatore (predefinito `;`, adatto a Excel in italiano).

Se un servizio viene aggiunto al sito, la sua colonna compare da sola. Le videate che si trovano nei dati vecchi ma non più nel sito vanno in fondo.

## Requisiti
Python 3, nessuna libreria aggiuntiva. Serve la connessione a Internet. `Tempi.csv` e `Tempi.html` restano solo sul PC (sono esclusi dalla pubblicazione).
