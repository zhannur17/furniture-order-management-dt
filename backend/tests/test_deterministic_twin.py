import unittest
from unittest.mock import patch
from collections import defaultdict
from datetime import datetime, timedelta
from app.factory_twin import ZONE, simulate
from app.estimation import build_estimate
from app.schemas import OrderInput, Estimate
from capacity_fixture import documented_test_resources


class DeterministicTwinTest(unittest.TestCase):
    def setUp(self):
        capacity_patch=patch('app.estimation.load_resources',return_value=documented_test_resources())
        capacity_patch.start()
        self.addCleanup(capacity_patch.stop)

    def test_calendar_and_drying(self):
        start=datetime(2026,12,18,16,tzinfo=ZONE)
        # Artificial one-machine/one-worker fixture, explicitly supplied by this test.
        result=simulate([{"id":0,"hours":{"painting":1,"drying":48,"staging":1}}],start,
                        route=('painting','drying','staging'),
                        capacities={'painting':1,'drying':1,'staging':1},
                        worker_capacities={'painting':1,'staging':1})[0]
        ops=result['timeline']
        self.assertEqual(datetime.fromisoformat(ops[1]['finish'])-datetime.fromisoformat(ops[1]['start']),timedelta(hours=48))
        self.assertEqual(result['finish'],datetime(2026,12,21,10,tzinfo=ZONE))

    def test_real_concurrent_resources_and_worker_limit(self):
        start=datetime(2026,12,17,9,tzinfo=ZONE)
        # Independent artificial capacities test shift enforcement and contention.
        result=simulate([{'id':0,'hours':{'panel_cutting':10,'painting':2}},
                         {'id':1,'hours':{'painting':2}},
                         {'id':2,'hours':{'panel_cutting':10}}],start,
                        route=('panel_cutting','painting'),
                        capacities={'panel_cutting':1,'painting':1},
                        worker_capacities={'panel_cutting':1,'painting':1})
        self.assertEqual(result[1]['finish'],start+timedelta(hours=2))
        daily=defaultdict(float)
        intervals=defaultdict(list)
        for job in result.values():
            for op in job['timeline']:
                intervals[op['station']].append((op['start'],op['finish']))
                for seg in op['work_segments']:
                    a,b=map(datetime.fromisoformat,(seg['start'],seg['finish']))
                    self.assertEqual(a.date(),b.date())
                    self.assertLess(a.weekday(),5)
                    self.assertGreaterEqual(a.hour,9)
                    self.assertLessEqual(b.hour,17)
                    daily[op['station'],a.date()]+=seg['hours']
        self.assertTrue(all(hours<=8+1e-6 for hours in daily.values()))
        for entries in intervals.values():
            entries.sort()
            for a,b in zip(entries,entries[1:]):
                self.assertLessEqual(a[1],b[0])

    def test_missing_machine_or_worker_counts_are_rejected_without_resource_defaults(self):
        start=datetime(2026,12,17,9,tzinfo=ZONE)
        jobs=[{'id':0,'hours':{'cutting':1,'drying':2}}]
        route=('cutting','drying')
        for kwargs in ({},
                       {'capacities':{'cutting':1,'drying':1}},
                       {'capacities':{'cutting':1},'worker_capacities':{'cutting':1}},
                       {'capacities':{'cutting':1,'drying':1},'worker_capacities':{}},
                       {'capacities':{'cutting':0,'drying':1},'worker_capacities':{'cutting':1}}):
            with self.subTest(inputs=kwargs),self.assertRaises(ValueError):
                simulate(jobs,start,route=route,**kwargs)

    def test_fixed_seed_reproduces_the_full_forecast_distribution(self):
        item={'product_type':'wardrobe','dimensions_mm':{'width':900,'height':2000,'depth':500},
              'material':'laminated_chipboard','finish':'painted','quantity':1,'options':[]}
        order=OrderInput(customer={'name':'Test'},requested_date='2099-01-01',items=[item])
        now=datetime(2026,12,17,16,tzinfo=ZONE)
        first,_=build_estimate(order,[],now)
        second,_=build_estimate(order,[],now)
        self.assertEqual(first.timeline,second.timeline)
        self.assertEqual(first.simulation.completion_counts, second.simulation.completion_counts)
        self.assertLessEqual(first.earliest, first.most_likely)
        self.assertLessEqual(first.most_likely, first.p80)
        self.assertLessEqual(first.p80, first.latest)
        self.assertEqual(first.probability_on_requested_date, 1)
        self.assertEqual(first.simulation.seed, second.simulation.seed)
        self.assertGreater(first.simulation.distinct_completions, 1)
        self.assertEqual(first.simulation.runs, 200)
        self.assertGreaterEqual(first.most_likely,(now+timedelta(hours=48)).date())
        self.assertLess(first.simulation.duration_seconds,10)

    def test_legacy_estimate_is_explicitly_marked(self):
        value={'earliest':'2026-12-20','most_likely':'2026-12-21','latest':'2026-12-22',
               'probability_on_requested_date':0.8,'assessment':'on_time','reasons':[],
               'simulation':{'runs':200,'seed':42,'factory_state_time':'2026-12-17T09:00:00Z','duration_seconds':0.1}}
        old=Estimate.model_validate(value)
        self.assertEqual(old.method,'legacy_saved_estimate')
        self.assertEqual(old.simulation.mode,'legacy')

    def test_material_release_date_precedes_route(self):
        item={'product_type':'wardrobe','dimensions_mm':{'width':3000,'height':2800,'depth':1000},
              'material':'solid_wood','finish':'painted','quantity':50,'options':[]}
        payload=OrderInput(customer={'name':'Test'},requested_date='2099-01-01',items=[item],allow_backorder=True)
        estimate,_=build_estimate(payload,[],datetime(2026,12,17,16,tzinfo=ZONE))
        self.assertIsNotNone(estimate.material_ready_date)
        self.assertGreaterEqual(datetime.fromisoformat(estimate.timeline[0]['start']).date(),estimate.material_ready_date)

    def test_confirmation_rechecks_current_capacity_and_handles_old_requested_date(self):
        from types import SimpleNamespace
        from datetime import date
        from app.main import validate_committed_date
        from app.errors import OrderError
        item={'product_type':'wardrobe','dimensions_mm':{'width':900,'height':2000,'depth':500},
              'material':'laminated_chipboard','finish':'painted','quantity':1,'options':[]}
        order=SimpleNamespace(customer={'name':'Test'},requested_date=date(2020,1,1),items=[item],allow_backorder=True)
        now=datetime(2026,12,17,16,tzinfo=ZONE)
        with self.assertRaises(OrderError) as raised:
            validate_committed_date(order,[[item] for _ in range(10)],now,date(2026,12,18))
        self.assertEqual(raised.exception.code,'date_before_schedule')
        validate_committed_date(order,[],now,date(2099,1,1))
