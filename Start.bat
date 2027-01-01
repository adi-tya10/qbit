@echo off
setlocal
cd /d "%~dp0"
py -3.12 -V >nul 2>&1
if not errorlevel 1 goto py312
python -c "import sys; sys.exit(sys.version_info < (3,12))" >nul 2>&1
if not errorlevel 1 goto native
py -3 -V >nul 2>&1
if not errorlevel 1 goto fallback
echo Please install Python 3.12 for Windows x64 from python.org.
echo Select Add Python to PATH during installation.
pause
exit /b 1
:py312
py -3.12 Start.py
goto done
:native
python Start.py
goto done
:fallback
py -3 Start.py
:done
if errorlevel 1 pause
