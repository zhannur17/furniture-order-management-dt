"""Independent arithmetic checks and a deliberately mixed full-design outcome."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from experiments.metrics import METHODS, SCENARIOS, _holm, _signed_rank, evaluate


def _read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _rows():
    for oid, actual, forecast in (("a", 2, 1), ("b", 4, 6)):
        for method in METHODS:
            yield {"scenario": "low_normal", "replication": 1, "method": method,
                   "order_id": oid, "actual": actual, "predicted": forecast if method == "twin" else 3,
                   "seconds": 0.25 if oid == "a" else 11.0}


class PairedMetricsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def test_known_lead_times_and_partial_design(self):
        summary = evaluate(_rows(), self.out, seed=25)
        self.assertEqual(summary, json.loads((self.out / "decisions.json").read_text()))
        self.assertFalse(summary["full_design"])
        self.assertIsNone(summary["H1"]["supported_overall"])
        self.assertIsNone(summary["H2"]["by_scenario"]["low_normal"])
        measures = _read(self.out / "replications.csv")[0]
        self.assertEqual(measures["method"], "twin")
        self.assertEqual(float(measures["mae"]), 1.5)
        self.assertEqual(float(measures["mape_pct"]), 50.0)
        self.assertEqual(float(measures["bias"]), 0.5)
        self.assertEqual(float(measures["on_time_share"]), 0.5)
        self.assertEqual(_read(self.out / "summary.csv")[0]["mae_sd"], "")
        timing = _read(self.out / "timing.csv")[0]
        self.assertEqual(float(timing["mean_seconds"]), 5.625)
        self.assertEqual(float(timing["p95_seconds"]), 11.0)
        self.assertEqual(float(timing["share_within_10s"]), 0.5)
        self.assertEqual(len(_read(self.out / "tests.csv")), 4)

    def test_missing_duplicate_conflicting_or_invalid_observations_are_rejected(self):
        rows = list(_rows())
        for case in (rows[:-1], rows + [rows[0]], []):
            with self.assertRaises(ValueError):
                evaluate(case, self.out, seed=1)
        for change in ({"actual": 7}, {"actual": 0}, {"predicted": True}, {"predicted": 1.2},
                       {"seconds": float("nan")}, {"seconds": -0.1}, {"warmup": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate([rows[0] | change, *rows[1:]], self.out, seed=1)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_exact_one_sided_rank_probability_with_zeros_and_ties(self):
        # Ranks 1.5, 3, 4 and 1.5 yield 5 out of 16 possible signs with W+ >= 7.
        result = _signed_rank([1, -2, 3, 0, 1, 0])
        self.assertEqual(result["nonzero_pairs"], 4)
        self.assertEqual(result["w_plus"], 7.0)
        self.assertEqual(result["p_raw"], 5 / 16)
        self.assertEqual(result["rank_biserial"], 0.4)
        self.assertEqual(_signed_rank([-1, -1, -1])["p_raw"], 1.0)
        self.assertEqual(_signed_rank([0, 0])["p_raw"], 1.0)

    def test_holm_monotonicity_and_full_family_even_for_preview(self):
        tests = [{"p_raw": p} for p in (0.03, 0.00101, 0.001, 0.8)]
        _holm(tests)
        for test, adjusted in zip(tests, (0.66, 0.024, 0.024, 1.0)):
            self.assertAlmostEqual(test["p_holm"], adjusted)

    def test_order_and_runtime_do_not_change_seeded_inference(self):
        rows = [r | {"replication": rep, "predicted": r["predicted"] + (rep if r["method"] == "B1" else 0)}
                for rep in range(10) for r in _rows()]
        evaluate(rows, self.out, seed=73)
        rerun = self.out / "rerun"
        evaluate((r | {"seconds": 1.23} for r in reversed(rows)), rerun, seed=73)
        for name in ("tests.csv", "summary.csv", "replications.csv", "decisions.json"):
            self.assertEqual((self.out / name).read_bytes(), (rerun / name).read_bytes())
        self.assertNotEqual((self.out / "timing.csv").read_bytes(), (rerun / "timing.csv").read_bytes())

    def test_full_design_requires_both_baselines_in_four_scenarios(self):
        def observations():
            for index, scenario in enumerate(sorted(SCENARIOS)):
                # B2 is always early. B1 is early in three scenarios, late in a fourth,
                # and exact in the other two. The late promise raises MAE on an on-time order.
                forecasts = {"twin": 2, "B1": (1, 1, 1, 3, 2, 2)[index], "B2": 1}
                for rep in range(30):
                    for oid in range(200):
                        for method, predicted in forecasts.items():
                            yield {"scenario": scenario, "replication": rep, "method": method,
                                   "order_id": str(oid), "actual": 2, "predicted": predicted, "seconds": 0}

        summary = evaluate(observations(), self.out, seed=29)
        self.assertTrue(summary["full_design"])
        self.assertEqual(summary["orders_per_method"], 36_000)
        self.assertEqual(summary["H1"]["supported_count"], 4)
        self.assertTrue(summary["H1"]["supported_overall"])
        self.assertEqual(summary["H2"]["supported_count"], 3)
        self.assertFalse(summary["H2"]["supported_overall"])
        tests = _read(self.out / "tests.csv")
        self.assertEqual(len(tests), 24)
        self.assertEqual(float(tests[0]["p_raw"]), 2 ** -30)
        self.assertEqual(float(tests[0]["p_holm"]), 24 * 2 ** -30)
        self.assertEqual(float(tests[0]["ci95_low"]), 1.0)
        self.assertEqual(float(tests[0]["ci95_high"]), 1.0)
        trial = evaluate(observations(), self.out, seed=29, protocol_complete=False)
        self.assertFalse(trial["full_design"])
        self.assertIsNone(trial["H1"]["supported_overall"])
