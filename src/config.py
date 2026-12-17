import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    base_url: str = "https://api.gateio.ws/api/v4"
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")
    interval: str = os.getenv("INTERVAL", "4h")
    min_quote_volume_usdt: float = float(os.getenv("MIN_QUOTE_VOLUME_USDT", "1000000"))
    top_n: int = int(os.getenv("TOP_N", "10"))
    market_type: str = os.getenv("MARKET_TYPE", "spot")
    tenkan: int = int(os.getenv("TENKAN", "9"))
    kijun: int = int(os.getenv("KIJUN", "26"))
    senkou_b: int = int(os.getenv("SENKOU_B", "52"))
    displacement: int = int(os.getenv("DISPLACEMENT", "26"))
    request_limit: int = int(os.getenv("CANDLE_LIMIT", "150"))
    concurrency: int = int(os.getenv("CONCURRENT_REQUESTS", "15"))
SETTINGS = Settings()
