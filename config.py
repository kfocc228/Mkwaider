import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')

# Database Configuration
DATABASE_PATH = os.getenv('DATABASE_PATH', 'crypto_bot.db')

# Blockchain RPC URLs
ETH_RPC_URL = os.getenv('ETH_RPC_URL', 'https://cloudflare-eth.com')
BSC_RPC_URL = os.getenv('BSC_RPC_URL', 'https://bsc-dataseed1.binance.org/')
POLYGON_RPC_URL = os.getenv('POLYGON_RPC_URL', 'https://polygon-rpc.com/')

# API Keys
INFURA_API_KEY = os.getenv('INFURA_API_KEY', '')
ALCHEMY_API_KEY = os.getenv('ALCHEMY_API_KEY', '')

# Security
ENCRYPTION_KEY = os.getenv('ENCRYPTION_KEY', 'your_32_byte_encryption_key_here')

# Bot Settings
MAX_WALLETS_PER_USER = int(os.getenv('MAX_WALLETS_PER_USER', '5'))
MAX_DEVICES_PER_USER = int(os.getenv('MAX_DEVICES_PER_USER', '10'))
MONITORING_INTERVAL = int(os.getenv('MONITORING_INTERVAL', '30'))

# Supported Networks
SUPPORTED_NETWORKS = {
    'ethereum': {
        'name': 'Ethereum',
        'rpc_url': ETH_RPC_URL,
        'chain_id': 1,
        'native_token': 'ETH'
    },
    'bsc': {
        'name': 'Binance Smart Chain',
        'rpc_url': BSC_RPC_URL,
        'chain_id': 56,
        'native_token': 'BNB'
    },
    'polygon': {
        'name': 'Polygon',
        'rpc_url': POLYGON_RPC_URL,
        'chain_id': 137,
        'native_token': 'MATIC'
    }
}
