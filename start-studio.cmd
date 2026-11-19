@echo off
setlocal
cd /d "%~dp0"
set "STUDIO_EXE=%PERSIANASR_PYTHON%"
if defined STUDIO_EXE goto selected
set "STUDIO_EXE=.venv-verify\Scripts\python.exe"
if not exist "%STUDIO_EXE%" (
  echo Reference interpreter missing. Set PERSIANASR_PYTHON explicitly; no fallback attempted.
  exit /b 1
)
:selected
if not exist "%STUDIO_EXE%" (
  echo Selected interpreter does not exist; no fallback attempted.
  exit /b 1
)
echo Starting local PersianASR Studio. Keep this terminal open; press Ctrl+C to stop.
"%STUDIO_EXE%" -B -m persianasr.studio_launcher %*
exit /b %errorlevel%
