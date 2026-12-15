# Controlla-Palestra.py e Pubblica-Palestra.bat — manuale d'uso

## A cosa servono
Tengono aggiornato in Putignano Utile l'orario settimanale della palestra Joy Fit.
L'orario è il PDF "Palestra-orari.pdf" su Google Drive (lo stesso usato per Facebook), con la data nel titolo.

**Ogni ora** (alle :35) l'attività pianificata di Windows **"Putignano Utile - Palestra"** lancia `Pubblica-Palestra.bat`, che:

1. esegue `Controlla-Palestra.py`: scarica il PDF da Drive e confronta
   - la **data nel titolo** con quella pubblicata (`joyfit.data_pdf` in `dati.json`);
   - il **contenuto del file** con `joyfit-settimana.pdf` (così si accorge anche di correzioni fatte senza cambiare la data);
2. se qualcosa è cambiato, **ricostruisce tutto** con `aggiorna_dati.py`: orari dei corsi, PDF della settimana,
   corsi degli istruttori (foto grandi e PDF Istruttori li ricavano da qui) e tutti gli altri dati della prima videata;
3. pubblica su GitHub **solo i file dei dati**: `dati.json`, `joyfit-settimana.pdf`, `tv.json`.
   Le altre modifiche in corso nella cartella non vengono pubblicate (come per i Decessi).

Se l'orario non è cambiato non fa nient'altro: il controllo dura pochi secondi.

## Uso a mano
- Doppio clic su `Pubblica-Palestra.bat`: fa subito il controllo.
- `Pubblica-Palestra.bat --forza` (oppure `python Controlla-Palestra.py --forza`): ricostruisce e pubblica anche se l'orario non è cambiato.

## Codici di uscita di Controlla-Palestra.py
| Codice | Significato |
|---|---|
| 0 | orario uguale a quello pubblicato |
| 10 | orario cambiato: bisogna ricostruire |
| 1 | errore (Drive non raggiungibile, file non condiviso, PDF illeggibile) |

## Registro
`Pubblica-Palestra-log.txt` (resta sul PC): l'ultimo controllo, con la data trovata, la ricostruzione e l'esito della pubblicazione (`PUSH OK`).

## Attivazione
L'attività oraria viene creata da `Pianifica-Pubblica.ps1`, che `.Pubblica.bat` rilancia a ogni pubblicazione.
Il controllo funziona quando il PC è acceso; se il PC era spento, parte appena viene acceso.

## Requisiti
Python con la libreria `pypdf` (la installa `.Pubblica.bat` se manca), Git configurato come per `.Pubblica.bat`.

## Video degli istruttori
Quando l'orario cambia, dopo `aggiorna_dati.py` parte anche `istruttori\Video-Istruttori.py --se-cambiato`: se i corsi
degli istruttori (o le foto, i ruoli, il logo, la musica) sono cambiati rifà il video degli istruttori, e la versione
leggera `istruttori\video-istruttori.mp4` viene pubblicata insieme a `dati.json`. Se non è cambiato niente il video
non si rifà. Lo stesso controllo lo fa anche `.Pubblica.bat`. Vedi `istruttori\Manuale-Video-Istruttori.md`.
