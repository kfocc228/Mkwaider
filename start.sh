#!/bin/bash

echo "===================================="
echo "    CRYPTO WALLET BOT - LINUX"
echo "===================================="
echo

# Проверяем наличие Python
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 не найден! Установите Python 3.8+"
    exit 1
fi

# Проверяем наличие .env файла
if [ ! -f .env ]; then
    echo "WARNING: Файл .env не найден!"
    echo "Скопируйте env_example.txt как .env и заполните данными"
    exit 1
fi

# Создаем виртуальное окружение если нужно
if [ ! -d "venv" ]; then
    echo "Создание виртуального окружения..."
    python3 -m venv venv
fi

echo "Активация виртуального окружения..."
source venv/bin/activate

echo "Установка зависимостей..."
pip install -r requirements.txt

echo
echo "===================================="
echo "      ЗАПУСК CRYPTO BOT"
echo "===================================="
echo

# Запускаем бота
python main.py
