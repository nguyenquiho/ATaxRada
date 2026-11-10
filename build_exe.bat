@echo off
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

title Build Executable - Tax and Accounting Law Radar
echo ========================================================
echo   BUILDING EXECUTABLE: TAX AND ACCOUNTING LAW RADAR
echo ========================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [*] Tao moi truong ao .venv...
    python -m venv .venv
)

echo [*] Cai dat va cap nhat thu vien can thiet...
if exist ".venv\Scripts\pip.exe" (
    .venv\Scripts\pip.exe install -r requirements.txt
    .venv\Scripts\pip.exe install pyinstaller
) else (
    pip install -r requirements.txt
    pip install pyinstaller
)

echo.
echo [*] Tien hanh dong goi file ATaxRadar.exe (kem icon chim hac)...
if exist ".venv\Scripts\pyinstaller.exe" (
    .venv\Scripts\pyinstaller.exe --noconfirm --clean --onefile --console --icon="app_icon.ico" --name "ATaxRadar" app.py
) else (
    pyinstaller --noconfirm --clean --onefile --console --icon="app_icon.ico" --name "ATaxRadar" app.py
)

if errorlevel 1 (
    echo.
    echo [LOI] Dong goi that bai! Vui long kiem tra thong bao loi ben tren.
    pause
    exit /b 1
)

copy /y "CaiDat_TaxRadar.bat" "dist\CaiDat_TaxRadar.bat" >nul
if exist "tax_radar_data.db" (
    copy /y "tax_radar_data.db" "dist\tax_radar_data.db" >nul
)
if exist "app_icon.ico" (
    copy /y "app_icon.ico" "dist\app_icon.ico" >nul
)

echo.
echo =======================================================================
echo [THANH CONG] File thuc thi da duoc dong goi hoan tat!
echo.
echo Thu muc dong goi: %~dp0dist\
echo   - ATaxRadar.exe       : File chay truc tiep, tu cai vao D:\TaxRadar
echo   - CaiDat_TaxRadar.bat : Script 1-click cai dat vao D:\TaxRadar
echo   - tax_radar_data.db   : Du lieu 59 van ban mau da cao san
echo.
echo Ban chi can copy thu muc 'dist' hoac rieng file ATaxRadar.exe sang may
echo vo ban. Khi chay, ung dung se tu dong mac dinh cai dat va luu du lieu tai D:\TaxRadar!
echo =======================================================================
echo.
pause
