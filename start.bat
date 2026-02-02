@echo off
REM Create venv if missing, activate and install requirements, then start bot
if not exist venv (
    python -m venv venv
)
call venv\Scripts\activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python bot.py
pause
