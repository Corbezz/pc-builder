@echo off
REM Fai doppio clic una volta sola: crea un'attivita che aggiorna i prezzi ogni giorno alle 9:00
cd /d "%~dp0"
pip install requests beautifulsoup4
schtasks /Create /F /SC DAILY /ST 09:00 /TN "PC Builder - aggiorna prezzi" /TR "\"%~dp0aggiorna_prezzi.bat\""
echo.
echo Fatto! I prezzi si aggiorneranno ogni giorno alle 9:00 (se il PC e acceso).
echo Per toglierlo: schtasks /Delete /TN "PC Builder - aggiorna prezzi" /F
pause
