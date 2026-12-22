# Manuale d'uso — Aggiorna_Decessi.py

## A cosa serve
Raccoglie in automatico i **decessi a Putignano degli ultimi 30 giorni** per il futuro servizio di **Putignano Utile**.
Per ogni persona ricava: nome, data del decesso, età, familiari (dal manifesto), agenzia, link alla fonte e immagine del manifesto.

## Da dove prende i dati
| Fonte | Cosa copre | Come la legge |
|---|---|---|
| **Funer24 – pagina di Putignano** (`app.funer24.com/necrologi/putignano/`) | tutte le agenzie che pubblicano su Funer24: soprattutto **Denovellis**, ma anche altre (es. Mancini, Intini) | scorre le pagine dell'elenco (8 annunci per pagina) finché arriva a 30 giorni fa; da ogni necrologio prende data di morte, agenzia ("Servizio offerto da"), età (dalla data di nascita) e il manifesto |
| **Facebook – Onoranze Funebri F.lli Pinto** | annunci Pinto | legge i post della pagina; il testo del post dice già "Necrologio di …" |
| **Facebook – La Flora di Fanigliuolo** | annunci La Flora | i post sono solo l'immagine del manifesto: lo script la scarica a piena risoluzione e la legge con l'OCR; il **nome** è riconosciuto come la scritta più grande del manifesto |
| **Facebook – Agenzia Funebre Giuseppe** | annunci Agenzia Giuseppe | come sopra |
| **Monopoli Times – Necrologi, categoria Putignano** (`www.monopolitimes.com`) | annunci pubblicati sul giornale (es. Agenzia Funebre Mancini) | legge gli articoli con l'interfaccia pubblica di WordPress: testo completo (età, familiari, data), **agenzia** = autore dell'articolo (se l'autore è la redazione resta "Monopoli Times"), **foto** = immagine dell'articolo. Tiene solo i titoli che iniziano con "Necrologio" (niente trigesimi o anniversari). Altri giornali WordPress si aggiungono con una riga nell'elenco `WP_SITI` in cima allo script |
| **Ricordi di Vita – Necrologi Putignano** (`ricordidivita.it/bari-e-provincia/putignano/necrologi`) | annunci delle agenzie aderenti al portale | apre solo i necrologi della sezione di Putignano (la pagina mostra anche annunci di altri comuni), al massimo 25; **data del decesso** = la più recente scritta nella scheda (anche con il mese abbreviato, es. "2 dic. 2026"); **agenzia** = quella di Putignano citata nella scheda (chiavi di `agenzie-funebri.json`), altrimenti "Ricordi di Vita". Scarta anniversari e trigesimi |
| **VIVIX – Defunti a Putignano** (`vivix.it/defunti-putignano`) | bacheca alimentata da agenzie e familiari | apre le schede `vivix.it/d-NUMERO`; tiene solo quelle in cui "Putignano" è il luogo e la data cade nel periodo. Altri portali si aggiungono con una riga nell'elenco `PORTALI` in cima allo script |
| **Google News** | necrologi online | tiene solo i risultati in cui "Putignano" è il **luogo** e non il cognome. Come fonte indica il nome del giornale. Se Google risponde con la sua pagina dei cookie invece dell'articolo, lo script tiene il **link di Google News** (nel browser porta all'articolo) e non salva mai il link della pagina dei consensi |

Le pagine Facebook si leggono con un browser dedicato a questo script (Chrome o Edge tramite Playwright), con un **profilo proprio** in `%LOCALAPPDATA%\PutignanoUtile\profilo-facebook` (fuori da Dropbox), che conserva cookie ed eventuale accesso:
1. prima prova con il browser **invisibile**, scorrendo la pagina come con la rotella finché arrivano post nuovi;
2. se una pagina dà meno di 3 post, la rilegge con un browser **normale**, la cui finestra si apre **fuori dallo schermo** e si chiude da sola;
3. se anche così i post restano pochi, la pagina di controllo lo segnala in rosso e suggerisce l'accesso a Facebook (vedi sotto).

### Accesso a Facebook (facoltativo, una volta sola)
Senza accesso Facebook mostra pochi post. Con l'accesso li mostra tutti:
```
python Aggiorna_Decessi.py --login
```
Si apre una finestra di Chrome: accedi a Facebook, torna nella finestra comandi e premi INVIO. L'accesso resta salvato nel profilo dedicato, quindi i giri successivi leggono le pagine come un utente collegato. Se un giorno Facebook chiede di nuovo l'accesso, si ripete il comando.

Vengono **scartati** in automatico anniversari, trigesimi, ringraziamenti e pubblicità, perché non sono nuovi decessi.
Su Funer24 vengono scartati anche gli **annunci di prova o incompleti**: data di nascita fittizia (anno prima del 1900, es. "01 Gennaio 0101") oppure età impossibile (es. "di 1925 anni"), **e** nessun manifesto. Se una voce del genere era già stata salvata in un giro precedente, viene tolta.
La pagina *Necrologi24 Putignano* non è usata: ripubblica solo annunci già presenti su Funer24.

**Per aggiungere un'altra agenzia** con pagina Facebook basta una riga in `FB_PAGES`, all'inizio dello script:
```python
("Nome agenzia", "https://www.facebook.com/<indirizzo della pagina>/"),
```

## File prodotti (nella cartella `C:\Dropbox\Prog\Servizi`)
| File | A cosa serve |
|---|---|
| `decessi.json` | dati per la web app |
| `decessi.js` | stessi dati come `window.DATI_DECESSI = {...}` |
| `Decessi.html` | **pagina di controllo**: per ogni voce mostra il manifesto accanto ai dati letti; bordo giallo per le voci incomplete (età / familiari / manifesto mancanti); in alto quante voci per fonte e, in rosso, le fonti non lette (anche una pagina Facebook che non ha restituito post) |
| `decessi-correzioni.json` | *facoltativo*: correzioni manuali, vedi sotto |

La cache dell'OCR (testo e nome già letti dai manifesti) sta in `C:\Temp\Putignano-Utile\cache_decessi`, **fuori da Dropbox**.

## Come si usa
```
cd C:\Dropbox\Prog\Servizi
python Aggiorna_Decessi.py
```
Poi aprire `Decessi.html` per controllare.

Opzioni:
- `--senza-facebook` → salta Facebook (più veloce; utile per le prove).
- `--giorni 15` → periodo diverso dai 30 giorni.
- `--oggi 2026-12-03` → fa finta che oggi sia quella data (per le prove).
- `--login` → accesso a Facebook una volta sola nel browser dedicato.
- `--diagnosi` → per ogni pagina Facebook salva la schermata e i post letti in `C:\Temp\Putignano-Utile\diagnosi` (per capire cosa vede lo script).

**Conviene lanciarlo ogni giorno.** Facebook mostra solo i post più recenti (pochi senza accesso), ma le voci trovate restano salvate finché sono nei 30 giorni: lanciandolo tutti i giorni il periodo è coperto per intero.

## Foto dei defunti (cartella `foto-decessi`)
Quando è possibile, lo script salva un ritratto (lato massimo 600 pixel, costante `FOTO_LATO`) in `foto-decessi/`; il sito lo mostra accanto al nome e, toccandolo, lo ingrandisce (un altro tocco lo chiude). Se si cambia `FOTO_LATO`, le foto si rifanno da sole al giro successivo.
1. **Foto del profilo Funer24**: usata se è una foto vera; la sagoma grigia che Funer24 mette quando la foto manca viene riconosciuta e scartata (anche le vecchie foto in bianco e nero sono riconosciute come foto vere).
2. **Ritaglio dal manifesto**: altrimenti cerca nel manifesto il riquadro della foto, cioè un rettangolo pieno nella parte alta, su sfondo bianco. Ovali, croci, fiori e loghi vengono scartati; se ci sono più riquadri (es. foto e immagine sacra) vince quello in cui viene riconosciuto un volto.
   - **Foto con sfondo chiaro** (muro bianco, cielo): il riquadro "pieno" perde i pezzi chiari e non sembra più un rettangolo. Per questo lo script cerca il riquadro anche in un secondo modo: dal contorno della **cornice sottile** che racchiude la foto, che resta un rettangolo perfetto (la cornice viene poi tolta dal ritaglio). Se lo stesso riquadro viene trovato in tutti e due i modi conta una volta sola. (Dic 2026: risolto il caso di Giuseppe Mangini, F.lli Pinto.)
   - **Immagini sacre (Madonna, Cristo, santini)**: se nel manifesto ci sono due riquadri con un volto, vince quello **più a destra** (l'immagine sacra di solito sta a sinistra). In più lo script **impara** le immagini sacre e di repertorio: un riquadro già visto nel manifesto di un'altra persona (le agenzie riusano sempre le stesse) viene scartato da solo. L'archivio è `decessi-immagini-ricorrenti.json` (solo sul PC).
   - **Manifesto intero al posto della foto**: alcune fonti (es. Monopoli Times) danno come "immagine" il manifesto intero. Lo script lo riconosce (immagine larga, quasi tutta chiara) e cerca la foto dentro il manifesto. Le foto salvate in passato che sono manifesti interi vengono rifatte da sole al giro successivo.
3. Se non trova una foto sicura, **non mette nulla** (meglio nessuna foto che una sbagliata). I manifesti Denovellis, per esempio, di solito non hanno foto.

Le foto di chi esce dai 30 giorni vengono cancellate da sole. Una foto sbagliata si toglie con le correzioni: `"correggi": {"Nome Cognome": {"foto": ""}}`.
Serve la libreria OpenCV: `python -m pip install opencv-python` (senza, lo script funziona lo stesso ma senza foto, e la pagina di controllo lo segnala).

## Correzioni manuali (`decessi-correzioni.json`)
L'OCR può sbagliare una lettera, o un manifesto può essere preso per errore. Per correggere una volta per tutte, senza toccare lo script, si crea il file `decessi-correzioni.json` accanto allo script:
```json
{
  "escludi": ["Nome Cognome da togliere", "https://link-della-fonte-da-togliere"],
  "correggi": {
    "Michele Liddo": {"familiari": "la moglie Luisa, i figli Salvo con Ionia e Marica con Simone, ..."},
    "https://link-della-fonte": {"nome": "Nome Corretto", "eta": 84, "data_iso": "2026-11-20"}
  }
}
```
La voce si indica con il **nome** (come compare in Decessi.html) oppure con il **link** della fonte. Campi correggibili: `nome`, `eta`, `familiari`, `data_iso`, `foto`. Le correzioni vengono riapplicate a ogni giro.

## Come lavora
- **Doppioni**: la stessa persona trovata da più fonti compare una volta sola (anche con nome leggermente diverso, es. "Maria Campanella" e "Maria Campanella In Lerario"). Si tiene la versione più completa e, se all'altra fonte c'è un dato in più (età, familiari, manifesto), lo si aggiunge. Il link della seconda fonte compare come "altra fonte".
- **Data del decesso dal manifesto**: prima "il giorno 10 novembre", poi "Putignano, 28 novembre 2026", altrimenti la data più vecchia scritta (le altre sono veglia e funerale). Se il manifesto non ne ha, vale la data del post.
- **Familiari**: dal testo dopo "ne danno il triste annuncio" / "ne danno l'annuncio", fino a "i parenti tutti".
- Se un giornale risponde con una pagina al posto dei dati, lo script riprova altre due volte; se continua, il messaggio dice che cosa ha risposto.
- Se una fonte non risponde, il giro prosegue con le altre e il problema compare in rosso nella pagina di controllo.

## Requisiti (una volta sola)
1. Python 3.9 o superiore.
2. Librerie:
   ```
   python -m pip install requests beautifulsoup4 feedparser pytesseract pillow playwright opencv-python
   ```
   (se ne manca una, lo script lo dice e indica il comando; `opencv-python` serve solo per le foto).
3. **Tesseract OCR** con la lingua italiana, installato in `C:\Program Files\Tesseract-OCR` (installer "UB Mannheim", spuntare *Italian*). Se è altrove, impostare la variabile `TESSERACT_CMD` con il percorso di `tesseract.exe`. Senza Tesseract lo script gira lo stesso, ma non legge i manifesti (si perdono La Flora e l'Agenzia Giuseppe, oltre a età e familiari).
4. Per Facebook serve Chrome o Edge installato.

## Cosa stampa (esempio)
```
=== 04/11/2026 - 03/12/2026 ===
[Funer24] pagina di Putignano...
  + 28/11 Gaetano Campanella - Servizi Funebri Denovellis
  + 22/11 Franco Campanella - Mancini Onoranze Funebri
  ...
[Facebook] Onoranze Funebri F.lli Pinto
  post letti: 9
...
  + 01/12 Lucia Manzari - Onoranze Funebri F.lli Pinto
  + 28/11 Franco Michele Polignano - La Flora di Fanigliuolo
[Facebook] trovati: 4
[Web] trovati: 0
Salvate 11 voci in decessi.json, decessi.js e Decessi.html
```
Una riga `? manifesto senza nome leggibile: <link>` indica un annuncio di cui non si è riusciti a leggere il nome. Compare anche **in rosso in `Decessi.html`**, con il link e il nome del file del manifesto. Per inserirlo si scrive in `decessi-correzioni.json`:

    {"nomi": {"940353982_..._n.png": "Nome Cognome"}}

(al posto del nome del file va bene anche il link del post). Al giro successivo la voce entra nell'elenco con foto, età e familiari.

### Nomi scritti in corsivo
Se la lettura normale non trova il nome (o trova una frase al posto del nome), lo script isola la riga del nome, la allarga in più misure e la rilegge; accetta il risultato solo se più letture coincidono o se contiene il cognome scritto nel post ("Defunta Dalena"). Se non basta e nel post ci sono nome e cognome ("Def. Stefano Impedovo"), usa quelli.

## Nel sito Putignano Utile
Il servizio **Decessi** (🕊️, prima di "Notizie") legge `decessi.json` e `agenzie-funebri.json`:
- **in evidenza** (riquadro arancione con "oggi", "ieri", "3 giorni fa") le persone decedute negli **ultimi 5 giorni**, oggi compreso; sotto, i "Giorni precedenti" fino a 30 giorni;
- per ogni persona: età, giorno, familiari, agenzia, pulsanti **Annuncio**, **Manifesto** (solo quelli di Funer24, perché le immagini di Facebook scadono) e **Agenzia** (chiama l'agenzia);
- nella scheda **Agenzie**: le agenzie funebri di Putignano con indirizzo, telefoni, mappa e i **link di riferimento** (sito, Facebook, scheda sui portali); sotto, l'elenco **"Dove si pubblicano i necrologi di Putignano"** (Funer24, Ricordi di Vita, VIVIX, Monopoli Times, InMemoria).

Il numero dei giorni evidenziati si cambia in `index.html`, costante `DECESSI_RECENTI_GIORNI`.

### Elenco delle agenzie (`agenzie-funebri.json`)
Si modifica a mano. Ogni agenzia ha `nome`, `indirizzo`, `cap`, `telefoni` (etichetta e numero), `sito`, `link` (pulsanti di riferimento: `etichetta` e `url`) e `chiavi`: le parole con cui viene riconosciuta nel campo "agenzia" dei decessi (es. `"pinto"`), per collegare il pulsante **Agenzia** al numero giusto (le usa anche lo script per riconoscere l'agenzia nelle schede dei portali). In fondo al file, `portali` è l'elenco dei siti dove si pubblicano i necrologi (`nome`, `url`, `descrizione`), mostrato nella scheda Agenzie.

## Aggiornamento automatico (ogni 2 ore)
L'attività pianificata di Windows **"Putignano Utile - Decessi"** lancia `Pubblica-Decessi.bat` **ogni 2 ore, dalle 07:10 alle 21:10** (se il PC è spento, appena viene acceso). Gli orari stanno in `Pianifica-Pubblica.ps1` e `.Pubblica.bat` li riscrive a ogni pubblicazione, quindi una modifica agli orari vale dalla pubblicazione successiva. Per vedere subito un annuncio appena uscito basta un doppio clic su `Pubblica-Decessi.bat`. Il file:
1. esegue `Aggiorna_Decessi.py`;
2. pubblica su GitHub **solo** `decessi.json` e la cartella `foto-decessi` (le altre modifiche in corso nella cartella non vengono pubblicate); se l'invio viene rifiutato riprova fino a 3 volte.

Il resoconto dell'ultimo giro è in `Pubblica-Decessi-log.txt` (resta sul PC).

L'attività viene creata da `.Pubblica.bat` (tramite `Pianifica-Pubblica.ps1`) la prima volta che lo si lancia dopo questa modifica; per toglierla: Utilità di pianificazione di Windows → "Putignano Utile - Decessi" → Elimina. Per cambiare gli orari: modificarli in `Pianifica-Pubblica.ps1` e rilanciarlo:
```
powershell -NoProfile -ExecutionPolicy Bypass -File Pianifica-Pubblica.ps1
```

`Decessi.html` (pagina di controllo), `decessi-correzioni.json` e il registro **non** vanno online: sono esclusi in `.gitignore`.

## Limiti noti
- L'OCR può sbagliare qualche lettera (es. "lonia" invece di "Ionia"): per questo ci sono la pagina di controllo e il file delle correzioni.
- Facebook può cambiare l'aspetto delle pagine: se una pagina smette di dare post, la pagina di controllo lo segnala in rosso.
- Dalle notizie di Google News lo script non riesce a leggere il testo dell'articolo (Google mostra prima la sua pagina dei cookie): età e familiari arrivano completi solo quando lo stesso annuncio è anche su Funer24, Facebook o Monopoli Times.
