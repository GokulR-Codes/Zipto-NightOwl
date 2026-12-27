# Zippto Night Owl

Should Zippto keep overnight delivery and waive the ₹25 fee? The eight weeks after launch produced 29,343 night deliveries. Each contributed ₹48.71 before overnight store costs and lost ₹21.52 after them. Free delivery increased frequency by 14.85% and reduced variable contribution by ₹12.48 per assigned customer.

**Recommendation.** End the blanket waiver. Test paid delivery for four weeks in Bengaluru, then continue only if contribution remains positive after refunds and actual costs. Hold Mumbai. Confirm which costs can be avoided before pausing Gurugram and Hyderabad. The pilot estimate assumes the paid control group represents future demand.

## Where to start

| File | Purpose |
| --- | --- |
| [Answers](../Answers.pdf) | All 12 official questions, charts, worked answers and SQLite queries. Select a row on page 1 to jump to its calculation. |
| [Dashboard export](../Dashboard.pdf) | Five native Power BI pages at the default launch window. |
| [Bonus analysis](../bonus/Bonus%20Analysis.pdf) | Daytime comparison, four-week demand forecast and chat examples. [Weekly forecast](../bonus/Forecast.csv) |
| [Ask the Data](../bonus/Ask%20the%20Data.html#ask-data) | Download the HTML and open it locally in a modern browser. Choose **Ask the data** for the offline chat. No server or API key is needed. |
| [Power BI report](Project/Night%20Owl.pbix) | Canonical interactive report, with data loaded. The [PBIP](Project/Night%20Owl.pbip) is its editable build source. |
| [Decision guide](Night%20Owl%20-%20Decision%20Guide.pdf) | CFO decision, five-page walkthrough, data audit, unit economics, experiment and SQL appendix. |
| [One-page CFO memo](Night%20Owl%20-%20CFO%20Memo.pdf) | Standalone copy of the first page of the guide. |

The top level contains the two presentation PDFs, `bonus/` and `supporting/`. This README lives in `supporting/` with the editable project, source scripts, report documents and screenshots. In a repository checkout, `validation/` also contains release evidence. The local ZIP excludes internal audit notes, raw files, the recovery copy and Power BI caches.

## Questions and definitions

The [original questions](analysis/questions.md) cover cleaned deliveries, city net GMV, night share, gross AOV, on-time performance, contribution per order, the worst-performing city, customer repeat, refund rate, duplicate removal, UTC timestamps and frequency lift. The [answer table](analysis/answer_table.md) pairs each result with SQL. See [analysis.sql](analysis/analysis.sql) for the required setup.

- The full observation window is 3 August through 22 November 2026 IST. W09–W16 start on 28 September. Night is 00:00 inclusive to 04:00 exclusive.
- Shift Z-stamped timestamps by 330 minutes, normalize city names against stores, and deduplicate on normalized order records. Exclude tests and cancellations. Match negative refund rows to their purchase by removing the final `-R`. The purchase determines time and city.
- Gross AOV divides gross GMV by deliveries. Net GMV deducts refunds. Refunded share divides refunded GMV by gross GMV. On-time uses each order’s promise. At a common 10-minute cutoff only 28.35% of night deliveries qualify.
- Contribution equals 22% of gross GMV after discounts plus fees, less hourly rider costs, ₹7 packaging and ₹2,300 for every enabled store-night. The cost sheet does not specify a refund deduction in this formula. The report separately models 22% and full deductions.
- Repeat counts distinct buyers with two or more orders divided by all buyers under the selected filters. Experiment frequency retains every assigned user, including non-buyers. See the [experiment methods](analysis/experiment_readout.md) for confidence intervals, Holm tests, covariate adjustment and the weekly decline in lift.

## Using the report

Open `Project/Night Owl.pbix` in Power BI Desktop. Use Fit to page if the editing panes narrow the canvas. The tabs cover Decision, Service, Economics, Experiment and Paid pilot. The City, Hour band, Week and Experiment group slicers are page-specific. Clear Week to include the full history. The experiment begins in W09. Earlier assignment views describe historical activity.

Choose a city bar to filter other visuals. Use the hierarchy arrows on the city charts to move through store, hour and date. Experiment skips store because assignment totals exist by city. On Economics, compare the three refund assumptions. Paid pilot uses control users for the reference even if the historical view is filtered to another group. Vary paid demand and refund deduction to see projected contribution and sampling uncertainty.

![Decision page with city rankings and overnight contribution](screenshots/report-1.png)

## Model and assumptions

Power Query decodes 11 embedded tables. The four shared dimensions are date, store, hour and assignment. FactOrders aggregates delivered orders at date × store × hour × arm. FactCustomerFrequency retains a pseudonymous buyer key for repeat. FactStoreNights covers 896 enabled dates and stores, including any idle capacity. FactAssignments supplies city and arm counts. Demand, Curve and Refund provide scenarios. See the [DAX definitions](analysis/measures.md).

A one-hour view receives a quarter of the nightly bill. A selected arm receives its share of the city roster. The experiment also shows an alternative allocation by orders per store-night. Both allocate ₹2,060,800 in total. The principal experiment outcome excludes shared fixed costs. A paid rollout charges the whole selected footprint. Shared riders, the unrecorded randomization mechanism and a change in customer mix can affect a rollout.

The [bonus methods](analysis/bonus_analysis.md) use all 42,000 customers. The daytime gap was +0.002 orders per customer with a 95% interval from −0.069 to +0.073. The 14,152-order forecast assumes unchanged fees and store coverage. Eight observed weeks give limited evidence for future volatility. Chat is a local rules-based query interface. Specify the desired filters in the question. Some combinations are unsupported.

## Rebuild and validate

Viewing the PBIX, HTML or PDFs does not require raw data. For a rebuild, obtain the original Zippto Night Owl v1.1 bundle from the challenge organizer. Extract the untouched files into `supporting/data/` or keep the original folder named `1797833337810-zippto_night_owl_v1.1` next to the repository. The scripts also accept `--data-dir`. The six inputs are orders.csv, customers.csv, stores.csv, experiment_assignment.csv, cost_rider_by_hour.csv and cost_sheet.json. The supplied riders.csv is a reference dimension. Costs use the hourly table.

Use Python 3.10 or later, PowerShell 7, Node.js 18 or later and Power BI Desktop with project support. The PDF scripts use Segoe UI, Georgia and Consolas from Windows. Run from this directory with the editable project closed.

```powershell
python -m pip install -r requirements.txt
python -X utf8 build/prepare.py
python -X utf8 analysis/experiment_readout.py | Set-Content -Encoding utf8NoBOM analysis/experiment_readout.md
python -X utf8 analysis/bonus_analysis.py
python -X utf8 build/report.py
python -X utf8 build/verify_report.py
python -X utf8 dashboard/build_dashboard.py
python -X utf8 build/publications.py
```

Open the PBIP, use Home > Refresh, check all pages, then save as a Power BI file at `Project/Night Owl.pbix`. Desktop refresh reads the embedded snapshot. When source data changes, regenerate the snapshot and PBIP first. Restore W09–W16, all cities, bands and groups, 100% demand and the cost sheet. Export to PDF as `../Dashboard.pdf`. With Poppler on PATH, run the final checks and regenerate the other deliverables.

```powershell
pdftoppm -scale-to 1450 -png ../Dashboard.pdf screenshots/report
python -X utf8 build/independent.py
python -X utf8 build/answers.py
python -X utf8 build/guide.py
python -X utf8 build/package.py
```

The independent check reconstructs deliveries from CSVs in pandas, compares each SQL answer with the offline dashboard and checks values in the native PDF. The model test verifies embedded data, relationships, projections and report bindings. The package test checks visible rows, query text, navigation links, the saved PBIX and each ZIP entry. Expected totals are specific to the v1.1 release.

## Author and publication

M7 is reserved for the author. Save the author’s text as `analysis/m7_judgment.md` and rerun the guide and package steps to include it. These two steps use the shipped model and work without the original CSVs. The challenge requires a public repository created after the brief unlocks, a public report link and a live supported dashboard link. Confirm the release window and permission to share embedded order-level data before publication. Use the public decision guide for the report and publish the PBIX to an authorized Power BI workspace. Test both links with judge permissions before submitting. The local HTML is a bonus companion.
