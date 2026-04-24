@echo off
chcp 65001 >nul
title KAU Meeting Bot — Setup

echo.
echo  ==========================================
echo    بوت الحضور التلقائي — تثبيت المتطلبات
echo  ==========================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  [!] Python غير مثبت.
    echo      حمّل Python من: https://www.python.org/downloads/
    echo      تأكد من تفعيل خيار "Add Python to PATH" عند التثبيت.
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version') do set PYVER=%%i
echo  [✓] %PYVER%

:: Create virtual environment
if not exist venv (
    echo  [*] إنشاء بيئة Python الافتراضية...
    python -m venv venv
    if errorlevel 1 (
        echo  [!] فشل إنشاء البيئة الافتراضية.
        pause
        exit /b 1
    )
    echo  [✓] تم إنشاء البيئة الافتراضية
) else (
    echo  [✓] البيئة الافتراضية موجودة
)

:: Activate and install
echo  [*] تثبيت المكتبات المطلوبة...
call venv\Scripts\activate.bat

python -m pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet

if errorlevel 1 (
    echo  [!] فشل تثبيت بعض المكتبات.
    pause
    exit /b 1
)

echo  [✓] تم تثبيت جميع المكتبات

:: Create launch shortcut script
echo @echo off > run.bat
echo chcp 65001 ^>nul >> run.bat
echo call venv\Scripts\activate.bat >> run.bat
echo python main.py >> run.bat
echo pause >> run.bat

echo  [✓] تم إنشاء run.bat لتشغيل البوت

echo.
echo  ==========================================
echo    اكتمل التثبيت بنجاح!
echo    لتشغيل البوت: انقر مرتين على run.bat
echo  ==========================================
echo.
pause
