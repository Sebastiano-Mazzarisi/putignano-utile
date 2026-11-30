# Manuale d'uso — aggiorna_dati.py

## A cosa serve
Scarica i dati "variabili" della web app **Putignano Utile** e li salva in `dati.json`, che la pagina `index.html` legge all'apertura:

- **Prezzi carburanti** dei distributori di Putignano (BA), dagli open data MIMIT (file CSV pubblicati ogni giorno verso le 8:00).
- **Farmacie di turno** di oggi e di domani, più l'elenco di tutte le farmacie di Putignano con telefono e orari, lette da farmaciediturno.org. La pagina le mostra direttamente (con i pulsanti Chiama e Mappa), senza aprire siti con pubblicità.
- **Ultime notizie locali** dal feed RSS di Informatissimo (le prime 10).

Meteo e calendario della raccolta rifiuti NON passano da qui: il meteo è letto in tempo reale dalla pagina (Open-Meteo), la differenziata è calcolata dal giorno della settimana.

## Come si usa
### In automatico (normale)
Su GitHub il workflow **Aggiorna Dati Putignano** (`.github/workflows/aggiorna.yml`) esegue lo script ogni giorno verso le 8:17 e le 16:43 (ora italiana; un'ora in più con l'ora legale) e salva `dati.json` nel repository. Non serve fare nulla.

Per forzare un aggiornamento subito: repository → scheda **Actions** → **Aggiorna Dati Putignano** → **Run workflow**.

### Dal PC con pubblicazione (consigliato)
Doppio clic su `Pubblica.bat`: aggiorna `dati.json` (prezzi compresi), salva le modifiche e le pubblica su GitHub. Il resoconto finisce in `Pubblica-log.txt`.

### A mano sul PC (solo aggiornamento locale)
```
cd C:\Dropbox\Prog\Servizi
python aggiorna_dati.py
```
Non richiede librerie esterne (solo Python 3.9 o superiore).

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
| `carburanti` | elenco distributori con `bandiera`, `nome`, `indirizzo`, `lat`, `lon` e `prezzi` (carburante, prezzo, self/servito, data comunicazione) |
| `farmacie` | `turni` (per data AAAA-MM-GG: farmacie di turno con nome, indirizzo, telefono, orario, turno) ed `elenco` (tutte le farmacie) |
| `carburanti_aggiornati`, `farmacie_aggiornate`, `notizie_aggiornate` | quando ciascuna fonte ha risposto l'ultima volta |
| `notizie` | elenco notizie con `titolo`, `link`, `data`, `estratto`, `fonte` |
| `errori` | eventuali problemi incontrati (vuoto se tutto ok) |

I campi `carburanti_aggiornati` e `notizie_aggiornate` dicono quando ciascuna fonte ha risposto l'ultima volta.

Se una fonte non risponde (o restituisce un elenco vuoto), lo script non si blocca e **non cancella** i dati: conserva gli ultimi dati validi già presenti in `dati.json` e annota il problema in `errori`.

## Problemi frequenti
- **Prezzi carburanti non aggiornati online**: il sito MIMIT non risponde ai server di GitHub (che sono all'estero), quindi il workflow automatico aggiorna solo le notizie e conserva i prezzi precedenti. I prezzi si aggiornano quando lo script gira dal PC: basta un doppio clic su `Pubblica.bat`.
- **`carburanti` vuoto**: guardare il campo `errori`. Lo script riconosce da solo il separatore (`|` o `;`) e riallinea le righe in cui l'indirizzo contiene il separatore.
- **Farmacia di turno "non disponibile"**: il sito dei turni non ha risposto per più di un giorno. La pagina mostra comunque l'elenco completo delle farmacie con il pulsante per chiamarle. Se il problema dura, il sito potrebbe aver cambiato struttura: va adattata la funzione `_leggi_pagina_farmacie`.
- **`notizie` vuoto**: il feed di Informatissimo può essere momentaneamente giù.
- **Su GitHub il workflow fallisce con "Permission denied" sul push**: repository → Settings → Actions → General → Workflow permissions → **Read and write permissions** → Save.
