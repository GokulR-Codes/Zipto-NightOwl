# Zippto Night Owl experiment readout

Free delivery raised delivered night orders per assigned user by **14.85%** and reduced contribution before store costs by **₹12.48 per assigned user**. The frequency lift was strongest in the first two weeks and faded toward zero by week eight. The conversion and AOV intervals both include zero.

## Assignment and randomization checks

All 42,000 assigned users joined to the 42,000-row customer table. Each user had one assignment dated 28 September 2026. Free delivery had 21,098 users (50.23%) and control had 20,902. Against an assumed 50:50 allocation, the sample-ratio test was χ² = 0.915, p = 0.339. The dataset does not document the target allocation or assignment mechanism.

City mix gave χ²(3) = 2.406, p = 0.492. Bengaluru 34.39% vs 34.06%, Gurugram 17.67% vs 18.17%, Hyderabad 17.67% vs 17.85%, Mumbai 30.27% vs 29.92% (free delivery vs control).

| Baseline, 3 Aug–27 Sep IST | Free delivery | Control | Standardized difference | p |
| --- | ---: | ---: | ---: | ---: |
| Account age at assignment, days | 253.62 | 256.57 | -0.026 | 0.00884 |
| Users with a delivered order | 86.82% | 85.77% | +0.031 | 0.00173 |
| Delivered orders per user | 3.408 | 3.414 | -0.002 | 0.826 |
| Gross GMV per user | ₹1,961.78 | ₹1,972.91 | -0.006 | 0.534 |

### Within-city baseline balance

The two-sided p-values below are descriptive and unadjusted. Participation was the main baseline imbalance in Bengaluru.

| City | Baseline metric | Free delivery | Control | Std. difference | p |
| --- | --- | ---: | ---: | ---: | ---: |
| Bengaluru | Account age at assignment, days | 252.65 | 257.79 | -0.045 | 0.00761 |
| Bengaluru | Users with a delivered order | 86.93% | 85.00% | +0.056 | 0.000838 |
| Bengaluru | Delivered orders per user | 3.374 | 3.358 | +0.005 | 0.748 |
| Bengaluru | Gross GMV per user | ₹1,942.66 | ₹1,940.90 | +0.001 | 0.954 |
| Gurugram | Account age at assignment, days | 253.59 | 253.63 | -0.000 | 0.988 |
| Gurugram | Users with a delivered order | 86.70% | 86.02% | +0.020 | 0.39 |
| Gurugram | Delivered orders per user | 3.423 | 3.423 | +0.000 | 0.996 |
| Gurugram | Gross GMV per user | ₹1,985.98 | ₹1,978.25 | +0.004 | 0.856 |
| Hyderabad | Account age at assignment, days | 253.87 | 256.16 | -0.020 | 0.392 |
| Hyderabad | Users with a delivered order | 86.37% | 86.46% | -0.003 | 0.905 |
| Hyderabad | Delivered orders per user | 3.366 | 3.446 | -0.026 | 0.259 |
| Hyderabad | Gross GMV per user | ₹1,933.37 | ₹1,979.59 | -0.025 | 0.273 |
| Mumbai | Account age at assignment, days | 254.59 | 257.21 | -0.023 | 0.201 |
| Mumbai | Users with a delivered order | 87.02% | 86.07% | +0.028 | 0.119 |
| Mumbai | Delivered orders per user | 3.461 | 3.454 | +0.002 | 0.903 |
| Mumbai | Gross GMV per user | ₹1,985.95 | ₹2,002.12 | -0.009 | 0.623 |

### Within-city adjusted treatment effects

| City | Raw frequency lift | Adjusted frequency lift | Adjusted orders / user (95% CI) | Adjusted CM / user |
| --- | ---: | ---: | ---: | ---: |
| Bengaluru | +10.74% | +10.53% | +0.0701 (+0.0195 to +0.1208) | −₹12.98 |
| Gurugram | +21.88% | +21.87% | +0.1374 (+0.0664 to +0.2083) | −₹10.44 |
| Hyderabad | +10.47% | +10.60% | +0.0683 (−0.0008 to +0.1375) | −₹14.21 |
| Mumbai | +18.12% | +18.22% | +0.1184 (+0.0642 to +0.1726) | −₹12.25 |

Bengaluru’s +10.74% raw lift remains positive at +10.53% after adjustment (adjusted absolute difference 95% CI +0.0195 to +0.1208 orders per assigned user).

**Delivery fees on delivered night orders.** Free delivery recorded 100.00% at ₹0, mean fee ₹0.00. Control recorded 0.00% at ₹0, mean fee ₹25.00. Analysis follows the original assignment.

Pre-launch purchase participation and account age differed slightly between arms. The observed baseline differences were all small in standardized units. The sensitivity check below adjusts for them.

## Treatment effects

Outcomes use delivered orders placed from 00:00 through 03:59:59 IST from 28 September to 22 November. Conversion is the share of assigned users with at least one delivered night order. Frequency and margin per user include everyone assigned. AOV is gross GMV divided by orders within each arm.

| Outcome | Free delivery | Control | Difference (95% CI) | Holm p |
| --- | ---: | ---: | ---: | ---: |
| Conversion | 21.53% | 21.18% | +0.35 pp (−0.43 pp to +1.14 pp) | 0.755 |
| Orders per assigned user | 0.7467 | 0.6501 | +0.0966 (+0.0670 to +0.1262) | 4.93e-10 |
| AOV | ₹475.54 | ₹474.54 | +₹0.99 (−₹4.21 to +₹6.19) | 0.755 |
| Contribution before store cost per assigned user | ₹27.82 | ₹40.30 | −₹12.48 (−₹14.16 to −₹10.80) | 1.65e-47 |

Conversion counts were 4,542/21,098 vs 4,426/20,902. Free delivery produced 15,754 orders vs 13,589, a **+14.85%** relative frequency lift (95% CI +10.09% to +19.83%).

**Margin per order.** Before store costs, free delivery averaged ₹37.26 vs ₹61.99, a difference of −₹24.73 (95% CI −₹25.87 to −₹23.59, unadjusted p < 1e-300). Allocating the shared ₹2,060,800.00 occupied night store cost by orders on each store-night gives −₹32.91 per order for free delivery and −₹8.31 for control. The arm values describe observed shared capacity. Any idle-night cost remains in the full store-night ledger.

**Baseline-adjusted sensitivity.** Separate regressions by arm control for city, account age and pre-launch purchase participation, order count and GMV. Predictions are standardized to the full roster’s baseline averages. Effects were +0.35 pp on conversion (95% CI −0.43 pp to +1.14 pp), +0.0969 orders per user (95% CI +0.0673 to +0.1265), and −₹12.49 contribution per user (95% CI −₹14.17 to −₹10.81).

## Weekly novelty check

Weekly frequency uses all assigned users in each arm every week. The 95% intervals in this table are pointwise.

| Launch week starting IST | Free delivery | Control | Difference (95% CI) | Relative lift |
| --- | ---: | ---: | ---: | ---: |
| 28 Sep | 0.1084 | 0.0794 | +0.0290 (+0.0222 to +0.0358) | +36.57% |
| 5 Oct | 0.1003 | 0.0789 | +0.0214 (+0.0149 to +0.0280) | +27.19% |
| 12 Oct | 0.0954 | 0.0851 | +0.0103 (+0.0037 to +0.0169) | +12.05% |
| 19 Oct | 0.0904 | 0.0790 | +0.0114 (+0.0051 to +0.0177) | +14.42% |
| 26 Oct | 0.0883 | 0.0801 | +0.0082 (+0.0019 to +0.0145) | +10.19% |
| 2 Nov | 0.0917 | 0.0815 | +0.0102 (+0.0038 to +0.0166) | +12.51% |
| 9 Nov | 0.0880 | 0.0819 | +0.0061 (−0.0003 to +0.0125) | +7.47% |
| 16 Nov | 0.0842 | 0.0843 | 0.0000 (−0.0063 to +0.0063) | −0.03% |

The omnibus test of equal effects across weeks gave Wald χ²(7) = 67.26, p = 5.27e-12. The average effect in weeks 1–2 minus weeks 7–8 was +0.0222 orders per user per week (95% CI +0.0165 to +0.0279, p = 2.3e-14). Both tests account for the same customers contributing across weeks. The decline is consistent with a launch novelty effect. Other changes over time could produce the same pattern.

## Inference and limits

- Two-sided Wald tests use customer-level observations. AOV and contribution per order use the ratio of arm totals with delta-method standard errors clustered by customer. The four headline p-values use Holm correction. The baseline-adjusted intervals use HC2 standard errors.
- Contribution uses 22% of GMV after discounts plus delivery fees, less rider and packaging costs. The per-user effect measures the change in order economics for the observed, shared store schedule.
- The assignment roster supports user-level conversion. No session or offer-view data are available. AOV uses orders generated under each policy, so a change can reflect which customers ordered or which orders they placed.
- The two arms share stores and riders. The uncertainty estimates treat customer outcomes as independent across users. Shared capacity effects could change the impact of an all-user rollout.

## Four-week paid-pilot uncertainty and refund sensitivity

Paid control variable contribution per assigned user includes non-buyers. Project its mean to the whole city for four weeks, multiply by the demand factor and subtract all 112 store-nights per city. The 95% intervals propagate customer-level sampling error in variable contribution and refunds, allowing their covariance. Demand and fixed costs are held fixed.

| City | Paid demand | Refund deduction | Contribution | 95% half-width | 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bengaluru | 90% | 0% | +₹8,184 | ±₹14,849 | −₹6,665 to +₹23,032 |
| Bengaluru | 90% | 22% | −₹4,772 | ±₹14,275 | −₹19,046 to +₹9,503 |
| Bengaluru | 90% | 100% | −₹50,705 | ±₹14,961 | −₹65,666 to −₹35,744 |
| Bengaluru | 100% | 0% | +₹37,715 | ±₹16,499 | +₹21,217 to +₹54,214 |
| Bengaluru | 100% | 22% | +₹23,320 | ±₹15,861 | +₹7,460 to +₹39,181 |
| Bengaluru | 100% | 100% | −₹27,716 | ±₹16,623 | −₹44,340 to −₹11,093 |
| Gurugram | 90% | 0% | −₹127,686 | ±₹10,498 | −₹138,184 to −₹117,189 |
| Gurugram | 90% | 22% | −₹134,113 | ±₹10,033 | −₹144,146 to −₹124,080 |
| Gurugram | 90% | 100% | −₹156,899 | ±₹11,021 | −₹167,921 to −₹145,878 |
| Gurugram | 100% | 0% | −₹113,251 | ±₹11,664 | −₹124,915 to −₹101,587 |
| Gurugram | 100% | 22% | −₹120,392 | ±₹11,148 | −₹131,540 to −₹109,244 |
| Gurugram | 100% | 100% | −₹145,710 | ±₹12,246 | −₹157,956 to −₹133,464 |
| Hyderabad | 90% | 0% | −₹120,652 | ±₹10,828 | −₹131,480 to −₹109,824 |
| Hyderabad | 90% | 22% | −₹125,366 | ±₹10,549 | −₹135,915 to −₹114,817 |
| Hyderabad | 90% | 100% | −₹142,080 | ±₹10,715 | −₹152,795 to −₹131,366 |
| Hyderabad | 100% | 0% | −₹105,436 | ±₹12,032 | −₹117,467 to −₹93,404 |
| Hyderabad | 100% | 22% | −₹110,674 | ±₹11,721 | −₹122,395 to −₹98,952 |
| Hyderabad | 100% | 100% | −₹129,245 | ±₹11,905 | −₹141,150 to −₹117,340 |
| Mumbai | 90% | 0% | −₹28,499 | ±₹13,866 | −₹42,365 to −₹14,632 |
| Mumbai | 90% | 22% | −₹39,499 | ±₹13,330 | −₹52,829 to −₹26,169 |
| Mumbai | 90% | 100% | −₹78,499 | ±₹13,480 | −₹91,979 to −₹65,019 |
| Mumbai | 100% | 0% | −₹3,043 | ±₹15,407 | −₹18,450 to +₹12,364 |
| Mumbai | 100% | 22% | −₹15,265 | ±₹14,811 | −₹30,076 to −₹454 |
| Mumbai | 100% | 100% | −₹58,599 | ±₹14,978 | −₹73,576 to −₹43,621 |
