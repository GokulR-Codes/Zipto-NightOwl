# Zippto Night Owl bonus analysis

## Do night users order more during the day?

Night adopters averaged **3.439 daytime orders per customer** over the eight weeks since launch, compared with **3.437** for customers with no night orders. The descriptive gap was +0.055 before launch and +0.002 after launch. Adoption is defined from post-launch ordering, so the cohort comparison measures association.

| Customer cohort | Customers | Pre-launch day orders per user | Launch-period day orders per user | Launch-period day orders | Ordered during the day since launch |
| --- | ---: | ---: | ---: | ---: | ---: |
| At least one night order since launch | 8,968 | 3.454 | 3.439 | 30,842 | 86.31% |
| No night orders since launch | 33,032 | 3.399 | 3.437 | 113,541 | 86.62% |

- **Post-launch cohort gap.** +0.002 orders per user (95% CI -0.069 to +0.073). The gap changed by -0.053 orders per user (95% CI -0.114 to +0.008) between the two periods. The change compares each customer's post-launch and pre-launch daytime counts.
- **Randomized fee offer and daytime ordering.** Free delivery minus control was +0.033 orders per user (95% CI -0.026 to +0.091) for daytime orders. This is an assignment-based check for a daytime effect of the night promotion.
- **Scope.** The comparison uses the full customer roster, including customers with zero daytime orders. Pre-launch covers 3 August to 27 September 2026, and launch covers 28 September to 22 November 2026. Day runs from 04:00 through the end of the IST day. Intervals use customer-level differences in means.

## Four-week night demand forecast

The selected model forecasts **14,152 delivered night orders** for 23 November to 20 December 2026 IST. This is a forecast as of the dataset cutoff on 22 November, assuming the observed service footprint and pricing mix continue.

| Forecast week (IST) | Total orders | Planning range | Bengaluru | Gurugram | Hyderabad | Mumbai |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 23 Nov–29 Nov | 3,538 | 3,439–3,637 | 1,200 | 636 | 607 | 1,095 |
| 30 Nov–6 Dec | 3,538 | 3,439–3,637 | 1,200 | 636 | 607 | 1,095 |
| 7 Dec–13 Dec | 3,538 | 3,439–3,637 | 1,200 | 636 | 607 | 1,095 |
| 14 Dec–20 Dec | 3,538 | 3,439–3,637 | 1,200 | 636 | 607 | 1,095 |

**Observed weekly orders.** 28 Sep 3,946, 5 Oct 3,766, 12 Oct 3,791, 19 Oct 3,560, 26 Oct 3,538, 2 Nov 3,637, 9 Nov 3,567, 16 Nov 3,538.

**Model selection.** Last observed week had the lowest mean absolute error. Rolling backtests trained on at least four completed weeks and compared 10 overlapping origin–horizon predictions from one to four weeks ahead.

| Forecast method | Mean absolute error (orders) | WAPE |
| --- | ---: | ---: |
| Last observed week | 45.4 | 1.27% |
| Trailing four-week mean | 122.8 | 3.44% |
| Damped four-week trend | 134.6 | 3.77% |

The planning range adds and subtracts 99 orders, the rounded-up largest absolute backtest error for the selected model. Eight observed weeks provide limited information about future volatility. The city estimates allocate each week's forecast using the last four weeks’ city shares. Changes in delivery fees, hours or the store footprint warrant a new forecast.

## Ask the Data

Open [the dashboard](../../bonus/Ask%20the%20Data.html#ask-data) and use **Ask the data**. It answers questions about orders, GMV, AOV, margin, repeat, on-time delivery, refunds, cleanup counts, experimental lift, daytime ordering and this forecast. Questions and follow-ups can specify a city, hour band, week or experiment group. It runs locally on the analyzed data.

## Reproduce

Run `python bonus_analysis.py` from the analysis folder. The cohort and forecast queries reuse the cleaned SQLite data from [analysis.sql](analysis.sql). From supporting, run `python dashboard/build_dashboard.py` to refresh the dashboard and chat data.
