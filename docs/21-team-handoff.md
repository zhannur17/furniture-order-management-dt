# Sylva Twin · Implementation handoff

**23 December 2026 · integration guide**

Use the IDs from the [YouTrack project](https://furniture-dt.youtrack.cloud/issues/DIP) in branch names, commit titles and reviews. The commission sheet uses another numbering scheme. Its DIP-24 is the joint research article, which is DIP-35 in YouTrack. No new issues are required.

## Review sequence

| Step | YouTrack | Owner | Commission reference | Include in the review |
|---|---|---|---|---|
| 01 | [DIP-20](https://furniture-dt.youtrack.cloud/issue/DIP-20) | Zhannur | 16 | Source cells, staffing, machine limits, calendar coverage and drying rules |
| 02 | [DIP-24](https://furniture-dt.youtrack.cloud/issue/DIP-24) | Ayazhan | Supports 16, 17 | Measured cycles, equipment observations, source audit, attribution and duplicate checks |
| 03 | [DIP-22](https://furniture-dt.youtrack.cloud/issue/DIP-22) | Zhannur | Catalog extension | Ten parameter schemas, workloads, image source links and rights |
| 04 | [DIP-25](https://furniture-dt.youtrack.cloud/issue/DIP-25) | Ayazhan | 20 | Separate UPC chair emulator and KS diagnostics |
| 05 | [DIP-26](https://furniture-dt.youtrack.cloud/issue/DIP-26) | Ayazhan | 21 | Six paired scenarios, common random numbers and isolated historical synthetic data |
| 06 | [DIP-27](https://furniture-dt.youtrack.cloud/issue/DIP-27) | Zhannur | Supports 17 | Fitted forests, model adapter, holdout comparison and reproducible refit |
| 07 | [DIP-21](https://furniture-dt.youtrack.cloud/issue/DIP-21) | Zhannur | 17 | Shared queue, material release, SimPy, 200 trials, P80, convergence and throughput |
| 08 | [DIP-28](https://furniture-dt.youtrack.cloud/issue/DIP-28) | Ayazhan | 22 | FastAPI, PostgreSQL, staff assignments, measured completion logic and HTTP tests |
| 09 | [DIP-23](https://furniture-dt.youtrack.cloud/issue/DIP-23) | Zhannur | Workshop extension | Interactive workshop, per-order stage state and remaining planned time |
| 10 | [DIP-29](https://furniture-dt.youtrack.cloud/issue/DIP-29) | Zhannur | Manager interface | New order, confirmation, saved estimates, load and capacity |
| 11 | [DIP-30](https://furniture-dt.youtrack.cloud/issue/DIP-30) | Ayazhan | 23 | Historical and static-capacity baselines with manual checks |
| 12 | [DIP-31](https://furniture-dt.youtrack.cloud/issue/DIP-31) | Ayazhan | 23 | Runner, Docker integration, seeds, order-level evidence and replay |
| 13 | [DIP-32](https://furniture-dt.youtrack.cloud/issue/DIP-32) | Zhannur | 19 | Paired tests, effect sizes, uncertainty intervals, performance interpretation and results page |
| 14 | [DIP-33](https://furniture-dt.youtrack.cloud/issue/DIP-33) | Zhannur | 25 | Duration and crew sensitivity, separate large-order transfer check |
| 15 | [DIP-34](https://furniture-dt.youtrack.cloud/issue/DIP-34) | Zhannur | 18 | Mean, P80 and P90, coverage by scenario, split calibration and verified-input checks |
| 16 | [DIP-35](https://furniture-dt.youtrack.cloud/issue/DIP-35) | Both | 24 | Ayazhan carries the article draft. Both authors review the methods, tables, limitations and references. |

## How to integrate

The common base is [DIP-19, PR 24](https://github.com/zhannur17/furniture-order-management-dt/pull/24) at `cdd288343fa302b1bb5686f8893b977f35661cd5`. It runs the initial PostgreSQL prototype independently. DIP-28 adds the production API. DIP-31 supplies the integrated Docker build and launch scripts. Each ticket contains only its own files. No single ticket contains the complete advisor site.

1. Create each review branch from the shared base. Review each other's work. Use the issue ID in each branch and commit.
2. Collect the reviewed branches in a separate integration branch in the order above. Use either a Git branch or its patch once. Several tests require a later task. Keep incomplete combinations out of the default branch.
3. Test from a fresh checkout with Docker Desktop and `START-ADVISOR.cmd`. Confirm that the manager, 10 products, the 3D workshop, the API and the study page open. Check a 200-trial P80 estimate and restart the stack to test persistence.
4. Review the [commission checklist](19-commission-checks.md) and [draft manuscript](20-article-draft.md) together. Verify model and study hashes before merging the full integration. The P80 policy still needs validation on completed factory orders.

The handoff excludes local order records, workstation state, private credentials, raw external workbooks and downloaded PDFs. The UPC-derived parameter file is licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Retain the attribution and share-alike terms on that material. Photo references link to their own license records.
