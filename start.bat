@echo off
echo ====================================
echo    CRYPTO WALLET BOT - WINDOWS
echo ====================================
echo.

REM Проверяем наличие Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python не найден! Установите Python 3.8+
    pause
    exit /b 1
)

REM Проверяем наличие .env файла
if not exist .env (
    echo WARNING: Файл .env не найден!
    echo Скопируйте env_example.txt как .env и заполните данными
    pause
    exit /b 1
)

REM Устанавливаем зависимости если нужно
if not exist venv (
    echo Создание виртуального окружения...
    python -m venv venv
)

echo Активация виртуального окружения...
call venv\Scripts\activate

echo Установка зависимостей...
pip install -r requirements.txt

echo.
echo ====================================
echo      ЗАПУСК CRYPTO BOT
echo ====================================
echo.

REM Запускаем бота
python main.py

pause
