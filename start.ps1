# Create venv, activate, install deps, and run bot
if (-not (Test-Path -Path ".\venv")) {
    python -m venv venv
}
# Bypass execution policy for this session to activate
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\venv\Scripts\Activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python bot.py
