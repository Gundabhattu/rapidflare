@echo off
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 goto fail
py app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Could not start the demo. Check Python installation and the error above.
pause
