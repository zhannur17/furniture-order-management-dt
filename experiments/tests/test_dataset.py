"""Integrity checks for the synthetic full-order ML partitions."""

import copy
import json
import unittest
from collections import Counter
from datetime import datetime, timedelta
from unittest.mock import patch

from emulator.factory import simulate
from experiments import dataset
from experiments.generator import EPOCH, generate
from experiments.runner import DESIGN, derive, lead


class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(DESIGN.read_text(encoding="utf8"))
        cls.tasks = dataset.plan(cls.config)

    def test_six_balanced_scenarios_with_no_reused_streams(self):
        tasks = self.tasks
        counts = Counter((t["scenario"], t["split"]) for t in tasks)
        self.assertEqual(len(counts), 6 * 3)
        for (_, split), count in counts.items():
            self.assertEqual(count, {"train": 14, "validation": 3, "test": 3}[split])
        seeds = [t[k] for t in tasks for k in ("order_seed", "factory_seed")]
        self.assertEqual(len(set(seeds)), 240)
        for level in self.config["loads"]:
            for i in range(self.config["replications"] + 1):
                self.assertNotIn(derive(self.config["seed"], "orders", level, i), seeds)
                for stress in self.config["disturbances"]:
                    self.assertNotIn(derive(self.config["seed"], "plant", level, stress, i), seeds)

    def test_snapshot_ignores_future_arrivals_and_hidden_receipt_time(self):
        orders = generate(seed=53, load=0.95, count=50, warmup_days=0, capacity_per_day=30)
        now = orders[21]["arrival"]
        active = orders[:21]
        prefix = simulate(active, seed=3, disturbance="high")
        full = simulate(orders, seed=3, disturbance="high")
        before = dataset.snapshot(active, prefix, now)
        self.assertEqual(before, dataset.snapshot(active, full, now))
        # A later promised receipt date and an unobserved future outcome
        # must not change previous orders' observed waiting times.
        late = active[-1]
        record = prefix[late["id"]]
        record["material_ready"] = now + timedelta(hours=2)
        for trace in record["units"]:
            for event in trace:
                event["start"] = now + timedelta(days=1)
                event["finish"] = now + timedelta(days=2)
                event.pop("tunnel_finish", None)
        waiting = dataset.snapshot(active, prefix, now)
        self.assertGreater(waiting[2]["material_wait_orders"], 0)
        record["material_ready"] = now + timedelta(days=9)
        record["finish"] = now + timedelta(days=50)
        self.assertEqual(waiting, dataset.snapshot(active, prefix, now))

    def test_shared_tunnel_counts_one_operator_and_releases_during_hold(self):
        order = {"id": "test", "arrival": EPOCH,
                 "item": {"quantity": 3, "coating_min_drying_hours": 24}}
        start = EPOCH + timedelta(hours=2)
        exit_time = start + timedelta(minutes=25)
        event = dict(stage="drying", start=start, tunnel_finish=exit_time,
                     finish=exit_time + timedelta(hours=24), worker="tunnel-1", machine="tunnel")
        actuals = {"test": {"units": [[event] for _ in range(3)], "material_ready": EPOCH}}
        _, _, busy = dataset.snapshot([order], actuals, start)
        self.assertEqual((busy["busy_workers"], busy["busy_machines"], busy["in_service_units"]),
                         (1, 1, 3))
        _, _, cure = dataset.snapshot([order], actuals, exit_time)
        self.assertEqual((cure["holding_units"], cure["busy_workers"], cure["busy_machines"]), (3, 0, 0))
        self.assertEqual(cure["available_machines"], dataset.MACHINES)
        self.assertEqual(cure["available_workers"], dataset.WORKERS)

    def test_setup_excludes_unavailable_lanes_at_opening(self):
        _, _, values = dataset.snapshot([], {}, EPOCH)
        # Cutting, assembly, sanding and painting start with setup.
        self.assertEqual(values["available_workers"], 4)
        self.assertEqual(values["available_machines"], 1)
        self.assertEqual(values["machine_occupancy"], 0)

    def test_replay_and_isolated_label_with_invalid_values_rejected(self):
        with patch.object(dataset, "SAMPLE_SIZE", 4), patch.object(dataset, "WARMUP", 2):
            rows = dataset.make_group(self.tasks[0])
            self.assertEqual(rows, dataset.make_group(self.tasks[0]))
        for row, audit in rows:
            self.assertEqual(set(row), set(dataset.FEATURES) | {"lead_workdays"})
            self.assertFalse(set(row) & set(audit))
            actual = lead(datetime.fromisoformat(audit["accepted_at"]),
                          datetime.fromisoformat(audit["packed_at"]))
            self.assertEqual(row["lead_workdays"], actual)
        valid = rows[0][0]
        for key, value in (("open_units", None), ("machine_occupancy", float("nan")),
                           ("lead_workdays", 0), ("weekday", 5), ("width_mm", 0),
                           ("packed_at", 2027), ("open_orders", 100000)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                dataset.validate({**valid, key: value})
        missing = copy.copy(valid)
        missing.pop("slatted")
        with self.assertRaises(ValueError):
            dataset.validate(missing)
