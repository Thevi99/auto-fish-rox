@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
title AutoClick - RoX Fishing
cd /d "%~dp0"

:menu
cls
echo ================================================
echo   AutoClick - RoX Fishing Bot
echo ================================================
echo.
echo   [1] เริ่ม Auto-Click (โหมดปกติ)
echo   [2] เริ่ม Auto-Click (โหมด VERBOSE - debug)
echo   [3] แคปปุ่มใหม่ (ถ้าจอ/ปุ่มเปลี่ยน)
echo   [4] ทดสอบ Detection (ไม่คลิกจริง)
echo   [5] Debug Scan (แคปจอครั้งเดียว ดูว่าหาเจอไหม)
echo   [6] ติดตั้ง Dependencies (ครั้งแรก)
echo   [0] ออก
echo.
echo ------------------------------------------------
echo   ใน autoclick:  F8=เริ่ม/หยุด  F9=ออก
echo                  F10=snapshot  F11=test click
echo ================================================
echo.
set /p choice="เลือก [0-6]: "

if "%choice%"=="1" goto run_normal
if "%choice%"=="2" goto run_verbose
if "%choice%"=="3" goto recapture
if "%choice%"=="4" goto test
if "%choice%"=="5" goto debug
if "%choice%"=="6" goto install
if "%choice%"=="0" goto end
goto menu

:run_normal
cls
echo === รัน AutoClick (โหมดปกติ) ===
python autoclick.py
pause
goto menu

:run_verbose
cls
echo === รัน AutoClick (VERBOSE) ===
python autoclick.py --verbose
pause
goto menu

:recapture
cls
echo === แคปปุ่มใหม่ ===
echo.
echo เลือกปุ่มที่จะแคปใหม่:
echo   [1] cast (โยนเบ็ด)
echo   [2] reel_ready (ดึง - พื้นเขียว)
echo   [3] reel_waiting (ดึง - พื้นจาง)
echo   [4] ปุ่มใหม่ (ใส่ชื่อเอง)
echo   [0] กลับ
set /p cap_choice="เลือก: "
if "%cap_choice%"=="1" python capture.py cast
if "%cap_choice%"=="2" python capture.py reel_ready
if "%cap_choice%"=="3" python capture.py reel_waiting
if "%cap_choice%"=="4" (
    set /p new_name="ชื่อปุ่ม: "
    python capture.py !new_name!
)
if "%cap_choice%"=="0" goto menu
pause
goto menu

:test
cls
echo === ทดสอบ Detection (offline) ===
python test_detection.py
echo.
pause
goto menu

:debug
cls
echo === Debug Scan ===
echo จะแคปจอใน 3 วินาที — สลับไปเปิดเกมให้ปุ่มขึ้น
echo ผลออกเป็น debug_result.png
echo.
python debug_scan.py
echo.
echo เปิดดู debug_result.png เพื่อเห็นว่าระบบหาปุ่มเจอที่ไหน
pause
goto menu

:install
cls
echo === ติดตั้ง Dependencies ===
pip install -r requirements.txt
echo.
pause
goto menu

:end
exit
