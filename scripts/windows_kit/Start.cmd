@echo off
setlocal
cd /d "%~dp0"
if defined PERSIANASR_PYTHON goto explicit
py -3.12 -I -B launch.py
goto finish
:explicit
"%PERSIANASR_PYTHON%" -I -B launch.py
:finish
if errorlevel 1 (
  echo Install 64-bit Python 3.12 or set PERSIANASR_PYTHON to its full path.
  pause
  exit /b 1
)
