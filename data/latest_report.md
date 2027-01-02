## 🕒 Reporte Horario Paper Trading — Ejecución #33
**Fecha/Hora (UTC):** `2027-01-02 09:31:49 UTC` | **Modo:** Simulación sin dinero real | **Perfil:** `DEFENSIVE_MIX (E4 en BTC/XAUt/PAXG/ETH/ZEC + E3 en BNB)`

### 💰 Resumen Financiero
- **Balance total (Equity):** `$998.75 USD` *(Capital inicial: `$1,000.00 USD`)*
- **Efectivo disponible / cerrado:** `$998.05 USD`
- **PnL Total:** `$-1.25 USD` (`-0.13%`)
- **PnL Realizado:** `$-1.42 USD` | **PnL No Realizado:** `$+0.70 USD`
- **Comisiones acumuladas (sim.):** `$0.95 USD`
- **Trades cerrados:** `4` (Ganadores: `1` / Perdedores: `3`)

### 📊 Precios Actuales y Estado Técnico
| Activo | Precio Actual | Cambio 1h | Estrategia | SuperTrend | %B | Ancho BB (pct) |
| :--- | ---: | ---: | :---: | :---: | ---: | ---: |
| **BTC** | $46,949.50 | +0.33% | `E4` | BAJISTA | 0.30 | p87 |
| **XAUt** | $3,542.00 | -0.01% | `E4` | BAJISTA | 0.25 | p47 |
| **PAXG** | $3,530.25 | -0.02% | `E4` | BAJISTA | 0.24 | p46 |
| **ETH** | $1,523.75 | +0.07% | `E4` | BAJISTA | 0.26 | p100 |
| **ZEC** | $900.59 | +1.04% | `E4` | BAJISTA | 0.16 | p100 |
| **BNB** | $446.68 | +0.19% | `E3` | BAJISTA | 0.27 | p93 |

### 🔄 Operaciones Simuladas en esta Hora
- **No hubo operaciones simuladas en esta hora.** Ningún activo cumplió simultáneamente las condiciones de entrada o salida de su estrategia asignada.

### 💼 Activos en Cartera (Posiciones Abiertas)
| Activo | ID | Estrategia | Lado | Cantidad | Entrada | Actual | Stop | Nocional | PnL No Real. | R | TP Parcial |
| :--- | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **BTC** | `T00005` | `E4` | **SHORT** | 0.001251 | $46,757.27 | $46,949.50 | $48,754.38 | $58.72 | $-0.24 | -0.10R | No |
| **ETH** | `T00006` | `E4` | **SHORT** | 0.038623 | $1,548.14 | $1,523.75 | $1,612.77 | $58.85 | $+0.94 | +0.38R | No |

### ⚠️ Avisos
- XAUt: señal E4 SHORT filtrada por stop muy estrecho (0.48% < 1.5%, evita desgaste por comisiones).
- PAXG: señal E4 SHORT filtrada por stop muy estrecho (0.58% < 1.5%, evita desgaste por comisiones).

---
_Registro histórico guardado en `data/trades.csv`, `data/trades.jsonl`, `data/equity_curve.csv` y `data/notifications.jsonl`._