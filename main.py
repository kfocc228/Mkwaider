#!/usr/bin/env python3
"""
Главный файл для запуска Telegram-бота управления крипто-кошельками
"""

import asyncio
import logging
import signal
import sys
from concurrent.futures import ThreadPoolExecutor
import threading

from bot import CryptoBot
from transaction_monitor import TransactionMonitor
import config

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('crypto_bot.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class CryptoBotSystem:
    def __init__(self):
        self.bot = None
        self.monitor = None
        self.bot_thread = None
        self.monitor_task = None
        self.running = False
    
    def signal_handler(self, signum, frame):
        """Обработчик сигналов для корректного завершения"""
        logger.info(f"Получен сигнал {signum}, завершение работы...")
        self.stop()
        sys.exit(0)
    
    def start_bot(self):
        """Запуск Telegram-бота в отдельном потоке"""
        try:
            # Создаем новый event loop для потока
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            self.bot = CryptoBot()
            logger.info("🤖 Запуск Telegram-бота...")
            self.bot.run()
        except Exception as e:
            logger.error(f"Ошибка запуска бота: {e}")
        finally:
            if hasattr(self, 'bot') and self.bot and hasattr(self.bot, 'application'):
                try:
                    loop = asyncio.get_event_loop()
                    if not loop.is_closed():
                        loop.close()
                except:
                    pass
    
    async def start_monitor(self):
        """Запуск мониторинга транзакций"""
        try:
            self.monitor = TransactionMonitor(config.TELEGRAM_BOT_TOKEN)
            logger.info("🔍 Запуск мониторинга транзакций...")
            await self.monitor.start_monitoring()
        except Exception as e:
            logger.error(f"Ошибка мониторинга: {e}")
    
    def run(self):
        """Запуск всей системы"""
        # Проверяем конфигурацию
        if not config.TELEGRAM_BOT_TOKEN or config.TELEGRAM_BOT_TOKEN == 'your_bot_token_here':
            logger.error("❌ TELEGRAM_BOT_TOKEN не установлен или содержит значение по умолчанию!")
            logger.error("Получите токен у @BotFather и обновите файл .env")
            logger.error("Пример токена: 1234567890:ABCdefGHIjklMNOpqrsTUVwxyz")
            return
        
        # Устанавливаем обработчики сигналов
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        self.running = True
        logger.info("🚀 Запуск системы Crypto Bot...")
        
        try:
            # Запускаем бота в отдельном потоке
            self.bot_thread = threading.Thread(target=self.start_bot, daemon=True)
            self.bot_thread.start()
            
            # Запускаем мониторинг в основном потоке
            asyncio.run(self.start_monitor())
            
        except KeyboardInterrupt:
            logger.info("Получен сигнал прерывания")
        except Exception as e:
            logger.error(f"Критическая ошибка: {e}")
        finally:
            self.stop()
    
    def stop(self):
        """Остановка всех компонентов"""
        if not self.running:
            return
        
        self.running = False
        logger.info("🛑 Остановка системы...")
        
        # Останавливаем мониторинг
        if self.monitor:
            self.monitor.stop_monitoring()
        
        # Ждем завершения потока бота
        if self.bot_thread and self.bot_thread.is_alive():
            logger.info("Ожидание завершения бота...")
            self.bot_thread.join(timeout=5)
        
        logger.info("✅ Система остановлена")

def check_dependencies():
    """Проверка зависимостей и конфигурации"""
    try:
        # Проверяем импорты
        import telegram
        import web3
        import sqlite3
        import cryptography
        
        logger.info("✅ Все зависимости установлены")
        return True
    except ImportError as e:
        logger.error(f"❌ Отсутствует зависимость: {e}")
        logger.error("Установите зависимости: pip install -r requirements.txt")
        return False

def main():
    """Главная функция"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                    🤖 CRYPTO WALLET BOT 🤖                   ║
║                                                              ║
║  Telegram-бот для управления крипто-кошельками               ║
║  • Мониторинг транзакций в реальном времени                  ║
║  • Автоматические и ручные переводы                          ║
║  • Поддержка до 5 кошельков на пользователя                  ║
║  • Работа на 10 устройствах одновременно                     ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # Проверяем зависимости
    if not check_dependencies():
        return
    
    # Проверяем конфигурацию
    if not config.TELEGRAM_BOT_TOKEN:
        logger.error("❌ Конфигурация не завершена!")
        logger.error("Создайте файл .env на основе config.py")
        return
    
    # Выводим информацию о конфигурации
    logger.info(f"📊 Максимум кошельков на пользователя: {config.MAX_WALLETS_PER_USER}")
    logger.info(f"📱 Максимум устройств на пользователя: {config.MAX_DEVICES_PER_USER}")
    logger.info(f"⏱️ Интервал мониторинга: {config.MONITORING_INTERVAL} сек")
    logger.info(f"🗄️ База данных: {config.DATABASE_PATH}")
    
    # Запускаем систему
    system = CryptoBotSystem()
    system.run()

if __name__ == "__main__":
    main()
