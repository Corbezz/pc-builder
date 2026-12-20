@echo off
REM Aggiorna i prezzi della pagina. Lo lancia da solo l'Utilita di pianificazione (vedi installa_aggiornamento.bat)
cd /d "%~dp0"
python scraper_prezzi.py >> aggiornamento.log 2>&1
