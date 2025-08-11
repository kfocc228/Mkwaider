import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from telegram.constants import ParseMode
import asyncio
from datetime import datetime
import hashlib

from database import Database
from wallet_manager import WalletManager
import config

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class CryptoBot:
    def __init__(self):
        self.db = Database()
        self.wallet_manager = WalletManager()
        self.application = None
        
        # Состояния для пользователей
        self.user_states = {}
    
    def get_device_id(self, update: Update) -> str:
        """Генерация уникального ID устройства"""
        user_id = update.effective_user.id
        chat_id = update.effective_chat.id
        return hashlib.md5(f"{user_id}_{chat_id}".encode()).hexdigest()
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start"""
        user = update.effective_user
        device_id = self.get_device_id(update)
        
        # Добавляем пользователя в базу данных
        self.db.add_user(user.id, user.username, user.first_name, user.last_name)
        self.db.add_device(user.id, device_id, f"Device_{device_id[:8]}")
        
        welcome_text = f"""
🤖 **Добро пожаловать в Crypto Wallet Bot!**

Привет, {user.first_name}! 👋

Этот бот поможет вам:
🔐 Управлять до 5 крипто-кошельками
📊 Отслеживать транзакции в реальном времени
💸 Настроить автоматические переводы
📱 Работать одновременно на 10 устройствах

**Поддерживаемые сети:**
• Ethereum (ETH)
• Binance Smart Chain (BNB)
• Polygon (MATIC)

Используйте меню ниже для начала работы.
        """
        
        keyboard = self.get_main_keyboard()
        
        await update.message.reply_text(
            welcome_text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboard
        )
    
    def get_main_keyboard(self):
        """Основная клавиатура"""
        keyboard = [
            [KeyboardButton("💼 Мои кошельки"), KeyboardButton("➕ Добавить кошелек")],
            [KeyboardButton("📊 Транзакции"), KeyboardButton("⚙️ Настройки")],
            [KeyboardButton("💸 Переводы"), KeyboardButton("📱 Устройства")],
            [KeyboardButton("ℹ️ Помощь")]
        ]
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик текстовых сообщений"""
        text = update.message.text
        user_id = update.effective_user.id
        
        if text == "💼 Мои кошельки":
            await self.show_wallets(update, context)
        elif text == "➕ Добавить кошелек":
            await self.add_wallet_start(update, context)
        elif text == "📊 Транзакции":
            await self.show_transactions(update, context)
        elif text == "⚙️ Настройки":
            await self.show_settings(update, context)
        elif text == "💸 Переводы":
            await self.show_transfers(update, context)
        elif text == "📱 Устройства":
            await self.show_devices(update, context)
        elif text == "ℹ️ Помощь":
            await self.show_help(update, context)
        else:
            # Проверяем состояние пользователя
            if user_id in self.user_states:
                await self.handle_user_input(update, context)
            else:
                await update.message.reply_text(
                    "Используйте кнопки меню для навигации.",
                    reply_markup=self.get_main_keyboard()
                )
    
    async def show_wallets(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать кошельки пользователя"""
        user_id = update.effective_user.id
        wallets = self.db.get_user_wallets(user_id)
        
        if not wallets:
            await update.message.reply_text(
                "У вас пока нет добавленных кошельков.\n"
                "Нажмите '➕ Добавить кошелек' для добавления первого кошелька."
            )
            return
        
        text = "💼 **Ваши кошельки:**\n\n"
        
        for i, wallet in enumerate(wallets, 1):
            network_name = config.SUPPORTED_NETWORKS[wallet['network']]['name']
            balance_info = self.wallet_manager.get_wallet_balance(
                wallet['wallet_address'], 
                wallet['network']
            )
            
            balance_text = "⏳ Загрузка..."
            if 'native_balance' in balance_info:
                balance = float(balance_info['native_balance']['balance'])
                symbol = balance_info['native_balance']['symbol']
                balance_text = f"{balance:.6f} {symbol}"
            
            text += f"**{i}. {wallet['wallet_name'] or 'Кошелек ' + str(i)}**\n"
            text += f"🌐 Сеть: {network_name}\n"
            text += f"📍 Адрес: `{wallet['wallet_address']}`\n"
            text += f"💰 Баланс: {balance_text}\n\n"
        
        # Добавляем кнопки управления
        keyboard = []
        for i, wallet in enumerate(wallets):
            keyboard.append([
                InlineKeyboardButton(
                    f"📊 Кошелек {i+1}", 
                    callback_data=f"wallet_details_{wallet['id']}"
                ),
                InlineKeyboardButton(
                    f"🗑 Удалить {i+1}", 
                    callback_data=f"wallet_remove_{wallet['id']}"
                )
            ])
        
        keyboard.append([InlineKeyboardButton("🔄 Обновить", callback_data="refresh_wallets")])
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def add_wallet_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Начало процесса добавления кошелька"""
        user_id = update.effective_user.id
        wallet_count = self.db.get_user_wallet_count(user_id)
        
        if wallet_count >= config.MAX_WALLETS_PER_USER:
            await update.message.reply_text(
                f"❌ Вы уже добавили максимальное количество кошельков ({config.MAX_WALLETS_PER_USER}).\n"
                "Удалите один из существующих кошельков для добавления нового."
            )
            return
        
        keyboard = [
            [InlineKeyboardButton("🔑 Seed-фраза (12 слов)", callback_data="add_wallet_seed")],
            [InlineKeyboardButton("📍 Адрес кошелька", callback_data="add_wallet_address")],
            [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "Выберите способ добавления кошелька:",
            reply_markup=reply_markup
        )
    
    async def show_transactions(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать транзакции пользователя"""
        user_id = update.effective_user.id
        
        # Получаем неуведомленные транзакции
        transactions = self.db.get_unnotified_transactions(user_id)
        
        if not transactions:
            await update.message.reply_text(
                "📊 **Транзакции**\n\n"
                "У вас пока нет новых транзакций.\n"
                "Бот автоматически уведомит вас о новых операциях."
            )
            return
        
        text = "📊 **Последние транзакции:**\n\n"
        
        for tx in transactions[:10]:  # Показываем последние 10
            tx_type = "📈 Получение" if tx['tx_type'] == 'incoming' else "📉 Отправка"
            amount = float(tx['token_amount'])
            
            text += f"{tx_type}\n"
            text += f"💰 {amount:.6f} {tx['token_symbol']}\n"
            text += f"🌐 {config.SUPPORTED_NETWORKS[tx['network']]['name']}\n"
            text += f"📍 {tx['wallet_address'][:10]}...{tx['wallet_address'][-6:]}\n"
            text += f"🔗 Hash: `{tx['tx_hash'][:16]}...`\n"
            text += f"⏰ {tx['timestamp']}\n\n"
        
        keyboard = [
            [InlineKeyboardButton("🔄 Обновить", callback_data="refresh_transactions")],
            [InlineKeyboardButton("✅ Отметить прочитанными", callback_data="mark_read")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def show_settings(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать настройки"""
        user_id = update.effective_user.id
        user = self.db.get_user(user_id)
        
        auto_transfer_status = "✅ Включен" if user.get('auto_transfer_enabled') else "❌ Выключен"
        destination = user.get('destination_wallet', 'Не установлен')
        
        text = f"""
⚙️ **Настройки**

🔄 **Автоматические переводы:** {auto_transfer_status}
📍 **Адрес назначения:** `{destination[:10]}...{destination[-6:] if len(destination) > 16 else destination}`

**Описание функций:**
• Автоматические переводы - бот будет автоматически пересылать поступающие средства на указанный адрес
• Ручной режим - вы сами контролируете все переводы
        """
        
        keyboard = [
            [InlineKeyboardButton("🔄 Настроить автопереводы", callback_data="setup_auto_transfer")],
            [InlineKeyboardButton("📍 Изменить адрес назначения", callback_data="change_destination")],
            [InlineKeyboardButton("🔔 Настройки уведомлений", callback_data="notification_settings")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def show_transfers(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать меню переводов"""
        keyboard = [
            [InlineKeyboardButton("💸 Отправить перевод", callback_data="send_transfer")],
            [InlineKeyboardButton("📋 История переводов", callback_data="transfer_history")],
            [InlineKeyboardButton("⚡ Быстрый перевод", callback_data="quick_transfer")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "💸 **Переводы**\n\n"
            "Выберите действие:",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def show_devices(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать устройства пользователя"""
        user_id = update.effective_user.id
        device_count = self.db.get_user_device_count(user_id)
        current_device = self.get_device_id(update)
        
        text = f"""
📱 **Устройства**

👥 Активных устройств: {device_count}/{config.MAX_DEVICES_PER_USER}
📱 Текущее устройство: `{current_device[:16]}...`

Вы можете использовать бота одновременно на {config.MAX_DEVICES_PER_USER} устройствах.
Каждое устройство работает независимо.
        """
        
        keyboard = [
            [InlineKeyboardButton("📋 Список устройств", callback_data="device_list")],
            [InlineKeyboardButton("🗑 Удалить неактивные", callback_data="cleanup_devices")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def show_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать помощь"""
        help_text = """
ℹ️ **Помощь**

**Основные функции:**
💼 **Мои кошельки** - просмотр добавленных кошельков и их балансов
➕ **Добавить кошелек** - добавление нового кошелька (seed-фраза или адрес)
📊 **Транзакции** - просмотр истории операций
⚙️ **Настройки** - настройка автопереводов и уведомлений
💸 **Переводы** - отправка средств
📱 **Устройства** - управление устройствами

**Поддерживаемые сети:**
• Ethereum (ETH)
• Binance Smart Chain (BNB)
• Polygon (MATIC)

**Безопасность:**
🔐 Все seed-фразы шифруются и хранятся в защищенном виде
🛡️ Бот не имеет доступа к вашим средствам без вашего разрешения
⚠️ Никогда не делитесь своими seed-фразами с другими людьми

**Лимиты:**
• Максимум 5 кошельков на пользователя
• Максимум 10 устройств на пользователя
• Мониторинг транзакций в реальном времени

По вопросам обращайтесь к администратору.
        """
        
        await update.message.reply_text(
            help_text,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def handle_callback_query(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик callback запросов"""
        query = update.callback_query
        await query.answer()
        
        data = query.data
        user_id = update.effective_user.id
        
        if data == "add_wallet_seed":
            self.user_states[user_id] = {"action": "waiting_seed", "step": "seed"}
            await query.edit_message_text(
                "🔑 **Добавление кошелька через seed-фразу**\n\n"
                "Отправьте вашу 12-словную seed-фразу.\n"
                "⚠️ Убедитесь, что вы находитесь в приватном чате!\n\n"
                "Пример: word1 word2 word3 ... word12",
                parse_mode=ParseMode.MARKDOWN
            )
        
        elif data == "add_wallet_address":
            self.user_states[user_id] = {"action": "waiting_address", "step": "address"}
            await query.edit_message_text(
                "📍 **Добавление кошелька по адресу**\n\n"
                "Отправьте адрес кошелька для мониторинга.\n"
                "Вы сможете только отслеживать транзакции, но не отправлять средства.\n\n"
                "Пример: 0x742d35Cc6634C0532925a3b8D93B7d4B1b6b5Fbb",
                parse_mode=ParseMode.MARKDOWN
            )
        
        elif data == "cancel":
            if user_id in self.user_states:
                del self.user_states[user_id]
            await query.edit_message_text("❌ Операция отменена.")
        
        elif data == "refresh_wallets":
            # Обновляем информацию о кошельках
            await query.edit_message_text("🔄 Обновление данных...")
            await asyncio.sleep(1)
            await self.show_wallets_updated(update, context)
        
        elif data.startswith("wallet_remove_"):
            # Удаление кошелька
            wallet_id = int(data.split("_")[2])
            await self.confirm_wallet_removal(update, context, wallet_id)
        
        elif data.startswith("confirm_remove_"):
            # Подтверждение удаления
            wallet_id = int(data.split("_")[2])
            await self.remove_wallet_confirmed(update, context, wallet_id)
        
        elif data.startswith("wallet_details_"):
            # Детали кошелька
            wallet_id = int(data.split("_")[2])
            await self.show_wallet_details(update, context, wallet_id)
        
        elif data == "mark_read":
            # Отметить транзакции как прочитанные
            await self.mark_transactions_read(update, context)
    
    async def handle_user_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка пользовательского ввода в зависимости от состояния"""
        user_id = update.effective_user.id
        text = update.message.text
        
        if user_id not in self.user_states:
            return
        
        state = self.user_states[user_id]
        
        if state["action"] == "waiting_seed":
            await self.process_seed_phrase(update, context, text)
        elif state["action"] == "waiting_address":
            await self.process_wallet_address(update, context, text)
        elif state["action"] == "waiting_wallet_name":
            await self.process_wallet_name(update, context, text)
    
    async def process_seed_phrase(self, update: Update, context: ContextTypes.DEFAULT_TYPE, seed_phrase: str):
        """Обработка seed-фразы"""
        user_id = update.effective_user.id
        
        if not self.wallet_manager.validate_seed_phrase(seed_phrase):
            await update.message.reply_text(
                "❌ Неверная seed-фраза. Убедитесь, что вы ввели 12 слов через пробел."
            )
            return
        
        # Генерируем кошелек из seed-фразы
        wallet_info = self.wallet_manager.generate_wallet_from_seed(seed_phrase)
        if not wallet_info:
            await update.message.reply_text(
                "❌ Ошибка генерации кошелька. Проверьте seed-фразу."
            )
            return
        
        # Сохраняем информацию в состоянии пользователя
        self.user_states[user_id] = {
            "action": "waiting_wallet_name",
            "wallet_address": wallet_info['address'],
            "seed_phrase": seed_phrase,
            "network": "ethereum"  # По умолчанию Ethereum
        }
        
        await update.message.reply_text(
            f"✅ **Кошелек найден!**\n\n"
            f"📍 Адрес: `{wallet_info['address']}`\n"
            f"🌐 Сеть: Ethereum\n\n"
            f"Введите название для кошелька (или отправьте любой текст для автоматического названия):",
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def process_wallet_address(self, update: Update, context: ContextTypes.DEFAULT_TYPE, address: str):
        """Обработка адреса кошелька"""
        user_id = update.effective_user.id
        
        if not self.wallet_manager.validate_wallet_address(address):
            await update.message.reply_text(
                "❌ Неверный адрес кошелька. Убедитесь, что адрес начинается с 0x и содержит 42 символа."
            )
            return
        
        # Сохраняем информацию в состоянии пользователя
        self.user_states[user_id] = {
            "action": "waiting_wallet_name",
            "wallet_address": address,
            "seed_phrase": None,
            "network": "ethereum"
        }
        
        await update.message.reply_text(
            f"✅ **Адрес кошелька принят!**\n\n"
            f"📍 Адрес: `{address}`\n"
            f"🌐 Сеть: Ethereum\n\n"
            f"Введите название для кошелька:",
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def process_wallet_name(self, update: Update, context: ContextTypes.DEFAULT_TYPE, name: str):
        """Обработка названия кошелька"""
        user_id = update.effective_user.id
        state = self.user_states[user_id]
        
        # Добавляем кошелек в базу данных
        success = self.db.add_wallet(
            user_id=user_id,
            wallet_address=state["wallet_address"],
            seed_phrase=state.get("seed_phrase"),
            network=state["network"],
            wallet_name=name
        )
        
        if success:
            await update.message.reply_text(
                f"✅ **Кошелек успешно добавлен!**\n\n"
                f"📛 Название: {name}\n"
                f"📍 Адрес: `{state['wallet_address']}`\n"
                f"🌐 Сеть: {config.SUPPORTED_NETWORKS[state['network']]['name']}\n\n"
                f"Теперь бот будет отслеживать все транзакции этого кошелька.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=self.get_main_keyboard()
            )
        else:
            await update.message.reply_text(
                "❌ Ошибка при добавлении кошелька. Попробуйте еще раз.",
                reply_markup=self.get_main_keyboard()
            )
        
        # Очищаем состояние пользователя
        del self.user_states[user_id]
    
    async def show_wallets_updated(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обновленное отображение кошельков"""
        user_id = update.effective_user.id
        wallets = self.db.get_user_wallets(user_id)
        
        if not wallets:
            await update.callback_query.edit_message_text(
                "У вас пока нет добавленных кошельков.\n"
                "Нажмите '➕ Добавить кошелек' для добавления первого кошелька."
            )
            return
        
        text = "💼 **Ваши кошельки:**\n\n"
        
        for i, wallet in enumerate(wallets, 1):
            network_name = config.SUPPORTED_NETWORKS[wallet['network']]['name']
            balance_info = self.wallet_manager.get_wallet_balance(
                wallet['wallet_address'], 
                wallet['network']
            )
            
            balance_text = "⏳ Загрузка..."
            if 'native_balance' in balance_info:
                balance = float(balance_info['native_balance']['balance'])
                symbol = balance_info['native_balance']['symbol']
                balance_text = f"{balance:.6f} {symbol}"
            elif 'error' in balance_info:
                balance_text = "❌ Ошибка загрузки"
            
            text += f"**{i}. {wallet['wallet_name'] or 'Кошелек ' + str(i)}**\n"
            text += f"🌐 Сеть: {network_name}\n"
            text += f"📍 Адрес: `{wallet['wallet_address']}`\n"
            text += f"💰 Баланс: {balance_text}\n\n"
        
        # Добавляем кнопки управления
        keyboard = []
        for i, wallet in enumerate(wallets):
            keyboard.append([
                InlineKeyboardButton(
                    f"📊 Кошелек {i+1}", 
                    callback_data=f"wallet_details_{wallet['id']}"
                ),
                InlineKeyboardButton(
                    f"🗑 Удалить {i+1}", 
                    callback_data=f"wallet_remove_{wallet['id']}"
                )
            ])
        
        keyboard.append([InlineKeyboardButton("🔄 Обновить", callback_data="refresh_wallets")])
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.callback_query.edit_message_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def confirm_wallet_removal(self, update: Update, context: ContextTypes.DEFAULT_TYPE, wallet_id: int):
        """Подтверждение удаления кошелька"""
        user_id = update.effective_user.id
        wallets = self.db.get_user_wallets(user_id)
        
        # Находим кошелек
        wallet = None
        for w in wallets:
            if w['id'] == wallet_id:
                wallet = w
                break
        
        if not wallet:
            await update.callback_query.edit_message_text("❌ Кошелек не найден.")
            return
        
        text = f"🗑 **Удаление кошелька**\n\n"
        text += f"📛 Название: {wallet['wallet_name'] or 'Без названия'}\n"
        text += f"📍 Адрес: `{wallet['wallet_address']}`\n"
        text += f"🌐 Сеть: {config.SUPPORTED_NETWORKS[wallet['network']]['name']}\n\n"
        text += f"⚠️ **Вы уверены, что хотите удалить этот кошелек?**\n"
        text += f"Это действие нельзя отменить."
        
        keyboard = [
            [
                InlineKeyboardButton("✅ Да, удалить", callback_data=f"confirm_remove_{wallet_id}"),
                InlineKeyboardButton("❌ Отмена", callback_data="refresh_wallets")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.callback_query.edit_message_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def remove_wallet_confirmed(self, update: Update, context: ContextTypes.DEFAULT_TYPE, wallet_id: int):
        """Подтвержденное удаление кошелька"""
        user_id = update.effective_user.id
        wallets = self.db.get_user_wallets(user_id)
        
        # Находим кошелек для получения адреса
        wallet = None
        for w in wallets:
            if w['id'] == wallet_id:
                wallet = w
                break
        
        if not wallet:
            await update.callback_query.edit_message_text("❌ Кошелек не найден.")
            return
        
        # Удаляем кошелек
        success = self.db.remove_wallet(user_id, wallet['wallet_address'])
        
        if success:
            await update.callback_query.edit_message_text(
                f"✅ **Кошелек удален**\n\n"
                f"📍 Адрес: `{wallet['wallet_address']}`\n"
                f"🗑 Кошелек больше не отслеживается ботом."
            )
            
            # Показываем обновленный список через 2 секунды
            await asyncio.sleep(2)
            await self.show_wallets_updated(update, context)
        else:
            await update.callback_query.edit_message_text(
                f"❌ **Ошибка удаления**\n\n"
                f"Не удалось удалить кошелек. Попробуйте еще раз."
            )
    
    async def show_wallet_details(self, update: Update, context: ContextTypes.DEFAULT_TYPE, wallet_id: int):
        """Показать детали кошелька"""
        user_id = update.effective_user.id
        wallets = self.db.get_user_wallets(user_id)
        
        # Находим кошелек
        wallet = None
        for w in wallets:
            if w['id'] == wallet_id:
                wallet = w
                break
        
        if not wallet:
            await update.callback_query.edit_message_text("❌ Кошелек не найден.")
            return
        
        network_name = config.SUPPORTED_NETWORKS[wallet['network']]['name']
        balance_info = self.wallet_manager.get_wallet_balance(
            wallet['wallet_address'], 
            wallet['network']
        )
        
        text = f"📊 **Детали кошелька**\n\n"
        text += f"📛 Название: {wallet['wallet_name'] or 'Без названия'}\n"
        text += f"🌐 Сеть: {network_name}\n"
        text += f"📍 Адрес: `{wallet['wallet_address']}`\n"
        text += f"📅 Добавлен: {wallet['created_at']}\n\n"
        
        if 'native_balance' in balance_info:
            balance = float(balance_info['native_balance']['balance'])
            symbol = balance_info['native_balance']['symbol']
            text += f"💰 **Баланс:** {balance:.6f} {symbol}\n"
        elif 'error' in balance_info:
            text += f"💰 **Баланс:** ❌ Ошибка загрузки\n"
            text += f"🔍 Ошибка: {balance_info['error']}\n"
        else:
            text += f"💰 **Баланс:** ⏳ Загрузка...\n"
        
        has_seed = wallet.get('encrypted_seed') is not None
        text += f"🔑 **Приватный ключ:** {'✅ Есть' if has_seed else '❌ Только мониторинг'}\n"
        
        keyboard = [
            [InlineKeyboardButton("🔄 Обновить баланс", callback_data=f"wallet_details_{wallet_id}")],
            [InlineKeyboardButton("🗑 Удалить кошелек", callback_data=f"wallet_remove_{wallet_id}")],
            [InlineKeyboardButton("◀️ Назад к списку", callback_data="refresh_wallets")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.callback_query.edit_message_text(
            text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def mark_transactions_read(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Отметить транзакции как прочитанные"""
        user_id = update.effective_user.id
        transactions = self.db.get_unnotified_transactions(user_id)
        
        # Отмечаем все неуведомленные транзакции как прочитанные
        for tx in transactions:
            self.db.mark_transaction_notified(tx['id'])
        
        await update.callback_query.edit_message_text(
            f"✅ **Транзакции отмечены как прочитанные**\n\n"
            f"📊 Обработано транзакций: {len(transactions)}"
        )
    
    def run(self):
        """Запуск бота"""
        if not config.TELEGRAM_BOT_TOKEN or config.TELEGRAM_BOT_TOKEN == 'your_bot_token_here':
            logger.error("TELEGRAM_BOT_TOKEN не установлен или содержит значение по умолчанию!")
            logger.error("Получите токен у @BotFather и обновите файл .env")
            return
        
        try:
            # Создаем приложение
            self.application = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()
            
            # Добавляем обработчики
            self.application.add_handler(CommandHandler("start", self.start))
            self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
            self.application.add_handler(CallbackQueryHandler(self.handle_callback_query))
            
            # Запускаем бота
            logger.info("🚀 Бот запускается...")
            self.application.run_polling(allowed_updates=Update.ALL_TYPES)
        except Exception as e:
            logger.error(f"Ошибка при запуске бота: {e}")
            if "Unauthorized" in str(e):
                logger.error("Проверьте правильность TELEGRAM_BOT_TOKEN в файле .env")

if __name__ == "__main__":
    bot = CryptoBot()
    bot.run()
