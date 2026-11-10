@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

title Cai dat Tax & Accounting Law Radar vao D:\TaxRadar
echo ========================================================
echo   CÀI ĐẶT TAX & ACCOUNTING LAW RADAR (MANAGER EDITION)
echo ========================================================
echo.

set "TARGET_DIR=D:\TaxRadar"
if not exist "D:\" (
    echo [Chu y] May khong co o dia D. Tu dong chuyen sang C:\TaxRadar
    set "TARGET_DIR=C:\TaxRadar"
)

echo [1/3] Đang tạo thư mục hệ thống tại: %TARGET_DIR% ...
if not exist "%TARGET_DIR%" mkdir "%TARGET_DIR%"

echo [2/3] Đang sao chép file thực thi và cơ sở dữ liệu...
set "EXE_NAME=ATaxRadar.exe"
if exist "ATaxRadar.exe" (
    copy /y "ATaxRadar.exe" "%TARGET_DIR%\ATaxRadar.exe" >nul
) else if exist "TaxRadar.exe" (
    copy /y "TaxRadar.exe" "%TARGET_DIR%\ATaxRadar.exe" >nul
) else if exist "TaxLawRadar.exe" (
    copy /y "TaxLawRadar.exe" "%TARGET_DIR%\ATaxRadar.exe" >nul
) else (
    echo [Loi] Khong tim thay file ATaxRadar.exe cung thu muc!
    pause
    exit /b 1
)

if exist "tax_radar_data.db" (
    if not exist "%TARGET_DIR%\tax_radar_data.db" (
        copy /y "tax_radar_data.db" "%TARGET_DIR%\tax_radar_data.db" >nul
    )
)

if exist "app_icon.ico" (
    copy /y "app_icon.ico" "%TARGET_DIR%\app_icon.ico" >nul
)

echo [3/3] Đang tạo biểu tượng lối tắt ngoài màn hình Desktop...
powershell -NoProfile -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut(\"$([Environment]::GetFolderPath('Desktop'))\ATaxRadar.lnk\"); $Shortcut.TargetPath = '%TARGET_DIR%\%EXE_NAME%'; $Shortcut.WorkingDirectory = '%TARGET_DIR%'; $Shortcut.IconLocation = '%TARGET_DIR%\%EXE_NAME%,0'; $Shortcut.Description = 'ATaxRadar - Accounting & Tax Law Radar'; $Shortcut.Save()"

echo.
echo ========================================================
echo [HOÀN TẤT] Cài đặt thành công vào %TARGET_DIR%!
echo Biểu tượng 'ATaxRadar' đã xuất hiện ngoài Desktop.
echo Đang tự động khởi chạy ứng dụng...
echo ========================================================
start "" "%TARGET_DIR%\%EXE_NAME%"
timeout /t 2 >nul
exit
