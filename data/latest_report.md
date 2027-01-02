## 🕒 Reporte Horario Paper Trading — Ejecución #31
**Fecha/Hora (UTC):** `2027-01-02 02:10:14 UTC` | **Modo:** Simulación sin dinero real | **Perfil:** `DEFENSIVE_MIX (E4 en BTC/XAUt/PAXG/ETH/ZEC + E3 en BNB)`

### 💰 Resumen Financiero
- **Balance total (Equity):** `$998.46 USD` *(Capital inicial: `$1,000.00 USD`)*
- **Efectivo disponible / cerrado:** `$995.92 USD`
- **PnL Total:** `$-1.54 USD` (`-0.15%`)
- **PnL Realizado:** `$-3.55 USD` | **PnL No Realizado:** `$+2.55 USD`
- **Comisiones acumuladas (sim.):** `$0.92 USD`
- **Trades cerrados:** `3` (Ganadores: `0` / Perdedores: `3`)

### 📊 Precios Actuales y Estado Técnico
| Activo | Precio Actual | Cambio 1h | Estrategia | SuperTrend | %B | Ancho BB (pct) |
| :--- | ---: | ---: | :---: | :---: | ---: | ---: |
| **BTC** | $47,250.70 | +0.80% | `E4` | BAJISTA | 0.13 | p88 |
| **XAUt** | $3,544.30 | -0.12% | `E4` | BAJISTA | -0.15 | p18 |
| **PAXG** | $3,537.16 | -0.09% | `E4` | BAJISTA | -0.11 | p18 |
| **ETH** | $1,547.81 | +0.86% | `E4` | BAJISTA | 0.13 | p87 |
| **ZEC** | $983.90 | +0.04% | `E4` | ALCISTA | 0.09 | p28 |
| **BNB** | $449.18 | +0.66% | `E3` | BAJISTA | 0.07 | p86 |

### 🔄 Operaciones Simuladas en esta Hora
- **OPEN SHORT `BTC`** (T00005, `E4`): qty `0.00125079` @ `$46,757.27` (nocional `$58.48`, fee `$0.0585`, PnL `$-0.06`, `+0.00R`) — *[E4 SHORT] Ruptura defensiva: 2 cierres fuera de BB(20,2.5) inf + ruptura mín 20v (46985.20) con ST(14,4) bajista. Riesgo 0.25%.*
- **OPEN SHORT `ETH`** (T00006, `E4`): qty `0.03862274` @ `$1,548.14` (nocional `$59.79`, fee `$0.0598`, PnL `$-0.06`, `+0.00R`) — *[E4 SHORT] Ruptura defensiva: 2 cierres fuera de BB(20,2.5) inf + ruptura mín 20v (1549.90) con ST(14,4) bajista. Riesgo 0.25%.*

### 💼 Activos en Cartera (Posiciones Abiertas)
| Activo | ID | Estrategia | Lado | Cantidad | Entrada | Actual | Stop | Nocional | PnL No Real. | R | TP Parcial |
| :--- | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **ZEC** | `T00002` | `E4` | **LONG** | 0.026065 | $862.96 | $983.90 | $865.20 | $25.64 | $+3.15 | +2.11R | Sí |
| **BTC** | `T00005` | `E4` | **SHORT** | 0.001251 | $46,757.27 | $47,250.70 | $48,754.38 | $59.10 | $-0.62 | -0.25R | No |
| **ETH** | `T00006` | `E4` | **SHORT** | 0.038623 | $1,548.14 | $1,547.81 | $1,612.77 | $59.78 | $+0.01 | +0.01R | No |

---
_Registro histórico guardado en `data/trades.csv`, `data/trades.jsonl`, `data/equity_curve.csv` y `data/notifications.jsonl`._