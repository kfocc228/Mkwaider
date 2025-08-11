# 🚀 Развертывание Crypto Wallet Bot

## 📋 Быстрый старт

### Windows
1. Запустите `start.bat`
2. Следуйте инструкциям в консоли

### Linux/Mac
1. Запустите `bash start.sh`
2. Следуйте инструкциям в консоли

### Ручная установка
```bash
# 1. Создайте виртуальное окружение
python -m venv venv

# 2. Активируйте окружение
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# 3. Установите зависимости
pip install -r requirements.txt

# 4. Настройте конфигурацию
cp env_example.txt .env
# Отредактируйте .env файл

# 5. Запустите бота
python main.py
```

## ⚙️ Настройка

### 1. Создание Telegram-бота
1. Найдите @BotFather в Telegram
2. Отправьте `/newbot`
3. Выберите имя и username для бота
4. Скопируйте полученный токен
5. Вставьте токен в `.env` файл как `TELEGRAM_BOT_TOKEN`

### 2. Настройка RPC провайдеров

#### Infura (рекомендуется)
1. Зарегистрируйтесь на https://infura.io
2. Создайте новый проект
3. Скопируйте Project ID
4. Используйте URL: `https://mainnet.infura.io/v3/YOUR_PROJECT_ID`

#### Alchemy (альтернатива)
1. Зарегистрируйтесь на https://alchemy.com
2. Создайте новое приложение
3. Скопируйте API Key
4. Используйте соответствующий URL из панели управления

#### Публичные RPC (бесплатно, но медленнее)
- BSC: `https://bsc-dataseed1.binance.org/`
- Polygon: `https://polygon-rpc.com/`
- Ethereum: `https://eth.public-rpc.com/`

### 3. Генерация ключа шифрования
```python
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
```

## 🐳 Docker развертывание

### Dockerfile
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "main.py"]
```

### docker-compose.yml
```yaml
version: '3.8'

services:
  crypto-bot:
    build: .
    volumes:
      - ./data:/app/data
      - ./.env:/app/.env
    restart: unless-stopped
    environment:
      - DATABASE_PATH=/app/data/crypto_bot.db
```

### Запуск с Docker
```bash
# Сборка и запуск
docker-compose up -d

# Просмотр логов
docker-compose logs -f

# Остановка
docker-compose down
```

## ☁️ Облачное развертывание

### VPS/Сервер
1. Арендуйте VPS (DigitalOcean, Vultr, AWS EC2)
2. Установите Python 3.8+
3. Клонируйте репозиторий
4. Настройте systemd service:

```ini
# /etc/systemd/system/crypto-bot.service
[Unit]
Description=Crypto Wallet Bot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/crypto-bot
Environment=PATH=/home/ubuntu/crypto-bot/venv/bin
ExecStart=/home/ubuntu/crypto-bot/venv/bin/python main.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
# Активация и запуск
sudo systemctl enable crypto-bot
sudo systemctl start crypto-bot
sudo systemctl status crypto-bot
```

### Heroku
1. Создайте `Procfile`:
```
worker: python main.py
```

2. Добавьте переменные окружения в Heroku Dashboard

3. Деплой:
```bash
heroku create your-crypto-bot
git push heroku main
heroku ps:scale worker=1
```

### Railway
1. Подключите GitHub репозиторий
2. Добавьте переменные окружения
3. Railway автоматически развернет приложение

## 🔐 Безопасность

### Рекомендации по безопасности
1. **Используйте сильный ключ шифрования** (32 символа)
2. **Ограничьте доступ к серверу** (файрвол, SSH ключи)
3. **Регулярно обновляйте зависимости**
4. **Мониторьте логи** на предмет подозрительной активности
5. **Создавайте резервные копии** базы данных

### Настройка файрвола (Ubuntu/Debian)
```bash
# Разрешить только SSH и HTTPS
sudo ufw allow ssh
sudo ufw allow https
sudo ufw enable
```

### Настройка SSL/TLS (опционально)
```bash
# Установка Certbot
sudo apt install certbot

# Получение сертификата
sudo certbot certonly --standalone -d your-domain.com
```

## 📊 Мониторинг

### Логи
```bash
# Просмотр логов в реальном времени
tail -f crypto_bot.log

# Поиск ошибок
grep "ERROR" crypto_bot.log

# Архивация старых логов
logrotate /etc/logrotate.d/crypto-bot
```

### Системные ресурсы
```bash
# Использование CPU/RAM
htop

# Дисковое пространство
df -h

# Сетевая активность
nethogs
```

## 🔄 Обновление

### Обновление кода
```bash
# Остановка бота
sudo systemctl stop crypto-bot

# Обновление кода
git pull origin main

# Установка новых зависимостей
pip install -r requirements.txt

# Запуск бота
sudo systemctl start crypto-bot
```

### Миграция базы данных
При необходимости обновления структуры БД:
```bash
# Создание резервной копии
cp crypto_bot.db crypto_bot.db.backup

# Выполнение миграций (если есть)
python migrate.py
```

## 🆘 Устранение неполадок

### Частые проблемы

#### Бот не отвечает
1. Проверьте токен бота
2. Проверьте интернет соединение
3. Проверьте логи на ошибки

#### Транзакции не отслеживаются
1. Проверьте RPC URLs
2. Проверьте лимиты API
3. Убедитесь в корректности адресов

#### Ошибки базы данных
1. Проверьте права доступа к файлу БД
2. Проверьте свободное место на диске
3. Восстановите из резервной копии

### Полезные команды
```bash
# Проверка статуса
systemctl status crypto-bot

# Перезапуск
systemctl restart crypto-bot

# Просмотр последних логов
journalctl -u crypto-bot -f

# Проверка подключения к RPC
curl -X POST -H "Content-Type: application/json" \
  --data '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}' \
  https://mainnet.infura.io/v3/YOUR_KEY
```

## 📞 Поддержка

При возникновении проблем:
1. Проверьте логи
2. Убедитесь в корректности конфигурации
3. Проверьте статус внешних сервисов
4. Создайте issue в репозитории с описанием проблемы

---

**Успешного развертывания! 🚀**
