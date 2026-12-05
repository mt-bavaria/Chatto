
@echo off
title Chatto

REM Ordner der Chatto-Anwendung ermitteln
set "APP_DIR=%~dp0.."

REM Python 3.12 Installationspfad ermitteln
for /f "delims=" %%P in ('py -3.12 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON=%%P"

REM Prüfen, ob Python gefunden wurde
if not defined PYTHON (
    echo Python 3.12 wurde nicht gefunden!
    pause
    exit /b 1
)

REM Python.exe durch pythonw.exe ersetzen
set "PYTHONW=%PYTHON:python.exe=pythonw.exe%"

if not exist "%PYTHONW%" (
    echo pythonw.exe wurde nicht gefunden!
    pause
    exit /b 1
)

REM Chatto starten
start "" "%PYTHONW%" "%APP_DIR%\Chatto_GUI.py"

exit /b 0
