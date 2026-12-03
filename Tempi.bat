@echo off
rem Tempi.bat - Putignano Utile
rem Scarica i tempi di permanenza, crea Tempi.csv e Tempi.html e apre la tabella.
chcp 65001 >nul
cd /d "%~dp0"
echo Scarico i tempi di permanenza di Putignano Utile...
python Tempi.py
if errorlevel 1 (
  echo.
  echo Si e' verificato un errore: controlla la connessione a Internet e riprova.
  pause
  exit /b 1
)
start "" "%~dp0Tempi.html"
