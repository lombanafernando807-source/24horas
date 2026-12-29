"""Unit tests for indicators, strategies, backtester, and paper trading engine."""

from __future__ import annotations

import math
import unittest

from src.indicators import (
    compute_atr,
    compute_bollinger,
    compute_confirmed_fractals,
    compute_supertrend,
    donchian_prev_high,
    donchian_prev_low,
)
from src.market_data import ASSETS, Candle
from src.paper_trader import run_tick
from src.strategies import STRATEGIES, evaluate_entry_signal, prepare_indicators


def _make_trend_candles(n: int = 120, start: float = 100.0, slope: float = 0.25) -> list[Candle]:
    candles: list[Candle] = []
    price = start
    ts0 = 1798000000
    for i in range(n):
        wave = math.sin(i * 0.55) * 2.0
        o = price
        c = price + slope + wave * 0.25
        h = max(o, c) + 0.8 + abs(math.cos(i * 0.7)) * 0.6
        l = min(o, c) - 0.8 - abs(math.sin(i * 0.9)) * 0.6
        candles.append(Candle(timestamp=ts0 + i * 3600, open=o, high=h, low=l, close=c, volume=100.0))
        price = c
    return candles


class TestIndicators(unittest.TestCase):
    def test_atr_and_supertrend_lengths(self) -> None:
        cs = _make_trend_candles(80)
        atr = compute_atr(cs, 14)
        self.assertEqual(len(atr), 80)
        self.assertIsNone(atr[13])
        self.assertIsNotNone(atr[14])
        st = compute_supertrend(cs, 14, 3.5)
        self.assertEqual(len(st["dir"]), 80)
        self.assertIn(st["dir"][-1], (-1, 1))

    def test_bollinger_percent_b(self) -> None:
        cs = _make_trend_candles(60)
        bb = compute_bollinger(cs, 20, 2.0)
        self.assertIsNone(bb["mid"][18])
        self.assertIsNotNone(bb["mid"][19])
        self.assertGreater(bb["upper"][-1], bb["lower"][-1])  # type: ignore[arg-type]

    def test_confirmed_fractal_no_lookahead(self) -> None:
        ts0 = 1798000000
        # Bar 2 is a strict swing low; confirmed strictly at bar 4
        lows = [10.0, 9.0, 7.0, 8.5, 9.5, 10.0]
        cs = [
            Candle(timestamp=ts0 + i * 3600, open=l + 1, high=l + 2, low=l, close=l + 1.2, volume=10.0)
            for i, l in enumerate(lows)
        ]
        frac = compute_confirmed_fractals(cs)
        self.assertIsNone(frac["bull"][2])
        self.assertIsNone(frac["bull"][3])
        self.assertEqual(frac["bull"][4], 7.0)

    def test_donchian_excludes_current_bar(self) -> None:
        cs = _make_trend_candles(30)
        d_high = donchian_prev_high(cs, 25, lookback=20)
        d_low = donchian_prev_low(cs, 25, lookback=20)
        self.assertEqual(d_high, max(c.high for c in cs[5:25]))
        self.assertEqual(d_low, min(c.low for c in cs[5:25]))


def _fresh_state(strategy_map: dict[str, str]) -> dict:
    return {
        "schema_version": 1,
        "mode": "PAPER_TRADING",
        "created_at_utc": "2026-12-28 00:00:00 UTC",
        "updated_at_utc": "2026-12-28 00:00:00 UTC",
        "run_count": 0,
        "initial_capital_usd": 1000.0,
        "cash_balance_usd": 1000.0,
        "realized_pnl_usd": 0.0,
        "total_fees_usd": 0.0,
        "closed_trades_count": 0,
        "winning_trades_count": 0,
        "losing_trades_count": 0,
        "next_trade_seq": 1,
        "strategy_profile": "TEST",
        "strategy_map": dict(strategy_map),
        "positions": {},
        "last_processed_candle_ts": {},
        "last_spot_prices": {},
    }


class TestStrategiesAndPaperTrader(unittest.TestCase):
    def test_all_five_strategies_defined(self) -> None:
        self.assertEqual(len(STRATEGIES), 5)
        self.assertAlmostEqual(STRATEGIES["defensive_breakout"].risk_pct, 0.0025)
        self.assertEqual(STRATEGIES["gold_slow_trend"].max_hold_bars, 72)
        self.assertEqual(STRATEGIES["mean_reversion"].max_hold_bars, 24)
        self.assertAlmostEqual(STRATEGIES["momentum_pullback"].partial_tp_r, 2.0)  # type: ignore[arg-type]
        self.assertAlmostEqual(STRATEGIES["momentum_pullback"].partial_tp_frac, 0.40)

    def test_defensive_breakout_risk_sizing_and_tick_no_persist(self) -> None:
        # Build flat base then strong breakout with 2 closes outside BB(20, 2.5)
        ts0 = 1798000000
        cs: list[Candle] = []
        for i in range(60):
            p = 100.0 + (0.2 if i % 2 == 0 else -0.2)
            cs.append(Candle(timestamp=ts0 + i * 3600, open=p, high=p + 0.5, low=p - 0.5, close=p, volume=100.0))
        # Breakout bars at 60 and 61
        cs.append(Candle(timestamp=ts0 + 60 * 3600, open=100.2, high=104.5, low=100.0, close=104.0, volume=500.0))
        cs.append(Candle(timestamp=ts0 + 61 * 3600, open=104.0, high=108.5, low=103.8, close=108.0, volume=600.0))
        # Entry bar 62 opens at 108.0
        cs.append(Candle(timestamp=ts0 + 62 * 3600, open=108.0, high=109.0, low=107.5, close=108.5, volume=400.0))

        spec = STRATEGIES["defensive_breakout"]
        ind = prepare_indicators(cs, spec)
        sig = evaluate_entry_signal(cs, 62, spec, ind)
        self.assertIsNotNone(sig)
        assert sig is not None
        self.assertEqual(sig.side, "LONG")
        self.assertAlmostEqual(sig.entry_price, 108.0)
        self.assertLess(sig.stop_price, 108.0)

        # Verify paper_trader opens position cleanly and formats report
        st = _fresh_state({a: "defensive_breakout" for a in ASSETS})
        candles_map = {a: cs for a in ASSETS}
        spot_map = {a: 108.5 for a in ASSETS}
        rec = run_tick(state=st, closed_candles_override=candles_map, spot_prices_override=spot_map, persist=False)
        self.assertEqual(rec["run_number"], 1)
        self.assertGreater(rec["trades_count"], 0)
        self.assertIn("OPEN LONG", rec["message_markdown"])
        self.assertIn("Balance total", rec["message_markdown"])

    def test_report_mentions_when_no_trades(self) -> None:
        from src.notifier import format_telegram_message

        cs = _make_trend_candles(60, start=100.0, slope=0.0)
        st = _fresh_state({a: "defensive_breakout" for a in ASSETS})
        rec = run_tick(
            state=st,
            closed_candles_override={a: cs for a in ASSETS},
            spot_prices_override={a: cs[-1].close for a in ASSETS},
            persist=False,
        )
        self.assertEqual(rec["trades_count"], 0)
        self.assertIn("No hubo operaciones simuladas en esta hora", rec["message_markdown"])

        tg_msg = format_telegram_message(rec)
        self.assertIn("COT", tg_msg)
        self.assertIn("Sin operaciones simuladas", tg_msg)
        self.assertIn("Balance total:", tg_msg)
        self.assertIn("BTC:", tg_msg)

    def test_hourly_dedup_logic(self) -> None:
        from src.notifier import should_skip_hourly_duplicate

        self.assertTrue(should_skip_hourly_duplicate("2026-12-29 01:35:00 UTC", "2026-12-29 01:07:00 UTC", False))
        self.assertFalse(should_skip_hourly_duplicate("2026-12-29 01:35:00 UTC", "2026-12-29 01:07:00 UTC", True))
        self.assertFalse(should_skip_hourly_duplicate("2026-12-29 02:05:00 UTC", "2026-12-29 01:07:00 UTC", False))
        self.assertFalse(should_skip_hourly_duplicate("2026-12-29 01:07:00 UTC", None, False))

    def test_min_stop_filter_skips_micro_stops(self) -> None:
        # Build flat base then tiny breakout where E4 stop is < 1.5%
        ts0 = 1798000000
        cs: list[Candle] = []
        for i in range(60):
            p = 100.0 + (0.05 if i % 2 == 0 else -0.05)
            cs.append(Candle(timestamp=ts0 + i * 3600, open=p, high=p + 0.08, low=p - 0.08, close=p, volume=100.0))
        cs.append(Candle(timestamp=ts0 + 60 * 3600, open=100.0, high=100.5, low=99.98, close=100.45, volume=200.0))
        cs.append(Candle(timestamp=ts0 + 61 * 3600, open=100.45, high=100.9, low=100.4, close=100.85, volume=200.0))
        cs.append(Candle(timestamp=ts0 + 62 * 3600, open=100.85, high=100.95, low=100.75, close=100.9, volume=200.0))

        st = _fresh_state({"BTC": "defensive_breakout", **{a: "defensive_breakout" for a in ASSETS}})
        rec = run_tick(
            state=st,
            closed_candles_override={a: cs for a in ASSETS},
            spot_prices_override={a: 100.9 for a in ASSETS},
            persist=False,
        )
        self.assertEqual(rec["trades_count"], 0)
        self.assertTrue(any("stop muy estrecho" in w for w in rec["warnings"]))


if __name__ == "__main__":
    unittest.main()
