"""Pure-Python technical indicators with zero external dependencies.

Implements:
- True Range & Wilder ATR
- SuperTrend (direction + line)
- Bollinger Bands (middle, upper, lower, bandwidth, %B)
- Bill Williams 5-bar Fractals (strictly confirmed at i = center + 2, zero look-ahead)
- Donchian rolling high/low (previous N bars, excluding current bar)
- Rolling percentile helper for volatility compression / range detection
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence

from src.market_data import Candle


def compute_atr(candles: Sequence[Candle], period: int = 14) -> List[Optional[float]]:
    """Wilder's Average True Range (ATR)."""
    n = len(candles)
    atr: List[Optional[float]] = [None] * n
    if n < period + 1:
        return atr

    tr: List[float] = [0.0] * n
    for i in range(n):
        if i == 0:
            tr[i] = candles[i].high - candles[i].low
        else:
            prev_close = candles[i - 1].close
            tr[i] = max(
                candles[i].high - candles[i].low,
                abs(candles[i].high - prev_close),
                abs(candles[i].low - prev_close),
            )

    initial_sum = sum(tr[1 : period + 1])
    atr[period] = initial_sum / period
    for i in range(period + 1, n):
        prev_atr = atr[i - 1]
        assert prev_atr is not None
        atr[i] = (prev_atr * (period - 1) + tr[i]) / period
    return atr


def compute_supertrend(
    candles: Sequence[Candle],
    atr_period: int = 14,
    multiplier: float = 3.0,
) -> Dict[str, List[Optional[float]]]:
    """Compute SuperTrend line and direction (+1 bullish, -1 bearish)."""
    n = len(candles)
    atr = compute_atr(candles, atr_period)
    st_line: List[Optional[float]] = [None] * n
    st_dir: List[Optional[int]] = [None] * n
    final_upper: List[Optional[float]] = [None] * n
    final_lower: List[Optional[float]] = [None] * n

    for i in range(n):
        a = atr[i]
        if a is None:
            continue
        hl2 = (candles[i].high + candles[i].low) / 2.0
        basic_upper = hl2 + multiplier * a
        basic_lower = hl2 - multiplier * a

        if i == 0 or final_upper[i - 1] is None or final_lower[i - 1] is None:
            final_upper[i] = basic_upper
            final_lower[i] = basic_lower
            st_dir[i] = 1 if candles[i].close >= hl2 else -1
            st_line[i] = final_lower[i] if st_dir[i] == 1 else final_upper[i]
            continue

        prev_fu = final_upper[i - 1]
        prev_fl = final_lower[i - 1]
        prev_close = candles[i - 1].close
        prev_dir = st_dir[i - 1]
        assert prev_fu is not None and prev_fl is not None and prev_dir is not None

        if basic_upper < prev_fu or prev_close > prev_fu:
            cur_fu = basic_upper
        else:
            cur_fu = prev_fu

        if basic_lower > prev_fl or prev_close < prev_fl:
            cur_fl = basic_lower
        else:
            cur_fl = prev_fl

        final_upper[i] = cur_fu
        final_lower[i] = cur_fl

        close = candles[i].close
        if prev_dir == 1:
            if close < cur_fl:
                cur_dir = -1
            else:
                cur_dir = 1
        else:
            if close > cur_fu:
                cur_dir = 1
            else:
                cur_dir = -1

        st_dir[i] = cur_dir
        st_line[i] = cur_fl if cur_dir == 1 else cur_fu

    return {
        "atr": atr,
        "line": st_line,
        "dir": st_dir,  # type: ignore[dict-item]
    }


def compute_bollinger(
    candles: Sequence[Candle],
    period: int = 20,
    num_std: float = 2.0,
) -> Dict[str, List[Optional[float]]]:
    """Compute Bollinger Bands, bandwidth ((upper-lower)/mid), and %B."""
    n = len(candles)
    closes = [c.close for c in candles]
    mid: List[Optional[float]] = [None] * n
    upper: List[Optional[float]] = [None] * n
    lower: List[Optional[float]] = [None] * n
    bandwidth: List[Optional[float]] = [None] * n
    percent_b: List[Optional[float]] = [None] * n

    for i in range(period - 1, n):
        window = closes[i - period + 1 : i + 1]
        mean = sum(window) / period
        variance = sum((x - mean) ** 2 for x in window) / period
        std = math.sqrt(variance)
        u = mean + num_std * std
        l = mean - num_std * std
        mid[i] = mean
        upper[i] = u
        lower[i] = l
        bandwidth[i] = (u - l) / mean if mean > 0 else 0.0
        span = u - l
        percent_b[i] = (closes[i] - l) / span if span > 0 else 0.5

    return {
        "mid": mid,
        "upper": upper,
        "lower": lower,
        "bandwidth": bandwidth,
        "percent_b": percent_b,
    }


def compute_confirmed_fractals(candles: Sequence[Candle]) -> Dict[str, List[Optional[float]]]:
    """Bill Williams 5-bar fractals confirmed strictly at bar i (pivot at i-2).

    bull_fractal[i]: low price of confirmed swing low at i-2 (or None)
    bear_fractal[i]: high price of confirmed swing high at i-2 (or None)
    """
    n = len(candles)
    bull: List[Optional[float]] = [None] * n
    bear: List[Optional[float]] = [None] * n

    for i in range(4, n):
        c_low = candles[i - 2].low
        if (
            c_low < candles[i - 4].low
            and c_low < candles[i - 3].low
            and c_low < candles[i - 1].low
            and c_low < candles[i].low
        ):
            bull[i] = c_low

        c_high = candles[i - 2].high
        if (
            c_high > candles[i - 4].high
            and c_high > candles[i - 3].high
            and c_high > candles[i - 1].high
            and c_high > candles[i].high
        ):
            bear[i] = c_high

    return {"bull": bull, "bear": bear}


def donchian_prev_high(candles: Sequence[Candle], idx: int, lookback: int = 20) -> Optional[float]:
    """Highest high of the `lookback` bars strictly BEFORE idx."""
    if idx < lookback:
        return None
    return max(c.high for c in candles[idx - lookback : idx])


def donchian_prev_low(candles: Sequence[Candle], idx: int, lookback: int = 20) -> Optional[float]:
    """Lowest low of the `lookback` bars strictly BEFORE idx."""
    if idx < lookback:
        return None
    return min(c.low for c in candles[idx - lookback : idx])


def rolling_percentile_rank(
    values: Sequence[Optional[float]],
    idx: int,
    window: int = 100,
) -> Optional[float]:
    """Percentile rank [0..1] of values[idx] within the trailing window."""
    cur = values[idx]
    if cur is None:
        return None
    start = max(0, idx - window + 1)
    sample = [v for v in values[start : idx + 1] if v is not None]
    if len(sample) < 20:
        return None
    below_or_eq = sum(1 for v in sample if v <= cur)
    return below_or_eq / len(sample)
