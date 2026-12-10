@echo off
rem Pubblica-Palestra.bat - Putignano Utile
rem Ogni ora controlla se l'orario settimanale della palestra (PDF su Google Drive, data nel titolo) e' cambiato
rem (Controlla-Palestra.py). Se e' cambiato ricostruisce tutti i dati (aggiorna_dati.py: orari, PDF della settimana,
rem istruttori e tutto il resto) e pubblica su GitHub SOLO i file dei dati: dati.json, joyfit-settimana.pdf, tv.json.
rem Le altre modifiche in corso nella cartella non vengono pubblicate.
rem Lanciato in automatico ogni ora dall'attivita' pianificata "Putignano Utile - Palestra" (creata da Pianifica-Pubblica.ps1).
rem Si puo' anche lanciare a mano con un doppio clic.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
set LOG=%~dp0Pubblica-Palestra-log.txt
echo ===== Palestra %date% %time% ===== > "%LOG%"
echo Putignano Utile - controllo orario della palestra, attendere...

set PY=python
where python >nul 2>&1 || set PY=py
echo [1] Controllo orario >> "%LOG%"
%PY% Controlla-Palestra.py %1 >> "%LOG%" 2>&1
if errorlevel 10 goto ricostruisci
if errorlevel 1 (echo CONTROLLO NON RIUSCITO >> "%LOG%" & goto fine)
goto fine

:ricostruisci
echo [2] Ricostruzione di tutti i dati >> "%LOG%"
%PY% aggiorna_dati.py >> "%LOG%" 2>&1
if errorlevel 1 (echo AGGIORNAMENTO NON RIUSCITO >> "%LOG%" & goto fine)

echo [3] Pubblicazione dei dati >> "%LOG%"
set TENTATIVO=0
:pubblica
set /a TENTATIVO+=1
rem ci si allinea alla versione online senza toccare i file del PC, poi si pubblicano solo i file dei dati
git fetch origin main >> "%LOG%" 2>&1
git reset --mixed origin/main >> "%LOG%" 2>&1
git add dati.json >> "%LOG%" 2>&1
if exist joyfit-settimana.pdf git add joyfit-settimana.pdf >> "%LOG%" 2>&1
if exist tv.json git add tv.json >> "%LOG%" 2>&1
git diff --cached --quiet && (echo Nessuna novita' da pubblicare >> "%LOG%" & goto fine)
git commit -m "Nuovo orario palestra %date% %time:~0,5%" >> "%LOG%" 2>&1
git push origin main >> "%LOG%" 2>&1
if not errorlevel 1 (echo PUSH OK >> "%LOG%" & goto fine)
if %TENTATIVO% LSS 3 (echo Invio rifiutato, nuovo tentativo... >> "%LOG%" & timeout /t 20 >nul & goto pubblica)
echo PUSH FALLITO >> "%LOG%"

:fine
echo ===== FINE ===== >> "%LOG%"
