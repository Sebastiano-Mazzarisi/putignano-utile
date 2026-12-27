# Manuale d'uso — Controllo-Putignano.py (controllo completo di Putignano Utile)

**Cartella:** `C:\Dropbox\Prog\Servizi`
**Ultima modifica:** 27/12/2026 (aggiunte le prove di Giulia, gruppo E)

## A cosa serve
Fa un **controllo completo e automatico** di Putignano Utile e ne salva gli esiti. Rilanciato dopo una
correzione, li confronta con il controllo precedente e mostra le **regressioni**, cioè le cose che prima
andavano e ora no, e i **miglioramenti**.

Non scrive nulla sul database e non conta nelle statistiche: l'app viene aperta in modalità test (`?test`).
Non invia suggerimenti, non salva contatti né parcheggi.

## Come si usa
Doppio clic su **`.Controllo-Putignano.bat`** (il punto davanti al nome lo tiene in cima alla cartella).
La prima volta installa da solo Playwright, il pacchetto che comanda Chrome. Alla fine si apre il rapporto nel browser.

- **Controllo rapido** (doppio clic, senza parametri): **circa 3 minuti**. File e dati locali, l'app come telefono
  (ogni servizio aperto una volta), la ricerca e le prove di Giulia. Salta PDF, PC, frecce, link diretti, treni, voli, immagini per
  Facebook, copertura di Utile-db e sito online. Da usare dopo le piccole modifiche, prima di `.Pubblica.bat`.
  Si confronta solo con il rapido precedente (file `Controlli\rapido_*.json`).
- **Controllo completo**: da una finestra di comando `.Controllo-Putignano.bat completo` (circa **11 minuti**).
  Da usare dopo cambiamenti grossi o prima di cancellare i file di prova.

| Comando | Effetto |
|---|---|
| `python Controllo-Putignano.py --rapido` | controllo rapido (è quello del doppio clic sul .bat) |
| `python Controllo-Putignano.py` | controllo completo della copia del PC |
| `python Controllo-Putignano.py --online` | prova il sito pubblicato invece della copia del PC |
| `python Controllo-Putignano.py --veloce` | senza i PDF dei servizi (circa la metà del tempo) |
| `python Controllo-Putignano.py --solo-file` | solo file, dati, contatori e sito online, senza browser (pochi secondi) |
| `python Controllo-Putignano.py --solo-file --dopo-pubblica` | come lo lancia `.Pubblica.bat`: aspetta che il sito online si aggiorni e non apre il rapporto |
| `python Controllo-Putignano.py --registro FILE` | scrive tutti i messaggi in FILE invece che nella finestra (si usa nei lanci senza finestra) |

**In automatico a ogni pubblicazione:** `.Pubblica.bat` (passo 7/7) lancia il controllo senza browser
(`--solo-file --dopo-pubblica`) **in sottofondo e senza finestra** (tramite `Nascosto.vbs`), così la finestra della pubblicazione si chiude subito. Il controllo
aspetta che GitHub metta online il sito (di solito 1-5 minuti): se trova errori apre da solo il rapporto
(`Controlli\ultimo.html`), altrimenti non disturba. Il suo registro è `Controlli\controllo-dopo-pubblica.txt`.

## Cosa controlla
**A. File della cartella Servizi**
- A1: tutti i file JSON si leggono senza errori.
- A2: tutti i programmi Python (anche quello della Guida TV) sono senza errori di scrittura.
- A3: ogni programma Python ha il suo `Manuale-*.md`.
- A4: i file citati dalla pagina, dal service worker e dal manifest esistono davvero.
- A5: la chiave `treni-firma.txt`, le copie di sicurezza e i controlli sono esclusi da GitHub (`.gitignore`).
- A6: il service worker ha la sua versione della cache.
- A7: le immagini per Facebook (`Facebook\immagini`) sono allineate ai servizi: ogni servizio del sito ha la sua scheda
  (errore se manca), nessuna immagine è da creare o da aggiornare, nessuna ha un nome o un numero superato (avvisi).

- A8: la chat della ricerca legge **tutti** i file dati (`.json`) usati dalla pagina: se un servizio nuovo ne usa uno non
  ancora elencato in `FONTI` (in `index.html`), compare un avviso con il nome del file da aggiungere.

- A9: **copertura della chat**. `Crea-Utile-db.py` raccoglie tutto il testo di ogni servizio in `Utile-db.txt` e misura
  quante di quelle parole la chat della ricerca sa trovare (`Utile-db-copertura.txt`, leggibile, e `.json`). Il controllo
  lo rilancia se il resoconto manca o ha più di 6 ore e segnala i servizi sotto il 90%, con le prime parole mancanti.
  Gli strumenti (Parcheggio, Esatto!, Contatti, Suggerimenti, Impostazioni, Statistiche) non contano.

**B. Freschezza dei dati**
- B1: `dati.json` (carburanti, farmacie, notizie, palestra) è aggiornato e le fonti si sono scaricate senza
  errori.
- B2: necrologi (`decessi.json`) e Guida TV (`tv.json`) sono aggiornati nelle ultime 26 ore.
- B3: il ponte dei treni e dei voli sul PC è acceso (ultimo segnale da meno di 10 minuti) e i rami di
  Firebase non sono vuoti. Viene contata anche la percentuale di fermate con la posizione per la cartina.
  B3d: ci sono le **fermate e gli orari di tutti i treni di Putignano** che usa la chat della ricerca (almeno 10 treni,
  aggiornati nelle ultime 3 ore).

- B4: **contatori e statistiche**:
  - B4a: il contatore dei visitatori (totale) è uguale ai dispositivi registrati;
  - B4b: ci sono visitatori registrati oggi o ieri, quindi il contatore sta contando;
  - B4c: l'ultima sessione dei tempi di permanenza è di meno di 48 ore fa;
  - B4d: ogni servizio del sito ha la sua colonna nelle statistiche;
  - B4e: i tempi dei servizi rinominati (per esempio "Treni" diventato "Treni-Putignano") si sommano ai
    nomi nuovi in `Tempi.py`, `Leggi.html` e nel servizio Statistiche, e le tre tabelle dei nomi vecchi
    (`RINOMINATI`) sono uguali. Quando si rinomina un servizio, il nome vecchio va aggiunto in tutte e tre.

**C. Sito online**
- C1: il sito risponde ed è uguale alla copia del PC. Se non lo è, ci sono modifiche non ancora pubblicate.
- C1c: GitHub Pages ha pubblicato davvero l'ultima versione: `pubblicato.txt` (data e ora scritte da `.Pubblica.bat`)
  deve essere uguale online e sul PC. Ogni tanto GitHub Pages pubblica la versione precedente: subito dopo una
  pubblicazione il controllo aspetta fino a 4 minuti e, se il sito è ancora vecchio, **ripubblica da solo** (un invio
  vuoto a GitHub) e riaspetta.
- C2: i file riservati **non** sono scaricabili dal sito (chiave dei treni, registri, copie di sicurezza).

**D. L'app vera, in Chrome senza finestra, come telefono (390×844) e come PC (1366×900)**
- D1: la prima videata si carica senza errori JavaScript e senza file mancanti.
- D2: ci sono tutti i servizi e i riquadri delle 5 aree.
- D2c: la **ricerca letterale** (per tutti: si apre con la lente in testata o nella barra di ogni videata) trova i servizi giusti:
  "farmacia" → Farmacie, "defibrillatore" → Defibrillatori, "carabinieri" → Emergenze. Controlla anche che
  parta solo dal terzo carattere ("mi" non dà risultati) e che non corregga gli errori ("mlano" non dà risultati).
  Regole della ricerca: tutte le parole scritte devono comparire nel servizio; una parola con il "-" davanti
  esclude i servizi che la contengono (es. "bari -lecce"); tra virgolette la sequenza esatta ("via roma");
  @(noci turi) vuol dire almeno una delle parole tra parentesi. Un servizio compare solo se la parola si vede nella
  sua videata (per treni e voli anche tra le fermate di ogni corsa); i menu delle rosticcerie (immagini) non si cercano.
- D2h: prova le regole: "via roma" trova qualcosa e "roma via" no; @(noci turi) dà gli stessi servizi di
  "noci" più quelli di "turi"; @(noci turi) -castellana non contiene servizi con "castellana".
- D2g: per alcune ricerche ("putignano", "via", "farmacia", "ospedale", "dicembre") apre ogni servizio trovato e
  controlla che il **numero sul pulsante sia uguale alle parole evidenziate** in giallo. Per i treni il numero è quello dei **treni**
  (righe gialle del tabellone) che contengono la parola nella riga o tra le fermate ("Segui il treno"). Non si confrontano i pulsanti
  "dal vivo" (aeroporto e parcheggio: la videata si riempie solo all'apertura).
- D2e: gli **archivi** dei servizi sono disponibili alla ricerca (oltre 300 schede).
- D2t: la **pagina per la TV di casa** (`?tv=1`) ha i suoi 10 riquadri, tutti con i dati e senza testo tagliato.
- D2f: **copertura dei dati ricercabili**: per ogni servizio si contano le schede (dati, menu delle
  rosticcerie, fermate dei treni, voli, calendario della raccolta, previsioni del meteo…) e le voci della pagina.
  Un servizio con zero informazioni compare nell'avviso (esclusi gli strumenti: Parcheggio, Esatto!, Contatti,
  Suggerimenti, Impostazioni, Statistiche). Aeroporto e treni risultano a zero se in quel momento i loro server
  non rispondono.
- D3: per **ogni servizio** controlla:
  - errori JavaScript;
  - testi sospetti nella videata (`NaN`, `undefined`, `Invalid Date`, …);
  - immagini rotte;
  - tabelle con colonne sbagliate;
  - videata vuota;
  - contenuto che esce dallo schermo;
  - messaggi tipo "non riesco a leggere…".
- D4: per ogni servizio crea il **PDF** della videata e controlla che si apra entro 60 secondi, che
  l'anteprima si veda e che **niente esca dal foglio** (dal 27/12/2026). Sul PC prova anche i volantini della prima videata.
- D5: in ogni area, con la freccia › si passa per tutti i suoi servizi.
- D6: i link diretti (`?m=farmacie`, `?m=meteo`) aprono il servizio giusto.
- D7: Treni-Putignano e Treni-Bari: dal primo treno si apre "Segui il treno" con fermate, cartina e PDF, e
  ESC lo chiude.
- D8: Aeroporto: si apre il dettaglio del primo volo, con il PDF, e ESC lo chiude. Se il tabellone resta vuoto, il controllo preme una volta "Aggiorna" e aspetta ancora; se il sito di Aeroporti di Puglia continua a non rispondere è solo un avviso (problema esterno), se il tabellone resta "Nessun volo da mostrare" è un errore.

**E. Giulia, l'assistente vocale** (G1-G7, dal 27/12/2026)
Le prove sono quelle di `Prove-Giulia.py`: giro di tutti i servizi, microfono, comandi, 166 risposte confrontate con
quelle approvate, numeri e velocità della voce, chi parla sopra. Vedi `Manuale-Prove-Giulia.md`. Si saltano con `--online` e `--solo-file`.

I servizi che dipendono da siti esterni lenti (Rosticcerie, Meteo, Notizie, Guida TV) danno un avviso
invece di un errore quando quel sito non risponde.

## Esiti e rapporto
Ogni controllo ha uno di tre esiti: **OK**, **AVVISO** (da guardare) o **ERRORE** (da correggere).

I risultati vanno nella cartella **`Controlli`**, che non va su GitHub:
- `controllo_AAAA-MM-GG_HHMM.json`: tutti gli esiti, servono per il confronto;
- `controllo_AAAA-MM-GG_HHMM.html`: il rapporto da leggere, con gli errori in cima;
- `ultimo.html`: copia dell'ultimo rapporto.

In cima al rapporto c'è il confronto con il controllo precedente:
- **Regressioni**: controlli che sono peggiorati (OK → AVVISO/ERRORE, AVVISO → ERRORE);
- **Migliorati**: controlli che sono passati a un esito migliore.

## Requisiti
- Python 3 e il pacchetto `playwright` (il .bat lo installa se manca).
- Google Chrome installato. Se manca, si usa il Chromium di Playwright: `python -m playwright install chromium`.
- Per C e B3 serve la connessione a Internet.
