@echo off
rem Backup-Putignano.bat - copia di sicurezza completa di Putignano Utile (vedi Manuale-Backup-Putignano.md)
rem Usa lo stesso blocco di .Pubblica.bat: non parte mentre una pubblicazione sta usando Git, e viceversa.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
if not exist "C:\Temp" mkdir "C:\Temp"
set LOCKF=C:\Temp\Putignano-Utile-git.lock
set ATTESA=0
:attesa
set ENTRATO=
2>nul (9>"%LOCKF%" (set ENTRATO=1& call :lavoro %*))
if defined ENTRATO goto fine
set /a ATTESA+=1
if %ATTESA%==1 echo Una pubblicazione e' in corso: attendo che finisca...
if %ATTESA% GTR 360 (echo Attesa troppo lunga: copia annullata & goto fine)
timeout /t 5 /nobreak >nul
goto attesa

:lavoro
where python >nul 2>&1
if errorlevel 1 (py Backup-Putignano.py %*) else (python Backup-Putignano.py %*)
exit /b

:fine
timeout /t 15 >nul 2>&1
