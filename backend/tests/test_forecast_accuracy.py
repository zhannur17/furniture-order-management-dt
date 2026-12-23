"""Offline checks of the read-only completed-order comparison."""
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest

from sqlalchemy import JSON, Column, DateTime, MetaData, String, Table, create_engine
from sqlalchemy.orm import Session

from app.forecast_accuracy import forecast_accuracy, summarize_accuracy


NOW = datetime(2026, 12, 31, 17, tzinfo=timezone.utc)


def record(packed="2026-12-20T16:00:00+05:00", **changes):
    fields = {
        "p80": "2026-12-20",
        "version": "chair-cycle-v4",
        "issued_at": "2026-12-10T11:00:00+05:00",
        "confirmed_at": datetime(2026, 12, 10, 7, tzinfo=timezone.utc),
        "production": {
            "tracking_source": "manual_manager_updates",
            "stages": [{"stage": "packing", "status": "completed", "completed_at": packed}],
        },
    }
    return SimpleNamespace(**{**fields, **changes})


class ForecastAccuracyTests(unittest.TestCase):
    def test_no_records_returns_no_measurements(self):
        self.assertEqual(summarize_accuracy([], NOW), {"groups": [], "excluded_completed": 0})

    def test_date_arithmetic_by_version_and_almaty_midnight(self):
        records = [
            record(),
            record("2026-12-18T23:30:00+05:00"),
            # Just after Almaty midnight on 21 Dec, despite the UTC date.
            record("2026-12-20T19:01:00Z"),
            record("2026-12-23T10:00:00+05:00", version=None),
        ]
        report = summarize_accuracy(records, NOW)
        current, legacy = report["groups"]
        self.assertEqual(current["version"], "chair-cycle-v4")
        self.assertEqual(current["sample_count"], 3)
        self.assertEqual(current["mae_days"], 1)
        self.assertAlmostEqual(current["bias_days"], -1 / 3)
        self.assertAlmostEqual(current["by_p80_fraction"], 2 / 3)
        self.assertEqual(legacy["version"], "legacy")
        self.assertEqual(legacy["sample_count"], 1)
        self.assertEqual(legacy["bias_days"], 3)
        self.assertEqual(legacy["by_p80_fraction"], 0)

    def test_missing_malformed_future_or_nonchronological_events_excluded(self):
        rows = [
            record(p80=None), record(p80="not a date"), record(p80="2026-12-09"),
            record(confirmed_at=None), record(issued_at=None), record(issued_at="2026-12-11T12:00:00Z"),
            record(None), record("2026-12-10T06:59:00Z"), record("2026-12-31T18:00:00Z"),
            record("2026-12-18T15:00:00"), record("bad"), record(production=None),
            record(production={"stages": []}), record(version="unexpected"),
        ]
        for changes in ({"legacy_untracked": True}, {"tracking_source": "forecast"},
                        {"stages": [{"stage": "packing", "status": "active"}]},
                        {"stages": [{"stage": "painting", "status": "completed"}]}):
            row = record()
            row.production.update(changes)
            rows.append(row)
        self.assertEqual(summarize_accuracy(rows, NOW), {"groups": [], "excluded_completed": len(rows)})

    def test_query_only_counts_completed_orders_and_returns_no_customer_fields(self):
        engine = create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        metadata = MetaData()
        orders = Table(
            "furniture_orders", metadata,
            Column("confirmed_at", DateTime), Column("status", String),
            Column("estimate", JSON), Column("production", JSON), Column("customer", JSON),
        )
        metadata.create_all(engine)
        row = record()
        saved = {
            "confirmed_at": row.confirmed_at,
            "production": row.production,
            "customer": {"name": "Private name"},
            "estimate": {
                "simulation": {"factory_state_time": row.issued_at},
                "model_info": {"forecast_version": row.version},
                "p80": row.p80,
            },
        }
        with Session(engine) as session:
            session.execute(orders.insert(), [dict(saved, status=status) for status in ("in_production", "completed")])
            self.assertEqual(forecast_accuracy(session, NOW), {
                "groups": [{"version": "chair-cycle-v4", "sample_count": 1,
                            "mae_days": 0.0, "bias_days": 0.0, "by_p80_fraction": 1.0}],
                "excluded_completed": 0,
            })
