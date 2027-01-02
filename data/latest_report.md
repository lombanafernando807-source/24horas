## 🕒 Reporte Horario Paper Trading — Ejecución #32
**Fecha/Hora (UTC):** `2027-01-02 03:18:24 UTC` | **Modo:** Simulación sin dinero real | **Perfil:** `DEFENSIVE_MIX (E4 en BTC/XAUt/PAXG/ETH/ZEC + E3 en BNB)`

### 💰 Resumen Financiero
- **Balance total (Equity):** `$997.84 USD` *(Capital inicial: `$1,000.00 USD`)*
- **Efectivo disponible / cerrado:** `$998.05 USD`
- **PnL Total:** `$-2.16 USD` (`-0.22%`)
- **PnL Realizado:** `$-1.42 USD` | **PnL No Realizado:** `$-0.21 USD`
- **Comisiones acumuladas (sim.):** `$0.95 USD`
- **Trades cerrados:** `4` (Ganadores: `1` / Perdedores: `3`)

### 📊 Precios Actuales y Estado Técnico
| Activo | Precio Actual | Cambio 1h | Estrategia | SuperTrend | %B | Ancho BB (pct) |
| :--- | ---: | ---: | :---: | :---: | ---: | ---: |
| **BTC** | $47,138.20 | +0.05% | `E4` | BAJISTA | 0.18 | p89 |
| **XAUt** | $3,539.40 | -0.26% | `E4` | BAJISTA | -0.16 | p26 |
| **PAXG** | $3,528.18 | -0.16% | `E4` | BAJISTA | -0.10 | p24 |
| **ETH** | $1,541.19 | -0.25% | `E4` | BAJISTA | 0.15 | p88 |
| **ZEC** | $954.51 | -3.89% | `E4` | BAJISTA | -0.11 | p60 |
| **BNB** | $447.89 | +0.00% | `E3` | BAJISTA | 0.12 | p89 |

### 🔄 Operaciones Simuladas en esta Hora
- **CLOSE LONG `ZEC`** (T00002, `E4`): qty `0.02606458` @ `$945.69` (nocional `$24.65`, fee `$0.0246`, PnL `$+2.13`, `+1.63R`) — *Cambio de dirección en SuperTrend.*

### 💼 Activos en Cartera (Posiciones Abiertas)
| Activo | ID | Estrategia | Lado | Cantidad | Entrada | Actual | Stop | Nocional | PnL No Real. | R | TP Parcial |
| :--- | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **BTC** | `T00005` | `E4` | **SHORT** | 0.001251 | $46,757.27 | $47,138.20 | $48,754.38 | $58.96 | $-0.48 | -0.19R | No |
| **ETH** | `T00006` | `E4` | **SHORT** | 0.038623 | $1,548.14 | $1,541.19 | $1,612.77 | $59.52 | $+0.27 | +0.11R | No |

### ⚠️ Avisos
- XAUt: señal E4 SHORT filtrada por stop muy estrecho (0.45% < 1.5%, evita desgaste por comisiones).
- PAXG: señal E4 SHORT filtrada por stop muy estrecho (0.51% < 1.5%, evita desgaste por comisiones).

---
_Registro histórico guardado en `data/trades.csv`, `data/trades.jsonl`, `data/equity_curve.csv` y `data/notifications.jsonl`._