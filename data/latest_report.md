## 🕒 Reporte Horario Paper Trading — Ejecución #10
**Fecha/Hora (UTC):** `2026-12-29 22:48:40 UTC` | **Modo:** Simulación sin dinero real | **Perfil:** `DEFENSIVE_MIX (E4 en BTC/XAUt/PAXG/ETH/ZEC + E3 en BNB)`

### 💰 Resumen Financiero
- **Balance total (Equity):** `$998.06 USD` *(Capital inicial: `$1,000.00 USD`)*
- **Efectivo disponible / cerrado:** `$997.64 USD`
- **PnL Total:** `$-1.94 USD` (`-0.19%`)
- **PnL Realizado:** `$-2.08 USD` | **PnL No Realizado:** `$+0.43 USD`
- **Comisiones acumuladas (sim.):** `$0.54 USD`
- **Trades cerrados:** `1` (Ganadores: `0` / Perdedores: `1`)

### 📊 Precios Actuales y Estado Técnico
| Activo | Precio Actual | Cambio 1h | Estrategia | SuperTrend | %B | Ancho BB (pct) |
| :--- | ---: | ---: | :---: | :---: | ---: | ---: |
| **BTC** | $48,104.80 | +0.38% | `E4` | BAJISTA | 0.34 | p84 |
| **XAUt** | $3,534.80 | +0.06% | `E4` | BAJISTA | 0.21 | p100 |
| **PAXG** | $3,525.79 | +0.07% | `E4` | BAJISTA | 0.22 | p100 |
| **ETH** | $1,536.98 | +0.40% | `E4` | BAJISTA | 0.34 | p83 |
| **ZEC** | $872.79 | +0.64% | `E4` | ALCISTA | 0.83 | p100 |
| **BNB** | $457.37 | +0.16% | `E3` | BAJISTA | 0.34 | p58 |

### 🔄 Operaciones Simuladas en esta Hora
- **OPEN LONG `ZEC`** (T00002, `E4`): qty `0.04344096` @ `$862.96` (nocional `$37.49`, fee `$0.0375`, PnL `$-0.04`, `+0.00R`) — *[E4 LONG] Ruptura defensiva: 2 cierres fuera de BB(20,2.5) sup + ruptura máx 20v (853.19) con ST(14,4) alcista. Riesgo 0.25%.*

### 💼 Activos en Cartera (Posiciones Abiertas)
| Activo | ID | Estrategia | Lado | Cantidad | Entrada | Actual | Stop | Nocional | PnL No Real. | R | TP Parcial |
| :--- | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **ZEC** | `T00002` | `E4` | **LONG** | 0.043441 | $862.96 | $872.79 | $805.54 | $37.91 | $+0.43 | +0.17R | No |

### ⚠️ Avisos
- XAUt: señal E4 SHORT filtrada por stop muy estrecho (1.28% < 1.5%, evita desgaste por comisiones).
- PAXG: señal E4 SHORT filtrada por stop muy estrecho (1.41% < 1.5%, evita desgaste por comisiones).

---
_Registro histórico guardado en `data/trades.csv`, `data/trades.jsonl`, `data/equity_curve.csv` y `data/notifications.jsonl`._