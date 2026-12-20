@echo off
REM Prende i prezzi da idealo e li pubblica sul sito (GitHub Pages).
REM Lo lancia ogni giorno l'Utilita di pianificazione: vedi installa_aggiornamento.bat
cd /d "%~dp0"
echo ==== %date% %time% ==== >> aggiornamento.log
git pull -q >> aggiornamento.log 2>&1
python scraper_prezzi.py --browser >> aggiornamento.log 2>&1
if errorlevel 1 python scraper_prezzi.py >> aggiornamento.log 2>&1
git add prezzi.json index.html >> aggiornamento.log 2>&1
git diff --cached --quiet || git commit -q -m "Prezzi aggiornati %date%" >> aggiornamento.log 2>&1
git push -q >> aggiornamento.log 2>&1
