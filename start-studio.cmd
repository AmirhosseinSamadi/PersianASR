@echo off
setlocal
cd /d "%~dp0"
set "STUDIO_EXE=.venv312\Scripts\python.exe"
if not exist "%STUDIO_EXE%" set "STUDIO_EXE=.venv\Scripts\python.exe"
if not exist "%STUDIO_EXE%" (
  echo Install the project into a supported Python virtual environment first. See README.md.
  exit /b 1
)
echo Starting local PersianASR Studio. Keep this terminal open; press Ctrl+C to stop.
"%STUDIO_EXE%" -m persianasr studio --config "configs\whisper-long-cpu.json" --output "outputs\studio-data" --port 8765
endlocal
