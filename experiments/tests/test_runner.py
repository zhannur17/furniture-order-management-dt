"""Acceptance-time information boundaries and integration with the manager scheduler."""
import copy
import unittest
from datetime import timedelta

from experiments.generator import EPOCH, generate
from experiments.runner import calibration, completion_date, forecast, observations, lead
from app.estimation import _schedule, build_estimate
from app.schemas import Item, OrderInput


class RunnerTests(unittest.TestCase):
    def setUp(self):
        item = generate(seed=72, load=.7, count=1, warmup_days=0, capacity_per_day=30)[0]["item"]
        self.item = dict(item, finish="painted", coating_min_drying_hours=48, quantity=2)

    def test_historical_and_p80_schedulers_receive_the_same_queue(self):
        from datetime import date
        queue = [[dict(self.item, quantity=12, _completed_stages=["cutting"])]]
        payload = OrderInput.model_construct(customer={"name": "Research"}, items=[Item.model_validate(self.item)],
                                             requested_date=date(2099, 1, 1), allow_backorder=False)
        profile, minutes, _ = calibration()
        original, _, _, _ = _schedule([self.item], queue, EPOCH, minutes, 0, profile)
        self.assertEqual(completion_date(EPOCH, forecast(self.item, queue, EPOCH)), original.date().isoformat())
        result, _ = build_estimate(payload, queue, EPOCH, resources=profile)
        self.assertEqual(result.model_info["backlog_units"], 12)
        self.assertEqual(result.p80, result.scheduled_completion.date())
        self.assertEqual(result.simulation.runs, 200)
        self.assertEqual(result.probability_on_requested_date, 1.0)

    def test_future_times_and_partial_work_are_hidden(self):
        future = EPOCH + timedelta(hours=3)
        traces = [[dict(stage="cutting", finish=EPOCH), dict(stage="assembly", finish=future)],
                  [dict(stage="cutting", finish=future)]]
        observed = observations(self.item, traces, EPOCH)
        self.assertEqual(observed[0]["_completed_stages"], [])
        altered = copy.deepcopy(traces)
        altered[1][0]["finish"] += timedelta(days=90)
        self.assertEqual(observations(self.item, altered, EPOCH), observed)
        self.assertEqual(observations(self.item, traces, future)[0]["_completed_stages"], ["cutting"])

    def test_only_observed_tunnel_exits_can_set_the_hold_deadline(self):
        exits = [EPOCH, EPOCH+timedelta(minutes=25)]
        traces = [[dict(stage="drying", tunnel_finish=t, finish=t+timedelta(hours=48))] for t in exits]
        self.assertNotIn("_active_stage_not_before", observations(self.item, traces, EPOCH)[0])
        observed = observations(self.item, traces, exits[1])[0]
        self.assertEqual(observed["_active_stage_not_before"], (exits[1]+timedelta(hours=48)).isoformat())

    def test_lead_days_include_partial_shifts_and_exclude_weekends(self):
        friday = EPOCH + timedelta(days=4, hours=7)
        monday = EPOCH + timedelta(days=7, hours=1)
        self.assertEqual(lead(friday, monday), 2)
        self.assertEqual(completion_date(friday, 2), monday.date().isoformat())
        self.assertEqual(lead(friday, friday+timedelta(minutes=20)), 1)
