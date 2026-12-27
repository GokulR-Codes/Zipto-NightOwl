# Night Owl release review

**NOT READY — MANDATORY REQUIREMENTS UNVERIFIED**

The local analysis, bonus work and Power BI deliverables are complete. The author reserved M7. The public repository, public report and live dashboard links remain unpublished. No remote is configured and no changes were committed or pushed.

## Coverage

| Scope | Implemented | Verified | Pending |
|---|---:|---:|---:|
| Mandatory rubric sections M1–M7 | 6/7 (85.7%) | 6/7 (85.7%) | 1 |
| Mandatory analytical questions | 12/12 | 12/12 | 0 |
| Bonus items | 3/3 | 3/3 | 0 |
| Public submission checks | 0/3 | 0/3 | 3 |

The section count is unweighted. The 12 questions belong to M3. Public access is separate from local testing. These figures do not predict judge scores. See [the 51-row checklist](Traceability.csv) for the individual tests and original wording.

## Verification and decisions

- **A. Coverage remains open.** M1 through M6 have evidence in the local files. No AI judgment was written for the author. Once the author adds `supporting/analysis/m7_judgment.md`, run the last two build commands in the [README](../README.md) to include it in the guide and archive.
- **B. Numerical verification passed.** All 12 SQL outputs exactly matched rounded pandas results. All 26 [dashboard comparisons](comparison.csv) matched at the stated precision. Integer counts are exact. Money and percentages use two decimals and assignment frequency uses six. Checks of unrounded pilot values use an absolute ₹0.000001 tolerance for floating-point operations. There were no unmatched refund IDs, city mismatches or idle enabled store-nights.
- **C. Local functionality passed targeted tests.** Desktop refreshed the 11 embedded tables. The saved PBIX has 77 visuals, 88 measures and 11 relationships. Selecting Bengaluru returned 58,749 deliveries and ₹32,123,771.74 net GMV. The city chart drilled to stores and back. Night returned 29,343, ₹475.08 AOV, −₹21.52 margin, 85.72% repeat and 80.31% on time. Day returned 144,383, ₹575.30, ₹97.17, 80.20% and 66.58%. All-city totals returned on reset. Page 5 displayed 13,654 projected orders and −₹184,014 at default demand. The five exported pages were inspected, including the Mumbai rows and 16 stores.
- **D. No known open local P0/P1 calculation or rendering defects.** [Resolution matrix](Resolution.md) covers 7 Agent A defect IDs, 5 Agent B scope IDs inferred from changes, and 2 integration handoffs. The two sets of defect IDs do not overlap. All 12 mapped IDs and both handoffs were resolved and verified. One earlier axis finding duplicates the later work. Two earlier conclusions were rejected, including one withdrawn by its reviewer. Three additional integration findings were resolved. A separate Agent B final narrative was unavailable, so its full original finding count is unknown.
- **E. Repository and publication.** Local structure and archive checks passed. The public-access gate remains open. The local ZIP intentionally excludes internal QA notes, caches, raw files and old reports. The PBIX and companion include derived records and pseudonymous buyer keys. Confirm the organizer permits distribution of these extracts and that the GitHub creation date follows the unlock. The dataset does not supply that timestamp.

The [independent experiment calculations](experiment.csv) include conversion, frequency, gross AOV and variable contribution with 95% intervals and Holm-adjusted tests. The weekly effect test returned χ²(7) = 67.26. The model tests matched all 24 city, demand and refund combinations and all 16 store projections. The native export contains visible default values. Q10 and Q11 are source audits reported in the answer book and offline chat. The Q12 native cards show four decimal places.

Agent A separately exercised the refund slicer, W09, partial hours and inactive stores on its isolated Desktop copy. This integration pass checked the regenerated bindings, replicated the scenario mathematics, tested live day/night and cross-filter interactions and inspected the new export. It did not exercise every slicer permutation or the Power BI Service. The chat tests execute the embedded JavaScript under Node, independent of a browser layout.

## Change log and actual layout

Preserved Git history at `7b16477`, source inputs and pre-existing edits. A recovery ZIP and the Desktop round-trip copy are outside the repo. Unified the duplicated answer Markdown, corrected lookup paths and chat filters, rebuilt the Power BI report and exported all pages. Added illustrated answer and bonus books, weekly CSV, independent tests, release notes, screenshots and an archive with 131 verified files. The [manifest](manifest.sha256) records each archived file’s SHA-256 digest.

```text
Night Owl/
  .gitignore
  Answers.pdf
  Dashboard.pdf
  bonus/
    Ask the Data.html
    Bonus Analysis.pdf
    Forecast.csv
  supporting/
    README.md
    requirements.txt
    Night Owl - CFO Memo.pdf
    Night Owl - Decision Guide.pdf
    Night Owl - Submission.zip    (local only)
    Project/
      Night Owl.pbix
      Night Owl.pbip
      Night Owl.Report/
      Night Owl.SemanticModel/
    analysis/                     SQL, questions, answers, measures and methods
    build/                        generators, verification and aggregate checks
    dashboard/                    offline chat and dashboard sources
    screenshots/                  five exported pages
    validation/                   matrices, results, manifest and release record
```

## Local paths and publication commands

- The repository is `D:\Data Analytics\Night Owl`.
- The interactive file is `D:\Data Analytics\Night Owl\supporting\Project\Night Owl.pbix`.
- The original data is in `D:\Data Analytics\1797833337810-zippto_night_owl_v1.1`. Its nine files match the hashes recorded before integration.
- The local archive is `D:\Data Analytics\Night Owl\supporting\Night Owl - Submission.zip`.
- The pre-edit recovery copy is `D:\Data Analytics\tmp\Preflight-Night-Owl.zip`.

After author completion and publication approval, use PowerShell with the HTTPS URL of the empty post-unlock GitHub repository. Review the staged files before committing. The URL prompt avoids embedding an invented account or repository name.

```powershell
Set-Location -LiteralPath 'D:\Data Analytics\Night Owl'
git status --short --branch
git add --all
git diff --cached --check
git diff --cached --stat
git commit -m "Finalize Night Owl answers, Power BI dashboard and bonus analyses"
$repoUrl = Read-Host 'GitHub HTTPS repository URL'
git remote add origin $repoUrl
git push -u origin main
```

Use the public GitHub link to the decision guide and the authorized live Power BI report URL. Verify that judges can open each and interact with the report. A static dashboard PDF alone cannot satisfy the live-link requirement.
