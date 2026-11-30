# Manuale d'uso — aggiorna_dati.py

## A cosa serve
Scarica i dati "variabili" della web app **Putignano Utile** e li salva in `dati.json`, che la pagina `index.html` legge all'apertura:

- **Prezzi carburanti** dei distributori di Putignano (BA), dagli open data MIMIT (file CSV pubblicati ogni giorno verso le 8:00).
- **Ultime notizie locali** dal feed RSS di Informatissimo (le prime 10).

Meteo e calendario della differenziata NON passano da qui: il meteo è letto in tempo reale dalla pagina (Open-Meteo), la differenziata è calcolata dal giorno della settimana.

## Come si usa
### In automatico (normale)
Su GitHub il workflow **Aggiorna Dati Putignano** (`.github/workflows/aggiorna.yml`) esegue lo script ogni giorno verso le 8:17 e le 16:43 (ora italiana; un'ora in più con l'ora legale) e salva `dati.json` nel repository. Non serve fare nulla.

Per forzare un aggiornamento subito: repository → scheda **Actions** → **Aggiorna Dati Putignano** → **Run workflow**.

### A mano sul PC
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
| `notizie` | elenco notizie con `titolo`, `link`, `data`, `estratto`, `fonte` |
| `errori` | eventuali problemi incontrati (vuoto se tutto ok) |

Se una fonte non risponde, lo script non si blocca: scrive l'errore in `errori` e salva comunque il resto.

## Problemi frequenti
- **`carburanti` vuoto**: guardare il campo `errori`. Se il sito MIMIT è irraggiungibile, riprovare più tardi. Lo script riconosce da solo il separatore (`|` o `;`) e riallinea le righe in cui l'indirizzo contiene il separatore.
- **`notizie` vuoto**: il feed di Informatissimo può essere momentaneamente giù.
- **Su GitHub il workflow fallisce con "Permission denied" sul push**: repository → Settings → Actions → General → Workflow permissions → **Read and write permissions** → Save.
