# Integration and defect resolution

The organizing brief, official questions and v1.1 cost sheet govern the analysis. The IDs below follow the later remediation assignment. Earlier forensic review IDs were reused for different issues and are reconciled separately below.

Agent A supplied a completion note, code, verification script and regenerated model. The seven defect IDs and two handoffs in that scope are identifiable. Agent B’s assigned dashboard, guide, package changes and test suite were present, including five identifiable defect IDs. No separate Agent B completion record was found. The rows attributed to B reflect the assignment and actual file changes, not a claim about what an unavailable report said. Code paths below are relative to supporting.

## Integration matrix

| ID and severity | Agent A finding | Agent B work or finding | Requirement | Status | Evidence | Decision and action |
|---|---|---|---|---|---|---|
| D-02 P0 | Pilot interval fields failed | Export error scan | M5 | RESOLVED AND VERIFIED | Native page 5 has bounds, 24 scenarios agree within ₹0.000001 | Retain ADDCOLUMNS with context transition and ControlWeight in build/semantic.py. Refresh, save PBIX and re-export. |
| D-06 P1 | Refund selection left economics unchanged | HTML controls tracked under D-15 | M2, M5 | RESOLVED AND VERIFIED | Paid break-even 37.1, 38.9, 46.9 and free 61.7, 66.8, 94.3 | Use adjusted variable contribution in break-even and bind adjusted margin to the page 3 chart and table in build/report.py. |
| D-08 P1 | Clipped service, cost and store rows | Added visible-row checks | M2, M5 | RESOLVED AND VERIFIED | Native pages 2, 3 and 5 show Mumbai night and all 16 stores | Retain resized tables, single-line headers and descending paid CM sort. |
| D-09 P2 | Weekly order axis exaggerated movement | — | M5 | RESOLVED AND VERIFIED | Native page 1 begins at zero | Keep explicit axis floor in build/report.py. |
| D-10 P2 | Invalid drill granularity and hour costing | Store scope handling | M5 | RESOLVED AND VERIFIED | A tested ₹575 for one hour and blank SBEN04 density. Desktop drill and hierarchy tests passed. | Scale fixed costs, suppress unsupported denominators and omit store from the experiment hierarchy. |
| D-11 P2 | Eight-week projection ignored shorter periods and refund scenarios | Store checks | M2, M5 | RESOLVED AND VERIFIED | Page 5 has SBEN01 ₹23,272.53 and SMUM02 ₹1,748.71 | Normalize paid-control exposure to 28 days, double the adjusted net result. Check 16 stores in build/independent.py. |
| D-12 P3 | Empty filters produced incomplete text | Empty scope tests | M5 | RESOLVED AND VERIFIED | A’s live empty-slice check, measure guards, HTML prelaunch and inactive store tests | Keep explicit empty-state text. Power BI cards follow the viewer locale. Readouts and the answer book use three-digit grouping. |
| D-07 P1 | — | Ignored store, pricing and unsupported filters | Bonus | RESOLVED AND VERIFIED | Node tests cover SBEN01, SBEN04, unknown inputs and paid scenarios | Keep dashboard/ask_data.js parsing and refuse unsupported combinations. Extend tests as described under F1. |
| D-15 P4 | — | Refund switch and bonus output location | Bonus | RESOLVED AND VERIFIED | 0%, 22%, 100% night margins of −₹21.52, −₹24.36, −₹34.44 | Retain HTML selector. Publish the offline HTML, analysis PDF and forecast CSV together in bonus. |
| D-13 P3 | — | Discount header wrapping and missing sensitivity detail | M2 | RESOLVED AND VERIFIED | Guide p. 8 has intact Discount label and six thresholds | Preserve widths and add paid-demand thresholds in build/guide.py. |
| D-14 P3 | — | Memo omitted imbalance and shared-capacity risk | M6 | RESOLVED AND VERIFIED | One page identical to guide p. 1, 86.93% vs 85.00%, adjusted +10.53% | Retain explicit risk language and four-week decision rule. |
| D-03 release | — | Native walkthrough and packaging checks | M3–M6 | RESOLVED AND VERIFIED | 19-page guide, 5-page export, one-page memo, archive content checks | Use fresh Desktop output and correct both handoffs below. |
| H1 release | Experiment drill omits StoreID | Package still expected all four levels | M5 | RESOLVED AND VERIFIED | build/package.py accepted all 77 native bindings | Use City → Hour → Date only on page 4. |
| H2 release | Walkthrough indices were off by one | Visible checks targeted preceding pages | M5 | RESOLVED AND VERIFIED | Guide pp. 3 and 4 show Mumbai Night 80.73% and −₹9.41. Page 6 shows SMUM02. | Offset for the memo and check visible rows in the report frame. |

## Additional integration findings

| ID | Severity | Finding and correction | Evidence | Status |
|---|---|---|---|---|
| F1 | P1 | The chat parsed “since” and “has” as city names in Q2 and Q7. Corrected the vocabulary, unknown-city guard, cleanup scope and forecast horizon handling in dashboard/ask_data.js. | build/verify_dashboard.cjs executes all 12 original questions, negative cases, forecast and cohort checks. | RESOLVED AND VERIFIED |
| F2 | P1 | The previous default data path missed the original sibling folder. Duplicate Markdown output and old archive paths disagreed. Consolidated the answer source and corrected paths in the analysis, build and dashboard scripts. | Full rebuild from the sibling inputs, checked archive and links. | RESOLVED AND VERIFIED |
| F3 | P2 | Fixed-cost splits by orders and by assigned customers gave different group margins. Documented both in guide p. 12. Keep variable contribution for the randomized comparison. | The HTML arm totals reconcile to −₹631,513.43. Both splits charge ₹2,060,800. | RESOLVED AND VERIFIED |
| M7 | Author | The author expressly retained the AI judgment. The guide accepts author text later. | No generated assertion of personal experience. | BLOCKED |
| Public links | Submission | Challenge requires a public GitHub repo after unlock, report link and live dashboard. Publication was outside authorization. | No Git remote configured. No external upload. | BLOCKED |

## Earlier audit crosswalk

- Earlier D-01 is **REJECTED — INCORRECT FINDING**. The reviewer withdrew the pilot period objection. Applying the city roster weight to eight weeks of controls and multiplying by 28/56 gives a four-week demand estimate. Four enabled stores cost ₹257,600 per city over that period.
- Earlier D-02 and D-04 are **RESOLVED AND VERIFIED**. Page 4 and guide pp. 12–13 show weekly lift, interval estimates and the novelty test. Page 5 and guide p. 14 quantify refund exposure.
- Earlier D-03 and D-06 are **RESOLVED AND VERIFIED** by the gross-to-contribution table, explicit 22% definition and day/night cost allocation on guide p. 8. An invented daytime fixed charge would contradict the cost sheet.
- Earlier D-05 is a **DUPLICATE FINDING** of the axis issue. The weekly order chart starts at zero. The lift chart includes zero and negative bounds.
- Earlier D-07 and D-12 are **RESOLVED AND VERIFIED**. Answers pp. 4–5 and the live hour-band slicer distinguish the common cutoff from actual promises and show the 80.20% day repeat comparator.
- Earlier D-08 through D-11 are **ALREADY CORRECT** after the first remediation. Canonical rows precede exclusions, UTC markers agree with legacy_pos, the complete window is explicit and full-precision rates reconcile to display rounding.
- The earlier Mumbai rollout recommendation is **REJECTED — INCORRECT FINDING**. The paid-only city must pay its full bill. Mumbai projects −₹3,043 in four weeks at 100% demand and zero refund deduction. The memo recommends holding it.
