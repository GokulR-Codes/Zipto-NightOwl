# AI judgment and working process

I led the analytical direction, cost rules, verification checks, and final recommendation across Zippto Night Owl. AI accelerated code, statistical scripts, and layout drafts, while I controlled every definition, audit, and business call.

## Where AI helped

- **SQL and cleaning.** Drafted the SQLite pipeline in analysis.sql reconciling 340,249 raw rows to 316,981 deliveries (3,702 duplicates removed, 102,224 UTC rows shifted +330 minutes, 102,359 city variants normalized, 900 test and 8,661 cancelled rows excluded, and 10,005 refunds linked by order_id).
- **Experiment and scenario code.** Accelerated scripts for randomization balance, Holm-adjusted tests, baseline-adjusted regressions, the weekly Wald novelty test (chi-squared = 67.26, p = 5.27e-12), and 24 pilot scenarios with customer-level covariance.
- **Dashboard and documents.** Scaffolded the Power BI semantic model, DAX measures, 5-page layout, ReportLab memo and guide generators, and the offline Ask the Data companion so every deliverable stayed reproducible.

## My work and how I verified it

- **Locked definitions and cost rules.** Enforced the IST night window (00:00–04:00), 28 September launch cutoff, literal cost sheet (₹2,300 across all 896 enabled store-nights), purchase-time refund attribution, and 0%, 22%, and 100% refund sensitivities.
- **Rebuilt everything independently in pandas.** Matched SQLite on all 12 questions and all 26 dashboard checks (exact counts, 2-decimal money/percentages, 6-decimal frequency, and unrounded pilot math within ₹0.000001).
- **Audited cleaning impact.** Verified UTC conversion shifts night share from 13.73% to 16.89%, purchase-time refund linking shifts night refund share from 3.71% to 2.72%, city mismatches equal 0, orphan refunds equal 0, idle store-nights equal 0, and fixed costs reconcile to ₹2,060,800 under both splits.
- **Tested live outputs.** Refreshed Power BI Desktop, verified cross-filtering, drill-down, and slicer resets (including Bengaluru at 58,749 orders and ₹32,123,771.74 net GMV), ran Node tests on Ask the Data for all 12 questions and rejected inputs, and inspected every exported PDF page.
- **Triaged review findings.** Fixed failing pilot intervals (D-02), an unwired refund slicer (D-06), clipped Mumbai/store rows (D-08), an 8-week projection bug (D-11), and chat misparsing of "since"/"has" as cities (F1), while rejecting false positives including a withdrawn 28/56 scaling objection (D-01) and a duplicate axis note.

## One place AI was wrong: Mumbai rollout

An earlier AI-assisted recommendation supported rolling out Mumbai alongside Bengaluru. Checking full-footprint **paid** economics showed Mumbai must cover its full four-week store bill (4 stores × 28 nights × ₹2,300 = ₹257,600) on paid-control demand alone:

| Mumbai 4-week paid scenario | Projected contribution | 95% confidence interval |
| --- | ---: | ---: |
| 100% demand, 0% refund | −₹3,043 | −₹18,450 to +₹12,364 |
| 100% demand, 22% refund | −₹15,265 | −₹30,076 to −₹454 |
| 90% demand, 0% refund | −₹28,499 | −₹42,365 to −₹14,632 |

Mumbai needs **101.2%** of paid-control demand just to break even before refunds; Bengaluru clears its bill at **87.2%** (+₹37,715 at 100% demand before refunds). I overrode the rollout call, moved Mumbai to **Hold**, and limited the recommendation to a conditional four-week Bengaluru pilot gated on positive post-refund contribution.

**Takeaway.** AI compressed implementation time, but judgment came from owning the framing, verifying denominators and fixed-cost scope independently, and overriding plausible conclusions when the numbers did not hold up.
