# Manuale d'uso — aggiorna_dati.py

## A cosa serve
Scarica i dati "variabili" della web app **Putignano Utile** e li salva in `dati.json`, che la pagina `index.html` legge all'apertura:

- **Prezzi carburanti** dei distributori di Putignano (BA), dagli open data MIMIT (file CSV pubblicati ogni giorno verso le 8:00).
- **Turni delle farmacie** dal calendario ufficiale del Comune ("Turnazione Farmacie - anno AAAA", PDF pubblicato sul sito del Comune). Lo script trova da solo il PDF dell'anno in corso e, quando il Comune lo pubblica, quello dell'anno successivo. I turni riguardano sabati, domeniche e festivi; nei giorni feriali la pagina indica che tutte le farmacie sono aperte e quale farmacia è reperibile a battenti chiusi (dal lunedì pomeriggio della settimana prima del suo turno fino alle 8:30 del lunedì dopo, solo con ricetta urgente).
- **Elenco di tutte le farmacie** di Putignano con indirizzo, telefono e orari, da farmaciediturno.org (usato anche per correggere indirizzi e telefoni del calendario).
- **Allerte meteo** per Putignano (zona "Puglia Centrale Adriatica", PUGLIA-C) di oggi e domani, da due fonti ufficiali:
  - il bollettino nazionale della Protezione Civile pubblicato su GitHub (pcm-dpc): rischio idrogeologico, idraulico e temporali;
  - il **Messaggio di Allerta della Protezione Civile Puglia** (dal 20/12/2026): l'unico che comprende il **vento** (D.G.R. 619/2026).
    Il programma apre la homepage protezionecivile.regione.puglia.it, prende il PDF del messaggio "in corso di validità",
    legge per la zona PUGLIA-C ogni rischio con livello e orari (dalle/alle), l'evento previsto e le cautele.
  Il livello del giorno è il più alto tra le due fonti (verde = nessuna allerta, poi gialla, arancione, rossa); nell'app sotto il
  livello compaiono rischio e orari (es. "Vento · 00:00–18:00") e, tenendoci sopra il dito o il mouse, evento previsto e cautele.
  Se il messaggio regionale viene ritirato, il livello torna quello del solo bollettino nazionale.
- **Orari dei corsi della palestra Joy Fit**, letti dal PDF "Palestra-orari.pdf" sul Google Drive di Nino (deve restare condiviso con link). Quando il PDF viene aggiornato su Drive, l'app mostra da sola i nuovi orari. La pagina evidenzia le attività del giorno (in corso, prossima, già passate). Lo stesso PDF viene copiato nella cartella del sito come `joyfit-settimana.pdf` (solo quando cambia): è il PDF che l'app mostra con Palestra → PDF → **Settimana**.
- **Ultime notizie locali** dal feed RSS di Informatissimo (le prime 10).
- **Controllo dei defibrillatori (DAE)**, una volta al giorno: verifica che le fonti delle postazioni di `defibrillatori.json` siano ancora consultabili e cerca nuovi DAE su OpenStreetMap entro 4 km dal centro di Putignano (vedi la sezione "Defibrillatori").
- **Guida TV** (file a parte `tv.json`, per non appesantire `dati.json`): palinsesti di oggi e domani di Rai 1, Rai 2, Rai 3, Rete 4, Canale 5, Italia 1, La7, Sky Cinema 1 e Sky Cinema 2, da un feed XMLTV pubblico (epgshare01, e se non risponde epg.lat). Stessa logica di `C:\Dropbox\Prog\TV\TV.py`. Si riscarica solo se `tv.json` non ha i programmi di oggi e domani o ha più di 6 ore; se nessuna fonte risponde resta la guida precedente e l'avviso va in `errori`. `.Pubblica.bat` (ogni mattina) pubblica il nuovo `tv.json`.

Meteo e calendario della raccolta rifiuti NON passano da qui: il meteo è letto in tempo reale dalla pagina (Open-Meteo), la differenziata è calcolata dal giorno della settimana.

## Come si usa
### In automatico (normale)
Su GitHub il workflow **Aggiorna Dati Putignano** (`.github/workflows/aggiorna.yml`) esegue lo script ogni giorno verso le 8:17 e le 16:43 (ora italiana; un'ora in più con l'ora legale) e salva `dati.json` nel repository. Non serve fare nulla.

Per forzare un aggiornamento subito: repository → scheda **Actions** → **Aggiorna Dati Putignano** → **Run workflow**.

### In automatico dal PC, ogni mattina
L'attività pianificata di Windows "Putignano Utile - Pubblica" lancia `.Pubblica.bat` ogni giorno alle 8:20 (se il PC è spento, appena viene acceso). Così i prezzi dei carburanti, che i server di GitHub non riescono a scaricare, si aggiornano ogni giorno. L'attività viene creata da `.Pubblica.bat` stesso tramite `Pianifica-Pubblica.ps1`, la prima volta che si lancia. Per toglierla: Utilità di pianificazione di Windows → "Putignano Utile - Pubblica" → Elimina.

### Decessi (3 volte al giorno, dal PC)
I decessi **non** passano da questo script: li aggiorna `Aggiorna_Decessi.py`, lanciato da `Pubblica-Decessi.bat` con l'attività pianificata "Putignano Utile - Decessi" (07:40, 13:10, 19:40), creata anch'essa da `.Pubblica.bat`. Vedi `Manuale-Aggiorna_Decessi.md`.

### Dal PC con pubblicazione (consigliato)
Doppio clic su `.Pubblica.bat`: aggiorna `dati.json` (prezzi compresi), salva le modifiche e le pubblica su GitHub. Il resoconto finisce in `Pubblica-log.txt`.

La finestra mostra **19 passi**, ognuno con l'ora in cui comincia: i primi 6 (carburanti, farmacie, allerte, palestra, notizie, defibrillatori e
guida TV) li scrive questo script, gli altri `.Pubblica.bat`. Al passo 12 (voci per la TV), se ci sono molte voci nuove, compare anche quante ne ha create.
Lanciato a mano, da GitHub o dagli altri programmi, lo script non mostra i passi (manca la variabile `PU_PASSI`, che contiene il totale).

### A mano sul PC (solo aggiornamento locale)
```
cd C:\Dropbox\Prog\Servizi
python aggiorna_dati.py
```
Richiede Python 3.9 o superiore e la libreria `pypdf` (per leggere il PDF della palestra). `.Pubblica.bat` e il workflow GitHub la installano da soli se manca; a mano: `python -m pip install pypdf`.

## Cosa stampa
```
Scarico anagrafica impianti MIMIT...
Trovati N distributori a Putignano (delimitatore '|'). Scarico prezzi...
Associati M prezzi ai distributori di Putignano.
Scarico feed RSS Informatissimo...
Caricate 10 notizie.
Fatto! File salvato in: ...\dati.json
```

## Struttura di dati.json
| Campo | Contenuto |
|---|---|
| `ultimo_aggiornamento` | data/ora italiana dell'ultimo aggiornamento |
| `carburanti` | elenco distributori con `bandiera`, `nome`, `indirizzo`, `telefono` (con `telefono_nota` se è un numero verde o degli uffici del marchio), `lat`, `lon` e `prezzi` (carburante, prezzo, self/servito, data comunicazione) |
| `farmacie` | `turni_comune` (calendario ufficiale: data, farmacia, indirizzo, telefono), `elenco` (tutte le farmacie) e `turni` (dati di farmaciediturno.org, di riserva) |
| `allerta` | `bollettino` (ultimo bollettino nazionale letto), `messaggio_puglia` (es. "n.1 del 19/12/2026") e `giorni` (per data: zona, livello verde/gialla/arancione/rossa, dettaglio per rischio; con il messaggio regionale anche `dettagli` con rischio/livello/dalle/alle, `evento`, `cautele`, `fonte`, `pdf`) |
| `carburanti_aggiornati`, `farmacie_aggiornate`, `notizie_aggiornate` | quando ciascuna fonte ha risposto l'ultima volta |
| `joyfit` | `data_pdf` (data indicata nel PDF) e `corsi` per giorno (ora, attività, istruttore, sala) |
| `notizie` | elenco notizie con `titolo`, `link`, `data`, `estratto`, `fonte` |
| `defibrillatori` | controllo giornaliero dei DAE: `ultimo_controllo`, `stato_controllo` (completo/parziale), `stato_postazioni` (per ogni postazione: data dell'ultima fonte verificata, riscontro su OpenStreetMap, posizione esatta se nota), `nuove_postazioni` (pubblicate), `candidati_da_verificare` (NON pubblicati) |
| `errori` | eventuali problemi incontrati (vuoto se tutto ok) |

I campi `carburanti_aggiornati` e `notizie_aggiornate` dicono quando ciascuna fonte ha risposto l'ultima volta.

Se una fonte non risponde (o restituisce un elenco vuoto), lo script non si blocca e **non cancella** i dati: conserva gli ultimi dati validi già presenti in `dati.json` e annota il problema in `errori`.

## Indirizzi dei distributori
L'anagrafica del Ministero ha alcuni indirizzi sbagliati o poco chiari (per esempio "Strada comunale Due Lamie" per il distributore IP di via Gioia del Colle). Per questo nello script c'è l'elenco `INDIRIZZI_DISTRIBUTORI`, con l'indirizzo verificato sulla mappa di ogni distributore di Putignano, indicato con il suo codice del Ministero (`idImpianto`).
- Per correggere un indirizzo basta cambiare la riga del distributore nell'elenco e rilanciare `.Pubblica.bat`.
- Un distributore nuovo, non ancora nell'elenco, usa l'indirizzo del Ministero reso leggibile (senza CAP, senza "SNC"/"N.C.", con le maiuscole giuste). Conviene poi aggiungerlo all'elenco con l'indirizzo controllato.

## Telefoni dei distributori
L'anagrafica del Ministero non contiene i numeri di telefono. Per questo nello script c'è l'elenco `TELEFONI_DISTRIBUTORI`, sempre indicato con il codice del Ministero (`idImpianto`): per ogni distributore il numero e, se serve, una breve nota (per esempio "numero verde IP" o "uffici Dill's") quando non è il numero del singolo impianto.
- Per aggiungere o correggere un numero basta cambiare la riga del distributore e rilanciare `.Pubblica.bat`.
- Un distributore senza riga resta senza telefono: in Putignano Utile si vede solo il pulsante della mappa.
- L'elenco `BANDIERE_CORRETTE` corregge i nomi delle bandiere scritti male (es. "Dill s" → "Dill's").

## Problemi frequenti
- **Errori "certificate has expired" / "CERTIFICATE_VERIFY_FAILED"** in `errori`: lo script usa i certificati di Windows tramite il pacchetto **truststore** (come fa Chrome), che `.Pubblica.bat` installa da solo. Se compaiono, installarlo a mano: `python -m pip install truststore`.
- **Guida TV ferma** (nell'app i programmi di ieri): guardare in `errori` la riga "Guida TV". Il controllo automatico `.Controllo-Putignano.bat` la segnala se `tv.json` ha più di 26 ore.
- **Prezzi carburanti non aggiornati online**: il sito MIMIT non risponde ai server di GitHub (che sono all'estero), quindi il workflow automatico aggiorna solo le notizie e conserva i prezzi precedenti. I prezzi si aggiornano quando lo script gira dal PC: basta un doppio clic su `.Pubblica.bat`.
- **`carburanti` vuoto**: guardare il campo `errori`. Lo script riconosce da solo il separatore (`|` o `;`) e riallinea le righe in cui l'indirizzo contiene il separatore.
- **"Calendario turni non disponibile"**: il sito del Comune non ha risposto o il PDF ha cambiato impaginazione (va adattata la funzione `leggi_turni_comune`). A inizio anno, se il Comune non ha ancora pubblicato il nuovo calendario, i turni del nuovo anno mancano finché non esce il PDF. La pagina mostra comunque l'elenco di tutte le farmacie con il pulsante per chiamarle.
- **Allerta "non disponibile"**: il bollettino della Protezione Civile non è stato letto; si conservano gli ultimi dati validi.
- **"Errore messaggio di allerta Protezione Civile Puglia"** nel registro: il sito regionale non ha risposto o il formato del PDF è cambiato
  ("formato non riconosciuto"); in questo caso il vento non viene aggiunto e va controllato il PDF indicato nell'errore.
- **Orari Joy Fit non aggiornati**: controllare in `errori`. Se dice che il file non è un PDF, su Google Drive il file "Palestra-orari.pdf" non è più condiviso con "Chiunque abbia il link". Se il PDF cambia impaginazione (non più tabelle con i giorni come intestazione), va adattata la funzione `leggi_orari_joyfit`. Se il file viene sostituito con uno nuovo (ID diverso), aggiornare `ID_PDF_JOYFIT`.
- **`notizie` vuoto**: il feed di Informatissimo può essere momentaneamente giù.
- **Su GitHub il workflow fallisce con "Permission denied" sul push**: repository → Settings → Actions → General → Workflow permissions → **Read and write permissions** → Save.

## Contatore utenti "(n/tot)" nella pagina
Non dipende da questo script: è nella pagina `index.html` e usa lo stesso sistema di IMT, cioè il Firebase Realtime Database "IMT Menu", nel ramo separato `putignano-utile`.
- Al primo utilizzo ogni dispositivo riceve un codice anonimo salvato nel browser.
- Ogni 10 secondi, solo con la pagina visibile, il dispositivo manda un segnale.
- `n` = dispositivi con un segnale negli ultimi 45 secondi; `tot` = dispositivi diversi che hanno aperto l'app almeno una volta.
- Cancellando i dati del browser o usando la navigazione privata, il dispositivo viene contato di nuovo.
- Per azzerare il conteggio: nella console Firebase di "IMT Menu" cancellare il ramo `putignano-utile`. Le regole del database permettono a questo ramo solo `totale`, `utenti` e `online`, con gli stessi controlli di IMT.

## Eventi del Carnevale (eventi-carnevale.json)
Il gruppo **🎭 Carnevale** dell'app legge il file `eventi-carnevale.json`, non `dati.json`.
- Da chiuso mostra il **prossimo evento**, con il conto alla rovescia.
- Da aperto mostra **tutti gli eventi**: quelli passati in grigio, il prossimo evidenziato.
- Per aggiungere o cambiare un evento basta modificare il file, una riga per evento, con data `AAAA-MM-GG`, `ora` (facoltativa), `titolo`, `dettaglio` e `"sfilata": true` per le sfilate dei carri. Poi va lanciato .Pubblica.bat.
- Quando il Carnevale è finito il gruppo mostra "Carnevale concluso". Per una nuova edizione basta sostituire gli eventi nel file.

## Colonnine di ricarica elettrica (elettrico.json)
Il bottone **Elettrico** del servizio Carburanti legge il file `elettrico.json`, che si scrive a mano (non lo aggiorna lo script):
- `aggiornamento`: il mese delle tariffe (es. "Dicembre 2026"), scritto sotto la tabella del PDF;
- `colonnine`: una riga per colonnina con `operatore`, `indirizzo`, `prese` (numero di prese Tipo 2), `kw`, `orari`, `prezzo` (€/kWh senza abbonamento) e, se c'è, `notte` (tariffa notturna);
- `note`: le frasi che compaiono sotto l'elenco nell'app.

L'elenco è ordinato dal prezzo più basso. Nel PDF dei Carburanti le colonnine sono la terza tabella, sotto Benzina/Gasolio e GPL/Metano, tutto in un solo foglio A4 verticale. Dopo una modifica basta lanciare `.Pubblica.bat`.

## Ambulanze private (ambulanze.json)
Il gruppo **🚑 Ambulanze private** legge il file `ambulanze.json`, ricavato dal documento Word "Ambulanze Private Putignano e Dintorni".
- Nel titolo il numero tra parentesi, per esempio "Ambulanze private (21)", si calcola da solo contando le associazioni nel file.
- Ogni associazione ha `zona`, `nome`, `indirizzo` (una riga per elemento), `telefoni` (uno o più) e `"principale": true` per i comuni principali, che appaiono per primi su fondo azzurrino.
- Per aggiungere, togliere o correggere un'associazione basta modificare il file e lanciare .Pubblica.bat.

## Apertura supermercati (supermercati.json)
Il gruppo **🛒 Apertura supermercati**, dopo Joy Fit, legge il file `supermercati.json`.
- Da chiuso mostra quanti supermercati sono **aperti adesso**, con i primi nomi. Lo stato si ricalcola da solo ogni minuto.
- Da aperto elenca i supermercati, prima quelli aperti, con l'orario di oggi, gli orari della settimana, il telefono e la mappa.
- `orari` è un elenco di 7 giorni, **dalla domenica al sabato**. Ogni giorno è un elenco di fasce `"08:00-13:30"`; un elenco vuoto `[]` vuol dire chiuso; `"orari": null` vuol dire orari non conosciuti.
- Per correggere un orario o aggiungere un supermercato basta modificare il file e lanciare .Pubblica.bat.

## Defibrillatori (defibrillatori.json)
Il servizio **Defibrillatori** del sito mostra le postazioni DAE di Putignano con un'installazione documentata da fonti pubbliche, divise in tre gruppi: all'esterno e sempre disponibili (verde), all'interno negli orari di apertura (arancione), installati nelle scuole con accesso da verificare (grigio). In alto c'è sempre l'invito a chiamare il 112.

- **Elenco base**: `defibrillatori.json`, modificabile a mano. Per ogni postazione: `id`, `nome`, `indirizzo`, `accesso` (frase mostrata), `categoria` (`pubblico_24h`, `accesso_limitato`, `accesso_da_confermare`), `installato`, `fonte` e `fonte_url`, `atteso` (parola che deve comparire nella pagina della fonte; vuoto per i PDF) e `parole` (nomi e vie con cui riconoscere la stessa postazione su OpenStreetMap).
- **Controllo giornaliero** (in questo script, una sola volta al giorno anche se lo script gira più volte):
  1. apre la fonte di ogni postazione e annota se è ancora consultabile (`fonte_verificata`, oppure `fonte_non_trovata`);
  2. cerca su OpenStreetMap tutti i DAE entro 4 km dal centro. Se uno corrisponde a una postazione nota, ne registra la posizione esatta (il pulsante Mappa la usa); se è nuovo e indica una **fonte istituzionale** (Comune, ASL, Regione, Ministero, scuole statali) viene pubblicato; altrimenti resta in `candidati_da_verificare` dentro `dati.json` e **non** compare nel sito.
- **Limite**: il controllo verifica le fonti, non l'apparecchio. Batteria, piastre e accessibilità reale si accertano solo sul posto o con il Comune (che ha la manutenzione della rete).
- **Per aggiungere una postazione** confermata: aggiungi una voce in `defibrillatori.json` (copiando una esistente) e lancia .Pubblica.bat.
- **Per controllare le segnalazioni nuove**: apri `dati.json` e guarda `defibrillatori` → `candidati_da_verificare`.
