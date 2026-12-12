@echo off
setlocal enabledelayedexpansion

:: ============================================================
::  SNI-MCT Generator - wizard pemasangan dan peluncur aplikasi
::  Tidak butuh git. Setelah terpasang, aplikasi berjalan lokal
::  tanpa internet.
:: ============================================================
set "REPO=https://github.com/kikifadilah31/sni-load-combination-generator"
set "ZIP_MAIN=%REPO%/archive/refs/heads/main.zip"
set "PAKET=sni-mct-generator"

echo ============================================
echo   SNI-MCT GENERATOR - Peluncur Aplikasi
echo ============================================
echo.

where uv >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] uv belum terpasang.
    echo Pasang sekali dari https://docs.astral.sh/uv/ , misalnya lewat PowerShell:
    echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    echo Lalu tutup dan buka lagi jendela ini.
    echo.
    pause
    exit /b 1
)

set INSTALLED=0
where loadcomb-ui >nul 2>&1
if %errorlevel% equ 0 set INSTALLED=1

echo --------------------------------------------
echo PILIH TINDAKAN
echo --------------------------------------------
if "%INSTALLED%"=="1" (
    for /f "delims=" %%v in ('loadcomb-ui --version 2^>nul') do echo Terpasang: %%v
) else (
    echo Status: SNI-MCT Generator belum terpasang di PC ini.
)
echo.
echo [1] Jalankan aplikasi (versi terpasang, tanpa internet)
echo [2] Pasang / perbarui ke versi terbaru (butuh internet)
echo [3] Pasang versi tertentu, misal v2.3.1 (butuh internet)
echo [4] Jalankan sekali tanpa memasang (butuh internet)
echo [5] Jalankan di peramban (bila jendela aplikasi tidak muncul)
echo [6] Hapus dari PC ini
echo.
set /p act="Masukkan pilihan (1-6) [Default: 1]: "
if "%act%"=="" set act=1

if "%act%"=="2" (
    call :install "%ZIP_MAIN%"
    if errorlevel 1 goto :end
    set INSTALLED=1
) else if "%act%"=="3" (
    set /p ver="Masukkan versi (tag, misal v2.3.1): "
    if "!ver!"=="" (
        echo [ERROR] Versi belum diisi.
        goto :end
    )
    call :install "%REPO%/archive/refs/tags/!ver!.zip"
    if errorlevel 1 goto :end
    set INSTALLED=1
) else if "%act%"=="4" (
    echo.
    echo [INFO] Mengunduh dan menjalankan versi terbaru tanpa memasang ...
    uvx --from "%ZIP_MAIN%" loadcomb-ui
    goto :end
) else if "%act%"=="6" (
    uv tool uninstall %PAKET%
    goto :end
) else if not "%act%"=="1" (
    if not "%act%"=="5" echo [WARN] Pilihan tidak valid, menggunakan pilihan 1.
)

if "%INSTALLED%"=="0" (
    echo.
    echo SNI-MCT Generator belum terpasang. Pasang sekarang? Butuh internet sekali ini saja.
    set /p yn="Pasang versi terbaru (Y/N) [Default: Y]: "
    if "!yn!"=="" set yn=Y
    if /i not "!yn!"=="Y" goto :end
    call :install "%ZIP_MAIN%"
    if errorlevel 1 goto :end
)

set "OPSI="
if "%act%"=="5" set "OPSI=--browser"
echo.
echo ============================================
echo   MEMBUKA: loadcomb-ui %OPSI%
echo ============================================
echo   Aplikasi terbuka di jendela tersendiri; tutup jendelanya untuk keluar.
echo.
loadcomb-ui %OPSI%
goto :end

:: ------------------------------------------------------------
:install
echo.
echo [INFO] Memasang SNI-MCT Generator dari %~1
uv tool install --force "%PAKET% @ %~1"
if errorlevel 1 (
    echo [ERROR] Pemasangan gagal. Periksa koneksi internet atau nomor versi.
    pause
    exit /b 1
)
uv tool update-shell >nul 2>&1
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
echo [OK] SNI-MCT Generator terpasang: perintah loadcomb-ui dan sni-mct siap dipakai.
exit /b 0

:end
echo.
pause
endlocal
