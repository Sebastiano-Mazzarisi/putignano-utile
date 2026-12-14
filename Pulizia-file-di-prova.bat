@echo off
rem Pulizia-file-di-prova.bat - Putignano Utile
rem Sposta i file e le cartelle di prova (copie, anteprime, prototipi superati) da Servizi in
rem C:\Dropbox\Prog\Servizi-da-cancellare. Niente viene cancellato: controllato che il sito funzioni,
rem si cancella a mano quella cartella. Tutto e' comunque anche nella copia di sicurezza dell'11/12/2026.
rem Al prossimo .Pubblica.bat i file spostati spariscono anche dal sito online.
chcp 65001 >nul
cd /d "%~dp0"
set DEST=C:\Dropbox\Prog\Servizi-da-cancellare
if not exist "%DEST%" mkdir "%DEST%"
echo Sposto i file di prova in %DEST% ...
if exist "index - Copia.html" (move "index - Copia.html" "%DEST%\" >nul && echo   spostato: index - Copia.html) else (echo   gia' assente: index - Copia.html)
if exist "Index-test.html" (move "Index-test.html" "%DEST%\" >nul && echo   spostato: Index-test.html) else (echo   gia' assente: Index-test.html)
if exist "putignano_utile_index_html_con_suggerimenti_1.html" (move "putignano_utile_index_html_con_suggerimenti_1.html" "%DEST%\" >nul && echo   spostato: putignano_utile_index_html_con_suggerimenti_1.html) else (echo   gia' assente: putignano_utile_index_html_con_suggerimenti_1.html)
if exist "New.html" (move "New.html" "%DEST%\" >nul && echo   spostato: New.html) else (echo   gia' assente: New.html)
if exist "_render_parcheggio" (move "_render_parcheggio" "%DEST%\" >nul && echo   spostato: _render_parcheggio) else (echo   gia' assente: _render_parcheggio)
if exist "_render_parcheggio_final" (move "_render_parcheggio_final" "%DEST%\" >nul && echo   spostato: _render_parcheggio_final) else (echo   gia' assente: _render_parcheggio_final)
if exist "build_parcheggio_spec.py" (move "build_parcheggio_spec.py" "%DEST%\" >nul && echo   spostato: build_parcheggio_spec.py) else (echo   gia' assente: build_parcheggio_spec.py)
if exist "istruttori - Copia" (move "istruttori - Copia" "%DEST%\" >nul && echo   spostato: istruttori - Copia) else (echo   gia' assente: istruttori - Copia)
if exist "Claude outputs" (move "Claude outputs" "%DEST%\" >nul && echo   spostato: Claude outputs) else (echo   gia' assente: Claude outputs)
if exist "Segui_Treno.html" (move "Segui_Treno.html" "%DEST%\" >nul && echo   spostato: Segui_Treno.html) else (echo   gia' assente: Segui_Treno.html)
if exist "Segui_Treno.py" (move "Segui_Treno.py" "%DEST%\" >nul && echo   spostato: Segui_Treno.py) else (echo   gia' assente: Segui_Treno.py)
if exist "Tabellone_Bari_Palese.py" (move "Tabellone_Bari_Palese.py" "%DEST%\" >nul && echo   spostato: Tabellone_Bari_Palese.py) else (echo   gia' assente: Tabellone_Bari_Palese.py)
if exist "Tabellone_Putignano.html" (move "Tabellone_Putignano.html" "%DEST%\" >nul && echo   spostato: Tabellone_Putignano.html) else (echo   gia' assente: Tabellone_Putignano.html)
if exist "Tabellone_Putignano.py" (move "Tabellone_Putignano.py" "%DEST%\" >nul && echo   spostato: Tabellone_Putignano.py) else (echo   gia' assente: Tabellone_Putignano.py)
if exist "tabellone_aerei.html" (move "tabellone_aerei.html" "%DEST%\" >nul && echo   spostato: tabellone_aerei.html) else (echo   gia' assente: tabellone_aerei.html)
if exist "aereo3d.glb" (move "aereo3d.glb" "%DEST%\" >nul && echo   spostato: aereo3d.glb) else (echo   gia' assente: aereo3d.glb)
if exist "treno3d.glb" (move "treno3d.glb" "%DEST%\" >nul && echo   spostato: treno3d.glb) else (echo   gia' assente: treno3d.glb)
echo.
echo Fatto. Controlla il sito; quando sei sicuro puoi cancellare la cartella %DEST%.
pause
