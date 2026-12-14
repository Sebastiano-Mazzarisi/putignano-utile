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
- `mipiace/<servizio>/<codice>`: data e ora in cui quel dispositivo ha messo il cuore al servizio (la voce sparisce se il cuore viene tolto);
- `mipiace_nomi/<servizio>`: nome del servizio come appare nel sito.

## Creare Tempi.csv e Tempi.html
Il modo più semplice: **doppio clic su `Tempi.bat`**. Scarica i dati, crea `Tempi.csv` e `Tempi.html` e apre la tabella nel browser.

In alternativa, dal prompt:

```
cd C:\Dropbox\Prog\Servizi
python Tempi.py
```

Crea (o riscrive) `Tempi.csv` nella stessa cartella, una riga per sessione, dalla più vecchia alla più recente:

`Data;Ora;Inizio;Emergenze;Farmacie;...;Notizie;Impostazioni;Codice;Dispositivo;Provenienza`

- **Data, Ora**: inizio della sessione (ora italiana);
- **colonne delle videate**: secondi passati su ciascuna;
- **Codice**: codice univoco che Putignano Utile assegna al dispositivo;
- **Dispositivo**: Windows, iOS (iPhone), iPad, Android, Mac, Altro;
- **Provenienza**: da dove è arrivato l'utente (vuota per le sessioni più vecchie).

## Tempi.html
**Legge i dati dal vivo dal database** ogni volta che la apri e poi ogni minuto finché resta aperta (c'è anche il pulsante "Aggiorna adesso"). Non serve rigenerarla: basta riaprirla. Se il database non risponde, mostra la copia dei dati presa dall'ultimo `Tempi.csv` e lo segnala in rosso.

Tre tabelle affiancate (vanno a capo da sole se la finestra è stretta), tutte con le colonne **Tempi** e **Sessioni** e la riga **Totale** in fondo:
1. **Videate** (Inizio, Emergenze, …, Impostazioni): Tempi = tempo totale passato su quella videata; Sessioni = quante sessioni (un utente che entra ed esce) l'hanno toccata almeno una volta. Nel Totale: numero di sessioni.
2. **Per tipo di dispositivo** (Windows, iOS, Android, Mac, iPad, Altro): tempo totale e numero di sessioni fatte con quel tipo di dispositivo.
3. **Per provenienza**: da dove è arrivato l'utente (vedi sotto).
4. **Mi piace**: un rigo per ogni servizio e la colonna **Cuori** = quanti dispositivi hanno il cuore rosso su quel servizio. All'apertura è ordinata dal servizio con più cuori; clic su "Cuori" per invertire (crescente/decrescente), clic su "Servizio" per l'ordine del sito. I cuori del codice escluso (il tuo dispositivo di prova) non sono contati.

In alto: numero di sessioni, dispositivi diversi, tempo totale. Clic su un'intestazione per ordinare, di nuovo per invertire; clic sulla prima colonna per tornare all'ordine iniziale. L'ordinamento scelto resta anche dopo l'aggiornamento automatico.

### Provenienza
Il sito la rileva all'apertura:
- **QR Code**: il QR code stampato (contiene `?provenienza=QRCode`);
- **PDF**: logo o QR toccati dentro il PDF riepilogativo;
- **WhatsApp**: link inviato con il pulsante WhatsApp di Condividi;
- **Condivisione**: link inviato con il pulsante Condividi del telefono o copiato;
- **Facebook**, **Instagram**: link aperto da quei siti/app;
- **Motori di ricerca** (Google, Bing…), **Altro sito**;
- **App (Home)**: app aperta dall'icona sulla schermata Home;
- **Diretto**: indirizzo scritto a mano, preferiti, o nessuna informazione;
- **Non rilevata**: sessioni registrate prima che il sito annotasse la provenienza.

Solo la prima sessione eredita la provenienza del link; se l'utente rientra dopo più di 30 minuti, la nuova sessione vale "App (Home)" o "Diretto". Il sito annota anche la prima provenienza di ogni dispositivo (voce `provenienze` del database). Per aggiungere un canale basta usare un link con `?provenienza=NomeCanale` (ad esempio in un volantino o in un post).

**Dispositivi esclusi**: le sessioni dei codici elencati in `CODICI_ESCLUSI`, all'inizio di `Tempi.py`, non entrano nella tabella (oggi `e4c0e612`). Basta l'inizio del codice. Restano comunque in `Tempi.csv`. Per escluderne altri aggiungili all'elenco, ad esempio `CODICI_ESCLUSI = ["e4c0e612", "86da3c4c"]`.

**Dispositivi del gestore**: sono esclusi in automatico anche tutti i dispositivi abilitati come gestore (il PC e l'iPhone di Nino, abilitati con `?gestore=nino` o con i 7 tocchi su "by Mazzarisi"). Le loro sessioni nel database hanno il segno `gestore`; la prima volta che un dispositivo del gestore apre il sito, vengono segnate anche le sue sessioni registrate prima. Lo stesso criterio vale per il servizio **Statistiche** del sito.

Opzioni di Tempi.py:
- `--solo-html`: rifà `Tempi.html` (con la copia di riserva presa dal `Tempi.csv` già presente), senza scaricare;
- `--out percorso\file.csv`: crea il file in un'altra posizione;
- `--sep ,`: usa la virgola come separatore (predefinito `;`, adatto a Excel in italiano).

Se un servizio viene aggiunto al sito, la sua colonna compare da sola. Le videate che si trovano nei dati vecchi ma non più nel sito vanno in fondo.

## Requisiti
Python 3, nessuna libreria aggiuntiva. Serve la connessione a Internet. `Tempi.csv` e `Tempi.html` restano solo sul PC (sono esclusi dalla pubblicazione).

## Leggi.html (statistiche dal sito)
`Tempi.py` crea anche **Leggi.html** nella cartella del sito: è la stessa pagina di Tempi.html, ma senza la copia dei dati di Tempi.csv, così online non finiscono i codici dei dispositivi. Viene pubblicata con `.Pubblica.bat`.

Sul PC di Nino, nella videata principale di Putignano Utile, **toccando la data e i contatori in alto (n-g-tot) si apre Leggi.html** in una nuova scheda, con le tre tabelle dal vivo. Il PC è riconosciuto dal segno "gestore": per attivarlo su un altro browser basta aprire una volta il sito con `?gestore=nino` in fondo all'indirizzo.

Leggi.html è raggiungibile da chiunque conosca l'indirizzo e chiede ai motori di ricerca di non indicizzarla; mostra solo totali (nessun codice).

### Tabella iniziale (Tempi.html e Leggi.html)
In cima alla pagina, prima di tutte le altre, c'è una tabella di riepilogo:

| | Dispositivi | Sessioni | Tempo |
|---|---|---|---|
| **Oggi** | dispositivi diversi | visite | tempo totale |
| **Da inizio mese** | … | … | … |
| **Da sempre** | … | … | … |

I giorni seguono l'ora italiana. Come nelle altre tabelle, sono esclusi i dispositivi dell'elenco `CODICI_ESCLUSI`.

## Mi piace (cuore dei servizi)
> **Per ora i "Mi piace" sono nascosti**: nel sito il cuore non compare (`MI_PIACE_ATTIVI = false` in index.html) e la tabella Mi piace non si vede (`MOSTRA_MI_PIACE = false` in Tempi.py). Per riattivarli basta rimettere `true` in tutti e due i punti. I cuori già dati restano nel database.

Nella prima videata, in alto a destra di ogni riquadro di servizio, c'è un **piccolo cuore** (senza cerchio):
- **bianco (vuoto)**: l'utente non ha mai messo "Mi piace" a quel servizio;
- **rosso**: l'utente l'ha cliccato. Un nuovo clic lo toglie e torna bianco.

Il clic sul cuore non apre il servizio. La scelta è ricordata sul dispositivo e salvata nel database (un cuore per dispositivo e per servizio). Se il clic avviene senza connessione, viene inviato di nuovo alla successiva apertura del sito. I conteggi si vedono nella tabella **Mi piace** di Tempi.html e Leggi.html.
