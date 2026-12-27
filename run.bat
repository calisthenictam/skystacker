@echo off
cd /d "%~dp0"
if not exist .venv\ready (
  echo First start: installing. This needs internet and can take a few minutes.
  python -m venv .venv 2>nul || py -3 -m venv .venv || goto fail
  .venv\Scripts\python -m pip install -r requirements.txt || goto fail
  echo ok> .venv\ready
)
.venv\Scripts\python -m skystacker %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo Something went wrong. Check that 64-bit Python is installed and on PATH.
pause
exit /b 1
