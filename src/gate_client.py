import asyncio
import random
from typing import Iterable

import aiohttp


class GateClient:
    def __init__(self, base_url: str, concurrency: int = 15):
        self.base_url = base_url.rstrip("/")
        self.semaphore = asyncio.Semaphore(concurrency)

    async def _request(self, session: aiohttp.ClientSession, path: str, params: dict | None = None):
        url = f"{self.base_url}{path}"
        for attempt in range(4):
            try:
                async with self.semaphore:
                    async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=30)) as response:
                        if response.status in (429, *range(500, 600)):
                            if attempt == 3:
                                response.raise_for_status()
                            await asyncio.sleep((2 ** attempt) + random.uniform(0, 0.25))
                            continue
                        response.raise_for_status()
                        return await response.json()
            except (aiohttp.ClientError, asyncio.TimeoutError):
                if attempt == 3:
                    raise
                await asyncio.sleep((2 ** attempt) + random.uniform(0, 0.25))
        raise RuntimeError(f"request failed: {url}")

    async def liquid_pairs(self, session: aiohttp.ClientSession, market_type: str, min_volume: float) -> list[str]:
        if market_type not in ("spot", "futures"):
            raise ValueError("MARKET_TYPE must be 'spot' or 'futures'")
        path = "/spot/tickers" if market_type == "spot" else "/futures/usdt/tickers"
        rows = await self._request(session, path)
        pairs = []
        for row in rows:
            pair = row.get("currency_pair") or row.get("contract")
            if not pair or not pair.endswith("_USDT"):
                continue
            if pair in {"USDC_USDT", "FDUSD_USDT", "DAI_USDT", "TUSD_USDT", "USDE_USDT"}:
                continue
            upper = pair.upper()
            if any(token in upper for token in ("3L", "3S", "5L", "5S")):
                continue
            volume = row.get("quote_volume")
            if volume is None:
                volume = row.get("volume_24h_quote") or row.get("volume_24h_usd")
            try:
                if float(volume or 0) >= min_volume:
                    pairs.append(pair)
            except (TypeError, ValueError):
                continue
        return sorted(set(pairs))

    async def candlesticks(self, session: aiohttp.ClientSession, pair: str, interval: str, limit: int, market_type: str):
        path = "/spot/candlesticks" if market_type == "spot" else "/futures/usdt/candlesticks"
        params = {"currency_pair": pair, "interval": interval, "limit": limit}
        if market_type == "futures":
            params = {"contract": pair, "interval": interval, "limit": limit}
        rows = await self._request(session, path, params)
        return pair, rows

    async def fetch_all(
        self,
        pairs: Iterable[str],
        interval: str,
        limit: int,
        market_type: str,
    ):
        async with aiohttp.ClientSession() as session:
            tasks = [self.candlesticks(session, pair, interval, limit, market_type) for pair in pairs]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        candles = {}
        for result in results:
            if isinstance(result, Exception):
                continue
            pair, rows = result
            candles[pair] = rows
        return candles
