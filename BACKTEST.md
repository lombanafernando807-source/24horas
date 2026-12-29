# Análisis Cuantitativo y Optimización de las 5 Estrategias — 24horas

- **Costos realistas incluidos:** `0.10%` comisión + `0.03%` slippage por lado (**`0.26%` ida y vuelta**)
- **Fuente:** Velas cerradas reales de Kraken (`1h` ≈ 30 días, `4h` ≈ 120 días, `1d` ≈ 2 años / 473–720 velas según par)
- **Sesgo *look-ahead*:** Ninguno (fractales de Bill Williams confirmados 2 velas después; Donchian excluye vela actual)

## 1. Diagnóstico del Problema (por qué perdió el trade `T00001` en `BNB`)

En la Ejecución #4, `BNB` (`E3 SHORT`) abrió con un stop de solo **`0.70%`** (`$457.86` → `$461.07`, riesgo `$1.75`). Al cerrarse por stop loss, las comisiones + slippage ida y vuelta (`$0.50` + `$0.07`) convirtieron una pérdida de **`-1.00R`** en **`-1.33R`** (`-$2.08`). En el backtest base de `1h`, los costos se comieron el edge bruto de las estrategias intradía.

## 2. Dos Mejoras Estructurales Validadas (manteniendo las 5 estrategias exactas)

1. **Mover el Stop Loss a Breakeven + buffer de costos (`+0.26%`) tras la toma parcial (`+1.5R` / `+2.0R`)**: protege ganancias ya alcanzadas y cubre comisiones ida y vuelta.
2. **Filtro de stop mínimo (`1.5%` en `1h` / `1.0%` en `4h` y `1d`)**: descarta señales con micro-stops donde `0.26%` de costos ida y vuelta devora más del `18%` de `1R`.

## 3. Comparativa Multi-Temporalidad: Baseline vs Mejorado (`BE + minStop`)

### A. Portafolio Uniforme — `1h` (~30 días)
| Estrategia | Base Ret. / DD / PF | Con `BE + minStop 1.5%` Ret. / DD / PF |
| :--- | :---: | :---: |
| **E1 — Tendencia Lenta** | `-0.84%` / `2.05%` / `0.86` | **`+0.39%`** / `1.15%` / **`1.25`** (WR `50.0%`, Sh `+1.17`) |
| **E2 — Ruptura tras Compresión** | `-0.86%` / `1.74%` / `0.62` | `-0.48%` / `1.32%` / `0.76` |
| **E3 — Momentum con Retroceso** | `-0.90%` / `2.46%` / `0.87` | **`+0.08%`** / `1.56%` / **`1.11`** (Sh `+0.23`) |
| **E4 — Ruptura Defensiva (0.25%)** | `-0.54%` / `0.57%` / `0.20` | `-0.33%` / `0.36%` / `0.29` |
| **E5 — Reversión a la Media** | `-2.30%` / `2.34%` / `0.34` | `-0.84%` / `0.84%` / `0.37` |

### B. Portafolio Uniforme — `4h` (~120 días)
| Estrategia | Base Ret. / DD / PF | Con `BE + minStop 1.0%` Ret. / DD / PF |
| :--- | :---: | :---: |
| **E1 — Tendencia Lenta** | `-1.69%` / `2.52%` / `0.75` | `-1.51%` / `2.59%` / `0.76` |
| **E2 — Ruptura tras Compresión** | `-0.92%` / `1.10%` / `0.62` | `-0.91%` / `1.09%` / `0.62` |
| **E3 — Momentum con Retroceso** | `-1.21%` / `2.60%` / `0.85` | `-0.86%` / `2.48%` / `0.87` |
| **E4 — Ruptura Defensiva (0.25%)** | **`+0.08%`** / **`0.22%`** / **`1.30`** | **`+0.08%`** / **`0.22%`** / **`1.21`** |
| **E5 — Reversión a la Media** | `-0.72%` / `1.07%` / `0.91` | `-0.17%` / `0.79%` / `1.05` |

### C. Portafolio Uniforme — `1d` (~2 años / 473–720 velas)
| Estrategia | Base Ret. / DD / PF | Con `BE + minStop 1.0%` Ret. / DD / PF | Walk-Forward H1 / H2 (PF) |
| :--- | :---: | :---: | :---: |
| **E1 — Tendencia Lenta** | `+2.96%` / `1.42%` / `2.60` | **`+3.24%`** / `1.27%` / **`2.15`** (Sh **`+1.45`**) | `2.53` / `1.27` |
| **E2 — Ruptura tras Compresión** | `-0.40%` / `0.75%` / `2.11` | `-0.37%` / `0.72%` / `2.14` | `0.70` / `5.65` |
| **E3 — Momentum con Retroceso** | `+9.45%` / `7.48%` / `2.75` | **`+9.63%`** / `7.54%` / **`2.40`** (Sh `+1.06`) | `4.56` / `0.72` |
| **E4 — Ruptura Defensiva (0.25%)** | `+0.41%` / `0.49%` / `3.75` | **`+0.41%`** / **`0.49%`** / **`3.19`** (Sh `+0.86`) | `4.39` / `1.21` |
| **E5 — Reversión a la Media** | `-1.41%` / `1.50%` / `0.56` | `-1.41%` / `1.50%` / `0.56` | `0.73` / `0.54` |

## 4. Comparativa de Carteras Mixtas (con `BE + minStop`)

| Cartera | `1h` (30d) | `4h` (120d) | `1d` (2 años) |
| :--- | :---: | :---: | :---: |
| ⭐ **`DEFENSIVE_MIX` (`E4×5 + E3 BNB`)** | **`-0.06%`** (DD **`0.55%`**, PF `0.96`) | **`+0.02%`** (DD **`0.83%`**, PF **`1.07`**) | **`+0.58%`** (DD **`0.85%`**, PF **`1.76`**, Sh `+0.79`) |
| `GOLD_E1_MIX` (`E1` oro + `E4` BTC/ETH/ZEC + `E3` BNB) | `-0.13%` (DD `0.80%`, PF `0.89`) | `-0.48%` (DD `1.85%`, PF `0.89`) | `+1.26%` (DD `0.93%`, PF `2.63`, Sh `+1.11`) |
| `PURE_E1` (`E1×6`) | `+0.39%` (DD `1.15%`, PF `1.25`) | `-1.51%` (DD `2.59%`, PF `0.76`) | `+3.24%` (DD `1.27%`, PF `2.15`, Sh `+1.45`) |

## 5. Conclusión Operativa

- **`DEFENSIVE_MIX` + `BE (+0.26%)` + `minStop 1.5%`** se mantiene activa porque es la **única cartera con `DD ≤ 0.85%` en las tres temporalidades** y positiva tanto en `4h` (4 meses) como en `1d` (2 años).
- Las 5 estrategias mantienen sus reglas e indicadores exactos; únicamente se añaden las dos protecciones de gestión de riesgo (`BE` tras parcial y filtro de stop mínimo).
- **`E1` (Tendencia lenta)** se destaca como la mejor estrategia pura a largo plazo (`1d`: positiva en los 6 activos, PF > 1 en ambas mitades del walk-forward). **`E5` (Reversión a la media)** sigue siendo la más débil por comisiones y exposición contra tendencia.
