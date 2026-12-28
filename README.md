# 24horas — Simulación Automatizada de Crypto Paper Trading

Simulación de **paper trading (sin dinero real)** para **BTC, XAUt, PAXG, ETH, ZEC y BNB** con capital inicial simulado de **$1,000.00 USD**, ejecutada automáticamente **cada hora** mediante GitHub Actions.

## Estrategia Seleccionada (`DEFENSIVE_MIX`)

Tras evaluar cuantitativamente las 5 estrategias propuestas sobre velas históricas reales cerradas de Kraken en **1h (~30 días)** y **4h (~120 días)** con costos realistas (**0.10% comisión + 0.03% slippage por lado**), la asignación elegida es:

| Activo | Estrategia Activa | Riesgo / Trade | Motivo Principal |
| :--- | :--- | ---: | :--- |
| **BTC** | `E4` — Ruptura Defensiva | 0.25% | Única estrategia pura rentable tras comisiones en 4h (+0.08%, PF 1.31); +0.77% en BTC 4h. |
| **XAUt** | `E4` — Ruptura Defensiva | 0.25% | Minimiza rotación y comisiones en rangos estrechos del oro tokenizado. |
| **PAXG** | `E4` — Ruptura Defensiva | 0.25% | Protege capital en oro tokenizado (+0.09% en 4h, DD 0.48%). |
| **ETH** | `E4` — Ruptura Defensiva | 0.25% | #1 en 1h (-0.51%) y drawdown mínimo en 4h (0.92%). |
| **ZEC** | `E4` — Ruptura Defensiva | 0.25% | Volatilidad extrema (~145% anual.); riesgo reducido imprescindible. |
| **BNB** | `E3` — Momentum con Retroceso | 1.00% | Positiva en **ambas** temporalidades (1h: +0.95%, 4h: +0.20%). |

Consulta el estudio completo y las matrices Activo × Estrategia en [`BACKTEST.md`](BACKTEST.md).

## Automatización y Notificaciones Horarias

El workflow [`.github/workflows/paper_trading.yml`](.github/workflows/paper_trading.yml) corre con `cron: '0 * * * *'` (cada hora en punto UTC) y realiza:

1. Ejecuta las pruebas unitarias (`tests/test_engine.py`).
2. Descarga precios y velas horarias cerradas de Kraken (respaldo de precios spot en CoinGecko).
3. Evalúa salidas (stop loss, TP parcial, cambio de SuperTrend, límite temporal) y nuevas entradas con tamaño de posición por riesgo.
4. Actualiza y hace `commit` del estado e historial en `data/`:
   - `data/state.json`: efectivo, posiciones abiertas, contadores y precios recientes.
   - `data/trades.csv` y `data/trades.jsonl`: registro histórico completo de cada apertura, toma parcial y cierre con su motivo.
   - `data/equity_curve.csv`: serie histórica de balance, PnL realizado/no realizado y comisiones.
   - `data/notifications.jsonl`: archivo histórico de todas las notificaciones horarias emitidas.
   - `data/latest_report.md`: último reporte en Markdown.
5. Publica el reporte completo como comentario en el Issue **`📊 Registro Horario — Paper Trading 24horas`**.

### Cómo recibir alertas en tu correo o app
- En GitHub, haz clic en **Watch → All Activity** en este repositorio para recibir notificación cada hora cuando el bot comente el reporte.
- *(Opcional)* Para alertas por **Telegram** o **Discord**, agrega en **Settings → Secrets and variables → Actions**:
  - `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`, o
  - `DISCORD_WEBHOOK_URL`.

## Ejecución Manual Local

```bash
python3 -m unittest discover -s tests -v   # Ejecutar tests
python3 -m src.backtest                    # Re-ejecutar análisis de las 5 estrategias (1h y 4h)
python3 -m src.paper_trader run            # Ejecutar 1 ciclo de paper trading
```

> **Aviso:** Este repositorio realiza únicamente simulaciones con dinero ficticio y no se conecta a ninguna cuenta real de exchange ni coloca órdenes reales.
