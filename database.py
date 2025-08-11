import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from cryptography.fernet import Fernet
import config

class Database:
    def __init__(self, db_path: str = config.DATABASE_PATH):
        self.db_path = db_path
        self.encryption_key = config.ENCRYPTION_KEY.encode() if len(config.ENCRYPTION_KEY) == 32 else Fernet.generate_key()
        self.cipher = Fernet(self.encryption_key)
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Таблица пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    auto_transfer_enabled BOOLEAN DEFAULT FALSE,
                    destination_wallet TEXT
                )
            ''')
            
            # Таблица кошельков
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS wallets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    wallet_address TEXT NOT NULL,
                    encrypted_seed TEXT,
                    network TEXT NOT NULL,
                    wallet_name TEXT,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # Таблица устройств
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_devices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    device_id TEXT NOT NULL,
                    device_name TEXT,
                    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # Таблица транзакций
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    wallet_address TEXT,
                    tx_hash TEXT UNIQUE,
                    network TEXT,
                    tx_type TEXT, -- 'incoming', 'outgoing'
                    token_symbol TEXT,
                    token_amount TEXT,
                    token_address TEXT,
                    from_address TEXT,
                    to_address TEXT,
                    block_number INTEGER,
                    timestamp TIMESTAMP,
                    notified BOOLEAN DEFAULT FALSE,
                    processed BOOLEAN DEFAULT FALSE,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            # Таблица настроек автопереводов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS auto_transfer_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    source_wallet TEXT,
                    destination_wallet TEXT,
                    token_address TEXT,
                    min_amount TEXT,
                    is_enabled BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            conn.commit()
    
    def encrypt_data(self, data: str) -> str:
        """Шифрование данных"""
        return self.cipher.encrypt(data.encode()).decode()
    
    def decrypt_data(self, encrypted_data: str) -> str:
        """Расшифровка данных"""
        return self.cipher.decrypt(encrypted_data.encode()).decode()
    
    def add_user(self, user_id: int, username: str = None, first_name: str = None, last_name: str = None) -> bool:
        """Добавление нового пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO users (user_id, username, first_name, last_name)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, username, first_name, last_name))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error adding user: {e}")
            return False
    
    def get_user(self, user_id: int) -> Optional[Dict]:
        """Получение информации о пользователе"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
                row = cursor.fetchone()
                if row:
                    columns = [description[0] for description in cursor.description]
                    return dict(zip(columns, row))
                return None
        except Exception as e:
            print(f"Error getting user: {e}")
            return None
    
    def add_wallet(self, user_id: int, wallet_address: str, seed_phrase: str = None, 
                   network: str = 'ethereum', wallet_name: str = None) -> bool:
        """Добавление кошелька"""
        try:
            # Проверяем количество кошельков пользователя
            wallet_count = self.get_user_wallet_count(user_id)
            if wallet_count >= config.MAX_WALLETS_PER_USER:
                return False
            
            encrypted_seed = self.encrypt_data(seed_phrase) if seed_phrase else None
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO wallets (user_id, wallet_address, encrypted_seed, network, wallet_name)
                    VALUES (?, ?, ?, ?, ?)
                ''', (user_id, wallet_address, encrypted_seed, network, wallet_name))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error adding wallet: {e}")
            return False
    
    def get_user_wallets(self, user_id: int) -> List[Dict]:
        """Получение всех кошельков пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM wallets WHERE user_id = ? AND is_active = TRUE
                ''', (user_id,))
                rows = cursor.fetchall()
                columns = [description[0] for description in cursor.description]
                return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            print(f"Error getting user wallets: {e}")
            return []
    
    def get_user_wallet_count(self, user_id: int) -> int:
        """Получение количества кошельков пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COUNT(*) FROM wallets WHERE user_id = ? AND is_active = TRUE
                ''', (user_id,))
                return cursor.fetchone()[0]
        except Exception as e:
            print(f"Error getting wallet count: {e}")
            return 0
    
    def remove_wallet(self, user_id: int, wallet_address: str) -> bool:
        """Удаление кошелька (деактивация)"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE wallets SET is_active = FALSE 
                    WHERE user_id = ? AND wallet_address = ?
                ''', (user_id, wallet_address))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error removing wallet: {e}")
            return False
    
    def add_transaction(self, user_id: int, wallet_address: str, tx_hash: str, 
                       network: str, tx_type: str, token_symbol: str, token_amount: str,
                       token_address: str = None, from_address: str = None, 
                       to_address: str = None, block_number: int = None) -> bool:
        """Добавление транзакции"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO transactions 
                    (user_id, wallet_address, tx_hash, network, tx_type, token_symbol, 
                     token_amount, token_address, from_address, to_address, block_number, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (user_id, wallet_address, tx_hash, network, tx_type, token_symbol,
                      token_amount, token_address, from_address, to_address, 
                      block_number, datetime.now()))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error adding transaction: {e}")
            return False
    
    def get_unnotified_transactions(self, user_id: int) -> List[Dict]:
        """Получение неуведомленных транзакций"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM transactions 
                    WHERE user_id = ? AND notified = FALSE
                    ORDER BY timestamp DESC
                ''', (user_id,))
                rows = cursor.fetchall()
                columns = [description[0] for description in cursor.description]
                return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            print(f"Error getting unnotified transactions: {e}")
            return []
    
    def mark_transaction_notified(self, tx_id: int) -> bool:
        """Отметить транзакцию как уведомленную"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE transactions SET notified = TRUE WHERE id = ?
                ''', (tx_id,))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error marking transaction as notified: {e}")
            return False
    
    def set_auto_transfer(self, user_id: int, enabled: bool, destination_wallet: str = None) -> bool:
        """Настройка автоматических переводов"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE users SET auto_transfer_enabled = ?, destination_wallet = ?
                    WHERE user_id = ?
                ''', (enabled, destination_wallet, user_id))
                conn.commit()
                return cursor.rowcount > 0
        except Exception as e:
            print(f"Error setting auto transfer: {e}")
            return False
    
    def add_device(self, user_id: int, device_id: str, device_name: str = None) -> bool:
        """Добавление устройства"""
        try:
            # Проверяем количество устройств
            device_count = self.get_user_device_count(user_id)
            if device_count >= config.MAX_DEVICES_PER_USER:
                return False
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO user_devices (user_id, device_id, device_name, last_active)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, device_id, device_name, datetime.now()))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error adding device: {e}")
            return False
    
    def get_user_device_count(self, user_id: int) -> int:
        """Получение количества устройств пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT COUNT(*) FROM user_devices WHERE user_id = ? AND is_active = TRUE
                ''', (user_id,))
                return cursor.fetchone()[0]
        except Exception as e:
            print(f"Error getting device count: {e}")
            return 0
    
    def get_all_monitored_wallets(self) -> List[Tuple[int, str, str]]:
        """Получение всех кошельков для мониторинга (user_id, wallet_address, network)"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT user_id, wallet_address, network 
                    FROM wallets WHERE is_active = TRUE
                ''')
                return cursor.fetchall()
        except Exception as e:
            print(f"Error getting monitored wallets: {e}")
            return []
