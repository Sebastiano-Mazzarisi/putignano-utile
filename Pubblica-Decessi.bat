@echo off
rem Pubblica-Decessi.bat - Putignano Utile
rem Aggiorna l'elenco dei decessi (Aggiorna_Decessi.py) e pubblica su GitHub SOLO decessi.json e le foto (foto-decessi):
rem le altre modifiche in corso nella cartella non vengono pubblicate.
rem Lanciato in automatico ogni 2 ore (7:10-21:10) dall'attivita' pianificata "Putignano Utile - Decessi"
rem (creata da Pianifica-Pubblica.ps1). Si puo' anche lanciare a mano con un doppio clic.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
set LOG=%~dp0Pubblica-Decessi-log.txt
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
echo ===== Decessi %date% %time% ===== > "%LOG%"
echo Putignano Utile - aggiornamento decessi in corso, attendere...

set PY=python
where python >nul 2>&1 || set PY=py
echo [1] Ricerca decessi >> "%LOG%"
%PY% Aggiorna_Decessi.py >> "%LOG%" 2>&1
if errorlevel 1 (echo AGGIORNAMENTO NON RIUSCITO >> "%LOG%" & goto fine)

echo [2] Pubblicazione di decessi.json e foto >> "%LOG%"
set TENTATIVO=0
:pubblica
set /a TENTATIVO+=1
rem ci si allinea alla versione online senza toccare i file del PC, poi si pubblicano solo decessi.json e le foto
git fetch origin main >> "%LOG%" 2>&1
git reset --mixed origin/main >> "%LOG%" 2>&1
git add decessi.json >> "%LOG%" 2>&1
if exist foto-decessi git add -A foto-decessi >> "%LOG%" 2>&1
git diff --cached --quiet && (echo Nessuna novita' da pubblicare >> "%LOG%" & goto fine)
rem SICUREZZA: si pubblica solo se il sito resta completo (index.html presente e almeno 30 file)
set NFILE=0
for /f %%n in ('git ls-files ^| find /c /v ""') do set NFILE=%%n
git ls-files --error-unmatch index.html >nul 2>&1
if errorlevel 1 set NFILE=0
if %NFILE% LSS 30 (echo SICUREZZA: elenco dei file incompleto, pubblicazione annullata >> "%LOG%" & goto fine)
git commit -m "Aggiornamento decessi %date% %time:~0,5%" >> "%LOG%" 2>&1
git push origin main >> "%LOG%" 2>&1
if not errorlevel 1 (echo PUSH OK >> "%LOG%" & goto fine)
if %TENTATIVO% LSS 3 (echo Invio rifiutato, nuovo tentativo... >> "%LOG%" & timeout /t 20 >nul & goto pubblica)
echo PUSH FALLITO >> "%LOG%"

:fine
echo ===== FINE ===== >> "%LOG%"
exit /b

:chiudi
