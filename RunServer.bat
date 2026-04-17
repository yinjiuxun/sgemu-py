@echo off
cd /d "%~dp0"
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
  "%LocalAppData%\Programs\Python\Python312\python.exe" main.py
) else (
  echo Python 3.12 not found at %%LocalAppData%%\Programs\Python\Python312\python.exe
  echo Install Python 3.12 or adjust this script, then run: pip install -r requirements.txt
  pause
  exit /b 1
)
