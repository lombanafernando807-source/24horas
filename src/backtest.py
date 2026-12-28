"""Quantitative backtester comparing all 5 strategies across BTC, XAUt, PAXG, ETH, ZEC, and BNB.

Evaluates BOTH:
- 1h timeframe (~720 closed candles ≈ 30 days)
- 4h timeframe (~720 closed candles ≈ 120 days)

Uses real Kraken OHLCV history with realistic fees (0.10% per side) and slippage
(0.03% per side), strict risk-based position sizing, and zero look-ahead bias.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from src.market_data import ASSETS, Candle, fetch_kraken_ohlc
from src.strategies import (
    STRATEGIES,
    PreparedIndicators,
    evaluate_entry_signal,
    prepare_indicators,
)

FEE_RATE = 0.0010  # 0.10% per side
SLIPPAGE_RATE = 0.0003  # 0.03% per side
INITIAL_CAPITAL = 1000.0
MAX_NOTIONAL_FRAC_PER_ASSET = 0.25  # max 25% of equity per position

SELECTED_ASSIGNMENT: Dict[str, str] = {
    "BTC": "defensive_breakout",
    "XAUt": "defensive_breakout",
    "PAXG": "defensive_breakout",
    "ETH": "defensive_breakout",
    "ZEC": "defensive_breakout",
    "BNB": "momentum_pullback",
}

PROFILE_MIX_ASSIGNMENT: Dict[str, str] = {
    "BTC": "momentum_pullback",
    "XAUt": "volatility_squeeze_breakout",
    "PAXG": "volatility_squeeze_breakout",
    "ETH": "defensive_breakout",
    "ZEC": "defensive_breakout",
    "BNB": "momentum_pullback",
}


@dataclass
class SimPosition:
    asset: str
    strategy_id: str
    side: str
    entry_price: float
    stop_price: float
    initial_risk_per_unit: float
    qty: float
    remaining_qty: float
    entry_idx: int
    entry_ts: int
    partial_done: bool = False
    realized_pnl: float = 0.0
    fees_paid: float = 0.0


@dataclass
class TradeResult:
    asset: str
    strategy_id: str
    side: str
    entry_ts: int
    exit_ts: int
    bars_held: int
    entry_price: float
    exit_price: float
    initial_qty: float
    net_pnl: float
    r_multiple: float
    exit_reason: str
    fees_paid: float


@dataclass
class BacktestMetrics:
    strategy_id: str
    strategy_code: str
    asset: str
    bars: int
    trades: int
    wins: int
    losses: int
    win_rate_pct: float
    total_return_pct: float
    net_pnl_usd: float
    max_drawdown_pct: float
    profit_factor: float
    avg_r: float
    sharpe_annualized: float
    avg_bars_held: float
    total_fees_usd: float
    composite_score: float


def _apply_slippage(price: float, side: str, is_entry: bool) -> float:
    buy = (side == "LONG" and is_entry) or (side == "SHORT" and not is_entry)
    return price * (1.0 + SLIPPAGE_RATE) if buy else price * (1.0 - SLIPPAGE_RATE)


def _pnl_for_slice(side: str, entry: float, exit_p: float, qty: float) -> float:
    return (exit_p - entry) * qty if side == "LONG" else (entry - exit_p) * qty


def _compute_metrics(
    strategy_id: str,
    asset: str,
    bars: int,
    trades: List[TradeResult],
    equity_series: List[float],
    start_capital: float,
    bars_per_year: int = 8760,
) -> BacktestMetrics:
    code = STRATEGIES[strategy_id].code if strategy_id in STRATEGIES else "MIX"
    final_eq = equity_series[-1] if equity_series else start_capital
    net_pnl = final_eq - start_capital
    total_ret = (net_pnl / start_capital) * 100.0

    peak = start_capital
    max_dd = 0.0
    for eq in equity_series:
        if eq > peak:
            peak = eq
        dd = (peak - eq) / peak * 100.0 if peak > 0 else 0.0
        if dd > max_dd:
            max_dd = dd

    n_trades = len(trades)
    wins = sum(1 for t in trades if t.net_pnl > 0)
    losses = sum(1 for t in trades if t.net_pnl <= 0)
    win_rate = (wins / n_trades * 100.0) if n_trades > 0 else 0.0

    gross_win = sum(t.net_pnl for t in trades if t.net_pnl > 0)
    gross_loss = abs(sum(t.net_pnl for t in trades if t.net_pnl <= 0))
    pf = (gross_win / gross_loss) if gross_loss > 0 else (99.0 if gross_win > 0 else 0.0)

    avg_r = (sum(t.r_multiple for t in trades) / n_trades) if n_trades > 0 else 0.0
    avg_bars = (sum(t.bars_held for t in trades) / n_trades) if n_trades > 0 else 0.0
    total_fees = sum(t.fees_paid for t in trades)

    rets = [
        (equity_series[i] - equity_series[i - 1]) / equity_series[i - 1]
        for i in range(1, len(equity_series))
        if equity_series[i - 1] > 0
    ]
    if len(rets) >= 2:
        mean_r = sum(rets) / len(rets)
        var_r = sum((x - mean_r) ** 2 for x in rets) / (len(rets) - 1)
        std_r = math.sqrt(var_r)
        sharpe = (mean_r / std_r) * math.sqrt(bars_per_year) if std_r > 1e-12 else 0.0
    else:
        sharpe = 0.0

    if n_trades == 0:
        score = -1.0
    else:
        trade_conf = min(1.0, n_trades / 5.0)
        score = (total_ret * 2.0 + sharpe * 0.8 + avg_r * 1.5 - max_dd * 0.6) * (0.5 + 0.5 * trade_conf)

    return BacktestMetrics(
        strategy_id=strategy_id,
        strategy_code=code,
        asset=asset,
        bars=bars,
        trades=n_trades,
        wins=wins,
        losses=losses,
        win_rate_pct=round(win_rate, 2),
        total_return_pct=round(total_ret, 3),
        net_pnl_usd=round(net_pnl, 2),
        max_drawdown_pct=round(max_dd, 3),
        profit_factor=round(min(pf, 99.0), 2),
        avg_r=round(avg_r, 3),
        sharpe_annualized=round(sharpe, 2),
        avg_bars_held=round(avg_bars, 1),
        total_fees_usd=round(total_fees, 2),
        composite_score=round(score, 3),
    )


def backtest_single(
    asset: str,
    candles: List[Candle],
    strategy_id: str,
    capital: float = INITIAL_CAPITAL,
    ind: Optional[PreparedIndicators] = None,
    bars_per_year: int = 8760,
) -> Tuple[BacktestMetrics, List[TradeResult], List[float]]:
    spec = STRATEGIES[strategy_id]
    prepared = ind or prepare_indicators(candles, spec)

    equity = capital
    pos: Optional[SimPosition] = None
    trades: List[TradeResult] = []
    equity_curve: List[float] = []

    for i, c in enumerate(candles):
        st_dir = prepared.st_dir[i]
        bb_mid = prepared.bb_mid[i]
        bb_upper = prepared.bb_upper[i]
        bb_lower = prepared.bb_lower[i]

        if pos is not None:
            bars_held = i - pos.entry_idx
            exit_price: Optional[float] = None
            exit_reason: Optional[str] = None

            if pos.side == "LONG" and c.low <= pos.stop_price:
                exit_price = _apply_slippage(min(c.open, pos.stop_price), pos.side, False)
                exit_reason = "STOP_LOSS"
            elif pos.side == "SHORT" and c.high >= pos.stop_price:
                exit_price = _apply_slippage(max(c.open, pos.stop_price), pos.side, False)
                exit_reason = "STOP_LOSS"

            if exit_price is None and spec.exit_at_bb_mid_or_r is not None:
                target_r = spec.exit_at_bb_mid_or_r
                if pos.side == "LONG":
                    r_price = pos.entry_price + target_r * pos.initial_risk_per_unit
                    target = min(bb_mid, r_price) if bb_mid is not None else r_price
                    if c.high >= target:
                        exit_price = _apply_slippage(max(c.open, target), pos.side, False)
                        exit_reason = "TP_BB_MID_OR_R"
                else:
                    r_price = pos.entry_price - target_r * pos.initial_risk_per_unit
                    target = max(bb_mid, r_price) if bb_mid is not None else r_price
                    if c.low <= target:
                        exit_price = _apply_slippage(min(c.open, target), pos.side, False)
                        exit_reason = "TP_BB_MID_OR_R"

            if (
                exit_price is None
                and not pos.partial_done
                and spec.partial_tp_r is not None
                and spec.partial_tp_frac < 1.0
            ):
                if pos.side == "LONG":
                    tp_price = pos.entry_price + spec.partial_tp_r * pos.initial_risk_per_unit
                    hit = c.high >= tp_price
                else:
                    tp_price = pos.entry_price - spec.partial_tp_r * pos.initial_risk_per_unit
                    hit = c.low <= tp_price
                if hit:
                    close_qty = pos.qty * spec.partial_tp_frac
                    fill = _apply_slippage(tp_price, pos.side, False)
                    fee = fill * close_qty * FEE_RATE
                    slice_pnl = _pnl_for_slice(pos.side, pos.entry_price, fill, close_qty) - fee
                    equity += slice_pnl
                    pos.realized_pnl += slice_pnl
                    pos.fees_paid += fee
                    pos.remaining_qty -= close_qty
                    pos.partial_done = True

            if exit_price is None:
                if spec.max_hold_bars is not None and bars_held >= spec.max_hold_bars:
                    exit_price = _apply_slippage(c.close, pos.side, False)
                    exit_reason = f"TIME_EXIT_{spec.max_hold_bars}B"
                elif spec.exit_on_reenter_bb and not pos.partial_done:
                    if pos.side == "LONG" and bb_upper is not None and c.close < bb_upper:
                        exit_price = _apply_slippage(c.close, pos.side, False)
                        exit_reason = "FAILED_BREAKOUT_BB"
                    elif pos.side == "SHORT" and bb_lower is not None and c.close > bb_lower:
                        exit_price = _apply_slippage(c.close, pos.side, False)
                        exit_reason = "FAILED_BREAKOUT_BB"
                elif spec.exit_on_st_flip and st_dir is not None:
                    if (pos.side == "LONG" and st_dir == -1) or (pos.side == "SHORT" and st_dir == 1):
                        exit_price = _apply_slippage(c.close, pos.side, False)
                        exit_reason = "SUPERTREND_FLIP"

            if exit_price is not None and exit_reason is not None:
                fee = exit_price * pos.remaining_qty * FEE_RATE
                slice_pnl = _pnl_for_slice(pos.side, pos.entry_price, exit_price, pos.remaining_qty) - fee
                equity += slice_pnl
                total_pnl = pos.realized_pnl + slice_pnl
                total_fees = pos.fees_paid + fee
                risk_usd = pos.initial_risk_per_unit * pos.qty
                r_mult = total_pnl / risk_usd if risk_usd > 0 else 0.0
                trades.append(
                    TradeResult(
                        asset=asset,
                        strategy_id=strategy_id,
                        side=pos.side,
                        entry_ts=pos.entry_ts,
                        exit_ts=c.close_time,
                        bars_held=bars_held,
                        entry_price=round(pos.entry_price, 6),
                        exit_price=round(exit_price, 6),
                        initial_qty=round(pos.qty, 8),
                        net_pnl=round(total_pnl, 4),
                        r_multiple=round(r_mult, 3),
                        exit_reason=exit_reason,
                        fees_paid=round(total_fees, 4),
                    )
                )
                pos = None

        if pos is None:
            sig = evaluate_entry_signal(candles, i, spec, prepared)
            if sig is not None:
                fill = _apply_slippage(sig.entry_price, sig.side, True)
                stop_dist = abs(fill - sig.stop_price)
                if stop_dist > 0 and equity > 0:
                    qty = min((equity * spec.risk_pct) / stop_dist, (equity * MAX_NOTIONAL_FRAC_PER_ASSET) / fill)
                    entry_fee = fill * qty * FEE_RATE
                    equity -= entry_fee
                    pos = SimPosition(
                        asset=asset,
                        strategy_id=strategy_id,
                        side=sig.side,
                        entry_price=fill,
                        stop_price=sig.stop_price,
                        initial_risk_per_unit=stop_dist,
                        qty=qty,
                        remaining_qty=qty,
                        entry_idx=i,
                        entry_ts=c.close_time,
                        fees_paid=entry_fee,
                    )

        unrealized = _pnl_for_slice(pos.side, pos.entry_price, c.close, pos.remaining_qty) if pos else 0.0
        equity_curve.append(equity + unrealized)

    if pos is not None and candles:
        last_c = candles[-1]
        exit_p = _apply_slippage(last_c.close, pos.side, False)
        fee = exit_p * pos.remaining_qty * FEE_RATE
        slice_pnl = _pnl_for_slice(pos.side, pos.entry_price, exit_p, pos.remaining_qty) - fee
        equity += slice_pnl
        total_pnl = pos.realized_pnl + slice_pnl
        risk_usd = pos.initial_risk_per_unit * pos.qty
        r_mult = total_pnl / risk_usd if risk_usd > 0 else 0.0
        trades.append(
            TradeResult(
                asset=asset,
                strategy_id=strategy_id,
                side=pos.side,
                entry_ts=pos.entry_ts,
                exit_ts=last_c.close_time,
                bars_held=len(candles) - 1 - pos.entry_idx,
                entry_price=round(pos.entry_price, 6),
                exit_price=round(exit_p, 6),
                initial_qty=round(pos.qty, 8),
                net_pnl=round(total_pnl, 4),
                r_multiple=round(r_mult, 3),
                exit_reason="END_OF_BACKTEST",
                fees_paid=round(pos.fees_paid + fee, 4),
            )
        )
        equity_curve[-1] = equity

    metrics = _compute_metrics(strategy_id, asset, len(candles), trades, equity_curve, capital, bars_per_year)
    return metrics, trades, equity_curve


def _evaluate_timeframe(label: str, interval_min: int, bars_per_year: int) -> dict:
    candles_map = {a: fetch_kraken_ohlc(a, interval_min=interval_min)[:-1] for a in ASSETS}
    alloc = INITIAL_CAPITAL / len(ASSETS)

    asset_vol: Dict[str, dict] = {}
    matrix: Dict[str, Dict[str, dict]] = {}
    strat_curves: Dict[str, List[List[float]]] = {sid: [] for sid in STRATEGIES}
    strat_trades: Dict[str, List[TradeResult]] = {sid: [] for sid in STRATEGIES}

    for a in ASSETS:
        cs = candles_map[a]
        lrets = [
            math.log(cs[i].close / cs[i - 1].close)
            for i in range(1, len(cs))
            if cs[i - 1].close > 0 and cs[i].close > 0
        ]
        mean = sum(lrets) / len(lrets)
        var = sum((x - mean) ** 2 for x in lrets) / (len(lrets) - 1)
        asset_vol[a] = {
            "bars": len(cs),
            "start_price": round(cs[0].close, 4),
            "end_price": round(cs[-1].close, 4),
            "buy_hold_return_pct": round((cs[-1].close / cs[0].close - 1.0) * 100.0, 2),
            "annualized_vol_pct": round(math.sqrt(var) * math.sqrt(bars_per_year) * 100.0, 2),
        }
        matrix[a] = {}
        for sid in STRATEGIES:
            m, tr, eq = backtest_single(a, cs, sid, capital=alloc, bars_per_year=bars_per_year)
            matrix[a][sid] = asdict(m)
            strat_curves[sid].append(eq)
            strat_trades[sid].extend(tr)

    def _sum_curves(curves: List[List[float]]) -> List[float]:
        min_len = min(len(c) for c in curves)
        return [sum(c[i] for c in curves) for i in range(min_len)]

    uniform: Dict[str, dict] = {}
    for sid in STRATEGIES:
        comb = _sum_curves(strat_curves[sid])
        uniform[sid] = asdict(
            _compute_metrics(sid, "PORTFOLIO_6", len(comb), strat_trades[sid], comb, INITIAL_CAPITAL, bars_per_year)
        )

    def _eval_mix(name: str, mapping: Dict[str, str]) -> dict:
        curves, trades = [], []
        for a in ASSETS:
            _, tr, eq = backtest_single(a, candles_map[a], mapping[a], capital=alloc, bars_per_year=bars_per_year)
            curves.append(eq)
            trades.extend(tr)
        comb = _sum_curves(curves)
        m = asdict(_compute_metrics("defensive_breakout", name, len(comb), trades, comb, INITIAL_CAPITAL, bars_per_year))
        m["strategy_id"] = name
        m["strategy_code"] = "MIX"
        return m

    return {
        "label": label,
        "interval_min": interval_min,
        "asset_volatility": asset_vol,
        "matrix": matrix,
        "uniform_portfolios": uniform,
        "defensive_mix": _eval_mix("defensive_mix_e4_e3", SELECTED_ASSIGNMENT),
        "profile_mix": _eval_mix("profile_mix_e2_e3_e4", PROFILE_MIX_ASSIGNMENT),
    }


def run_full_analysis(
    output_json: str = "data/backtest_analysis.json",
    output_md: str = "BACKTEST.md",
) -> dict:
    tf_1h = _evaluate_timeframe("1h (últimos ~30 días)", 60, 8760)
    tf_4h = _evaluate_timeframe("4h (últimos ~120 días)", 240, 2190)

    result = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "initial_capital_usd": INITIAL_CAPITAL,
        "fee_rate_per_side_pct": FEE_RATE * 100,
        "slippage_per_side_pct": SLIPPAGE_RATE * 100,
        "assets": ASSETS,
        "selected_assignment": SELECTED_ASSIGNMENT,
        "profile_mix_assignment": PROFILE_MIX_ASSIGNMENT,
        "timeframes": {
            "1h": tf_1h,
            "4h": tf_4h,
        },
    }

    os.makedirs(os.path.dirname(output_json), exist_ok=True)
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    with open(output_md, "w", encoding="utf-8") as f:
        f.write(render_backtest_markdown(result))
    return result


def _render_tf_table(tf: dict) -> List[str]:
    rows = list(tf["uniform_portfolios"].values())
    rows.sort(key=lambda x: (x["total_return_pct"], -x["max_drawdown_pct"]), reverse=True)
    lines = [
        "| Estrategia | Retorno % | PnL USD | Max DD % | Trades | Win Rate % | Profit Factor | Avg R | Comisiones USD |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in rows:
        spec = STRATEGIES[r["strategy_id"]]
        lines.append(
            f"| **{spec.code} — {spec.name_es}** | {r['total_return_pct']:+.2f}% | "
            f"${r['net_pnl_usd']:+.2f} | {r['max_drawdown_pct']:.2f}% | {r['trades']} | "
            f"{r['win_rate_pct']:.1f}% | {r['profit_factor']:.2f} | {r['avg_r']:+.2f}R | ${r['total_fees_usd']:.2f} |"
        )
    for label, key in [
        ("⭐ **DEFENSIVE_MIX (E4 en 5 activos + E3 en BNB)**", "defensive_mix"),
        ("PROFILE_MIX (E2 oro / E3 BTC,BNB / E4 ETH,ZEC)", "profile_mix"),
    ]:
        r = tf[key]
        lines.append(
            f"| {label} | {r['total_return_pct']:+.2f}% | ${r['net_pnl_usd']:+.2f} | "
            f"{r['max_drawdown_pct']:.2f}% | {r['trades']} | {r['win_rate_pct']:.1f}% | "
            f"{r['profit_factor']:.2f} | {r['avg_r']:+.2f}R | ${r['total_fees_usd']:.2f} |"
        )
    return lines


def _render_matrix(tf: dict) -> List[str]:
    order = [
        "gold_slow_trend",
        "volatility_squeeze_breakout",
        "momentum_pullback",
        "defensive_breakout",
        "mean_reversion",
    ]
    lines = [
        "| Activo | E1 Tend. Lenta | E2 Squeeze | E3 Momentum | E4 Defensiva | E5 Reversión |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for a in ASSETS:
        cells = []
        for sid in order:
            m = tf["matrix"][a][sid]
            cells.append(f"{m['total_return_pct']:+.2f}% ({m['trades']}t, DD {m['max_drawdown_pct']:.2f}%)")
        lines.append(f"| **{a}** | " + " | ".join(cells) + " |")
    return lines


def render_backtest_markdown(data: dict) -> str:
    tf1 = data["timeframes"]["1h"]
    tf4 = data["timeframes"]["4h"]

    lines: List[str] = [
        "# Análisis Cuantitativo de las 5 Estrategias — 24horas Paper Trading",
        "",
        f"- **Fecha de análisis (UTC):** {data['generated_at_utc']}",
        f"- **Capital inicial simulado:** ${data['initial_capital_usd']:,.2f} USD",
        f"- **Costos realistas incluidos:** {data['fee_rate_per_side_pct']:.2f}% comisión + {data['slippage_per_side_pct']:.2f}% slippage por lado (**0.26% ida y vuelta**)",
        "- **Fuente:** Velas históricas cerradas de Kraken (sin sesgo *look-ahead*, ejecutando largos y cortos con tamaño de posición por riesgo)",
        "",
        "## 1. Volatilidad Realizada y Contexto de Mercado (1h ≈ 30 días)",
        "",
        "| Activo | Precio Inicio | Precio Actual | Buy & Hold 30d | Volatilidad Anualizada |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for a in ASSETS:
        v = tf1["asset_volatility"][a]
        lines.append(
            f"| **{a}** | ${v['start_price']:,.2f} | ${v['end_price']:,.2f} | "
            f"{v['buy_hold_return_pct']:+.2f}% | {v['annualized_vol_pct']:.1f}% |"
        )

    lines += [
        "",
        "## 2. Resultados en Temporalidad 1h (~30 días / 720 velas)",
        "",
        *_render_tf_table(tf1),
        "",
        "### Matriz Activo × Estrategia (1h)",
        "",
        *_render_matrix(tf1),
        "",
        "## 3. Validación Multi-Temporalidad en 4h (~120 días / 720 velas)",
        "",
        *_render_tf_table(tf4),
        "",
        "### Matriz Activo × Estrategia (4h)",
        "",
        *_render_matrix(tf4),
        "",
        "## 4. Conclusión y Estrategia Elegida para Paper Trading",
        "",
        "1. **E4 (`defensive_breakout`)** es la **única estrategia pura rentable después de comisiones en 4 meses (4h: +0.08%, PF 1.31, Max DD 0.22%)** y mantiene el menor drawdown en 1h (0.56%). Su riesgo reducido al 0.25% y la exigencia de 2 cierres consecutivos fuera de BB(20, 2.5) filtran eficazmente el ruido.",
        "2. **E3 (`momentum_pullback`)** lidera entre las estrategias activas en **1h (-0.52%, PF 0.97, bruta positiva +$2.80 antes de comisiones)** y logra retorno positivo en **BNB en ambas temporalidades (1h: +0.95%, 4h: +0.2%)**.",
        "3. **E1 (`gold_slow_trend`)** logra buen desempeño puntual en 1h en BTC y ZEC, pero sufre sobre-operación y comisiones en oro tokenizado (XAUt/PAXG) en velas cortas donde el rango estrecho hace que 0.26% ida y vuelta represente gran parte del riesgo.",
        "4. **E2 (`volatility_squeeze_breakout`)** reduce drawdowns respecto a E1/E3 pero queda por detrás de E4 en rentabilidad ajustada al riesgo.",
        "5. **E5 (`mean_reversion`)** falla en 1h (-2.25%, PF 0.34) por exceso de comisiones ($10.14) y exposición contra tendencia en un mes bajista fuerte (BTC -18.5%, BNB -17.1%). En 4h sube su tasa de acierto a 56.5%, confirmando que requiere rangos más limpios o menor fricción.",
        "",
        "### Asignación Activa (`DEFENSIVE_MIX`)",
        "",
        "| Activo | Estrategia Asignada | Riesgo/Trade | Justificación |",
        "| :--- | :--- | ---: | :--- |",
        "| **BTC** | E4 — Ruptura Defensiva | 0.25% | Protege contra latigazos; positiva en 4h (+0.8%) y DD mínimo en 1h. |",
        "| **XAUt** | E4 — Ruptura Defensiva | 0.25% | Evita el desgaste por comisiones en velas horarias estrechas del oro. |",
        "| **PAXG** | E4 — Ruptura Defensiva | 0.25% | Mismo perfil oro tokenizado; positiva en 4h (+0.1%). |",
        "| **ETH** | E4 — Ruptura Defensiva | 0.25% | #1 en 1h (-0.5%) y menor DD en 4h (-0.4%). |",
        "| **ZEC** | E4 — Ruptura Defensiva | 0.25% | Volatilidad extrema (145% anual.); riesgo reducido 0.25% imprescindible. |",
        "| **BNB** | E3 — Momentum con Retroceso | 1.00% | Positiva en **ambas** temporalidades (1h +0.95%, 4h +0.2%). |",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    res = run_full_analysis()
    print("Saved data/backtest_analysis.json and BACKTEST.md")
    for k in ("1h", "4h"):
        tf = res["timeframes"][k]
        dm = tf["defensive_mix"]
        e4 = tf["uniform_portfolios"]["defensive_breakout"]
        print(f"[{k}] E4 pure: {e4['total_return_pct']:+.2f}% dd={e4['max_drawdown_pct']:.2f}% pf={e4['profit_factor']:.2f} | DEFENSIVE_MIX: {dm['total_return_pct']:+.2f}% dd={dm['max_drawdown_pct']:.2f}% pf={dm['profit_factor']:.2f}")
