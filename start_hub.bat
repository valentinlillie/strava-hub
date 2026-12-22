@echo off
SETLOCAL ENABLEDELAYEDEXPANSION
TITLE Strava Hub
color 0A

cd /d "%~dp0"

echo ============================================================
echo                    Lancement de Strava Hub
echo ============================================================
echo Interface Web:  http://127.0.0.1:5000/
echo ============================================================
echo.

set "PY_CMD="

where py >nul 2>nul
if errorlevel 1 goto TRY_PYTHON
py -3 -c "import sys" >nul 2>nul
if errorlevel 1 goto TRY_PYTHON
set "PY_CMD=py -3"
echo [SYSTEM] Python Launcher py -3 detecte et valide.
goto CHECK_DEPS

:TRY_PYTHON
where python >nul 2>nul
if errorlevel 1 goto TRY_PYTHON3
python -c "import sys" >nul 2>nul
if errorlevel 1 goto TRY_PYTHON3
set "PY_CMD=python"
echo [SYSTEM] python detecte et valide.
goto CHECK_DEPS

:TRY_PYTHON3
where python3 >nul 2>nul
if errorlevel 1 goto NO_PYTHON
python3 -c "import sys" >nul 2>nul
if errorlevel 1 goto NO_PYTHON
set "PY_CMD=python3"
echo [SYSTEM] python3 detecte et valide.
goto CHECK_DEPS

:NO_PYTHON
echo.
echo [ERREUR] Aucun Python valide detecte.
echo          Installez Python depuis https://www.python.org/downloads/
echo          (cochez Add Python to PATH)
echo.
pause
exit /b 1

:CHECK_DEPS
echo [CHECK] Verification de Flask...
call %PY_CMD% -c "import flask, requests, dotenv, openpyxl, pandas, garminconnect" >nul 2>nul
if errorlevel 1 goto INSTALL_DEPS
echo [OK] Bibliotheques deja installees.
goto RUN_SERVER

:INSTALL_DEPS
echo [INSTALL] Installation des bibliotheques. Patiente 1 a 2 minutes...
echo.
call %PY_CMD% -m pip install -r requirements.txt --disable-pip-version-check --no-warn-script-location
if errorlevel 1 goto INSTALL_FAIL
call %PY_CMD% -c "import flask, requests, dotenv" >nul 2>nul
if errorlevel 1 goto INSTALL_FAIL
echo [OK] Bibliotheques installees.
goto RUN_SERVER

:INSTALL_FAIL
echo.
echo [ERREUR] Impossible d'installer les bibliotheques.
echo          Essaie dans cette meme fenetre :
echo          %PY_CMD% -m pip install -r requirements.txt
echo.
pause
exit /b 1

:RUN_SERVER
echo.
echo [OK] Python : %PY_CMD%
echo [SERVER] Demarrage de Strava Hub...
echo [INFO] Attends la ligne "Running on http://127.0.0.1:5000"
echo [INFO] Le navigateur va s'ouvrir juste apres.
echo [INFO] Ctrl+C pour arreter.
echo.

call %PY_CMD% app.py

echo.
echo [INFO] Serveur arrete.
pause
