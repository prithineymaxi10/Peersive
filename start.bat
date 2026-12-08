@echo off
cd /d "%~dp0"
if not exist .venv (py -3 -m venv .venv)
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt -r requirements-build.txt
python launcher.py %*
pause
