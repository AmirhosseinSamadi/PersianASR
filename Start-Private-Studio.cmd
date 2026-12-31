@echo off
setlocal
cd /d "%~dp0"
"%~dp0.venv312\Scripts\python.exe" -I -B "%~dp0releases\private\4212a076eda06450\Studio\launch.py" %*
if errorlevel 1 (
  echo Could not start Studio. See the error above.
  pause
  exit /b 1
)
