@echo off
rem .Controllo-Putignano.bat - controllo di Putignano Utile (vedi Manuale-Controllo-Putignano.md)
rem Senza parametri: controllo RAPIDO (circa 3 minuti: file, dati, app come telefono, ricerca, Giulia; senza PDF e prove lunghe).
rem ".Controllo-Putignano.bat completo": controllo COMPLETO (circa 11 minuti: anche PC, PDF, frecce, treni, voli, sito online).
rem Alla fine apre il rapporto (Controlli\ultimo.html) con il confronto con il controllo precedente dello stesso tipo.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
python -c "import playwright" >nul 2>&1 || (echo Installo Playwright, solo la prima volta... & python -m pip install --quiet playwright)
set MODO=--rapido
if /i "%~1"=="completo" (set MODO=& shift)
where python >nul 2>&1
if errorlevel 1 (py Controllo-Putignano.py %MODO% %1 %2 %3) else (python Controllo-Putignano.py %MODO% %1 %2 %3)
echo.
pause
