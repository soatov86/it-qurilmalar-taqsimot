@echo off
rem ============================================================
rem  IT Qurilmalar Taqsimot Tizimi - Windows'da ishga tushirish
rem  Ikki marta bosing yoki:  start.bat [--ssl] [--host 0.0.0.0] [--port 8080]
rem  Birinchi marta: virtual muhit (.venv) yaratiladi va kutubxonalar o'rnatiladi.
rem ============================================================
setlocal
cd /d "%~dp0"
chcp 65001 >nul

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY goto :nopython

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Virtual muhit yaratilmoqda ^(.venv^)...
    %PY% -m venv .venv || goto :nopython
)

rem Kutubxonalar faqat requirements.txt o'zgarganda qayta o'rnatiladi
fc /b requirements.txt ".venv\requirements.installed" >nul 2>nul
if errorlevel 1 (
    echo [2/2] Kutubxonalar o'rnatilmoqda ^(bir marta, internet kerak^)...
    ".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt || goto :piperror
    copy /y requirements.txt ".venv\requirements.installed" >nul
)

".venv\Scripts\python.exe" run.py %*
if errorlevel 1 pause
exit /b %errorlevel%

:nopython
echo.
echo XATO: Python 3.10+ topilmadi.
echo https://www.python.org/downloads/ dan o'rnating va o'rnatishda
echo "Add python.exe to PATH" belgisini qo'ying.
pause
exit /b 1

:piperror
echo.
echo XATO: kutubxonalarni o'rnatib bo'lmadi. Internet aloqasini tekshiring.
pause
exit /b 1
