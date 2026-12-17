import asyncio
import logging
from datetime import datetime, timedelta, timezone

import aiohttp

from .config import SETTINGS
from .gate_client import GateClient
from .notifier import format_message, send_telegram
from .strategy import analyze_pair


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger(__name__)


async def run() -> None:
    client = GateClient(SETTINGS.base_url, SETTINGS.concurrency)
    async with aiohttp.ClientSession() as session:
        pairs = await client.liquid_pairs(session, SETTINGS.market_type, SETTINGS.min_quote_volume_usdt)
    LOGGER.info("Liquid pairs selected: %d", len(pairs))

    candles = await client.fetch_all(pairs, SETTINGS.interval, SETTINGS.request_limit, SETTINGS.market_type)
    results = []
    for pair, rows in candles.items():
        try:
            result = analyze_pair(
                pair,
                rows,
                SETTINGS.market_type,
                SETTINGS.tenkan,
                SETTINGS.kijun,
                SETTINGS.senkou_b,
                SETTINGS.displacement,
            )
            if result:
                results.append(result)
        except (TypeError, ValueError, IndexError) as exc:
            LOGGER.warning("Skip %s: %s", pair, exc)

    bullish = sorted((item for item in results if item["side"] == "bull"), key=lambda x: x["score"], reverse=True)[:SETTINGS.top_n]
    bearish = sorted((item for item in results if item["side"] == "bear"), key=lambda x: x["score"], reverse=True)[:SETTINGS.top_n]

    utc_plus_8 = timezone(timedelta(hours=8))
    now = datetime.now(utc_plus_8).strftime("%Y-%m-%d %H:%M UTC+8")
    message = format_message(now, SETTINGS.interval.upper(), bullish, bearish)
    LOGGER.info("Signals: bull=%d bear=%d", len(bullish), len(bearish))
    await send_telegram(SETTINGS.telegram_bot_token, SETTINGS.telegram_chat_id, message)


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
