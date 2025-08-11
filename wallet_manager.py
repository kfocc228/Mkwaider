from web3 import Web3
from eth_account import Account
from mnemonic import Mnemonic
import json
from typing import Dict, List, Optional, Tuple
import config

class WalletManager:
    def __init__(self):
        self.networks = config.SUPPORTED_NETWORKS
        self.web3_connections = {}
        self.mnemo = Mnemonic("english")
        self._init_web3_connections()
    
    def _init_web3_connections(self):
        """Инициализация подключений к блокчейн сетям"""
        for network_key, network_info in self.networks.items():
            try:
                web3 = Web3(Web3.HTTPProvider(network_info['rpc_url']))
                if web3.is_connected():
                    self.web3_connections[network_key] = web3
                    print(f"✅ Connected to {network_info['name']}")
                else:
                    print(f"❌ Failed to connect to {network_info['name']}")
            except Exception as e:
                print(f"❌ Error connecting to {network_info['name']}: {e}")
    
    def validate_seed_phrase(self, seed_phrase: str) -> bool:
        """Валидация seed-фразы"""
        try:
            words = seed_phrase.strip().split()
            if len(words) != 12:
                return False
            return self.mnemo.check(seed_phrase)
        except Exception:
            return False
    
    def validate_wallet_address(self, address: str, network: str = 'ethereum') -> bool:
        """Валидация адреса кошелька"""
        try:
            if network in ['ethereum', 'bsc', 'polygon']:
                return Web3.is_address(address)
            return False
        except Exception:
            return False
    
    def generate_wallet_from_seed(self, seed_phrase: str, network: str = 'ethereum') -> Optional[Dict]:
        """Генерация кошелька из seed-фразы"""
        try:
            if not self.validate_seed_phrase(seed_phrase):
                return None
            
            # Генерируем приватный ключ из seed-фразы
            Account.enable_unaudited_hdwallet_features()
            account = Account.from_mnemonic(seed_phrase)
            
            return {
                'address': account.address,
                'private_key': account.key.hex(),
                'network': network
            }
        except Exception as e:
            print(f"Error generating wallet from seed: {e}")
            return None
    
    def get_wallet_balance(self, address: str, network: str = 'ethereum') -> Dict:
        """Получение баланса кошелька"""
        try:
            if network not in self.web3_connections:
                return {'error': f'Network {network} not supported'}
            
            web3 = self.web3_connections[network]
            
            # Получаем баланс нативной валюты
            balance_wei = web3.eth.get_balance(address)
            balance_ether = web3.from_wei(balance_wei, 'ether')
            
            network_info = self.networks[network]
            
            result = {
                'address': address,
                'network': network,
                'native_balance': {
                    'symbol': network_info['native_token'],
                    'balance': str(balance_ether),
                    'wei': str(balance_wei)
                },
                'tokens': []
            }
            
            # Здесь можно добавить получение балансов токенов ERC-20
            # Для упрощения пока возвращаем только нативный баланс
            
            return result
        except Exception as e:
            return {'error': f'Error getting balance: {str(e)}'}
    
    def get_transaction_history(self, address: str, network: str = 'ethereum', 
                               limit: int = 10) -> List[Dict]:
        """Получение истории транзакций"""
        try:
            if network not in self.web3_connections:
                return []
            
            web3 = self.web3_connections[network]
            
            # Получаем последние блоки для поиска транзакций
            latest_block = web3.eth.block_number
            transactions = []
            
            # Простой поиск транзакций в последних блоках
            for block_num in range(max(0, latest_block - 100), latest_block + 1):
                try:
                    block = web3.eth.get_block(block_num, full_transactions=True)
                    for tx in block.transactions:
                        if tx['to'] == address or tx['from'] == address:
                            tx_info = {
                                'hash': tx['hash'].hex(),
                                'from': tx['from'],
                                'to': tx['to'],
                                'value': str(web3.from_wei(tx['value'], 'ether')),
                                'block_number': block_num,
                                'gas_used': tx['gas'],
                                'type': 'incoming' if tx['to'] == address else 'outgoing'
                            }
                            transactions.append(tx_info)
                            
                            if len(transactions) >= limit:
                                return transactions[:limit]
                except Exception as e:
                    continue
            
            return transactions
        except Exception as e:
            print(f"Error getting transaction history: {e}")
            return []
    
    def send_transaction(self, from_address: str, private_key: str, to_address: str, 
                        amount: str, network: str = 'ethereum') -> Optional[str]:
        """Отправка транзакции"""
        try:
            if network not in self.web3_connections:
                return None
            
            web3 = self.web3_connections[network]
            
            # Получаем nonce
            nonce = web3.eth.get_transaction_count(from_address)
            
            # Конвертируем amount в wei
            amount_wei = web3.to_wei(amount, 'ether')
            
            # Получаем цену газа
            gas_price = web3.eth.gas_price
            
            # Создаем транзакцию
            transaction = {
                'to': to_address,
                'value': amount_wei,
                'gas': 21000,
                'gasPrice': gas_price,
                'nonce': nonce,
                'chainId': self.networks[network]['chain_id']
            }
            
            # Подписываем транзакцию
            signed_txn = web3.eth.account.sign_transaction(transaction, private_key)
            
            # Отправляем транзакцию
            tx_hash = web3.eth.send_raw_transaction(signed_txn.rawTransaction)
            
            return tx_hash.hex()
        except Exception as e:
            print(f"Error sending transaction: {e}")
            return None
    
    def get_token_balance(self, wallet_address: str, token_address: str, 
                         network: str = 'ethereum') -> Optional[Dict]:
        """Получение баланса токена ERC-20"""
        try:
            if network not in self.web3_connections:
                return None
            
            web3 = self.web3_connections[network]
            
            # ERC-20 ABI для функций balanceOf и decimals
            erc20_abi = [
                {
                    "constant": True,
                    "inputs": [{"name": "_owner", "type": "address"}],
                    "name": "balanceOf",
                    "outputs": [{"name": "balance", "type": "uint256"}],
                    "type": "function"
                },
                {
                    "constant": True,
                    "inputs": [],
                    "name": "decimals",
                    "outputs": [{"name": "", "type": "uint8"}],
                    "type": "function"
                },
                {
                    "constant": True,
                    "inputs": [],
                    "name": "symbol",
                    "outputs": [{"name": "", "type": "string"}],
                    "type": "function"
                }
            ]
            
            contract = web3.eth.contract(address=token_address, abi=erc20_abi)
            
            balance = contract.functions.balanceOf(wallet_address).call()
            decimals = contract.functions.decimals().call()
            symbol = contract.functions.symbol().call()
            
            # Конвертируем баланс с учетом decimals
            formatted_balance = balance / (10 ** decimals)
            
            return {
                'token_address': token_address,
                'symbol': symbol,
                'balance': str(formatted_balance),
                'raw_balance': str(balance),
                'decimals': decimals
            }
        except Exception as e:
            print(f"Error getting token balance: {e}")
            return None
    
    def monitor_new_transactions(self, wallet_addresses: List[str], 
                                network: str = 'ethereum') -> List[Dict]:
        """Мониторинг новых транзакций для списка адресов"""
        try:
            if network not in self.web3_connections:
                return []
            
            web3 = self.web3_connections[network]
            latest_block = web3.eth.block_number
            new_transactions = []
            
            # Проверяем последние несколько блоков
            for block_num in range(max(0, latest_block - 2), latest_block + 1):
                try:
                    block = web3.eth.get_block(block_num, full_transactions=True)
                    for tx in block.transactions:
                        # Проверяем, касается ли транзакция наших адресов
                        if tx['to'] in wallet_addresses or tx['from'] in wallet_addresses:
                            tx_info = {
                                'hash': tx['hash'].hex(),
                                'from': tx['from'],
                                'to': tx['to'],
                                'value': str(web3.from_wei(tx['value'], 'ether')),
                                'block_number': block_num,
                                'network': network,
                                'timestamp': block.timestamp,
                                'type': 'incoming' if tx['to'] in wallet_addresses else 'outgoing'
                            }
                            new_transactions.append(tx_info)
                except Exception as e:
                    continue
            
            return new_transactions
        except Exception as e:
            print(f"Error monitoring transactions: {e}")
            return []
