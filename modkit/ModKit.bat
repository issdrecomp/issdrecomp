@echo off
rem Abre o ISS ModKit no navegador. Requer Python 3.11+.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 -m issmodkit %*) || (python -m issmodkit %*)
if errorlevel 1 pause
