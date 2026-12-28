"""Market data fetcher for BTC, XAUt, PAXG, ETH, ZEC, and BNB.

Uses Kraken public OHLC API (works globally including US GitHub Actions runners,
no API key required, returns up to 720 hourly candles per call).
Falls back to CoinGecko simple price API for live mark-to-market spot pricing
if a Kraken ticker request fails temporarily.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

ASSETS: List[str] = ["BTC", "XAUt", "PAXG", "ETH", "ZEC", "BNB"]

KRAKEN_PAIRS: Dict[str, str] = {
    "BTC": "XBTUSD",
    "XAUt": "XAUTUSD",
    "PAXG": "PAXGUSD",
    "ETH": "ETHUSD",
    "ZEC": "ZECUSD",
    "BNB": "BNBUSD",
}

COINGECKO_IDS: Dict[str, str] = {
    "BTC": "bitcoin",
    "XAUt": "tether-gold",
    "PAXG": "pax-gold",
    "ETH": "ethereum",
    "ZEC": "zcash",
    "BNB": "binancecoin",
}

USER_AGENT = "24horas-paper-trader/1.0 (+https://github.com/lombanafernando807-source/24horas)"


@dataclass
class Candle:
    timestamp: int  # Unix seconds (candle open time)
    open: float
    high: float
    low: float
    close: float
    volume: float

    @property
    def close_time(self) -> int:
        return self.timestamp + 3600


def _http_get_json(url: str, timeout: int = 15, retries: int = 3) -> dict:
    last_err: Optional[Exception] = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            if attempt < retries - 1:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def fetch_kraken_ohlc(asset: str, interval_min: int = 60, since: Optional[int] = None) -> List[Candle]:
    """Fetch OHLCV candles from Kraken for a given asset symbol."""
    pair = KRAKEN_PAIRS[asset]
    url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval={interval_min}"
    if since is not None:
        url += f"&since={since}"
    payload = _http_get_json(url)
    if payload.get("error"):
        raise RuntimeError(f"Kraken API error for {asset} ({pair}): {payload['error']}")
    result = payload.get("result", {})
    data_keys = [k for k in result.keys() if k != "last"]
    if not data_keys:
        raise RuntimeError(f"Kraken returned no OHLC data for {asset} ({pair})")
    raw_rows = result[data_keys[0]]
    candles: List[Candle] = []
    for row in raw_rows:
        # [time, open, high, low, close, vwap, volume, count]
        candles.append(
            Candle(
                timestamp=int(row[0]),
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                volume=float(row[6]),
            )
        )
    candles.sort(key=lambda c: c.timestamp)
    return candles


def fetch_coingecko_spot_prices(assets: Optional[List[str]] = None) -> Dict[str, float]:
    """Fetch spot USD prices from CoinGecko as a fallback source."""
    targets = assets or ASSETS
    ids = ",".join(COINGECKO_IDS[a] for a in targets)
    url = f"https://api.coingecko.com/api/v3/simple/price?ids={ids}&vs_currencies=usd"
    payload = _http_get_json(url)
    prices: Dict[str, float] = {}
    for asset in targets:
        cg_id = COINGECKO_IDS[asset]
        if cg_id in payload and "usd" in payload[cg_id]:
            prices[asset] = float(payload[cg_id]["usd"])
    return prices


def fetch_all_market_data(
    assets: Optional[List[str]] = None,
    interval_min: int = 60,
    now_ts: Optional[int] = None,
) -> Tuple[Dict[str, List[Candle]], Dict[str, float], Dict[str, str]]:
    """Fetch closed hourly candles and live spot price for all assets.

    Returns:
        closed_candles: asset -> list of fully closed Candle objects
        spot_prices:    asset -> latest live price (USD)
        sources:        asset -> data source descriptor
    """
    targets = assets or ASSETS
    current_ts = int(now_ts if now_ts is not None else time.time())
    closed_candles: Dict[str, List[Candle]] = {}
    spot_prices: Dict[str, float] = {}
    sources: Dict[str, str] = {}
    fallback_needed: List[str] = []

    for asset in targets:
        try:
            candles = fetch_kraken_ohlc(asset, interval_min=interval_min)
            if not candles:
                raise RuntimeError("Empty candle list")
            # Live price from latest candle (even if currently forming)
            spot_prices[asset] = candles[-1].close
            # Only closed candles are safe for look-ahead-free signal evaluation
            step = interval_min * 60
            closed = [c for c in candles if (c.timestamp + step) <= current_ts]
            if not closed and len(candles) > 1:
                closed = candles[:-1]
            closed_candles[asset] = closed
            sources[asset] = f"kraken:{KRAKEN_PAIRS[asset]}"
        except Exception:
            fallback_needed.append(asset)
            closed_candles[asset] = []

    if fallback_needed:
        try:
            cg_prices = fetch_coingecko_spot_prices(fallback_needed)
            for asset in fallback_needed:
                if asset in cg_prices:
                    spot_prices[asset] = cg_prices[asset]
                    sources[asset] = f"coingecko:{COINGECKO_IDS[asset]} (spot_only)"
        except Exception:
            pass

    return closed_candles, spot_prices, sources
