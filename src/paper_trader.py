"""Live hourly paper trading engine for 24horas.

Maintains persistent historical state and logs in data/:
- data/state.json          : Portfolio cash, open positions, strategy map, cumulative stats
- data/trades.csv          : Full tabular ledger of every fill (entries, partial TPs, exits)
- data/trades.jsonl        : Structured JSONL ledger of every fill
- data/equity_curve.csv    : Hourly equity, cash, realized/unrealized PnL, active positions
- data/notifications.jsonl : Immutable archive of every hourly notification payload & message
- data/latest_report.md    : Latest human-readable hourly report (also posted to GitHub Issue)

Run:
    python3 -m src.paper_trader run
"""

from __future__ import annotations

import csv
import json
import os
import sys
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from src.backtest import FEE_RATE, INITIAL_CAPITAL, MAX_NOTIONAL_FRAC_PER_ASSET, SELECTED_ASSIGNMENT, SLIPPAGE_RATE
from src.indicators import donchian_prev_high, donchian_prev_low, rolling_percentile_rank
from src.market_data import ASSETS, Candle, fetch_all_market_data
from src.strategies import STRATEGIES, evaluate_entry_signal, prepare_indicators

DATA_DIR = "data"
STATE_PATH = os.path.join(DATA_DIR, "state.json")
TRADES_CSV_PATH = os.path.join(DATA_DIR, "trades.csv")
TRADES_JSONL_PATH = os.path.join(DATA_DIR, "trades.jsonl")
EQUITY_CSV_PATH = os.path.join(DATA_DIR, "equity_curve.csv")
NOTIFICATIONS_JSONL_PATH = os.path.join(DATA_DIR, "notifications.jsonl")
LATEST_REPORT_PATH = os.path.join(DATA_DIR, "latest_report.md")

# Risk-management improvements validated across 1h (30d), 4h (120d), and 1d (2y) backtests:
# 1. Move stop to breakeven + round-trip cost buffer (0.26%) after partial TP.
# 2. Skip 1h entries where stop distance < 1.5% so 0.26% RT fees/slippage don't erode >18% of 1R.
MOVE_STOP_TO_BE_AFTER_PARTIAL = True
BE_FEE_BUFFER = 0.0026
MIN_STOP_PCT_1H = 0.015

TRADES_CSV_HEADERS = [
    "timestamp_utc",
    "trade_id",
    "asset",
    "strategy_id",
    "strategy_code",
    "action",
    "side",
    "qty",
    "price",
    "notional_usd",
    "fee_usd",
    "realized_pnl_usd",
    "r_multiple",
    "stop_price",
    "reason",
]

EQUITY_CSV_HEADERS = [
    "timestamp_utc",
    "run_number",
    "balance_usd",
    "realized_pnl_usd",
    "unrealized_pnl_usd",
    "total_pnl_usd",
    "total_pnl_pct",
    "fees_paid_usd",
    "open_positions_count",
    "trades_this_hour",
]


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _apply_slippage(price: float, side: str, is_entry: bool) -> float:
    buy = (side == "LONG" and is_entry) or (side == "SHORT" and not is_entry)
    return price * (1.0 + SLIPPAGE_RATE) if buy else price * (1.0 - SLIPPAGE_RATE)


def _slice_pnl(side: str, entry: float, exit_p: float, qty: float) -> float:
    return (exit_p - entry) * qty if side == "LONG" else (entry - exit_p) * qty


def _fmt_price(price: float) -> str:
    if price >= 1000:
        return f"${price:,.2f}"
    if price >= 10:
        return f"${price:,.2f}"
    return f"${price:,.4f}"


def _ensure_data_dir() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(TRADES_CSV_PATH):
        with open(TRADES_CSV_PATH, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(TRADES_CSV_HEADERS)
    if not os.path.exists(EQUITY_CSV_PATH):
        with open(EQUITY_CSV_PATH, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(EQUITY_CSV_HEADERS)


def load_or_init_state(strategy_map: Optional[Dict[str, str]] = None) -> dict:
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    now_iso = _now_utc_iso()
    return {
        "schema_version": 1,
        "mode": "PAPER_TRADING",
        "created_at_utc": now_iso,
        "updated_at_utc": now_iso,
        "run_count": 0,
        "initial_capital_usd": INITIAL_CAPITAL,
        "cash_balance_usd": INITIAL_CAPITAL,
        "realized_pnl_usd": 0.0,
        "total_fees_usd": 0.0,
        "closed_trades_count": 0,
        "winning_trades_count": 0,
        "losing_trades_count": 0,
        "next_trade_seq": 1,
        "strategy_profile": "DEFENSIVE_MIX (E4 en BTC/XAUt/PAXG/ETH/ZEC + E3 en BNB)",
        "strategy_map": dict(strategy_map or SELECTED_ASSIGNMENT),
        "positions": {},
        "last_processed_candle_ts": {},
        "last_spot_prices": {},
    }


def save_state(state: dict) -> None:
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def append_trade_event(event: dict) -> None:
    with open(TRADES_JSONL_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    with open(TRADES_CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([event.get(h, "") for h in TRADES_CSV_HEADERS])


def append_equity_row(row: dict) -> None:
    with open(EQUITY_CSV_PATH, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([row.get(h, "") for h in EQUITY_CSV_HEADERS])


def append_notification(record: dict) -> None:
    with open(NOTIFICATIONS_JSONL_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _compute_unrealized_and_equity(state: dict, spot_prices: Dict[str, float]) -> Tuple[float, float]:
    unrealized_total = 0.0
    for asset, pos in state["positions"].items():
        price = spot_prices.get(asset, pos["entry_price"])
        unrealized_total += _slice_pnl(pos["side"], pos["entry_price"], price, pos["remaining_qty"])
    balance = state["cash_balance_usd"] + unrealized_total
    return unrealized_total, balance


def _build_asset_diagnostic(
    asset: str,
    candles: List[Candle],
    strategy_id: str,
    ind,
) -> dict:
    if len(candles) < 45:
        return {"status": "datos_insuficientes"}
    i = len(candles) - 1
    st_dir = ind.st_dir[i]
    pct_b = ind.bb_pct_b[i]
    bw_rank = rolling_percentile_rank(ind.bb_width, i, window=100)
    prev_close = candles[i - 1].close
    cur_close = candles[i].close
    chg_1h_pct = ((cur_close / prev_close) - 1.0) * 100.0 if prev_close > 0 else 0.0
    d_high = donchian_prev_high(candles, i, lookback=20)
    d_low = donchian_prev_low(candles, i, lookback=20)

    diag = {
        "closed_candle_ts": candles[i].timestamp,
        "closed_candle_close": round(cur_close, 4),
        "change_1h_pct": round(chg_1h_pct, 2),
        "supertrend_dir": "ALCISTA" if st_dir == 1 else ("BAJISTA" if st_dir == -1 else "N/D"),
        "pct_b": round(pct_b, 2) if pct_b is not None else None,
        "bb_width_pct": round(bw_rank * 100.0, 0) if bw_rank is not None else None,
        "donchian_20_high": round(d_high, 4) if d_high is not None else None,
        "donchian_20_low": round(d_low, 4) if d_low is not None else None,
        "strategy_code": STRATEGIES[strategy_id].code,
    }
    return diag


def run_tick(
    state: Optional[dict] = None,
    closed_candles_override: Optional[Dict[str, List[Candle]]] = None,
    spot_prices_override: Optional[Dict[str, float]] = None,
    sources_override: Optional[Dict[str, str]] = None,
    persist: bool = True,
) -> dict:
    """Execute one hourly paper-trading evaluation cycle."""
    if persist:
        _ensure_data_dir()
    st = state if state is not None else load_or_init_state()

    if closed_candles_override is not None and spot_prices_override is not None:
        closed_candles = closed_candles_override
        spot_prices = spot_prices_override
        sources = sources_override or {a: "override" for a in ASSETS}
    else:
        closed_candles, spot_prices, sources = fetch_all_market_data(ASSETS, interval_min=60)

    now_iso = _now_utc_iso()
    trade_events: List[dict] = []
    diagnostics: Dict[str, dict] = {}
    warnings: List[str] = []

    def _next_trade_id() -> str:
        tid = f"T{st['next_trade_seq']:05d}"
        st["next_trade_seq"] += 1
        return tid

    # Estimate current total equity before evaluating signals for accurate risk sizing
    _, cur_equity = _compute_unrealized_and_equity(st, spot_prices)

    for asset in ASSETS:
        strategy_id = st["strategy_map"].get(asset, SELECTED_ASSIGNMENT[asset])
        spec = STRATEGIES[strategy_id]
        candles = closed_candles.get(asset, [])
        spot = spot_prices.get(asset)
        if spot is None:
            warnings.append(f"{asset}: sin precio disponible en esta ejecución.")
            diagnostics[asset] = {"status": "sin_precio"}
            continue

        if len(candles) < 50:
            warnings.append(f"{asset}: solo {len(candles)} velas cerradas disponibles (se evalúa solo mark-to-market).")
            diagnostics[asset] = {"status": "solo_spot", "source": sources.get(asset, "unknown")}
            continue

        ind = prepare_indicators(candles, spec)
        diagnostics[asset] = _build_asset_diagnostic(asset, candles, strategy_id, ind)
        diagnostics[asset]["source"] = sources.get(asset, "unknown")

        # Determine which newly closed candles haven't been processed yet
        last_ts = st["last_processed_candle_ts"].get(asset)
        if last_ts is None:
            # First run: only evaluate the latest closed candle (avoid replaying historical bars)
            new_indices = [len(candles) - 1]
        else:
            new_indices = [i for i, c in enumerate(candles) if c.timestamp > last_ts]

        for i in new_indices:
            c = candles[i]
            pos = st["positions"].get(asset)
            st_dir = ind.st_dir[i]
            bb_mid = ind.bb_mid[i]
            bb_upper = ind.bb_upper[i]
            bb_lower = ind.bb_lower[i]

            # ── Manage open position ────────────────────────────────────────
            if pos is not None:
                pos["bars_held"] = pos.get("bars_held", 0) + 1
                exit_price: Optional[float] = None
                exit_reason: Optional[str] = None

                # Stop loss intrabar check
                if pos["side"] == "LONG" and c.low <= pos["stop_price"]:
                    exit_price = _apply_slippage(min(c.open, pos["stop_price"]), pos["side"], False)
                    exit_reason = f"Stop loss alcanzado ({_fmt_price(pos['stop_price'])})."
                elif pos["side"] == "SHORT" and c.high >= pos["stop_price"]:
                    exit_price = _apply_slippage(max(c.open, pos["stop_price"]), pos["side"], False)
                    exit_reason = f"Stop loss alcanzado ({_fmt_price(pos['stop_price'])})."

                # Mean reversion full target
                if exit_price is None and spec.exit_at_bb_mid_or_r is not None:
                    r_target = spec.exit_at_bb_mid_or_r
                    if pos["side"] == "LONG":
                        r_p = pos["entry_price"] + r_target * pos["initial_risk_per_unit"]
                        tgt = min(bb_mid, r_p) if bb_mid is not None else r_p
                        if c.high >= tgt:
                            exit_price = _apply_slippage(max(c.open, tgt), pos["side"], False)
                            exit_reason = f"Objetivo alcanzado (BB media o +{r_target}R en {_fmt_price(tgt)})."
                    else:
                        r_p = pos["entry_price"] - r_target * pos["initial_risk_per_unit"]
                        tgt = max(bb_mid, r_p) if bb_mid is not None else r_p
                        if c.low <= tgt:
                            exit_price = _apply_slippage(min(c.open, tgt), pos["side"], False)
                            exit_reason = f"Objetivo alcanzado (BB media o +{r_target}R en {_fmt_price(tgt)})."

                # Partial TP
                if (
                    exit_price is None
                    and not pos.get("partial_done", False)
                    and spec.partial_tp_r is not None
                    and spec.partial_tp_frac < 1.0
                ):
                    if pos["side"] == "LONG":
                        tp_price = pos["entry_price"] + spec.partial_tp_r * pos["initial_risk_per_unit"]
                        hit = c.high >= tp_price
                    else:
                        tp_price = pos["entry_price"] - spec.partial_tp_r * pos["initial_risk_per_unit"]
                        hit = c.low <= tp_price
                    if hit:
                        close_qty = pos["qty"] * spec.partial_tp_frac
                        fill = _apply_slippage(tp_price, pos["side"], False)
                        fee = fill * close_qty * FEE_RATE
                        pnl = _slice_pnl(pos["side"], pos["entry_price"], fill, close_qty) - fee
                        st["cash_balance_usd"] += pnl
                        st["realized_pnl_usd"] += pnl
                        st["total_fees_usd"] += fee
                        pos["remaining_qty"] -= close_qty
                        pos["realized_pnl_usd"] = pos.get("realized_pnl_usd", 0.0) + pnl
                        pos["fees_paid_usd"] = pos.get("fees_paid_usd", 0.0) + fee
                        pos["partial_done"] = True
                        be_note = ""
                        if MOVE_STOP_TO_BE_AFTER_PARTIAL:
                            if pos["side"] == "LONG":
                                be_stop = pos["entry_price"] * (1.0 + BE_FEE_BUFFER)
                                if be_stop > pos["stop_price"]:
                                    pos["stop_price"] = round(be_stop, 6)
                                    be_note = f" Stop movido a breakeven+costos ({_fmt_price(pos['stop_price'])})."
                            else:
                                be_stop = pos["entry_price"] * (1.0 - BE_FEE_BUFFER)
                                if be_stop < pos["stop_price"]:
                                    pos["stop_price"] = round(be_stop, 6)
                                    be_note = f" Stop movido a breakeven+costos ({_fmt_price(pos['stop_price'])})."
                        ev = {
                            "timestamp_utc": now_iso,
                            "trade_id": pos["trade_id"],
                            "asset": asset,
                            "strategy_id": strategy_id,
                            "strategy_code": spec.code,
                            "action": "PARTIAL_TP",
                            "side": pos["side"],
                            "qty": round(close_qty, 8),
                            "price": round(fill, 6),
                            "notional_usd": round(fill * close_qty, 2),
                            "fee_usd": round(fee, 4),
                            "realized_pnl_usd": round(pnl, 4),
                            "r_multiple": round(spec.partial_tp_r, 2),
                            "stop_price": round(pos["stop_price"], 6),
                            "reason": (
                                f"Toma parcial ({int(spec.partial_tp_frac*100)}%) en "
                                f"+{spec.partial_tp_r}R ({_fmt_price(tp_price)}).{be_note}"
                            ),
                        }
                        trade_events.append(ev)
                        if persist:
                            append_trade_event(ev)

                # Close-based exits
                if exit_price is None:
                    if spec.max_hold_bars is not None and pos["bars_held"] >= spec.max_hold_bars:
                        exit_price = _apply_slippage(c.close, pos["side"], False)
                        exit_reason = f"Límite temporal alcanzado ({spec.max_hold_bars} velas)."
                    elif spec.exit_on_reenter_bb and not pos.get("partial_done", False):
                        if pos["side"] == "LONG" and bb_upper is not None and c.close < bb_upper:
                            exit_price = _apply_slippage(c.close, pos["side"], False)
                            exit_reason = "Ruptura fallida: cierre de regreso dentro de Bollinger."
                        elif pos["side"] == "SHORT" and bb_lower is not None and c.close > bb_lower:
                            exit_price = _apply_slippage(c.close, pos["side"], False)
                            exit_reason = "Ruptura fallida: cierre de regreso dentro de Bollinger."
                    elif spec.exit_on_st_flip and st_dir is not None:
                        if (pos["side"] == "LONG" and st_dir == -1) or (pos["side"] == "SHORT" and st_dir == 1):
                            exit_price = _apply_slippage(c.close, pos["side"], False)
                            exit_reason = "Cambio de dirección en SuperTrend."

                if exit_price is not None and exit_reason is not None:
                    rem_qty = pos["remaining_qty"]
                    fee = exit_price * rem_qty * FEE_RATE
                    slice_pnl = _slice_pnl(pos["side"], pos["entry_price"], exit_price, rem_qty) - fee
                    st["cash_balance_usd"] += slice_pnl
                    st["realized_pnl_usd"] += slice_pnl
                    st["total_fees_usd"] += fee
                    total_trade_pnl = pos.get("realized_pnl_usd", 0.0) + slice_pnl
                    risk_usd = pos["initial_risk_per_unit"] * pos["qty"]
                    r_mult = total_trade_pnl / risk_usd if risk_usd > 0 else 0.0
                    st["closed_trades_count"] += 1
                    if total_trade_pnl > 0:
                        st["winning_trades_count"] += 1
                    else:
                        st["losing_trades_count"] += 1
                    ev = {
                        "timestamp_utc": now_iso,
                        "trade_id": pos["trade_id"],
                        "asset": asset,
                        "strategy_id": strategy_id,
                        "strategy_code": spec.code,
                        "action": "CLOSE",
                        "side": pos["side"],
                        "qty": round(rem_qty, 8),
                        "price": round(exit_price, 6),
                        "notional_usd": round(exit_price * rem_qty, 2),
                        "fee_usd": round(fee, 4),
                        "realized_pnl_usd": round(slice_pnl, 4),
                        "r_multiple": round(r_mult, 2),
                        "stop_price": round(pos["stop_price"], 6),
                        "reason": exit_reason,
                    }
                    trade_events.append(ev)
                    if persist:
                        append_trade_event(ev)
                    del st["positions"][asset]
                    _, cur_equity = _compute_unrealized_and_equity(st, spot_prices)

            # ── Check entry if flat ─────────────────────────────────────────
            if asset not in st["positions"]:
                sig = evaluate_entry_signal(candles, i, spec, ind)
                if sig is not None:
                    stop_dist_pct = abs(sig.entry_price - sig.stop_price) / sig.entry_price if sig.entry_price > 0 else 0.0
                    if stop_dist_pct < MIN_STOP_PCT_1H:
                        warnings.append(
                            f"{asset}: señal {spec.code} {sig.side} filtrada por stop muy estrecho "
                            f"({stop_dist_pct*100:.2f}% < {MIN_STOP_PCT_1H*100:.1f}%, evita desgaste por comisiones)."
                        )
                        sig = None
                if sig is not None:
                    fill = _apply_slippage(sig.entry_price, sig.side, True)
                    stop_dist = abs(fill - sig.stop_price)
                    if stop_dist > 0 and cur_equity > 0:
                        risk_usd = cur_equity * spec.risk_pct
                        qty_risk = risk_usd / stop_dist
                        qty_cap = (cur_equity * MAX_NOTIONAL_FRAC_PER_ASSET) / fill
                        qty = min(qty_risk, qty_cap)
                        fee = fill * qty * FEE_RATE
                        st["cash_balance_usd"] -= fee
                        st["total_fees_usd"] += fee
                        trade_id = _next_trade_id()
                        st["positions"][asset] = {
                            "trade_id": trade_id,
                            "asset": asset,
                            "strategy_id": strategy_id,
                            "strategy_code": spec.code,
                            "side": sig.side,
                            "entry_price": round(fill, 6),
                            "stop_price": round(sig.stop_price, 6),
                            "initial_risk_per_unit": round(stop_dist, 6),
                            "qty": qty,
                            "remaining_qty": qty,
                            "partial_done": False,
                            "bars_held": 0,
                            "entry_ts": c.close_time,
                            "entry_utc": now_iso,
                            "realized_pnl_usd": -fee,
                            "fees_paid_usd": fee,
                            "reason": sig.reason,
                        }
                        ev = {
                            "timestamp_utc": now_iso,
                            "trade_id": trade_id,
                            "asset": asset,
                            "strategy_id": strategy_id,
                            "strategy_code": spec.code,
                            "action": "OPEN",
                            "side": sig.side,
                            "qty": round(qty, 8),
                            "price": round(fill, 6),
                            "notional_usd": round(fill * qty, 2),
                            "fee_usd": round(fee, 4),
                            "realized_pnl_usd": round(-fee, 4),
                            "r_multiple": 0.0,
                            "stop_price": round(sig.stop_price, 6),
                            "reason": sig.reason,
                        }
                        trade_events.append(ev)
                        if persist:
                            append_trade_event(ev)
                        _, cur_equity = _compute_unrealized_and_equity(st, spot_prices)

            st["last_processed_candle_ts"][asset] = c.timestamp

    # Final snapshot calculations
    st["run_count"] += 1
    st["updated_at_utc"] = now_iso
    st["last_spot_prices"] = {a: round(p, 4) for a, p in spot_prices.items()}

    unrealized_pnl, total_balance = _compute_unrealized_and_equity(st, spot_prices)
    total_pnl = total_balance - st["initial_capital_usd"]
    total_pnl_pct = (total_pnl / st["initial_capital_usd"]) * 100.0

    # Prepare active positions summary
    positions_summary: List[dict] = []
    for asset, pos in st["positions"].items():
        cur_p = spot_prices.get(asset, pos["entry_price"])
        upnl = _slice_pnl(pos["side"], pos["entry_price"], cur_p, pos["remaining_qty"])
        r_now = (
            ((cur_p - pos["entry_price"]) if pos["side"] == "LONG" else (pos["entry_price"] - cur_p))
            / pos["initial_risk_per_unit"]
            if pos["initial_risk_per_unit"] > 0
            else 0.0
        )
        positions_summary.append(
            {
                "asset": asset,
                "trade_id": pos["trade_id"],
                "strategy_code": pos["strategy_code"],
                "side": pos["side"],
                "remaining_qty": round(pos["remaining_qty"], 8),
                "entry_price": pos["entry_price"],
                "current_price": round(cur_p, 4),
                "stop_price": pos["stop_price"],
                "notional_usd": round(pos["remaining_qty"] * cur_p, 2),
                "unrealized_pnl_usd": round(upnl, 2),
                "r_multiple": round(r_now, 2),
                "partial_done": pos.get("partial_done", False),
                "bars_held": pos.get("bars_held", 0),
            }
        )

    notification_md = render_hourly_report(
        state=st,
        spot_prices=spot_prices,
        diagnostics=diagnostics,
        trade_events=trade_events,
        positions_summary=positions_summary,
        unrealized_pnl=unrealized_pnl,
        total_balance=total_balance,
        total_pnl=total_pnl,
        total_pnl_pct=total_pnl_pct,
        warnings=warnings,
    )

    notification_record = {
        "timestamp_utc": now_iso,
        "run_number": st["run_count"],
        "prices": {a: round(spot_prices[a], 4) for a in ASSETS if a in spot_prices},
        "trades_this_hour": trade_events,
        "trades_count": len(trade_events),
        "balance_usd": round(total_balance, 2),
        "cash_usd": round(st["cash_balance_usd"], 2),
        "realized_pnl_usd": round(st["realized_pnl_usd"], 2),
        "unrealized_pnl_usd": round(unrealized_pnl, 2),
        "total_pnl_usd": round(total_pnl, 2),
        "total_pnl_pct": round(total_pnl_pct, 3),
        "fees_paid_usd": round(st["total_fees_usd"], 2),
        "positions": positions_summary,
        "diagnostics": diagnostics,
        "warnings": warnings,
        "message_markdown": notification_md,
    }

    equity_row = {
        "timestamp_utc": now_iso,
        "run_number": st["run_count"],
        "balance_usd": round(total_balance, 2),
        "realized_pnl_usd": round(st["realized_pnl_usd"], 2),
        "unrealized_pnl_usd": round(unrealized_pnl, 2),
        "total_pnl_usd": round(total_pnl, 2),
        "total_pnl_pct": round(total_pnl_pct, 3),
        "fees_paid_usd": round(st["total_fees_usd"], 2),
        "open_positions_count": len(positions_summary),
        "trades_this_hour": len(trade_events),
    }

    if persist:
        save_state(st)
        append_equity_row(equity_row)
        append_notification(notification_record)
        with open(LATEST_REPORT_PATH, "w", encoding="utf-8") as f:
            f.write(notification_md)

    return notification_record


def render_hourly_report(
    state: dict,
    spot_prices: Dict[str, float],
    diagnostics: Dict[str, dict],
    trade_events: List[dict],
    positions_summary: List[dict],
    unrealized_pnl: float,
    total_balance: float,
    total_pnl: float,
    total_pnl_pct: float,
    warnings: List[str],
) -> str:
    lines: List[str] = [
        f"## 🕒 Reporte Horario Paper Trading — Ejecución #{state['run_count']}",
        f"**Fecha/Hora (UTC):** `{state['updated_at_utc']}` | **Modo:** Simulación sin dinero real | **Perfil:** `{state['strategy_profile']}`",
        "",
        "### 💰 Resumen Financiero",
        f"- **Balance total (Equity):** `${total_balance:,.2f} USD` *(Capital inicial: `${state['initial_capital_usd']:,.2f} USD`)*",
        f"- **Efectivo disponible / cerrado:** `${state['cash_balance_usd']:,.2f} USD`",
        f"- **PnL Total:** `${total_pnl:+,.2f} USD` (`{total_pnl_pct:+.2f}%`)",
        f"- **PnL Realizado:** `${state['realized_pnl_usd']:+,.2f} USD` | **PnL No Realizado:** `${unrealized_pnl:+,.2f} USD`",
        f"- **Comisiones acumuladas (sim.):** `${state['total_fees_usd']:,.2f} USD`",
        f"- **Trades cerrados:** `{state['closed_trades_count']}` (Ganadores: `{state['winning_trades_count']}` / Perdedores: `{state['losing_trades_count']}`)",
        "",
        "### 📊 Precios Actuales y Estado Técnico",
        "| Activo | Precio Actual | Cambio 1h | Estrategia | SuperTrend | %B | Ancho BB (pct) |",
        "| :--- | ---: | ---: | :---: | :---: | ---: | ---: |",
    ]

    for asset in ASSETS:
        p = spot_prices.get(asset)
        d = diagnostics.get(asset, {})
        price_str = _fmt_price(p) if p is not None else "N/D"
        chg_str = f"{d['change_1h_pct']:+.2f}%" if "change_1h_pct" in d else "—"
        st_dir = d.get("supertrend_dir", "—")
        pct_b = f"{d['pct_b']:.2f}" if d.get("pct_b") is not None else "—"
        bw = f"p{int(d['bb_width_pct'])}" if d.get("bb_width_pct") is not None else "—"
        strat_code = STRATEGIES[state["strategy_map"].get(asset, SELECTED_ASSIGNMENT[asset])].code
        lines.append(f"| **{asset}** | {price_str} | {chg_str} | `{strat_code}` | {st_dir} | {pct_b} | {bw} |")

    lines += ["", "### 🔄 Operaciones Simuladas en esta Hora"]
    if not trade_events:
        lines.append(
            "- **No hubo operaciones simuladas en esta hora.** Ningún activo cumplió simultáneamente "
            "las condiciones de entrada o salida de su estrategia asignada."
        )
    else:
        for ev in trade_events:
            lines.append(
                f"- **{ev['action']} {ev['side']} `{ev['asset']}`** ({ev['trade_id']}, `{ev['strategy_code']}`): "
                f"qty `{ev['qty']}` @ `{_fmt_price(ev['price'])}` "
                f"(nocional `${ev['notional_usd']:,.2f}`, fee `${ev['fee_usd']:.4f}`, "
                f"PnL `${ev['realized_pnl_usd']:+.2f}`, `{ev['r_multiple']:+.2f}R`) — *{ev['reason']}*"
            )

    lines += ["", "### 💼 Activos en Cartera (Posiciones Abiertas)"]
    if not positions_summary:
        lines.append("- **100% en efectivo simulado (USD).** No hay posiciones abiertas actualmente.")
    else:
        lines += [
            "| Activo | ID | Estrategia | Lado | Cantidad | Entrada | Actual | Stop | Nocional | PnL No Real. | R | TP Parcial |",
            "| :--- | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
        ]
        for pos in positions_summary:
            tp_flag = "Sí" if pos["partial_done"] else "No"
            lines.append(
                f"| **{pos['asset']}** | `{pos['trade_id']}` | `{pos['strategy_code']}` | **{pos['side']}** | "
                f"{pos['remaining_qty']:.6f} | {_fmt_price(pos['entry_price'])} | {_fmt_price(pos['current_price'])} | "
                f"{_fmt_price(pos['stop_price'])} | ${pos['notional_usd']:,.2f} | "
                f"${pos['unrealized_pnl_usd']:+,.2f} | {pos['r_multiple']:+.2f}R | {tp_flag} |"
            )

    if warnings:
        lines += ["", "### ⚠️ Avisos"]
        for w in warnings:
            lines.append(f"- {w}")

    lines += [
        "",
        "---",
        "_Registro histórico guardado en `data/trades.csv`, `data/trades.jsonl`, `data/equity_curve.csv` y `data/notifications.jsonl`._",
    ]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    cmd = args[0] if args else "run"
    if cmd == "run":
        record = run_tick()
        print(record["message_markdown"])
        return 0
    print(f"Uso: python3 -m src.paper_trader run (comando desconocido: {cmd})", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
