# DIP-34 • Offline calibration of the packing cutoff

See the [full study diagnostic](calibration-v4-full.json) for the final results. Recompute it with `python -m experiments.calibrate --synthetic experiments/evidence-v4-full/inputs.csv --output results/rechecked-calibration.json` using a new output file.

**The manager's P80 and the trained models remain unchanged.** This analysis asks whether a single additional calendar-day allowance improves on-time performance. It measures the corresponding change in error. The script reads one CSV, writes a new aggregate JSON file and has no database, model-fitting or deployment path.

## Replay the independent emulator study

From the project root, choose an unused output filename.

```sh
python -m experiments.calibrate --synthetic experiments/evidence-v4/inputs.csv --output results/calibration-sample.json
python -m experiments.calibrate --synthetic results/v4-full/inputs.csv --output results/calibration-full.json
python -m unittest discover -s experiments/tests -p test_calibrate.py -v
```

The [sample report](calibration-v4-sample.json) covers the preselected orders in [the paired study](V4.md). The second command uses a completed all-orders run. The sample is a subset of that run. Do not pool the two reports or describe them as independent confirmations. Use the experiment audit to verify the original inputs and timestamps.

1. Group complete arrival streams by replication ID. Assign IDs 1–15 to calibration and IDs 16–30 to evaluation in every scenario. Both disturbance versions of a matched order stay together. Reject duplicates, missing streams, unpaired IDs, mismatched inputs and unequal positions.
2. Pool only calibration residuals, defined as final packing date minus frozen P80 in local calendar days. Sort the residuals. Select rank `ceil(0.8 × n)`, counting from one. Use zero if the selected value is negative. The same allowance applies to every workload. It requires no future disruption label at quote time.
3. On the untouched half **for this calculation**, compare the mean, P80, P90 and P80 plus the allowance. Group by workload and disruptions for reporting. The allowance affects only the scoring threshold. No extra production is scheduled, and a weekend cutoff stays a weekend cutoff. A future client policy would need separate calendar and dispatch validation.
4. Report on-time share, absolute error, signed lateness and coverage minus nominal share. Positive signed lateness means packing was late. P80 pinball loss charges 0.8 per day late and 0.2 per day early. A low absolute error and a high on-time share answer different questions.

This is an exploratory, post-study diagnostic. The original aggregate results were visible before this analysis was designed. The split prevents holdout labels from setting the allowance. It does not create a fresh confirmatory study. Dependencies within a queue and differences between workshops preclude a formal coverage guarantee. Examine every scenario before judging the pooled result. In particular, a good average can coexist with substantial undercoverage at high workload. The 200 trial schedules describe variation within the twin. Only completed real orders can establish field calibration.

## Evaluate verified factory outcomes separately

Use an authorised, pseudonymised export from one workshop, one forecast version and a mature order cohort. Keep the source and report outside version control. No such export ships with the project. Choose the cutoff before examining outcomes. Replace the environment variables with local paths and a past offset-aware timestamp.

```sh
python -m experiments.calibrate --verified "$REVIEWED_CSV" --cutoff "$PAST_ISO_CUTOFF" --output "$PRIVATE_REPORT_JSON"
```

The UTF-8 CSV must have exactly this header in this order.

```csv
order_id,forecast_version,issued_at,confirmed_at,started_at,packed_at,verified_at,p80,origin
```

| Field | Required evidence |
|---|---|
| order_id | Stable pseudonym, unique across the entire export. Use letters, digits, underscores and hyphens. Exclude demo, synthetic and test records. |
| forecast_version | One frozen system version for the entire file. |
| issued_at, confirmed_at | Original issued estimate and order confirmation timestamps. Use the forecast frozen before production. |
| started_at, packed_at | Actual production start and completion of final packing for the whole order. |
| verified_at | Time a reviewer checked the source records. |
| p80 | Original recommendation in Almaty calendar dates, YYYY-MM-DD. A requested date or later revision is ineligible. |
| origin | The literal `verified_factory` attests to prior review. The program cannot establish provenance from this string. |

Timestamps require seconds and an explicit offset or Z. The checks require issuance ≤ confirmation ≤ start < packing ≤ verification ≤ now. The forecast date cannot precede issuance. Records verified by the cutoff form the historical sample. Orders first quoted after the cutoff form the test cohort. Earlier orders still pending review at the cutoff are excluded and counted. Both samples must contain records. The report contains only aggregate statistics and version metadata.

Check unresolved orders and missing records in the source system before making a field claim. A completed-only export taken too early can omit the slowest orders. The script cannot detect unreported orders, prove a quote was immutable or certify factory records. It rejects malformed rows and never merges verified exports with simulated outcomes.
