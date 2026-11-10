@echo off
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

title Tax and Accounting Law Radar - Manager Edition
echo ========================================================
echo   TAX AND ACCOUNTING LAW RADAR - MANAGER EDITION
echo ========================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Khoi tao moi truong ao .venv...
    python -m venv .venv
)

echo [2/3] Kiem tra va cai dat thu vien...
if exist ".venv\Scripts\pip.exe" (
    .venv\Scripts\pip.exe install -r requirements.txt
) else (
    pip install -r requirements.txt
)

echo.
echo [3/3] Dang khoi chay may chu tai http://127.0.0.1:5055 ...
echo Trinh duyet web se tu dong mo sau 1.5 giay.
echo Nhan Ctrl+C trong cua so nay de dung may chu.
echo.

if exist ".venv\Scripts\python.exe" (
    .venv\Scripts\python.exe app.py
) else (
    python app.py
)

pause
