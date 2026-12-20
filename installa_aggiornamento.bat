@echo off
REM Doppio clic una volta sola: prepara tutto e crea l'attivita giornaliera (ore 9:00)
cd /d "%~dp0"
python -m pip install requests beautifulsoup4 playwright
python -m playwright install chromium
schtasks /Create /F /SC DAILY /ST 09:00 /TN "PC Builder - aggiorna prezzi" /TR "\"%~dp0aggiorna_prezzi.bat\""
echo.
echo Fatto! Ogni giorno alle 9:00 i prezzi si aggiornano e vanno sul sito (se il PC e acceso).
echo Per toglierlo: schtasks /Delete /TN "PC Builder - aggiorna prezzi" /F
pause
