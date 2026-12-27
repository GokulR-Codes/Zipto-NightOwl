# Zippto Night Owl

Analysis of Zippto's overnight delivery launch (00:00–04:00 IST) across Bengaluru, Gurugram, Hyderabad, and Mumbai over 16 weeks (3 August – 22 November 2026 IST; launch weeks W09–W16 from 28 September 2026 IST).

**Decision:** End the blanket free-delivery waiver. Run a **conditional four-week paid pilot (₹25 fee) in Bengaluru**, **Hold Mumbai**, and **Pause Gurugram and Hyderabad** pending confirmation of which overnight store costs are avoidable. Continue Bengaluru only if four-week contribution stays positive after all refunds and actual store costs.

## Executive Summary

- **Overnight volume & retention:** Night generated **29,343** delivered orders (**16.89%** of 173,726 launch orders) with an **85.72%** repeat rate (7,687 of 8,968 customers) and **80.31%** on-time delivery against the 15-minute promise (**28.35%** at a 10-minute cutoff).
- **Unit economics:** Over eight weeks, Night lost **₹631,513.43** total (**−₹21.52/order** = ₹48.71 variable CM − ₹70.23 store cost across 896 enabled store-nights × ₹2,300 = ₹2,060,800). Day earned **₹14,030,313.76** (**₹97.17/order**). Under 22% refund reversal, CM/order shifts to **−₹24.36** Night and **₹94.88** Day; full refund write-off puts Night at **−₹34.44**.
- **Free-delivery experiment:** Free delivery lifted night orders per assigned user by **+14.85%** (95% CI +10.09% to +19.83%, Holm *p* = 4.93e-10) but cut variable contribution by **−₹12.48 per assigned user** (95% CI −₹14.16 to −₹10.80, Holm *p* = 1.65e-47). Weekly lift decayed from **+36.57%** (W09) to **−0.03%** (W16), Wald χ²(7) = 67.26 (*p* = 5.27e-12).
- **Paid-only four-week outlook (100% paid demand, 0% refund deduction):** Bengaluru **+₹37,715** (87.2% break-even), Mumbai **−₹3,043** (101.2%), Hyderabad **−₹105,436** (169.3%), Gurugram **−₹113,251** (178.5%). At 22% refund reversal, Bengaluru is **+₹23,320** at 100% demand and **−₹4,772** at 90% demand.

![Decision page of the Night Owl Power BI dashboard](supporting/screenshots/report-1.png)

## Verified Answers (M3)

| # | Question | Verified Answer |
| --- | --- | --- |
| Q1 | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| Q2 | Net GMV and city rank since launch | 1. Bengaluru **₹32,123,771.74** · 2. Mumbai **₹29,164,027.49** · 3. Gurugram **₹17,017,372.66** · 4. Hyderabad **₹16,815,852.52** |
| Q3 | Night share of delivered orders since launch | **16.89%** (29,343 of 173,726) |
| Q4 | Average gross order value (GMV) since launch | Night **₹475.08** · Day **₹575.30** |
| Q5 | On-time % (vs promised minutes) since launch | Night **80.31%** (23,566 / 29,343) · Day **66.58%** (96,136 / 144,383) |
| Q6 | Contribution margin per order since launch | Night **−₹21.52** · Day **₹97.17** |
| Q7 | City with most negative night CM per order | **Hyderabad** (**−₹52.14**) |
| Q8 | Night repeat rate (2+ orders) since launch | **85.72%** (7,687 / 8,968) |
| Q9 | Refund rate (refunded GMV / gross GMV) | Night **2.72%** · Day **1.81%** |
| Q10 | Duplicate order rows removed | **3,702** |
| Q11 | Raw rows stamped in UTC | **102,224** |
| Q12 | Night orders/assigned user & % lift | Free delivery **0.746706** (15,754 / 21,098) · Control **0.650129** (13,589 / 20,902) · Lift **+14.85%** |

## Data Quality Reconciliation (M1)

| Stage | Rows Removed | Rows Remaining |
| --- | ---: | ---: |
| Raw rows | — | 340,249 |
| Remove duplicate records after normalization | 3,702 | 336,547 |
| Exclude canonical test rows | 900 | 335,647 |
| Exclude non-test cancellations | 8,661 | 326,986 |
| Link `-R` refund rows to original orders | 10,005 | **316,981** |

- **UTC → IST shift:** 102,224 `legacy_pos` rows shifted +330 minutes; without this fix, night share drops from 16.89% to 13.73%.
- **City normalization:** 102,359 non-canonical raw variants mapped to the four store cities with **0 mismatches**.
- **Refund attribution:** All 10,005 refund rows (66 full, 9,939 partial, 0 orphans) sit +6 hours after purchase; joining on `order_id` keeps night refund share at **2.72%** (vs 3.71% on refund clock).

## Unit Economics by City & Band (M2)

Since launch (W09–W16); all per-order values use the literal cost sheet: `22% × (GMV − discount) + delivery fee − hourly rider − ₹7 packaging − ₹2,300/store-night` (night only; 0 idle enabled store-nights).

| City | Band | Orders | Var. CM / Order | Store Cost / Order | CM / Order | Total CM |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Bengaluru | Night | 10,070 | ₹49.39 | ₹51.16 | **−₹1.77** | −₹17,815.72 |
| Mumbai | Night | 8,973 | ₹48.01 | ₹57.42 | **−₹9.41** | −₹84,421.58 |
| Gurugram | Night | 5,239 | ₹47.68 | ₹98.34 | **−₹50.65** | −₹265,379.95 |
| Hyderabad | Night | 5,061 | ₹49.65 | ₹101.80 | **−₹52.14** | −₹263,896.17 |
| **All Cities** | **Night** | **29,343** | **₹48.71** | **₹70.23** | **−₹21.52** | **−₹631,513.43** |
| **All Cities** | **Day** | **144,383** | **₹97.17** | **₹0.00** | **₹97.17** | **₹14,030,313.76** |

- **Break-even density (orders/store-night at 0% / 22% / 100% refund leakage):** Paid control **37.1 / 38.9 / 46.9** · Free delivery **61.7 / 66.8 / 94.3**.
- **Top stores:** `SBEN01` was already profitable under blended pricing (**+₹636.62**, +₹0.25/order); `SMUM02` clears its 8-week bill on paid-scaled volume (**+₹1,748.71**).

## Experiment Readout (M4)

- **Randomization:** 42,000 assigned users (21,098 free delivery vs 20,902 control; SRM χ² = 0.915, *p* = 0.339; city mix χ²(3) = 2.406, *p* = 0.492). Minor pre-launch participation imbalance in Bengaluru (86.93% vs 85.00%, *p* = 0.000838); baseline-adjusted Bengaluru frequency lift remains **+10.53%** (95% CI +0.0195 to +0.1208).
- **Headline outcomes (free delivery − control, Holm-adjusted):**
  - Conversion: **+0.35 pp** (21.53% vs 21.18%, 95% CI −0.43 to +1.14 pp, *p* = 0.755)
  - Orders / assigned user: **+0.0966** (0.7467 vs 0.6501, 95% CI +0.0670 to +0.1262, *p* = 4.93e-10; **+14.85%**)
  - Gross AOV: **+₹0.99** (₹475.54 vs ₹474.54, 95% CI −₹4.21 to +₹6.19, *p* = 0.755)
  - Variable CM / assigned user: **−₹12.48** (₹27.82 vs ₹40.30, 95% CI −₹14.16 to −₹10.80, *p* = 1.65e-47)
- **Novelty decay:** Weekly lift fell from **+36.57%** (28 Sep) to **−0.03%** (16 Nov); omnibus Wald χ²(7) = 67.26 (*p* = 5.27e-12).

## Bonus Analyses (B1–B3)

- **Daytime ordering (B1):** Night adopters averaged **3.439** post-launch daytime orders vs **3.437** for non-night buyers (+0.002 gap, 95% CI −0.069 to +0.073; fee-offer daytime gap +0.033, 95% CI −0.026 to +0.091).
- **4-week night demand forecast (B2):** **14,152** orders for 23 Nov – 20 Dec 2026 IST (3,538/week; planning range 3,439–3,637; city split: Bengaluru 1,200, Mumbai 1,095, Gurugram 636, Hyderabad 607/week). Selected last-observed-week model via rolling backtest (MAE 45.4, WAPE 1.27% vs 122.8 / 3.44% trailing mean and 134.6 / 3.77% damped trend).
- **Ask the Data (B3):** Offline rules-based chat inside `bonus/Ask the Data.html` covering KPIs, filters, Q1–Q12, cohort results, forecast, and pilot scenarios.

## AI Judgment & Author Work (M7)

I led the analytical framing, cost-sheet definitions, verification checks, defect triage, and final recommendation, using AI to accelerate SQL, Python, Power BI, and document drafting. Every metric was independently reconstructed from raw CSVs in pandas (matching SQLite on all 12 questions and all 26 dashboard checks, with unrounded pilot math within ₹0.000001), live Power BI interactions and PDF exports were verified directly, and review findings were challenged rather than accepted blindly.

**One place AI was wrong:** An earlier AI-assisted pass recommended rolling out **Mumbai** alongside Bengaluru. Checking full-footprint paid economics showed Mumbai must cover ₹257,600 over four weeks (4 stores × 28 nights × ₹2,300) and projects **−₹3,043** even at 100% paid demand with zero refund leakage (95% CI −₹18,450 to +₹12,364; **101.2%** break-even) and **−₹15,265** at 22% refund reversal. I overrode that recommendation, moved Mumbai to **Hold**, and limited the rollout to a conditional Bengaluru pilot. Full note: [m7_judgment.md](supporting/analysis/m7_judgment.md) (also included in the Decision Guide PDF).

## Deliverables

| File | Description |
| --- | --- |
| [Answers.pdf](Answers.pdf) | All 12 business questions, charts, worked answers, and SQL queries |
| [Dashboard.pdf](Dashboard.pdf) | 5-page Power BI export (Decision, Service, Economics, Experiment, Paid pilot) |
| [Night Owl - CFO Memo.pdf](supporting/Night%20Owl%20-%20CFO%20Memo.pdf) | One-page CFO decision memo (decision, 3 evidence points, risks, continuation rule) |
| [Night Owl - Decision Guide.pdf](supporting/Night%20Owl%20-%20Decision%20Guide.pdf) | Complete report: memo, dashboard walkthrough, M1–M4, M3 SQL appendix, and M7 |
| [Night Owl.pbix](supporting/Project/Night%20Owl.pbix) | Interactive Power BI report with 11 embedded tables, 88 measures, and 77 visuals |
| [Bonus Analysis.pdf](bonus/Bonus%20Analysis.pdf) | Daytime cohort check, 4-week forecast, and chat examples |
| [Forecast.csv](bonus/Forecast.csv) | Weekly city-level night demand forecast |
| [Ask the Data.html](bonus/Ask%20the%20Data.html) | Offline interactive dashboard and chat companion |
| [analysis.sql](supporting/analysis/analysis.sql) | SQLite cleaning pipeline and Q1–Q12 queries |
| [answer_table.md](supporting/analysis/answer_table.md) | Q1–Q12 answers, SQL queries, and audit counts |
| [experiment_readout.md](supporting/analysis/experiment_readout.md) | Randomization checks, treatment effects, novelty test, and 24 pilot scenarios |
| [bonus_analysis.md](supporting/analysis/bonus_analysis.md) | Daytime ordering and forecast methodology |
| [m7_judgment.md](supporting/analysis/m7_judgment.md) | M7 AI judgment, verification process, and correction |
| [measures.md](supporting/analysis/measures.md) | Power BI DAX measure definitions |
