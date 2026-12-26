# Zippto Night Owl v1.1

**Decision.** End blanket free delivery. Run a conditional four-week ₹25 Bengaluru pilot with a refund-reconciled exit gate. Hold Mumbai. Pause Gurugram and Hyderabad once avoidable store charges are confirmed.

> Release status: The editable Power BI project contains the corrected model and visuals. Power BI Desktop must finish the native PBIX save and walkthrough export before the submission ZIP can be finalized. This checkout includes the analytical guide and CFO memo.

## Open the deliverables

- Open `Project/Night Owl.pbip` in Power BI Desktop. Refresh the embedded 16-week snapshot, then save the final PBIX.
- `Night Owl - Decision Guide.pdf` includes the CFO memo, data-quality audit, unit economics, experiment and SQL appendix. `Night Owl - CFO Memo.pdf` is the same first page as a standalone PDF.
- Open `dashboard/dashboard.html` in a browser for the companion dashboard. It runs locally without a backend or network connection.
- `analysis/answer_table.md` pairs the 12 verified answers with their SQL. `analysis/experiment_readout.md` includes the city randomization audit and paid-pilot confidence intervals. `analysis/measures.md` documents the Power BI calculations.

## Use the Power BI report

The Week slicer initially selects W09–W16. Clear it or choose W01–W08 to review the pre-launch baseline. City, Hour band, Week and Experiment group appear on every page. Pre-launch arm filters describe the same users’ historical activity. On a city chart, use the visual drill controls to follow City → Store → Hour → Date. Page 3 compares paid and free break-even density. Page 5 varies paid demand and refund deduction. The paid counterfactual always uses the control group as its reference and charges the full cost of the selected store footprint.

The model includes `FactOrders` at date, store, hour and assignment grain, plus `FactStoreNights`, `FactCustomerFrequency` and `FactAssignments`. The store-night ledger charges idle capacity. Both dashboards split each store-night equally across its four night hours and by assignment roster share within its city when inspecting one arm. Store hours and assignment allocation describe observed accounting. The pilot charges the full store bill. Repeat uses counts of buyers with at least one or at least two orders across the active filters. Gross AOV always uses gross GMV. Net GMV deducts refunds linked to the original purchase.

## Reproduce

Place the original v1.1 inputs in `data/` or pass `--data-dir` to the analysis and dashboard builders. Required inputs are `orders.csv`, `stores.csv`, `customers.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv` and `cost_sheet.json`. The challenge inputs are excluded from the archive.

Use Python 3.10+ and Node.js. From the extracted archive or a checkout, run:

```powershell
python -m pip install -r requirements.txt
python -X utf8 analysis/run_analysis.py
python -X utf8 analysis/experiment_readout.py | Set-Content -Encoding utf8NoBOM analysis/experiment_readout.md
python -X utf8 build/prepare.py
python -X utf8 build/report.py
python -X utf8 dashboard/build_dashboard.py
node build/verify_dashboard.cjs dashboard/dashboard.html
```

Open `Project/Night Owl.pbip` in Power BI Desktop and refresh all tables. Save a copy as `Zippto Night Owl.pbix`. With the default slicer selections restored, export the report to PDF and pass the native five-page export to `python -X utf8 build/guide.py --native path/to/native.pdf`. Run `python -X utf8 build/package.py` to check and rebuild the submission archive. The PDF builder uses Windows Segoe UI and Consolas fonts.

## Publish after the challenge unlock

1. Use the organizer’s stated unlock timestamp and timezone. The v1.1 data files do not state a timestamp.
2. After unlock, create an empty GitHub repository for this folder. From the repository root, add its remote and push `main`. The ignore rules exclude challenge inputs, Power BI caches and the generated submission ZIP. Attach the ZIP to the GitHub Release or submit it alongside the links.

   ```powershell
   git remote add origin https://github.com/YOUR-ACCOUNT/YOUR-REPOSITORY.git
   git push -u origin main
   ```
3. Enable GitHub Pages from the `main` branch and repository root. The PDF path is `/Night%20Owl%20-%20Decision%20Guide.pdf` and the dashboard path is `/dashboard/dashboard.html`. Open both published links in a signed-out browser, then add them to the repository README and submission.
4. For a Power BI Service link, publish the PBIX to an authorized workspace. Share it with judges through the access mechanism required by the challenge, then test the link with the intended viewer permissions. If anonymous access is required, use the GitHub Pages dashboard.

M7 is reserved for the author.
