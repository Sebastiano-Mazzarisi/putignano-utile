@echo off
rem Controllo-Putignano.bat - controllo completo di Putignano Utile (vedi Manuale-Controllo-Putignano.md)
rem Alla fine apre il rapporto (Controlli\ultimo.html) con il confronto con il controllo precedente.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
python -c "import playwright" >nul 2>&1 || (echo Installo Playwright, solo la prima volta... & python -m pip install --quiet playwright)
where python >nul 2>&1
if errorlevel 1 (py Controllo-Putignano.py %*) else (python Controllo-Putignano.py %*)
echo.
pause
