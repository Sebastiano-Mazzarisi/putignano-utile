@echo off
rem .Pubblica-Veloce.bat - Putignano Utile
rem Pubblicazione VELOCE: manda su GitHub solo i file che hai cambiato (index.html, voce.js, un .json...),
rem senza ricalcolare dati, video, voci, immagini Facebook, attivita' pianificate e controllo finale.
rem Da usare per le piccole modifiche (una virgola, un testo). Per il resto si usa .Pubblica.bat.
rem dati.json NON viene inviato: lo aggiorna ogni giorno il bot di GitHub e quello del PC puo' essere piu' vecchio.
rem Manuale: Manuale-Pubblica-Veloce.md
chcp 65001 >nul
rem senza, con un elenco di file piu' lungo dello schermo Git si ferma e aspetta il tasto Q
set GIT_PAGER=cat
cd /d "%~dp0"
set LOG=%~dp0Pubblica-Veloce-log.txt
rem PROVE DI GIULIA: se Giulia o la pagina sono cambiate si provano prima di pubblicare; se una prova non riesce non si pubblica niente.
rem ".Pubblica-Veloce.bat senza-prove" pubblica lo stesso
if /i "%~1"=="senza-prove" goto provato
set PYTHONIOENCODING=utf-8
python Prove-Giulia.py --se-serve
if not errorlevel 1 goto provato
echo ===== Pubblicazione veloce %date% %time% ===== > "%LOG%"
echo PROVE NON RIUSCITE: non ho pubblicato niente >> "%LOG%"
echo ===== FINE ===== >> "%LOG%"
echo.
echo NON HO PUBBLICATO: le prove di Giulia hanno trovato un errore (vedi qui sopra). Il sito resta com'era.
timeout /t 60 >nul 2>&1
exit /b 1
:provato
rem stesso blocco degli altri programmi di pubblicazione: uno solo alla volta usa Git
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
echo ===== Pubblicazione veloce %date% %time% ===== > "%LOG%"
echo Putignano Utile - pubblicazione veloce, attendere...
set TENTATIVO=0
:pubblica
set /a TENTATIVO+=1
rem ci si allinea alla versione online senza toccare i file del PC
git fetch origin main >> "%LOG%" 2>&1
git reset -q --mixed origin/main >> "%LOG%" 2>&1
rem tutti i file cambiati (nuovi, modificati, cancellati), tranne dati.json che resta quello online e il registro di questa pubblicazione
git add -A >> "%LOG%" 2>&1
git reset -q origin/main -- dati.json Pubblica-Veloce-log.txt >> "%LOG%" 2>&1
git diff --cached --quiet && (echo Nessuna modifica da pubblicare. & echo Nessuna modifica da pubblicare >> "%LOG%" & goto fine)
echo.
echo File che vengono pubblicati:
git diff --cached --name-status
git diff --cached --name-status >> "%LOG%" 2>&1
rem SICUREZZA: si pubblica solo se il sito resta completo (index.html presente e almeno 30 file)
set NFILE=0
for /f %%n in ('git ls-files ^| find /c /v ""') do set NFILE=%%n
git ls-files --error-unmatch index.html >nul 2>&1
if errorlevel 1 set NFILE=0
if %NFILE% LSS 30 (echo SICUREZZA: elenco dei file incompleto, pubblicazione annullata >> "%LOG%" & git reset -q --mixed origin/main & goto fine)
git commit -q -m "Pubblicazione veloce %date% %time:~0,5%" >> "%LOG%" 2>&1
echo.
echo Invio a GitHub...
git push origin main >> "%LOG%" 2>&1
if not errorlevel 1 (echo PUSH OK >> "%LOG%" & goto fine)
if %TENTATIVO% LSS 3 (echo Invio rifiutato, nuovo tentativo... >> "%LOG%" & timeout /t 15 >nul & goto pubblica)
echo PUSH FALLITO >> "%LOG%"

:fine
echo ===== FINE ===== >> "%LOG%"
exit /b

:chiudi
echo.
findstr /C:"PUSH OK" "%LOG%" >nul && (echo Pubblicazione completata: il sito si aggiorna in 1-3 minuti, poi Ctrl+F5.) || (findstr /C:"Nessuna modifica" "%LOG%" >nul || echo ATTENZIONE: invio a GitHub non riuscito, vedi Pubblica-Veloce-log.txt)
timeout /t 8 >nul 2>&1
