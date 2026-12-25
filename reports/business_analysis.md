# Zippto Night Owl — Comprehensive Business Analysis

**Period Analyzed:** 3 August – 22 November 2026 (16 weeks; Night Owl launched Week 9, 28 September 2026)  
**Scope:** 316,981 cleaned delivered orders (173,726 post-launch: 29,343 Night, 144,383 Day) across 4 cities, 28 dark stores (16 night-enabled), and 42,000 randomized users.

---

## 1. Demand Overview

![16-Week Order Volume](figures/07_weekly_orders_16w.png)

Since launch, Night Owl captured **16.89% of delivered orders** (29,343 of 173,726) and **14.26% of Net GMV** (₹1.36 Cr of ₹9.51 Cr). Night baskets are smaller (**₹475.08 AOV** vs ₹575.30 Day, −17.4%), while repeat engagement among night buyers is strong (**85.72%**, or 7,687 of 8,968 night buyers placing ≥2 orders).

On-time SLA appears higher at night (**80.31%** vs **66.58%** Day), but this reflects a more generous promise: **15 minutes at night vs 10 minutes during the day**. Actual mean delivery time is **3.4 minutes slower at night** (12.52 min vs 9.12 min). Refund rates are **1.50× higher at night** (2.72% vs 1.81% Day).

---

## 2. Unit Economics & Contribution Margin

![Night vs Day Unit Economics Bridge](figures/01_unit_economics_bridge.png)

| Metric (Since Launch, Wk 9–16) | Night (00:00–03:59 IST) | Day (06:00–23:59 IST) | Gap (Night − Day) |
|---|---:|---:|---:|
| Delivered Orders | 29,343 | 144,383 | — |
| Gross GMV | ₹1,39,40,154 | ₹8,30,63,651 | — |
| Refunded GMV (Refund Rate) | ₹3,78,998 (2.72%) | ₹15,03,783 (1.81%) | +0.91 pp |
| Average Order Value (GMV) | ₹475.08 | ₹575.30 | −₹100.22 |
| 22% Goods Margin / Order | ₹102.13 | ₹123.99 | −₹21.86 |
| Avg Delivery Fee / Order | ₹11.58 | ₹15.00 | −₹3.42 |
| **Net Revenue / Order** | **₹113.71** | **₹138.99** | **−₹25.28** |
| Rider Cost / Order | −₹58.00 | −₹34.81 | −₹23.19 |
| Packaging Cost / Order | −₹7.00 | −₹7.00 | ₹0.00 |
| **Variable CM (pre-store)** | **+₹48.71** | **+₹97.17** | **−₹48.46** |
| Night Store Cost / Order (896 store-nights) | −₹70.23 | ₹0.00 | −₹70.23 |
| **Contribution Margin / Order** | **−₹21.52** | **+₹97.17** | **−₹118.69** |
| **Total Contribution Margin (8 Weeks)** | **−₹6,31,513** | **+₹1,40,30,314** | — |

**Refund sensitivity check:** Under the exact `cost_sheet.json` formula, Night CM is **−₹21.52/order**. If Zippto also loses the 22% gross margin on refunded GMV, Night CM worsens to **−₹24.36/order** (Day: +₹94.88). If Zippto absorbs 100% of refunded GMV, Night CM worsens to **−₹34.44/order** (Day: +₹86.76).

**Hourly economics:** Every single night hour loses money consistently (**00:00:** −₹21.24, **01:00:** −₹21.84, **02:00:** −₹21.55, **03:00:** −₹21.68). Every daytime hour is strongly profitable (+₹89.63 at 22:00 to +₹99.32 at 12:00).

![Hourly Profitability](figures/03_hourly_profitability.png)

---

## 3. City Performance & Break-Even Analysis

![City Profitability and Break-Even](figures/02_city_profitability_breakeven.png)

| City | Night Orders | Orders / Store-Night | Variable CM / Order | Break-even Orders / Store-Night | Gap (%) | Actual CM / Order | Total Night CM (8 wks) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 10,070 | 44.96 | +₹49.39 | 46.57 | +3.6% | −₹1.77 | −₹17,816 |
| **Mumbai** | 8,973 | 40.06 | +₹48.01 | 47.91 | +19.6% | −₹9.41 | −₹84,422 |
| **Gurugram** | 5,239 | 23.39 | +₹47.68 | 48.23 | +106.2% | −₹50.65 | −₹2,65,380 |
| **Hyderabad** | 5,061 | 22.59 | +₹49.65 | 46.32 | +105.0% | −₹52.14 | −₹2,63,896 |
| **All Cities** | **29,343** | **32.75** | **+₹48.71** | **47.22** | **+44.2%** | **−₹21.52** | **−₹6,31,513** |

**Key structural insight:** Variable unit economics are **virtually identical across all 4 cities** (₹47.68–₹49.65/order before store fixed costs). The entire profitability gap is a **fixed-cost utilization problem**: ₹2,300/store-night requires ~47 orders/store-night. Bengaluru (45.0) and Mumbai (40.1) are nearly there; Hyderabad (22.6) and Gurugram (23.4) operate at half capacity and cause **83.8% (−₹5.29 L)** of total night losses.

---

## 4. Free-Delivery Experiment (ITT) & Novelty Effect

Randomization checks confirm clean execution across **42,000 users** (`free_delivery`: 21,098; `control`: 20,902): SRM `p = 0.339`, city mix `p = 0.493`, pre-launch orders `p = 0.826`, pre-launch GMV `p = 0.534`, pre-launch CM `p = 0.485`. Account tenure showed a minor statistically detectable difference (`253.6` vs `256.6` days, `p = 0.0088`, ~1.1% relative difference) driven by large sample power.

| Metric (ITT unless noted) | Free Delivery (₹0) | Control (₹25) | Lift / Diff | 95% CI | p-value | Sig? |
|---|---:|---:|---:|---|---:|:---:|
| Night conversion rate (%) | 21.53% | 21.18% | +1.67% | [−0.43, +1.14] pp | 0.377 | No |
| **Night orders / assigned user** | **0.7467** | **0.6501** | **+14.85%** | **[+0.067, +0.126]** | **1.66e−10** | **Yes** |
| Night orders / night buyer | 3.4685 | 3.0703 | +12.97% | [+0.328, +0.468] | 2.17e−29 | Yes |
| Night GMV / assigned user | ₹355.09 | ₹308.51 | +15.10% | [+32.1, +61.1] | 3.47e−10 | Yes |
| **Night CM / assigned user** | **−₹24.58** | **−₹5.41** | **−₹19.17 (4.55× larger loss)** | **[−20.5, −17.8]** | **4.88e−174** | **Yes** |
| Night AOV (order-level) | ₹475.54 | ₹474.54 | +0.21% | [−4.2, +6.2] | 0.707 | No |
| **Night CM / order (order-level)** | **−₹32.91** | **−₹8.31** | **−₹24.60 (3.96× larger loss)** | **[−25.6, −23.6]** | **9.31e−299** | **Yes** |
| Day orders / assigned user | 3.4539 | 3.4213 | +0.95% | [−0.026, +0.091] | 0.275 | No |
| **Total CM / user (Night + Day)** | **₹311.97** | **₹326.13** | **−4.34% (−₹14.16)** | **[−20.4, −7.9]** | **8.43e−06** | **Yes** |

![Experiment Novelty Decay](figures/04_experiment_novelty_decay.png)

**Novelty Effect (Launch Weeks 1–8):** Free delivery's volume lift collapsed monotonically from **+36.57% in Wk 1** (`p = 5.6e−17`) to **+12.05% in Wk 3**, **+7.47% in Wk 7** (`p = 0.062`, non-significant), and **−0.03% in Wk 8** (`p = 0.994` — completely vanished!). Meanwhile, CM loss stayed **−₹2.19 to −₹2.77/user every single week**.

![Experiment City CM](figures/05_experiment_city_cm.png)

**City-level experiment economics:** Under the ₹25 control fee, **Bengaluru (+₹7.03/user)** and **Mumbai (+₹2.80/user)** are *profit-positive* even across the full 8 weeks, while free delivery flips both negative (−₹9.36 and −₹15.96/user).

---

## 5. Bonus A — Daytime Spillover Analysis

We tested the Growth team's habit-creation thesis using both **randomized ITT** and **frequency-stratified Difference-in-Differences**:

| Analysis | Group A | Group B | Diff | p-value | Conclusion |
|---|---:|---:|---:|---:|---|
| Causal ITT: Post-launch day orders | 3.4539 (Free) | 3.4213 (Ctrl) | +0.0326 | 0.2752 | Not significant |
| Causal ITT DiD: Δ day orders (Post − Pre) | +0.0464 (Free) | +0.0072 (Ctrl) | +0.0392 | 0.1252 | Not significant |
| Observational Pre-launch baseline | 3.4539 (Adopter) | 3.3991 (Non) | +0.0548 | 0.1302 | No strong selection |
| Observational DiD: Δ day orders | −0.0148 (Adopter) | +0.0382 (Non) | −0.0530 | 0.0889 | Not significant |

No pre-launch frequency stratum (`0`, `1–2`, `3–5`, `6–10`, `11+` orders) showed statistically significant positive daytime spillover (`p ≥ 0.155` in every band). **Night delivery does not measurably drive daytime ordering habits.**

---

## 6. Bonus B — Four-Week Night Demand Forecast

Evaluated on a 14-day time-based holdout (Weeks 15–16, trained on Weeks 9–14):

| Model | MAE (ord/day) | RMSE (ord/day) | MAPE (%) | Selected |
|---|---:|---:|---:|:---:|
| **Ridge Regression (Trend + DoW)** | 23.23 | **26.59** | 4.54% | **Yes** |
| Holt-Winters (Add, s=7) | 23.60 | 26.70 | 4.61% | No |
| Seasonal Naive (7d lag) | 19.36 | 27.33 | 3.91% | No |

![4-Week Night Demand Forecast](figures/06_night_demand_forecast.png)

Refitting Ridge (Trend + Day-of-Week) on all 56 launch nights yields a modest downward trend under status-quo pricing:
- **Week 17 (23–29 Nov):** 3,436 orders (95% PI: 3,109–3,763)
- **Week 18 (30 Nov–6 Dec):** 3,384 orders (95% PI: 3,058–3,711)
- **Week 19 (7–13 Dec):** 3,333 orders (95% PI: 3,006–3,660)
- **Week 20 (14–20 Dec):** 3,282 orders (95% PI: 2,954–3,608)
- **Total 4-Week Forecast:** **13,435 orders** (conservative summed-daily 95% envelope: 12,127–14,742; independent-error approximation: ±247 orders, i.e. ~13,188–13,682)
