@echo off
rem Macskattinto indito (konzol nelkul)
cd /d "%~dp0"

py -3 -c "import PIL" >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 "%~dp0app.py"
  exit /b
)

python -c "import PIL" >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%~dp0app.py"
  exit /b
)

echo Nem talaltam olyan Pythont, amelyben van Pillow (PIL).
echo Telepites:  py -3 -m pip install pillow
pause
