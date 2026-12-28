# Análisis Cuantitativo de las 5 Estrategias — 24horas Paper Trading

- **Fecha de análisis (UTC):** 2026-12-28 15:39 UTC
- **Capital inicial simulado:** $1,000.00 USD
- **Costos realistas incluidos:** 0.10% comisión + 0.03% slippage por lado (**0.26% ida y vuelta**)
- **Fuente:** Velas históricas cerradas de Kraken (sin sesgo *look-ahead*, ejecutando largos y cortos con tamaño de posición por riesgo)

## 1. Volatilidad Realizada y Contexto de Mercado (1h ≈ 30 días)

| Activo | Precio Inicio | Precio Actual | Buy & Hold 30d | Volatilidad Anualizada |
| :--- | ---: | ---: | ---: | ---: |
| **BTC** | $59,454.80 | $48,482.20 | -18.46% | 77.5% |
| **XAUt** | $3,643.40 | $3,569.80 | -2.02% | 24.5% |
| **PAXG** | $3,643.65 | $3,565.17 | -2.15% | 25.0% |
| **ETH** | $1,649.64 | $1,538.07 | -6.76% | 80.4% |
| **ZEC** | $721.81 | $785.66 | +8.85% | 145.2% |
| **BNB** | $551.86 | $457.31 | -17.13% | 69.4% |

## 2. Resultados en Temporalidad 1h (~30 días / 720 velas)

| Estrategia | Retorno % | PnL USD | Max DD % | Trades | Win Rate % | Profit Factor | Avg R | Comisiones USD |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **E4 — Ruptura Defensiva (Alta Volatilidad)** | -0.50% | $-5.02 | 0.56% | 25 | 20.0% | 0.22 | -0.51R | $0.95 |
| **E3 — Momentum con Retroceso** | -0.52% | $-5.24 | 2.36% | 98 | 33.7% | 0.97 | -0.17R | $8.04 |
| **E2 — Ruptura tras Compresión de Volatilidad** | -0.65% | $-6.54 | 1.72% | 74 | 23.0% | 0.75 | -0.21R | $5.93 |
| **E1 — Tendencia Lenta (Oro Tokenizado)** | -0.67% | $-6.67 | 1.95% | 86 | 39.5% | 0.90 | -0.15R | $6.78 |
| **E5 — Reversión a la Media (Rango)** | -2.25% | $-22.45 | 2.25% | 124 | 33.9% | 0.34 | -0.52R | $10.14 |
| ⭐ **DEFENSIVE_MIX (E4 en 5 activos + E3 en BNB)** | -0.28% | $-2.80 | 0.74% | 37 | 32.4% | 0.80 | -0.22R | $2.26 |
| PROFILE_MIX (E2 oro / E3 BTC,BNB / E4 ETH,ZEC) | -0.16% | $-1.64 | 1.48% | 63 | 25.4% | 1.05 | -0.26R | $4.77 |

### Matriz Activo × Estrategia (1h)

| Activo | E1 Tend. Lenta | E2 Squeeze | E3 Momentum | E4 Defensiva | E5 Reversión |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **BTC** | +1.51% (13t, DD 2.21%) | -0.17% (11t, DD 2.19%) | +0.41% (17t, DD 4.21%) | +0.04% (2t, DD 0.20%) | -2.66% (19t, DD 3.05%) |
| **XAUt** | -1.59% (14t, DD 2.42%) | -0.75% (11t, DD 0.95%) | -1.39% (17t, DD 2.02%) | -0.95% (6t, DD 1.12%) | -1.41% (20t, DD 1.41%) |
| **PAXG** | -1.54% (13t, DD 2.36%) | -0.71% (11t, DD 1.14%) | -0.98% (16t, DD 1.34%) | -0.82% (5t, DD 0.98%) | -1.66% (22t, DD 1.66%) |
| **ETH** | -4.34% (17t, DD 5.75%) | -1.24% (16t, DD 2.19%) | -1.03% (17t, DD 3.93%) | -0.51% (4t, DD 0.86%) | -2.25% (19t, DD 2.53%) |
| **ZEC** | +2.86% (13t, DD 2.44%) | -0.60% (10t, DD 2.79%) | -1.11% (14t, DD 4.01%) | -0.39% (3t, DD 0.50%) | -2.49% (21t, DD 2.94%) |
| **BNB** | -0.91% (16t, DD 3.26%) | -0.46% (15t, DD 2.14%) | +0.95% (17t, DD 2.35%) | -0.38% (5t, DD 1.02%) | -3.00% (23t, DD 3.08%) |

## 3. Validación Multi-Temporalidad en 4h (~120 días / 720 velas)

| Estrategia | Retorno % | PnL USD | Max DD % | Trades | Win Rate % | Profit Factor | Avg R | Comisiones USD |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **E4 — Ruptura Defensiva (Alta Volatilidad)** | +0.08% | $+0.79 | 0.22% | 25 | 44.0% | 1.31 | +0.10R | $0.41 |
| **E2 — Ruptura tras Compresión de Volatilidad** | -0.90% | $-9.03 | 1.09% | 78 | 34.6% | 0.62 | -0.07R | $5.25 |
| **E5 — Reversión a la Media (Rango)** | -1.00% | $-10.03 | 1.11% | 124 | 56.5% | 0.78 | -0.12R | $9.85 |
| **E3 — Momentum con Retroceso** | -1.26% | $-12.58 | 2.60% | 102 | 28.4% | 0.84 | -0.01R | $7.76 |
| **E1 — Tendencia Lenta (Oro Tokenizado)** | -1.82% | $-18.23 | 2.52% | 90 | 40.0% | 0.72 | -0.10R | $6.67 |
| ⭐ **DEFENSIVE_MIX (E4 en 5 activos + E3 en BNB)** | +0.02% | $+0.17 | 0.83% | 39 | 43.6% | 1.09 | +0.35R | $1.81 |
| PROFILE_MIX (E2 oro / E3 BTC,BNB / E4 ETH,ZEC) | -1.08% | $-10.76 | 1.71% | 69 | 30.4% | 0.68 | +0.05R | $4.96 |

### Matriz Activo × Estrategia (4h)

| Activo | E1 Tend. Lenta | E2 Squeeze | E3 Momentum | E4 Defensiva | E5 Reversión |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **BTC** | -2.41% (13t, DD 3.82%) | -1.47% (12t, DD 2.06%) | -3.51% (14t, DD 4.00%) | +0.77% (2t, DD 0.31%) | -0.82% (18t, DD 1.33%) |
| **XAUt** | -1.49% (17t, DD 3.30%) | -0.95% (15t, DD 1.25%) | -3.17% (20t, DD 3.73%) | -0.06% (6t, DD 0.43%) | -1.61% (24t, DD 1.85%) |
| **PAXG** | -2.00% (18t, DD 3.36%) | -1.30% (13t, DD 1.41%) | -3.40% (21t, DD 3.96%) | +0.09% (4t, DD 0.48%) | -1.98% (27t, DD 2.11%) |
| **ETH** | -2.53% (15t, DD 4.44%) | -0.83% (9t, DD 1.32%) | -0.11% (14t, DD 3.78%) | -0.37% (5t, DD 0.92%) | -0.91% (22t, DD 1.77%) |
| **ZEC** | -2.48% (14t, DD 5.76%) | +1.19% (15t, DD 1.10%) | +2.45% (15t, DD 5.92%) | -0.53% (4t, DD 0.78%) | -1.31% (11t, DD 2.49%) |
| **BNB** | -0.03% (13t, DD 3.31%) | -2.06% (14t, DD 2.81%) | +0.20% (18t, DD 4.06%) | +0.57% (4t, DD 0.42%) | +0.60% (22t, DD 0.89%) |

## 4. Conclusión y Estrategia Elegida para Paper Trading

1. **E4 (`defensive_breakout`)** es la **única estrategia pura rentable después de comisiones en 4 meses (4h: +0.08%, PF 1.31, Max DD 0.22%)** y mantiene el menor drawdown en 1h (0.56%). Su riesgo reducido al 0.25% y la exigencia de 2 cierres consecutivos fuera de BB(20, 2.5) filtran eficazmente el ruido.
2. **E3 (`momentum_pullback`)** lidera entre las estrategias activas en **1h (-0.52%, PF 0.97, bruta positiva +$2.80 antes de comisiones)** y logra retorno positivo en **BNB en ambas temporalidades (1h: +0.95%, 4h: +0.2%)**.
3. **E1 (`gold_slow_trend`)** logra buen desempeño puntual en 1h en BTC y ZEC, pero sufre sobre-operación y comisiones en oro tokenizado (XAUt/PAXG) en velas cortas donde el rango estrecho hace que 0.26% ida y vuelta represente gran parte del riesgo.
4. **E2 (`volatility_squeeze_breakout`)** reduce drawdowns respecto a E1/E3 pero queda por detrás de E4 en rentabilidad ajustada al riesgo.
5. **E5 (`mean_reversion`)** falla en 1h (-2.25%, PF 0.34) por exceso de comisiones ($10.14) y exposición contra tendencia en un mes bajista fuerte (BTC -18.5%, BNB -17.1%). En 4h sube su tasa de acierto a 56.5%, confirmando que requiere rangos más limpios o menor fricción.

### Asignación Activa (`DEFENSIVE_MIX`)

| Activo | Estrategia Asignada | Riesgo/Trade | Justificación |
| :--- | :--- | ---: | :--- |
| **BTC** | E4 — Ruptura Defensiva | 0.25% | Protege contra latigazos; positiva en 4h (+0.8%) y DD mínimo en 1h. |
| **XAUt** | E4 — Ruptura Defensiva | 0.25% | Evita el desgaste por comisiones en velas horarias estrechas del oro. |
| **PAXG** | E4 — Ruptura Defensiva | 0.25% | Mismo perfil oro tokenizado; positiva en 4h (+0.1%). |
| **ETH** | E4 — Ruptura Defensiva | 0.25% | #1 en 1h (-0.5%) y menor DD en 4h (-0.4%). |
| **ZEC** | E4 — Ruptura Defensiva | 0.25% | Volatilidad extrema (145% anual.); riesgo reducido 0.25% imprescindible. |
| **BNB** | E3 — Momentum con Retroceso | 1.00% | Positiva en **ambas** temporalidades (1h +0.95%, 4h +0.2%). |
