@echo off
rem Starts NoteCraft and opens it in your browser. Keep this window open while you work.
cd /d "%~dp0"
title NoteCraft
rem This folder's own environment when it has one; otherwise the Python that already
rem runs NoteCraft on this computer. Only a computer with neither is set up (a download).
if exist ".venv\Scripts\python.exe" goto venv
python -c "import fastapi, uvicorn, jinja2" >nul 2>&1
if errorlevel 1 goto setup
python run_studio.py
goto done
:setup
py -3.13 scripts\setup.py
if errorlevel 1 (
    pause
    exit /b 1
)
:venv
".venv\Scripts\python.exe" run_studio.py
:done
if errorlevel 1 pause
