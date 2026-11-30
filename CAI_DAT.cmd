@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -c "import sys; raise SystemExit(sys.version_info < (3,11))" >nul 2>nul
if errorlevel 1 goto python_missing
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Da cai xong. Mo VietGang SwordXStaff.cmd de vao app.
pause
exit /b 0
:python_missing
echo Can cai Python 3.11 tro len va chon Add Python to PATH.
echo Sau khi cai, dong cua so nay va mo lai CAI_DAT.cmd.
pause
exit /b 1
:failed
echo Cai dat chua thanh cong. Kiem tra ket noi mang va thong bao o tren.
pause
exit /b 1
