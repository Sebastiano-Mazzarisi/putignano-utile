@echo off
rem .Pubblica.bat - Putignano Utile
rem Aggiorna dati.json, sistema il workflow GitHub, rimuove file superflui e pubblica su GitHub.
rem Riutilizzabile: si puo' rilanciare ogni volta che si modificano i file.
rem Sicurezza: non parte se un'altra pubblicazione e' in corso (aspetta) e non pubblica mai un sito incompleto.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
set LOG=%~dp0Pubblica-log.txt
rem Blocco comune ai tre programmi di pubblicazione (Pubblica, Pubblica-Decessi, Pubblica-Palestra):
rem uno solo alla volta usa Git; se un altro e' in corso, questo aspetta che finisca. Il blocco e' un file
rem tenuto aperto (C:\Temp\Putignano-Utile-git.lock): si libera da solo anche se il programma si chiude male.
if not exist "C:\Temp" mkdir "C:\Temp"
set LOCKF=C:\Temp\Putignano-Utile-git.lock
set ATTESA=0
:attesa
set ENTRATO=
2>nul (9>"%LOCKF%" (set ENTRATO=1& call :lavoro %*))
if defined ENTRATO goto chiudi
set /a ATTESA+=1
if %ATTESA%==1 echo Un'altra pubblicazione e' in corso: attendo che finisca...
if %ATTESA% GTR 360 (echo ATTESA TROPPO LUNGA: pubblicazione annullata >> "%LOG%" & goto chiudi)
timeout /t 5 /nobreak >nul
goto attesa

:lavoro
echo ===== Pubblicazione %date% %time% ===== > "%LOG%"
echo Putignano Utile - pubblicazione in corso, attendere...

echo [1] Aggiornamento dati >> "%LOG%"
rem PASSI: aggiorna_dati.py mostra da solo i passi da 1 a 6 (PU_PASSI = quanti sono in tutto); se si aggiunge un passo
rem si cambia il totale qui sotto e in tutte le righe "n/19"
set PU_PASSI=19
python -c "import pypdf" >nul 2>&1 || python -m pip install --quiet pypdf >> "%LOG%" 2>&1
python aggiorna_dati.py >> "%LOG%" 2>&1
if errorlevel 1 py aggiorna_dati.py >> "%LOG%" 2>&1
rem video degli istruttori (servizio Palestra): si rifa' da solo se sono cambiati i corsi, le foto o i ruoli
echo [1b] Video degli istruttori >> "%LOG%"
echo %time:~0,8%  7/19 Video degli istruttori della palestra...
if exist "istruttori\Video-Istruttori.py" python "istruttori\Video-Istruttori.py" --se-cambiato >> "%LOG%" 2>&1

rem numeri della Pagina Facebook per il servizio Statistiche (facebook-stat.json); senza collegamento non fa nulla
echo [1c] Statistiche della Pagina Facebook >> "%LOG%"
echo %time:~0,8%  8/19 Statistiche della pagina Facebook...
if exist "Facebook-Statistiche.py" python "Facebook-Statistiche.py" >> "%LOG%" 2>&1

rem Avvisi del Comune (albo.json): di norma lo aggiorna Pubblica-Albo.bat 3 volte al giorno; qui si legge l'Albo
rem solo se albo.json manca o ha piu' di 8 ore (cosi' la pubblicazione resta veloce)
echo [1d] Avvisi del Comune (Albo pretorio) >> "%LOG%"
echo %time:~0,8%  9/19 Avvisi del Comune...
if exist "Albo.py" python Albo.py --se-vecchio 8 >> "%LOG%" 2>&1

rem posizioni sulla cartina (bacheca TV) degli indirizzi nuovi di supermercati, medici, veterinari, defibrillatori
echo [1f] Posizioni degli indirizzi (Coordinate.py) >> "%LOG%"
echo %time:~0,8%  10/19 Cartine e parcheggi...
if exist "Coordinate.py" python Coordinate.py >> "%LOG%" 2>&1

rem Parcheggi (parcheggi.json): parcheggi da OpenStreetMap (una volta alla settimana) + vie con le strisce blu (strisce-blu.json)
echo [1g] Parcheggi e strisce blu (Parcheggi.py) >> "%LOG%"
if exist "Parcheggi.py" python Parcheggi.py --se-vecchio 168 >> "%LOG%" 2>&1

rem Video dei servizi per la bacheca TV (riquadro "Video"): Video-TV.py comprime i video nuovi di Taglia\output
rem in video\ e scrive video\elenco.json, letto dalla TV (vedi Manuale-Video-TV.md)
echo [1h] Video dei servizi per la TV >> "%LOG%"
echo %time:~0,8%  11/19 Video per la TV...
if exist "Video-TV.py" python Video-TV.py >> "%LOG%" 2>&1

rem Voce narrante del tour della bacheca TV (OK sul titolo): Voce-TV.py legge Tour-TV.txt, rifa' solo le voci cambiate
rem in voce-tv\ e scrive voce-tv\tour.json, letto dalla TV (vedi Manuale-Voce-TV.md)
echo [1i] Voce del tour per la TV >> "%LOG%"
echo %time:~0,8%  12/19 Voci per la TV (di piu se ci sono testi o localita nuovi)...
python -c "import edge_tts" >nul 2>&1 || python -m pip install --quiet --disable-pip-version-check edge-tts >> "%LOG%" 2>&1
if exist "Voce-TV.py" python Voce-TV.py >> "%LOG%" 2>&1

rem Nati (nati.json): numeri ISTAT dei bambini nati a Putignano; l'ISTAT li aggiorna una volta al mese,
rem quindi si scaricano solo se nati.json ha piu' di 20 ore (una volta al giorno, con la pubblicazione del mattino)
echo [1e] Nati (ISTAT) >> "%LOG%"
echo %time:~0,8%  13/19 Nati (ISTAT)...
if exist "Nati.py" python Nati.py --se-vecchio 20 >> "%LOG%" 2>&1

echo [2] Workflow GitHub >> "%LOG%"
if exist "aggiorna-workflow.yml" (
  if not exist ".github\workflows" mkdir ".github\workflows"
  move /Y "aggiorna-workflow.yml" ".github\workflows\aggiorna.yml" >> "%LOG%" 2>&1
)
if exist ".github\workflows\aggiorna.yml" (echo workflow presente >> "%LOG%") else (echo WORKFLOW MANCANTE >> "%LOG%")

echo [3] Pulizia file superflui >> "%LOG%"
if exist "VerificaFonti.py" del /Q "VerificaFonti.py" >> "%LOG%" 2>&1
if exist "avvia.bat" del /Q "avvia.bat" >> "%LOG%" 2>&1
if exist "__pycache__" rmdir /S /Q "__pycache__" >> "%LOG%" 2>&1

echo [4] Git >> "%LOG%"
echo %time:~0,8%  14/19 Preparazione dei file per GitHub...
if not exist ".git" git init >> "%LOG%" 2>&1
git config user.name >nul 2>&1 || git config user.name "Sebastiano Mazzarisi"
git config user.email >nul 2>&1 || git config user.email "s.mazzarisi@mazzarisi.it"
git config core.autocrlf true
rem invii piu grandi (foto) senza blocchi della connessione HTTPS
git config http.postBuffer 524288000
git config http.lowSpeedLimit 1000
git config http.lowSpeedTime 120
git branch -M main >> "%LOG%" 2>&1
git remote get-url origin >nul 2>&1 && git remote set-url origin https://github.com/Sebastiano-Mazzarisi/putignano-utile.git || git remote add origin https://github.com/Sebastiano-Mazzarisi/putignano-utile.git
rem La cartella del PC e' la copia principale: ci si allinea alla versione online
rem (che il bot aggiorna ogni giorno) senza fondere i file, poi si pubblicano i file locali.
git fetch origin main >> "%LOG%" 2>&1 && git reset --mixed origin/main >> "%LOG%" 2>&1
rem si tolgono dal sito i file elencati in .gitignore (restano sul PC), poi si aggiunge il resto
rem (fino a 3 tentativi: Dropbox o l'antivirus possono tenere occupato per un attimo l'archivio di Git)
rem pubblicato.txt: data e ora di questa pubblicazione. Il controllo del passo 10 lo confronta con quello online
rem per essere sicuro che GitHub Pages abbia davvero pubblicato l'ultima versione (a volte resta indietro).
echo %date% %time%> pubblicato.txt
set PROVA=0
:aggiungi
set /a PROVA+=1
git rm -r -q --cached . >nul 2>&1
git add -A >> "%LOG%" 2>&1
if not errorlevel 1 goto controlla
git reset -q --mixed origin/main >> "%LOG%" 2>&1
if %PROVA% LSS 3 (echo Aggiunta dei file non riuscita, nuovo tentativo... >> "%LOG%" & timeout /t 10 /nobreak >nul & goto aggiungi)
echo AGGIUNTA DEI FILE NON RIUSCITA: nulla e' stato pubblicato >> "%LOG%"
goto finegit
:controlla
rem SICUREZZA: si pubblica solo se il sito e' completo (index.html presente e almeno 30 file);
rem altrimenti si annulla tutto, cosi' un errore non puo' mai svuotare il sito
set NFILE=0
for /f %%n in ('git ls-files ^| find /c /v ""') do set NFILE=%%n
git ls-files --error-unmatch index.html >nul 2>&1
if errorlevel 1 set NFILE=0
if %NFILE% LSS 30 (
  echo SICUREZZA: elenco dei file incompleto (%NFILE% file^), pubblicazione annullata >> "%LOG%"
  git reset -q --mixed origin/main >> "%LOG%" 2>&1
  goto finegit
)
git commit -m "Pubblicazione Putignano Utile %date%" >> "%LOG%" 2>&1
echo %time:~0,8%  15/19 Invio a GitHub (con file grandi o rete lenta può richiedere qualche minuto)...
git push -u origin main >> "%LOG%" 2>&1
if errorlevel 1 (echo PUSH FALLITO >> "%LOG%") else (echo PUSH OK >> "%LOG%")
:finegit
echo. >> "%LOG%"
echo [5] File nel repository: >> "%LOG%"
git ls-files >> "%LOG%" 2>&1
echo. >> "%LOG%"
echo [6] Lancio automatico (ogni mattina + decessi ogni 2 ore) >> "%LOG%"
echo %time:~0,8%  16/19 Attivita' pianificate di Windows (pubblicazione, necrologi, palestra)...
rem attivita' pianificate: "Pubblica" ogni mattina e "Decessi" ogni 2 ore; si riscrivono a ogni pubblicazione,
rem cosi' gli orari cambiati in Pianifica-Pubblica.ps1 entrano subito in vigore
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Pianifica-Pubblica.ps1" >> "%LOG%" 2>&1
echo %time:~0,8%  17/19 Campanello visitatori e ponte dei treni e dei voli...
echo [7] Campanello visitatori (avvio automatico + avvio) >> "%LOG%"
python Campanello.py --installa >> "%LOG%" 2>&1
echo [8] Tabellone treni (avvio automatico + avvio) >> "%LOG%"
python -m pip install --quiet --disable-pip-version-check truststore edge-tts >> "%LOG%" 2>&1
python Treni-Putignano.py --installa >> "%LOG%" 2>&1
echo %time:~0,8%  18/19 Immagini e testi per Facebook (si rifanno solo se qualcosa e' cambiato)...
echo [9] Immagini Facebook (si rifanno solo se mancano schede o sono cambiati i servizi) >> "%LOG%"
rem Facebook\Crea_Materiale.py --verifica: uscita 0 = tutto aggiornato; altrimenti si rifanno immagini e testi
if exist "Facebook\Crea_Materiale.py" (
  pushd Facebook
  python Crea_Materiale.py --verifica >> "%LOG%" 2>&1 || python Crea_Materiale.py >> "%LOG%" 2>&1
  popd
)
echo %time:~0,8%  19/19 Controllo finale avviato in sottofondo (se trova errori apre da solo il rapporto)...
echo [10] Controllo di file, dati, contatori e statistiche: avviato in sottofondo, esito in Controlli\ultimo.html >> "%LOG%"
rem il controllo aspetta che GitHub metta online il sito (1-5 minuti): gira in sottofondo, cosi' la finestra si chiude
rem subito; il suo registro e' Controlli\controllo-dopo-pubblica.txt e, se trova errori, apre il rapporto
if not exist "Controlli" mkdir "Controlli"
rem senza finestra (Nascosto.vbs): prima restava aperta una finestra nera vuota per tutta l'attesa
if exist "Controllo-Putignano.py" wscript //B //Nologo "%~dp0Nascosto.vbs" python Controllo-Putignano.py --solo-file --dopo-pubblica --registro Controlli\controllo-dopo-pubblica.txt
echo ===== FINE ===== >> "%LOG%"
exit /b

:chiudi
findstr /C:"PUSH OK" "%LOG%" >nul && (echo Pubblicazione completata. Il sito si aggiorna entro 1-2 minuti.) || (echo ATTENZIONE: invio a GitHub non riuscito, vedi Pubblica-log.txt)
timeout /t 5 >nul 2>&1
