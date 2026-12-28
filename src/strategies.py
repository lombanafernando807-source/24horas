"""Exact implementations of the 5 candidate trading strategies.

Strategies:
1. E1 — gold_slow_trend:
   Tendencia lenta para oro tokenizado. SuperTrend(14, 3.5) + BB(20, 2.0).
   Entrada: pullback a banda media + fractal confirmado en dirección ST.
   Salida: 50% a +1.5R; resto con cambio de ST o 72 velas (72h).

2. E2 — volatility_squeeze_breakout:
   Ruptura tras compresión de volatilidad. BB(20, 2.0) estrecha en vela previa
   (percentil <= 0.30 de últimas 100 velas), cierre rompe extremo de 20 velas
   y sale de la banda correspondiente en dirección del SuperTrend(14, 3.0).
   Stop tras extremo reciente. 50% a +1.5R; se abandona si vuelve a cerrar
   dentro de las bandas sin progresar.

3. E3 — momentum_pullback:
   Momentum con retroceso. SuperTrend(10, 2.5) + BB(20, 2.2).
   Entrada: pullback a banda media + fractal confirmado, excluyendo %B > 0.95
   en largos o %B < 0.05 en cortos. 40% a +2.0R; resto corre con ST.

4. E4 — defensive_breakout:
   Defensiva de ruptura para activos extremadamente volátiles.
   SuperTrend(14, 4.0) + BB(20, 2.5). Dos cierres consecutivos fuera de banda
   + ruptura de extremo de 20 velas -> entrada en la siguiente apertura.
   Riesgo 0.25%. Stop más amplio. 40% a +2.0R; resto con cambio de ST.

5. E5 — mean_reversion:
   Reversión a la media en rango y volatilidad contenida. BB(20, 2.0) + ST(14, 3.5).
   Compra/venta tras tocar banda externa + fractal confirmado, sin tendencia
   fuerte en contra. Objetivo: banda media o +1.5R. Máximo 24 velas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from src.indicators import (
    compute_bollinger,
    compute_confirmed_fractals,
    compute_supertrend,
    donchian_prev_high,
    donchian_prev_low,
    rolling_percentile_rank,
)
from src.market_data import Candle


@dataclass(frozen=True)
class StrategySpec:
    id: str
    code: str
    name_es: str
    risk_pct: float
    partial_tp_r: Optional[float]
    partial_tp_frac: float
    max_hold_bars: Optional[int]
    exit_on_st_flip: bool
    exit_on_reenter_bb: bool
    exit_at_bb_mid_or_r: Optional[float]
    bb_period: int
    bb_std: float
    st_atr: int
    st_mult: float
    description_es: str


STRATEGIES: Dict[str, StrategySpec] = {
    "gold_slow_trend": StrategySpec(
        id="gold_slow_trend",
        code="E1",
        name_es="Tendencia Lenta (Oro Tokenizado)",
        risk_pct=0.01,
        partial_tp_r=1.5,
        partial_tp_frac=0.50,
        max_hold_bars=72,
        exit_on_st_flip=True,
        exit_on_reenter_bb=False,
        exit_at_bb_mid_or_r=None,
        bb_period=20,
        bb_std=2.0,
        st_atr=14,
        st_mult=3.5,
        description_es=(
            "SuperTrend(14, 3.5) + BB(20, 2.0). Pullback a banda media + fractal confirmado. "
            "50% a +1.5R; resto por cambio de SuperTrend o 72h."
        ),
    ),
    "volatility_squeeze_breakout": StrategySpec(
        id="volatility_squeeze_breakout",
        code="E2",
        name_es="Ruptura tras Compresión de Volatilidad",
        risk_pct=0.01,
        partial_tp_r=1.5,
        partial_tp_frac=0.50,
        max_hold_bars=None,
        exit_on_st_flip=True,
        exit_on_reenter_bb=True,
        exit_at_bb_mid_or_r=None,
        bb_period=20,
        bb_std=2.0,
        st_atr=14,
        st_mult=3.0,
        description_es=(
            "BB(20, 2.0) estrecha en vela previa + ruptura de extremo 20 velas fuera de banda "
            "en dirección ST(14, 3.0). 50% a +1.5R; salida si reingresa en bandas sin progresar."
        ),
    ),
    "momentum_pullback": StrategySpec(
        id="momentum_pullback",
        code="E3",
        name_es="Momentum con Retroceso",
        risk_pct=0.01,
        partial_tp_r=2.0,
        partial_tp_frac=0.40,
        max_hold_bars=None,
        exit_on_st_flip=True,
        exit_on_reenter_bb=False,
        exit_at_bb_mid_or_r=None,
        bb_period=20,
        bb_std=2.2,
        st_atr=10,
        st_mult=2.5,
        description_es=(
            "SuperTrend(10, 2.5) + BB(20, 2.2). Pullback a banda media + fractal confirmado "
            "sin %B > 0.95 (largos) ni %B < 0.05 (cortos). 40% a +2R; resto sigue la tendencia."
        ),
    ),
    "defensive_breakout": StrategySpec(
        id="defensive_breakout",
        code="E4",
        name_es="Ruptura Defensiva (Alta Volatilidad)",
        risk_pct=0.0025,
        partial_tp_r=2.0,
        partial_tp_frac=0.40,
        max_hold_bars=None,
        exit_on_st_flip=True,
        exit_on_reenter_bb=False,
        exit_at_bb_mid_or_r=None,
        bb_period=20,
        bb_std=2.5,
        st_atr=14,
        st_mult=4.0,
        description_es=(
            "SuperTrend(14, 4.0) + BB(20, 2.5). 2 cierres consecutivos fuera de banda + ruptura "
            "20 velas -> entrada en siguiente apertura. Riesgo 0.25%. 40% a +2R; resto con cambio ST."
        ),
    ),
    "mean_reversion": StrategySpec(
        id="mean_reversion",
        code="E5",
        name_es="Reversión a la Media (Rango)",
        risk_pct=0.01,
        partial_tp_r=None,
        partial_tp_frac=1.0,
        max_hold_bars=24,
        exit_on_st_flip=False,
        exit_on_reenter_bb=False,
        exit_at_bb_mid_or_r=1.5,
        bb_period=20,
        bb_std=2.0,
        st_atr=14,
        st_mult=3.5,
        description_es=(
            "BB(20, 2.0) + ST(14, 3.5) en rango y volatilidad contenida. Toque a banda externa + "
            "fractal confirmado sin tendencia fuerte en contra. Objetivo: banda media o +1.5R; máx 24 velas."
        ),
    ),
}


@dataclass
class EntrySignal:
    strategy_id: str
    side: str  # "LONG" or "SHORT"
    entry_price: float
    stop_price: float
    reason: str
    indicators: Dict[str, float]


@dataclass
class PreparedIndicators:
    st_atr: List[Optional[float]]
    st_line: List[Optional[float]]
    st_dir: List[Optional[int]]
    bb_mid: List[Optional[float]]
    bb_upper: List[Optional[float]]
    bb_lower: List[Optional[float]]
    bb_width: List[Optional[float]]
    bb_pct_b: List[Optional[float]]
    frac_bull: List[Optional[float]]
    frac_bear: List[Optional[float]]


def prepare_indicators(candles: Sequence[Candle], spec: StrategySpec) -> PreparedIndicators:
    st = compute_supertrend(candles, atr_period=spec.st_atr, multiplier=spec.st_mult)
    bb = compute_bollinger(candles, period=spec.bb_period, num_std=spec.bb_std)
    frac = compute_confirmed_fractals(candles)
    return PreparedIndicators(
        st_atr=st["atr"],
        st_line=st["line"],
        st_dir=st["dir"],  # type: ignore[arg-type]
        bb_mid=bb["mid"],
        bb_upper=bb["upper"],
        bb_lower=bb["lower"],
        bb_width=bb["bandwidth"],
        bb_pct_b=bb["percent_b"],
        frac_bull=frac["bull"],
        frac_bear=frac["bear"],
    )


def evaluate_entry_signal(
    candles: Sequence[Candle],
    idx: int,
    spec: StrategySpec,
    ind: PreparedIndicators,
) -> Optional[EntrySignal]:
    """Evaluate whether strategy `spec` emits an entry signal at closed bar `idx`."""
    if idx < 45:
        return None

    c = candles[idx]
    st_dir = ind.st_dir[idx]
    st_line = ind.st_line[idx]
    atr = ind.st_atr[idx]
    bb_mid = ind.bb_mid[idx]
    bb_upper = ind.bb_upper[idx]
    bb_lower = ind.bb_lower[idx]
    pct_b = ind.bb_pct_b[idx]

    if (
        st_dir is None
        or st_line is None
        or atr is None
        or atr <= 0
        or bb_mid is None
        or bb_upper is None
        or bb_lower is None
        or pct_b is None
    ):
        return None

    frac_bull = ind.frac_bull[idx]
    frac_bear = ind.frac_bear[idx]

    # ── E1: Tendencia lenta (oro tokenizado) ────────────────────────────────
    if spec.id == "gold_slow_trend":
        recent_low_touched_mid = any(
            ind.bb_mid[k] is not None and candles[k].low <= ind.bb_mid[k]  # type: ignore[operator]
            for k in (idx - 3, idx - 2, idx - 1)
        )
        recent_high_touched_mid = any(
            ind.bb_mid[k] is not None and candles[k].high >= ind.bb_mid[k]  # type: ignore[operator]
            for k in (idx - 3, idx - 2, idx - 1)
        )
        if st_dir == 1 and frac_bull is not None and recent_low_touched_mid and c.close >= bb_mid:
            stop = min(frac_bull - 0.25 * atr, c.close - 0.6 * atr)
            if stop < c.close:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="LONG",
                    entry_price=c.close,
                    stop_price=stop,
                    reason=(
                        f"[E1 LONG] SuperTrend(14,3.5) alcista, retroceso a BB media "
                        f"({bb_mid:.2f}) y fractal alcista confirmado ({frac_bull:.2f})."
                    ),
                    indicators={"atr": atr, "st_line": st_line, "bb_mid": bb_mid, "pct_b": pct_b},
                )
        if st_dir == -1 and frac_bear is not None and recent_high_touched_mid and c.close <= bb_mid:
            stop = max(frac_bear + 0.25 * atr, c.close + 0.6 * atr)
            if stop > c.close:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="SHORT",
                    entry_price=c.close,
                    stop_price=stop,
                    reason=(
                        f"[E1 SHORT] SuperTrend(14,3.5) bajista, retroceso a BB media "
                        f"({bb_mid:.2f}) y fractal bajista confirmado ({frac_bear:.2f})."
                    ),
                    indicators={"atr": atr, "st_line": st_line, "bb_mid": bb_mid, "pct_b": pct_b},
                )
        return None

    # ── E2: Ruptura tras compresión de volatilidad ──────────────────────────
    if spec.id == "volatility_squeeze_breakout":
        prev_rank = rolling_percentile_rank(ind.bb_width, idx - 1, window=100)
        if prev_rank is None or prev_rank > 0.30:
            return None
        d_high = donchian_prev_high(candles, idx, lookback=20)
        d_low = donchian_prev_low(candles, idx, lookback=20)
        if d_high is None or d_low is None:
            return None

        if st_dir == 1 and c.close > d_high and c.close > bb_upper:
            recent_low = min(candles[k].low for k in range(idx - 5, idx + 1))
            stop = min(recent_low - 0.1 * atr, c.close - 0.75 * atr)
            if stop < c.close:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="LONG",
                    entry_price=c.close,
                    stop_price=stop,
                    reason=(
                        f"[E2 LONG] Compresión BB previa (p{prev_rank*100:.0f}), ruptura de "
                        f"máx 20v ({d_high:.2f}) fuera de BB sup ({bb_upper:.2f}) con ST alcista."
                    ),
                    indicators={"atr": atr, "bb_upper": bb_upper, "bb_width_pct": prev_rank, "pct_b": pct_b},
                )
        if st_dir == -1 and c.close < d_low and c.close < bb_lower:
            recent_high = max(candles[k].high for k in range(idx - 5, idx + 1))
            stop = max(recent_high + 0.1 * atr, c.close + 0.75 * atr)
            if stop > c.close:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="SHORT",
                    entry_price=c.close,
                    stop_price=stop,
                    reason=(
                        f"[E2 SHORT] Compresión BB previa (p{prev_rank*100:.0f}), ruptura de "
                        f"mín 20v ({d_low:.2f}) fuera de BB inf ({bb_lower:.2f}) con ST bajista."
                    ),
                    indicators={"atr": atr, "bb_lower": bb_lower, "bb_width_pct": prev_rank, "pct_b": pct_b},
                )
        return None

    # ── E3: Momentum con retroceso ──────────────────────────────────────────
    if spec.id == "momentum_pullback":
        recent_low_touched_mid = any(
            ind.bb_mid[k] is not None and candles[k].low <= ind.bb_mid[k]  # type: ignore[operator]
            for k in (idx - 3, idx - 2, idx - 1)
        )
        recent_high_touched_mid = any(
            ind.bb_mid[k] is not None and candles[k].high >= ind.bb_mid[k]  # type: ignore[operator]
            for k in (idx - 3, idx - 2, idx - 1)
        )
        if (
            st_dir == 1
            and frac_bull is not None
            and recent_low_touched_mid
            and pct_b <= 0.95
            and c.close >= bb_mid
        ):
            stop = min(frac_bull - 0.25 * atr, c.close - 0.6 * atr)
            if stop < c.close:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="LONG",
                    entry_price=c.close,
                    stop_price=stop,
                    reason=(
                        f"[E3 LONG] Momentum ST(10,2.5) alcista, pullback a BB(20,2.2) media "
                        f"({bb_mid:.2f}), fractal ({frac_bull:.2f}) y %B={pct_b:.2f} ≤ 0.95."
                    ),
                    indicators={"atr": atr, "st_line": st_line, "bb_mid": bb_mid, "pct_b": pct_b},
                )
        if (
            st_dir == -1
            and frac_bear is not None
            and recent_high_touched_mid
            and pct_b >= 0.05
            and c.close <= bb_mid
        ):
            stop = max(frac_bear + 0.25 * atr, c.close + 0.6 * atr)
            if stop > c.close:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="SHORT",
                    entry_price=c.close,
                    stop_price=stop,
                    reason=(
                        f"[E3 SHORT] Momentum ST(10,2.5) bajista, pullback a BB(20,2.2) media "
                        f"({bb_mid:.2f}), fractal ({frac_bear:.2f}) y %B={pct_b:.2f} ≥ 0.05."
                    ),
                    indicators={"atr": atr, "st_line": st_line, "bb_mid": bb_mid, "pct_b": pct_b},
                )
        return None

    # ── E4: Defensiva de ruptura (2 cierres fuera de banda + máx/mín 20v) ───
    if spec.id == "defensive_breakout":
        # Two consecutive closes outside BB(20,2.5) ending at idx-1 (entry on next open = open[idx])
        p1, p2 = idx - 1, idx - 2
        if (
            ind.bb_upper[p1] is None
            or ind.bb_upper[p2] is None
            or ind.bb_lower[p1] is None
            or ind.bb_lower[p2] is None
            or ind.st_dir[p1] is None
            or ind.st_line[p1] is None
            or ind.st_atr[p1] is None
        ):
            return None
        d_high = donchian_prev_high(candles, p1, lookback=20)
        d_low = donchian_prev_low(candles, p1, lookback=20)
        if d_high is None or d_low is None:
            return None

        entry = c.open  # next open after confirmation at p1 close
        prev_atr = ind.st_atr[p1]
        prev_st = ind.st_line[p1]
        assert prev_atr is not None and prev_st is not None

        if (
            ind.st_dir[p1] == 1
            and candles[p2].close > ind.bb_upper[p2]  # type: ignore[operator]
            and candles[p1].close > ind.bb_upper[p1]  # type: ignore[operator]
            and candles[p1].close > d_high
        ):
            # Wider defensive stop: SuperTrend or at least 2.0 * ATR14 below entry
            stop = min(prev_st, entry - 2.0 * prev_atr)
            if stop < entry:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="LONG",
                    entry_price=entry,
                    stop_price=stop,
                    reason=(
                        f"[E4 LONG] Ruptura defensiva: 2 cierres fuera de BB(20,2.5) sup + "
                        f"ruptura máx 20v ({d_high:.2f}) con ST(14,4) alcista. Riesgo 0.25%."
                    ),
                    indicators={"atr": prev_atr, "st_line": prev_st, "bb_upper": ind.bb_upper[p1] or 0.0, "pct_b": ind.bb_pct_b[p1] or 0.0},
                )
        if (
            ind.st_dir[p1] == -1
            and candles[p2].close < ind.bb_lower[p2]  # type: ignore[operator]
            and candles[p1].close < ind.bb_lower[p1]  # type: ignore[operator]
            and candles[p1].close < d_low
        ):
            stop = max(prev_st, entry + 2.0 * prev_atr)
            if stop > entry:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="SHORT",
                    entry_price=entry,
                    stop_price=stop,
                    reason=(
                        f"[E4 SHORT] Ruptura defensiva: 2 cierres fuera de BB(20,2.5) inf + "
                        f"ruptura mín 20v ({d_low:.2f}) con ST(14,4) bajista. Riesgo 0.25%."
                    ),
                    indicators={"atr": prev_atr, "st_line": prev_st, "bb_lower": ind.bb_lower[p1] or 0.0, "pct_b": ind.bb_pct_b[p1] or 0.0},
                )
        return None

    # ── E5: Reversión a la media (rango y volatilidad contenida) ───────────
    if spec.id == "mean_reversion":
        bw_rank = rolling_percentile_rank(ind.bb_width, idx, window=100)
        mid_5_ago = ind.bb_mid[idx - 5]
        if bw_rank is None or mid_5_ago is None or mid_5_ago <= 0:
            return None
        # Contained volatility and flat-ish mid-band (range condition)
        mid_slope = (bb_mid - mid_5_ago) / mid_5_ago
        if bw_rank > 0.70 or abs(mid_slope) > 0.015:
            return None

        touched_lower = any(
            ind.bb_lower[k] is not None and candles[k].low <= ind.bb_lower[k]  # type: ignore[operator]
            for k in (idx - 3, idx - 2, idx - 1)
        )
        touched_upper = any(
            ind.bb_upper[k] is not None and candles[k].high >= ind.bb_upper[k]  # type: ignore[operator]
            for k in (idx - 3, idx - 2, idx - 1)
        )
        # Avoid strong trend against: disallow LONG if ST bearish AND slope strongly negative (< -0.4%)
        # disallow SHORT if ST bullish AND slope strongly positive (> +0.4%)
        strong_bear = st_dir == -1 and mid_slope < -0.004
        strong_bull = st_dir == 1 and mid_slope > 0.004

        if frac_bull is not None and touched_lower and c.close < bb_mid and not strong_bear:
            stop = min(frac_bull - 0.3 * atr, c.close - 0.6 * atr)
            if stop < c.close:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="LONG",
                    entry_price=c.close,
                    stop_price=stop,
                    reason=(
                        f"[E5 LONG] Reversión en rango (vol p{bw_rank*100:.0f}, pend={mid_slope*100:.2f}%): "
                        f"toque BB inf + fractal alcista ({frac_bull:.2f}). Obj: BB media ({bb_mid:.2f}) o +1.5R."
                    ),
                    indicators={"atr": atr, "bb_mid": bb_mid, "bb_lower": bb_lower, "bw_pct": bw_rank},
                )
        if frac_bear is not None and touched_upper and c.close > bb_mid and not strong_bull:
            stop = max(frac_bear + 0.3 * atr, c.close + 0.6 * atr)
            if stop > c.close:
                return EntrySignal(
                    strategy_id=spec.id,
                    side="SHORT",
                    entry_price=c.close,
                    stop_price=stop,
                    reason=(
                        f"[E5 SHORT] Reversión en rango (vol p{bw_rank*100:.0f}, pend={mid_slope*100:.2f}%): "
                        f"toque BB sup + fractal bajista ({frac_bear:.2f}). Obj: BB media ({bb_mid:.2f}) o +1.5R."
                    ),
                    indicators={"atr": atr, "bb_mid": bb_mid, "bb_upper": bb_upper, "bw_pct": bw_rank},
                )
        return None

    return None
