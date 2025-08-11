import asyncio
import logging
from typing import Dict, List, Set
from datetime import datetime, timedelta
import json
from telegram import Bot
from telegram.constants import ParseMode

from database import Database
from wallet_manager import WalletManager
import config

logger = logging.getLogger(__name__)

class TransactionMonitor:
    def __init__(self, bot_token: str):
        self.db = Database()
        self.wallet_manager = WalletManager()
        self.bot = Bot(token=bot_token)
        self.monitoring = False
        self.processed_transactions: Set[str] = set()
        self.last_block_numbers: Dict[str, int] = {}
        
        # Загружаем последние обработанные блоки
        self._load_last_blocks()
    
    def _load_last_blocks(self):
        """Загрузка последних обработанных блоков из файла"""
        try:
            with open('last_blocks.json', 'r') as f:
                self.last_block_numbers = json.load(f)
        except FileNotFoundError:
            # Инициализируем текущими блоками
            for network in config.SUPPORTED_NETWORKS.keys():
                if network in self.wallet_manager.web3_connections:
                    web3 = self.wallet_manager.web3_connections[network]
                    self.last_block_numbers[network] = web3.eth.block_number
        except Exception as e:
            logger.error(f"Error loading last blocks: {e}")
    
    def _save_last_blocks(self):
        """Сохранение последних обработанных блоков"""
        try:
            with open('last_blocks.json', 'w') as f:
                json.dump(self.last_block_numbers, f)
        except Exception as e:
            logger.error(f"Error saving last blocks: {e}")
    
    async def start_monitoring(self):
        """Запуск мониторинга транзакций"""
        self.monitoring = True
        logger.info("🔍 Transaction monitoring started")
        
        while self.monitoring:
            try:
                await self.check_all_networks()
                await asyncio.sleep(config.MONITORING_INTERVAL)
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(60)  # Ждем минуту при ошибке
    
    def stop_monitoring(self):
        """Остановка мониторинга"""
        self.monitoring = False
        self._save_last_blocks()
        logger.info("🛑 Transaction monitoring stopped")
    
    async def check_all_networks(self):
        """Проверка всех поддерживаемых сетей"""
        monitored_wallets = self.db.get_all_monitored_wallets()
        
        if not monitored_wallets:
            return
        
        # Группируем кошельки по сетям
        wallets_by_network: Dict[str, List[tuple]] = {}
        for user_id, wallet_address, network in monitored_wallets:
            if network not in wallets_by_network:
                wallets_by_network[network] = []
            wallets_by_network[network].append((user_id, wallet_address))
        
        # Проверяем каждую сеть
        for network, wallets in wallets_by_network.items():
            if network in self.wallet_manager.web3_connections:
                await self.check_network_transactions(network, wallets)
    
    async def check_network_transactions(self, network: str, wallets: List[tuple]):
        """Проверка транзакций в конкретной сети"""
        try:
            web3 = self.wallet_manager.web3_connections[network]
            current_block = web3.eth.block_number
            last_checked_block = self.last_block_numbers.get(network, current_block - 1)
            
            # Проверяем новые блоки
            for block_number in range(last_checked_block + 1, current_block + 1):
                await self.process_block(network, block_number, wallets)
            
            # Обновляем последний проверенный блок
            self.last_block_numbers[network] = current_block
            
        except Exception as e:
            logger.error(f"Error checking {network} transactions: {e}")
    
    async def process_block(self, network: str, block_number: int, wallets: List[tuple]):
        """Обработка блока на предмет новых транзакций"""
        try:
            web3 = self.wallet_manager.web3_connections[network]
            block = web3.eth.get_block(block_number, full_transactions=True)
            
            # Создаем словарь адресов для быстрого поиска
            wallet_users = {wallet_address.lower(): user_id for user_id, wallet_address in wallets}
            
            for tx in block.transactions:
                await self.process_transaction(network, tx, wallet_users, block.timestamp)
                
        except Exception as e:
            logger.error(f"Error processing block {block_number} in {network}: {e}")
    
    async def process_transaction(self, network: str, tx, wallet_users: Dict[str, int], block_timestamp: int):
        """Обработка отдельной транзакции"""
        try:
            tx_hash = tx['hash'].hex()
            
            # Проверяем, не обрабатывали ли мы уже эту транзакцию
            if tx_hash in self.processed_transactions:
                return
            
            from_address = tx['from'].lower() if tx['from'] else ""
            to_address = tx['to'].lower() if tx['to'] else ""
            
            # Проверяем, касается ли транзакция наших кошельков
            involved_users = []
            
            if to_address in wallet_users:
                # Входящая транзакция
                user_id = wallet_users[to_address]
                involved_users.append((user_id, to_address, 'incoming'))
            
            if from_address in wallet_users:
                # Исходящая транзакция
                user_id = wallet_users[from_address]
                involved_users.append((user_id, from_address, 'outgoing'))
            
            # Обрабатываем транзакции для каждого пользователя
            for user_id, wallet_address, tx_type in involved_users:
                await self.handle_user_transaction(
                    user_id, wallet_address, tx, network, tx_type, block_timestamp
                )
            
            # Отмечаем транзакцию как обработанную
            self.processed_transactions.add(tx_hash)
            
            # Ограничиваем размер множества обработанных транзакций
            if len(self.processed_transactions) > 10000:
                # Удаляем половину старых записей
                old_txs = list(self.processed_transactions)[:5000]
                for old_tx in old_txs:
                    self.processed_transactions.discard(old_tx)
                    
        except Exception as e:
            logger.error(f"Error processing transaction: {e}")
    
    async def handle_user_transaction(self, user_id: int, wallet_address: str, tx, 
                                    network: str, tx_type: str, block_timestamp: int):
        """Обработка транзакции пользователя"""
        try:
            tx_hash = tx['hash'].hex()
            value_wei = tx['value']
            web3 = self.wallet_manager.web3_connections[network]
            value_ether = float(web3.from_wei(value_wei, 'ether'))
            
            # Получаем информацию о токене (пока только нативные токены)
            token_symbol = config.SUPPORTED_NETWORKS[network]['native_token']
            
            # Сохраняем транзакцию в базу данных
            self.db.add_transaction(
                user_id=user_id,
                wallet_address=wallet_address,
                tx_hash=tx_hash,
                network=network,
                tx_type=tx_type,
                token_symbol=token_symbol,
                token_amount=str(value_ether),
                token_address=None,  # Для нативных токенов
                from_address=tx['from'],
                to_address=tx['to'],
                block_number=tx['blockNumber']
            )
            
            # Отправляем уведомление пользователю
            if value_ether > 0:  # Уведомляем только о значимых суммах
                await self.send_transaction_notification(
                    user_id, wallet_address, tx_hash, network, tx_type, 
                    value_ether, token_symbol, block_timestamp
                )
            
            # Проверяем настройки автоперевода
            user = self.db.get_user(user_id)
            if (user and user.get('auto_transfer_enabled') and 
                tx_type == 'incoming' and value_ether > 0.001):  # Минимальная сумма для автоперевода
                
                await self.process_auto_transfer(
                    user_id, wallet_address, value_ether, token_symbol, network
                )
                
        except Exception as e:
            logger.error(f"Error handling user transaction: {e}")
    
    async def send_transaction_notification(self, user_id: int, wallet_address: str, 
                                          tx_hash: str, network: str, tx_type: str,
                                          amount: float, token_symbol: str, timestamp: int):
        """Отправка уведомления о транзакции"""
        try:
            # Определяем эмодзи и текст в зависимости от типа транзакции
            if tx_type == 'incoming':
                emoji = "📈"
                action = "Получение средств"
                color = "🟢"
            else:
                emoji = "📉"
                action = "Отправка средств"
                color = "🔴"
            
            network_name = config.SUPPORTED_NETWORKS[network]['name']
            dt = datetime.fromtimestamp(timestamp)
            
            # Формируем сообщение
            message = f"""
{color} **{action}**

{emoji} **Сумма:** {amount:.6f} {token_symbol}
🌐 **Сеть:** {network_name}
📍 **Кошелек:** `{wallet_address[:10]}...{wallet_address[-6:]}`
🔗 **Hash:** `{tx_hash[:16]}...`
⏰ **Время:** {dt.strftime('%d.%m.%Y %H:%M:%S')}

_Бот автоматически отслеживает все операции на ваших кошельках._
            """
            
            await self.bot.send_message(
                chat_id=user_id,
                text=message,
                parse_mode=ParseMode.MARKDOWN
            )
            
        except Exception as e:
            logger.error(f"Error sending notification to user {user_id}: {e}")
    
    async def process_auto_transfer(self, user_id: int, source_wallet: str, 
                                  amount: float, token_symbol: str, network: str):
        """Обработка автоматического перевода"""
        try:
            user = self.db.get_user(user_id)
            destination_wallet = user.get('destination_wallet')
            
            if not destination_wallet:
                logger.warning(f"No destination wallet set for user {user_id}")
                return
            
            # Получаем информацию о кошельке из базы данных
            wallets = self.db.get_user_wallets(user_id)
            source_wallet_info = None
            
            for wallet in wallets:
                if wallet['wallet_address'].lower() == source_wallet.lower():
                    source_wallet_info = wallet
                    break
            
            if not source_wallet_info or not source_wallet_info.get('encrypted_seed'):
                # Кошелек добавлен только по адресу, автоперевод невозможен
                await self.bot.send_message(
                    chat_id=user_id,
                    text=f"⚠️ **Автоперевод недоступен**\n\n"
                         f"Кошелек `{source_wallet[:10]}...{source_wallet[-6:]}` "
                         f"добавлен только для мониторинга.\n"
                         f"Для автопереводов нужен доступ к приватному ключу.",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            # Расшифровываем seed-фразу
            encrypted_seed = source_wallet_info['encrypted_seed']
            seed_phrase = self.db.decrypt_data(encrypted_seed)
            
            # Генерируем кошелек для получения приватного ключа
            wallet_info = self.wallet_manager.generate_wallet_from_seed(seed_phrase, network)
            if not wallet_info:
                logger.error(f"Failed to generate wallet info for auto transfer")
                return
            
            # Рассчитываем сумму для перевода (оставляем немного на газ)
            transfer_amount = amount - 0.001  # Резервируем 0.001 на газ
            
            if transfer_amount <= 0:
                return  # Сумма слишком мала
            
            # Выполняем перевод
            tx_hash = self.wallet_manager.send_transaction(
                from_address=source_wallet,
                private_key=wallet_info['private_key'],
                to_address=destination_wallet,
                amount=str(transfer_amount),
                network=network
            )
            
            if tx_hash:
                # Уведомляем пользователя об успешном автопереводе
                await self.bot.send_message(
                    chat_id=user_id,
                    text=f"✅ **Автоперевод выполнен**\n\n"
                         f"💰 **Сумма:** {transfer_amount:.6f} {token_symbol}\n"
                         f"📍 **На адрес:** `{destination_wallet[:10]}...{destination_wallet[-6:]}`\n"
                         f"🔗 **Hash:** `{tx_hash}`\n\n"
                         f"_Средства автоматически переведены согласно настройкам._",
                    parse_mode=ParseMode.MARKDOWN
                )
            else:
                # Уведомляем об ошибке
                await self.bot.send_message(
                    chat_id=user_id,
                    text=f"❌ **Ошибка автоперевода**\n\n"
                         f"Не удалось выполнить автоматический перевод {transfer_amount:.6f} {token_symbol}.\n"
                         f"Проверьте баланс для оплаты газа.",
                    parse_mode=ParseMode.MARKDOWN
                )
                
        except Exception as e:
            logger.error(f"Error in auto transfer for user {user_id}: {e}")
    
    async def check_token_transfers(self, network: str, wallets: List[tuple]):
        """Проверка переводов токенов ERC-20 (расширенная функция)"""
        # Эта функция может быть реализована для мониторинга токенов ERC-20
        # Требует анализа логов событий Transfer
        pass
    
    async def get_transaction_receipt(self, tx_hash: str, network: str) -> dict:
        """Получение детальной информации о транзакции"""
        try:
            web3 = self.wallet_manager.web3_connections[network]
            receipt = web3.eth.get_transaction_receipt(tx_hash)
            return {
                'status': receipt['status'],
                'gas_used': receipt['gasUsed'],
                'logs': receipt['logs']
            }
        except Exception as e:
            logger.error(f"Error getting transaction receipt: {e}")
            return {}

async def main():
    """Основная функция для запуска мониторинга"""
    if not config.TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set!")
        return
    
    monitor = TransactionMonitor(config.TELEGRAM_BOT_TOKEN)
    
    try:
        await monitor.start_monitoring()
    except KeyboardInterrupt:
        logger.info("Monitoring stopped by user")
    finally:
        monitor.stop_monitoring()

if __name__ == "__main__":
    asyncio.run(main())
