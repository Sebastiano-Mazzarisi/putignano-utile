# Manuale d'uso – .Pubblica-Veloce.bat

## A cosa serve
Pubblica su GitHub **solo i file che hai cambiato** nella cartella `C:\Dropbox\Prog\Servizi`, per esempio `index.html` dopo una piccola correzione (una virgola, un testo, un colore).
Non ricalcola niente: niente aggiornamento dei dati, video, voci della TV, immagini Facebook, attività pianificate, campanello, treni e controllo finale. Per questo finisce in pochi secondi (circa due minuti se deve prima provare Giulia).

## Come si usa
1. Fai la modifica (o fattela fare da Claude) e salva.
2. Doppio clic su **.Pubblica-Veloce.bat**.
3. La finestra mostra l'elenco dei file pubblicati (`M` = modificato, `A` = nuovo, `D` = cancellato), poi "Pubblicazione completata".
4. Aspetta 1-3 minuti e ricarica il sito con **Ctrl+F5**.

Se non hai cambiato niente scrive "Nessuna modifica da pubblicare" e si chiude.

## Quando usare .Pubblica.bat (quella completa)
- La prima pubblicazione del giorno, o quando vuoi dati aggiornati (carburanti, meteo, notizie…).
- Dopo aver cambiato servizi, video, testi del tour TV o materiale Facebook.
- Quando vuoi il controllo finale automatico.

In ogni caso la pubblicazione completa parte già da sola ogni mattina alle 8:20.

## Cosa NON invia
- **dati.json**: lo aggiorna ogni giorno il bot di GitHub e quello sul PC può essere più vecchio. Resta quello online.
- I file elencati in `.gitignore` (come sempre).

## Sicurezza
- Usa lo stesso blocco degli altri programmi di pubblicazione (`C:\Temp\Putignano-Utile-git.lock`): se un'altra pubblicazione è in corso, aspetta che finisca.
- Non pubblica se il sito risultasse incompleto (manca `index.html` o ci sono meno di 30 file).
- Se GitHub rifiuta l'invio riprova fino a 3 volte.

- Dal 27/12/2026, se sono cambiati `voce.js`, `index.html` o `Descrizioni.txt`, prima di pubblicare partono le **prove di Giulia** (`Prove-Giulia.py`, circa un minuto e mezzo). Se trovano un errore non viene pubblicato niente e la finestra dice perché. Per pubblicare lo stesso: `.Pubblica-Veloce.bat senza-prove` da una finestra di comando.

## Registro
Tutto quello che fa è scritto in `Pubblica-Veloce-log.txt`, nella stessa cartella.
