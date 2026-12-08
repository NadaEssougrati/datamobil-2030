@echo off
REM DataMobil-2030 : double-cliquer sur ce fichier (Windows) pour lancer l'application
cd /d "%~dp0"
echo Installation des bibliotheques (la premiere fois seulement, environ 1 minute)...
python -m pip install -r requirements.txt
echo.
echo Demarrage du serveur. Le navigateur va s'ouvrir sur http://127.0.0.1:8000
echo (le premier calcul peut prendre 1 a 2 minutes). Pour arreter : Ctrl+C
start "" http://127.0.0.1:8000
python -m uvicorn api.main:app --reload
pause
