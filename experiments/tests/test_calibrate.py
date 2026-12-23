"""DIP-34 integrity tests. All fixtures are confined to this test process."""
import csv
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments import calibrate as c


NOW = datetime(2027, 4, 1, tzinfo=timezone.utc)
CUTOFF = "2027-03-01T00:00:00+05:00"


def row(number, month):
    # In-memory field validation only. No row ever enters the study data.
    day = f"2027-{month:02d}-02"
    return {
        "order_id": f"fixture_{number}", "forecast_version": "fixture",
        "issued_at": day + "T08:00:00+05:00", "confirmed_at": day + "T09:00:00+05:00",
        "started_at": day + "T11:00:00+05:00", "packed_at": day + "T15:00:00+05:00",
        "verified_at": day + "T16:00:00+05:00", "p80": day, "origin": "verified_factory",
    }


class CalibrationTests(unittest.TestCase):
    def verified(self, rows):
        with patch.object(c, "records", return_value=rows):
            return c.verified(None, CUTOFF, now=NOW)

    def test_entire_replication_split_and_no_duplicate_orders(self):
        source = Path(__file__).resolve().parents[1] / "evidence-v4" / "inputs.csv"
        if not source.is_file():
            self.skipTest("Sample archive not included")
        history, holdout, meta = c.synthetic(source)
        self.assertEqual(len(history), len(holdout))
        self.assertEqual(len(history), 6 * 15 * meta["orders_per_stream"])
        self.assertEqual({case.group for case in holdout}, c.SCENARIOS)
        rows = list(c.records(source, c.SYNTHETIC))
        cross = dict(rows[0], replication="16")
        with patch.object(c, "records", return_value=[rows[0], cross]):
            with self.assertRaisesRegex(ValueError, "Duplicate|overlap"):
                c.synthetic(source)
        with patch.object(c, "records", return_value=rows[:-1]):
            with self.assertRaises(ValueError):
                c.synthetic(source)

    def test_known_nearest_rank_and_holdout_independence(self):
        due = date(2027, 1, 1)
        def case(days):
            return c.Case("factory", due + timedelta(days=days), {"p80": due})
        history = [case(d) for d in (-2, 0, 1, 4, 9)]
        result = c.evaluate(history, [case(4), case(5)], {"synthetic": False})
        self.assertEqual(result["rank"], 4)
        self.assertEqual(result["buffer_calendar_days"], 4)
        measures = result["holdout_only"]["overall"]
        self.assertEqual(measures["p80_plus_buffer"]["on_time_share"], .5)
        self.assertEqual(measures["p80_plus_buffer"]["mae_calendar_days"], .5)
        self.assertAlmostEqual(measures["p80_plus_buffer"]["pinball_loss_80"], .4)
        self.assertEqual(c.evaluate(history, [case(500)], {"synthetic": False})["buffer_calendar_days"], 4)
        self.assertEqual(c.evaluate([case(-3)], [case(1)], {"synthetic": False})["buffer_calendar_days"], 0)

    def test_times_are_local_and_inflight_orders_stay_out(self):
        early = row(1, 2)
        later = row(2, 3)
        crosses = row(3, 2) | {"verified_at": later["verified_at"]}
        calibration, test, meta = self.verified([later, crosses, early])
        self.assertEqual((len(calibration), len(test)), (1, 1))
        self.assertEqual(meta["cross_cutoff_orders_excluded"], 1)
        self.assertFalse(meta["synthetic"])
        self.assertEqual(c.stamp("2027-01-02T23:45:00Z").date(), date(2027, 1, 3))

    def test_unverifiable_exports_are_rejected(self):
        for change in ({"order_id": "SYN-123"}, {"order_id": "fixture_2"},
                       {"origin": "manual_manager_updates"}, {"forecast_version": "changed"},
                       {"issued_at": "2027-02-02T08:00:00"}, {"issued_at": "2027-02-02T08:00:00+04:89"},
                       {"p80": "2027-02-01"}, {"packed_at": "2027-02-02T10:00:00+05:00"},
                       {"verified_at": "2029-01-01T10:00:00+05:00"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.verified([row(1, 2) | change, row(2, 3)])
        with self.assertRaises(ValueError):
            self.verified([row(1, 2)])

    def test_strict_schema_and_no_field_overflow(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.csv"
            for header, fields in ((c.SYNTHETIC, []), (c.VERIFIED, ["extra"] * (len(c.VERIFIED)+1)),
                                    (c.VERIFIED, ["missing"]), (c.VERIFIED + ("notes",), [])):
                with path.open("w", encoding="utf8", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(header)
                    writer.writerow(fields)
                with self.assertRaises(ValueError):
                    list(c.records(path, c.VERIFIED))
