# Manuale d'uso — Backup-Putignano.py (copia di sicurezza e ripristino di Putignano Utile)

**Cartella:** `C:\Dropbox\Prog\Servizi`
**Ultima modifica:** 11/12/2026

Questo file viene messo anche dentro ogni copia di sicurezza con il nome **RIPRISTINO.md**: se il PC
si rompe, le istruzioni per rimettere tutto in piedi sono nella copia stessa.

## A cosa serve
Crea un'unica **copia di sicurezza completa** del progetto Putignano Utile, da cui si può ripristinare tutto
anche se si perde il disco del PC:

    C:\Dropbox\Prog\Servizi\Backup\PutignanoUtile_backup_AAAA-MM-GG_HHMM.zip

La cartella `Backup` è dentro Dropbox, quindi la copia viene caricata anche nel cloud di Dropbox.
Non va invece su GitHub, perché `Backup/` è in `.gitignore`.

| Cartella nello zip | Contenuto |
|---|---|
| `Servizi/` | tutta la cartella `C:\Dropbox\Prog\Servizi`: sito, programmi Python, manuali, foto, materiale Facebook, documenti Word, la chiave `treni-firma.txt` e la storia Git (`.git`). Esclusa solo la cartella `Backup` |
| `TV/` | il programma della Guida TV (`C:\Dropbox\Prog\TV`) |
| `Firebase/` | i dati di Putignano Utile sul database Firebase: statistiche, tempi di permanenza, "mi piace", suggerimenti, treni e voli. C'è un file per ramo e `putignano-utile.json` con tutto insieme, pronto da importare |
| `Sistema/` | versione di Python, elenco dei pacchetti installati, attività pianificate e avvii automatici di Putignano Utile, stato di Git |
| `RIPRISTINO.md` | questo manuale |
| `CONTENUTO.txt` | riepilogo della copia: quanti file, cosa è stato salvato, eventuali file saltati |

## Come si usa
- **A mano:** doppio clic su `Backup-Putignano.bat`. Ci vogliono pochi minuti e la finestra mostra l'avanzamento.

Il programma usa lo stesso blocco di `.Pubblica.bat`, quindi non copia la cartella mentre una pubblicazione
sta usando Git, e viceversa.

Alla fine controlla lo zip rileggendolo per intero. Le copie vecchie **non vengono mai cancellate**:
ogni copia occupa circa 200 MB di Dropbox, quindi ogni tanto conviene togliere a mano quelle che non
servono più.

Opzioni (dal Prompt dei comandi, nella cartella Servizi):

| Comando | Effetto |
|---|---|
| `python Backup-Putignano.py` | copia completa |
| `python Backup-Putignano.py --senza-git` | senza la storia Git (che è comunque su GitHub): zip più piccolo |
| `python Backup-Putignano.py --tieni 10` | dopo la copia tiene solo le ultime 10 fatte da questo programma e cancella le altre |

I file temporanei vanno in `C:\Temp\Backup-Putignano` e si cancellano alla fine. Il registro dell'ultima
copia è `Backup-log.txt`, nella cartella Servizi.

## Cosa non serve salvare
- **Il sito online** è su GitHub (repository `Sebastiano-Mazzarisi/putignano-utile`, GitHub Pages).
  Se si rompe il PC resta online e continua ad aggiornarsi ogni giorno con il workflow `aggiorna.yml`.
- **Il database Firebase** è nel cloud di Google e non dipende dal PC. Lo zip ne contiene comunque una
  copia, per il caso in cui i dati vengano cancellati per errore.
- **I file di lavoro in `C:\Temp`** (per esempio `C:\Temp\Treni-Putignano`) si ricreano da soli.

---

# RIPRISTINO su un PC nuovo (o dopo aver perso il disco)

## 1. Programmi da installare
1. **Dropbox**, con accesso allo stesso account. Di solito ricompare da solo tutto `C:\Dropbox\Prog\...`,
   compresa la cartella `Servizi\Backup` con le copie. Se Dropbox ha tutto, salta il passo 2.
2. **Python 3.12** (python.org). Durante l'installazione spunta **"Add python.exe to PATH"**.
3. **Git for Windows** (git-scm.com). La prima pubblicazione chiederà di accedere a GitHub con l'utente
   Sebastiano-Mazzarisi.
4. **Google Chrome** (lo usano il controllo dei necrologi e i video).
5. **Tesseract OCR** con la lingua italiana, installato in `C:\Program Files\Tesseract-OCR` (installer
   "UB Mannheim", spuntare *Italian*). Serve a leggere i manifesti funebri.

## 2. Rimettere i file (solo se Dropbox non li ha già)
1. Prendi l'ultimo `PutignanoUtile_backup_....zip` da Dropbox (sito web o app) o da un'altra copia.
2. Estrai la cartella `Servizi` in `C:\Dropbox\Prog\Servizi`.
3. Estrai la cartella `TV` in `C:\Dropbox\Prog\TV`.

Controlla che in `Servizi` ci sia `treni-firma.txt`, la chiave che il programma dei treni usa per scrivere
su Firebase.

## 3. Pacchetti Python
Apri il Prompt dei comandi e scrivi:

    python -m pip install pypdf truststore edge-tts requests beautifulsoup4 feedparser pillow opencv-python playwright python-docx
    python -m playwright install chromium

L'elenco completo dei pacchetti del vecchio PC è in `Sistema\pacchetti-python.txt` dentro lo zip. Per
reinstallarli tutti uguali: `python -m pip install -r pacchetti-python.txt`.

## 4. Rimettere in funzione tutto
Doppio clic su **`C:\Dropbox\Prog\Servizi\.Pubblica.bat`**. Da solo:
- aggiorna i dati e pubblica il sito su GitHub;
- ricrea le attività pianificate di Windows: Pubblica (ogni mattina alle 8:20), Decessi (ogni 2 ore) e
  Palestra (ogni ora);
- reinstalla e avvia il **Campanello** visitatori e il **ponte dei treni e dei voli** (`Treni-Putignano.py`),
  con il loro avvio automatico all'accensione del PC.

Per controllare: `Pubblica-log.txt` deve finire con `PUSH OK` e le righe delle attività pianificate.

## 5. Solo se fosse andato perso anche GitHub
1. Su github.com crea il repository **`putignano-utile`** (pubblico) con l'utente Sebastiano-Mazzarisi.
2. Lancia `.Pubblica.bat`: invia tutti i file.
3. Nel repository: *Settings → Pages → Branch `main`, cartella `/ (root)` → Save*. Il sito torna su
   `https://sebastiano-mazzarisi.github.io/putignano-utile/`.
4. *Settings → Actions → General → Workflow permissions → Read and write*, così l'aggiornamento automatico
   può salvare `dati.json`.

## 6. Solo se fossero andati persi i dati di Firebase
I dati stanno nel progetto Firebase **imt-menu**, Realtime Database, ramo **`/putignano-utile`**. Questo
ramo **non** va confuso con IMT Menu, che è un'altra applicazione e non va toccata.
1. Console di Firebase → Realtime Database → scheda *Dati* → seleziona il nodo `putignano-utile`.
2. Menu ⋮ → **Importa JSON** → scegli `Firebase\putignano-utile.json` dello zip.
   Attenzione: l'importazione **sostituisce** il contenuto del nodo selezionato.
3. Le **regole di sicurezza** (scheda *Regole*) restano nella console e una copia di sicurezza non le può
   leggere. Il blocco dei suggerimenti è in `Firebase\Regole.Firebase.Suggerimenti.txt`. Il ramo `treni`
   richiede che chi scrive conosca la chiave di `treni-firma.txt` (firma + ora).

## 7. Prova finale
- Apri il sito dal telefono: le sezioni si caricano, i Treni-Putignano e l'Aeroporto si aggiornano entro un
  minuto (il ponte del PC è acceso).
- Doppio clic su `Backup-Putignano.bat`: deve finire con **FATTO** e creare un nuovo zip nella cartella Backup.
