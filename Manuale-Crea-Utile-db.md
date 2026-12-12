# Manuale d'uso – Crea-Utile-db.py

**Cartella:** `C:\Dropbox\Prog\Servizi`
**Ultima modifica:** 12/12/2026 (misura della copertura della chat della ricerca)

## A cosa serve
Raccoglie in un unico file di testo, `Utile-db.txt`, **tutto il testo** di ogni servizio di Putignano Utile, e misura
quanta parte di quel testo la **chat della ricerca** dell'app sa davvero trovare.

`Utile-db.txt` è l'archivio completo, cioè quello che la chat *dovrebbe* conoscere. Il confronto con quello che la chat
*conosce davvero* mostra subito se un servizio nuovo, o un testo aggiunto, è rimasto fuori dalla ricerca.

## Cosa raccoglie
Per ogni servizio, nell'ordine della prima videata:
1. **Testi della videata** scritti in `index.html`.
2. **Testi calcolati o caricati dall'app.** Il programma apre l'app in un Chrome invisibile, apre ogni videata
   e ne legge il testo; per aeroporto e treni legge sia le partenze sia gli arrivi. Legge anche il testo dei menu
   delle rosticcerie dalla pagina dell'app Menu.
3. **Dati strutturati completi**: ogni valore di ogni file `.json`, con il suo percorso
   (es. `medici.json.medici[3].telefono: 080 …`), più le fonti in diretta: meteo, treni, fermate e voli.

## La copertura della chat
Mentre l'app è aperta, il programma chiede alla chat l'elenco delle parole che sa trovare, servizio per servizio.
Poi confronta, per ogni servizio, le parole vere di `Utile-db.txt` con quelle note alla chat. Non conta:
- i percorsi dei dati;
- gli attributi tecnici (`href`, `aria-label`, `placeholder`…);
- gli indirizzi web e i codici;
- le parole corte.

Scrive due file, che restano solo sul PC:
- **`Utile-db-copertura.txt`**, da leggere: per ogni servizio la percentuale e le parole che mancano alla chat.
  `OK` = 90% o più, `!!` = sotto il 90%;
- **`Utile-db-copertura.json`**, per `Controllo-Putignano.py`.

Gli strumenti (Parcheggio, Esatto!, Contatti, Suggerimenti, Impostazioni, Statistiche) compaiono ma non contano.

Se un servizio è sotto il 90%, le parole mancanti dicono cosa la chat non sa trovare. Di solito il rimedio è in `index.html`:
- un file dati nuovo da aggiungere all'elenco `FONTI`;
- voci di un servizio nuovo senza una classe che finisce con `-voce`;
- sinonimi da aggiungere nella tabella `PAROLE`.

## Come si usa
Doppio clic non serve: lo lancia da solo **`Controllo-Putignano.py`** (prova A9) quando il resoconto manca o ha
più di 6 ore. A mano, da una finestra di comando nella cartella:

```
python Crea-Utile-db.py
```

Opzioni:
- `--senza-browser`: non apre Chrome. Raccoglie solo HTML statico e JSON, senza copertura della chat;
- `--senza-copertura`: crea `Utile-db.txt` ma non misura la chat;
- `--output FILE`: scrive l'archivio in un altro file;
- `--timeout SECONDI`: attesa massima del browser (predefinito 60).

Ci mette circa un minuto. Due esecuzioni insieme non si sovrappongono: la seconda termina subito. Il file viene
scritto prima in un file temporaneo e poi sostituito, così un errore non lascia mai un archivio a metà.

## Requisiti
Python con **Playwright** (`python -m pip install playwright`, poi `python -m playwright install chromium`), lo
stesso che usa `Controllo-Putignano.py`. Se usa il Chrome installato, `playwright install` non serve.

## File
| File | Cosa contiene | Online |
|---|---|---|
| `Utile-db.txt` | tutto il testo di ogni servizio (circa 1 MB) | no, solo PC |
| `Utile-db-copertura.txt` | copertura della chat, da leggere | no, solo PC |
| `Utile-db-copertura.json` | copertura per il controllo automatico | no, solo PC |
