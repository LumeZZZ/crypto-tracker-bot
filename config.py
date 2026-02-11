import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')
DEFAULT_INTERVAL = 300  # секунд
DEFAULT_CHANGE_PERCENT = 5.0
MIN_INTERVAL = 10
MAX_INTERVAL = 3600

DEFAULT_PAIRS = [
    "BTC/USDT",
    "ETH/USDT", 
    "ETH/BTC",
    "SOL/USDT",
    "JLP/USDT",
    "XAUT/USDT",
    "TWT/USDT"
]