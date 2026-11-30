@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto setup
".venv\Scripts\python.exe" -c "import cv2,numpy,customtkinter,PIL" >nul 2>nul
if errorlevel 1 goto setup
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0launcher.py"
exit /b 0
:setup
echo Lan dau: chay CAI_DAT.cmd de cai moi truong, sau do mo lai tool.
pause
