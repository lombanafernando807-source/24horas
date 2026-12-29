"""Telegram (and optional Discord) notification helper for 24horas paper trading.

Reads credentials from environment variables:
- TELEGRAM_BOT_TOKEN
- TELEGRAM_CHAT_ID
- DISCORD_WEBHOOK_URL (optional)

CLI usage:
    python3 -m src.notifier report   # sends data/latest_report.md (skips if unconfigured)
    python3 -m src.notifier test     # sends a connectivity test alert (fails if unconfigured)
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

COT_TZ = timezone(timedelta(hours=-5), name="COT")


def _fmt_price(price: float) -> str:
    if price >= 10:
        return f"${price:,.2f}"
    return f"${price:,.4f}"


def format_telegram_message(record: dict) -> str:
    """Build a concise, mobile-friendly plain-text message for Telegram."""
    ts_utc_str = record.get("timestamp_utc", "")
    ts_label = ts_utc_str
    try:
        dt_utc = datetime.strptime(ts_utc_str, "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc)
        dt_cot = dt_utc.astimezone(COT_TZ)
        ts_label = f"{dt_cot.strftime('%Y-%m-%d %H:%M')} COT ({dt_utc.strftime('%H:%M')} UTC)"
    except Exception:
        pass

    lines: List[str] = [
        f"🕒 Paper Trading 24horas — Ejecución #{record.get('run_number', '?')}",
        f"Fecha: {ts_label}",
        "",
        f"💰 Balance total: ${record.get('balance_usd', 0.0):,.2f} USD",
        f"📈 PnL Total: ${record.get('total_pnl_usd', 0.0):+,.2f} USD ({record.get('total_pnl_pct', 0.0):+.2f}%)",
        f"• Realizado: ${record.get('realized_pnl_usd', 0.0):+,.2f} | No realizado: ${record.get('unrealized_pnl_usd', 0.0):+,.2f}",
        f"• Efectivo: ${record.get('cash_usd', 0.0):,.2f} | Comisiones: ${record.get('fees_paid_usd', 0.0):,.2f}",
        "",
        "📊 Precios actuales:",
    ]

    prices: Dict[str, float] = record.get("prices", {})
    diags: Dict[str, dict] = record.get("diagnostics", {})
    for asset, price in prices.items():
        d = diags.get(asset, {})
        chg = f" ({d['change_1h_pct']:+.2f}%)" if "change_1h_pct" in d else ""
        st = d.get("supertrend_dir", "—")
        code = d.get("strategy_code", "—")
        lines.append(f"• {asset}: {_fmt_price(price)}{chg} | {code} · ST {st}")

    trades = record.get("trades_this_hour", [])
    lines.append("")
    lines.append("🔄 Operaciones en esta hora:")
    if not trades:
        lines.append("• Sin operaciones simuladas (no se cumplieron condiciones).")
    else:
        for ev in trades:
            lines.append(
                f"• {ev['action']} {ev['side']} {ev['asset']} ({ev['strategy_code']}) "
                f"@ {_fmt_price(ev['price'])} | qty {ev['qty']} | PnL ${ev['realized_pnl_usd']:+.2f} "
                f"— {ev['reason']}"
            )

    positions = record.get("positions", [])
    lines.append("")
    lines.append("💼 Cartera abierta:")
    if not positions:
        lines.append("• 100% en efectivo simulado (USD).")
    else:
        for pos in positions:
            lines.append(
                f"• {pos['asset']} {pos['side']} ({pos['strategy_code']}): "
                f"qty {pos['remaining_qty']:.6f} | entr {_fmt_price(pos['entry_price'])} | "
                f"SL {_fmt_price(pos['stop_price'])} | PnL ${pos['unrealized_pnl_usd']:+.2f} ({pos['r_multiple']:+.2f}R)"
            )

    warnings = record.get("warnings", [])
    if warnings:
        lines.append("")
        lines.append("⚠️ Avisos / Filtros:")
        for w in warnings[:4]:
            lines.append(f"• {w}")

    return "\n".join(lines)[:4000]


def send_telegram_message(text: str, token: str, chat_id: str, timeout: int = 15) -> dict:
    """Send a plain-text message via the Telegram Bot API."""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "24horas-paper-trader/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Telegram HTTP {exc.code}: {err_body}") from exc
    if not body.get("ok"):
        raise RuntimeError(f"Telegram API returned error: {body}")
    return body


def load_recent_notification_records(path: str = "data/notifications.jsonl", limit: int = 2) -> List[dict]:
    if not os.path.exists(path):
        return []
    lines: List[str] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if stripped:
                lines.append(stripped)
    return [json.loads(x) for x in lines[-limit:]]


def load_latest_notification_record(path: str = "data/notifications.jsonl") -> Optional[dict]:
    recs = load_recent_notification_records(path, limit=1)
    return recs[-1] if recs else None


def should_skip_hourly_duplicate(
    latest_ts: str,
    prev_sent_ts: Optional[str],
    has_trades: bool = False,
) -> bool:
    """Skip redundant alert only if same UTC hour already notified and there are no new trades."""
    if has_trades or not prev_sent_ts:
        return False
    return latest_ts[:13] == prev_sent_ts[:13]


LAST_SENT_PATH = os.path.join("data", "last_telegram_sent.txt")


def _read_last_sent_ts() -> Optional[str]:
    if not os.path.exists(LAST_SENT_PATH):
        return None
    with open(LAST_SENT_PATH, "r", encoding="utf-8") as f:
        val = f.read().strip()
        return val or None


def _write_last_sent_ts(ts: str) -> None:
    os.makedirs(os.path.dirname(LAST_SENT_PATH), exist_ok=True)
    with open(LAST_SENT_PATH, "w", encoding="utf-8") as f:
        f.write(ts.strip() + "\n")


def main(argv: Optional[List[str]] = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    dedup_hourly = "--dedup-hourly" in args
    positional = [a for a in args if not a.startswith("--")]
    mode = positional[0] if positional else "report"

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

    if bool(token) != bool(chat_id):
        missing = "TELEGRAM_CHAT_ID" if token else "TELEGRAM_BOT_TOKEN"
        print(f"Error: solo uno de los secrets de Telegram está configurado. Falta {missing}.", file=sys.stderr)
        return 1

    if not token or not chat_id:
        if mode == "test":
            print("Error: faltan TELEGRAM_BOT_TOKEN y/o TELEGRAM_CHAT_ID.", file=sys.stderr)
            return 1
        print("Telegram no configurado (faltan TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID); se omite envío.")
        return 0

    if mode == "test":
        now_cot = datetime.now(COT_TZ).strftime("%Y-%m-%d %H:%M:%S COT")
        msg = (
            "✅ Conexión exitosa — Paper Trading 24horas\n"
            f"Hora: {now_cot}\n\n"
            "Las alertas horarias de BTC, XAUt, PAXG, ETH, ZEC y BNB ($1,000 USD simulados, "
            "perfil DEFENSIVE_MIX + BE/filtro de comisiones) ya están activas en este chat."
        )
        send_telegram_message(msg, token, chat_id)
        print("Mensaje de prueba enviado a Telegram correctamente.")
        return 0

    record = load_latest_notification_record()
    if record is not None:
        ts_utc = record.get("timestamp_utc", "")
        has_trades = bool(record.get("trades_this_hour"))
        if dedup_hourly and should_skip_hourly_duplicate(ts_utc, _read_last_sent_ts(), has_trades=has_trades):
            print(f"Alerta ya enviada en esta hora UTC ({ts_utc[:13]}); se omite duplicado.")
            return 0
        msg = format_telegram_message(record)
    else:
        ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with open("data/latest_report.md", "r", encoding="utf-8") as f:
            msg = f.read()[:4000]

    send_telegram_message(msg, token, chat_id)
    if ts_utc:
        _write_last_sent_ts(ts_utc)
    print("Reporte horario enviado a Telegram correctamente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
