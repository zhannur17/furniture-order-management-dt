import copy
import unittest
from unittest.mock import patch
from collections import defaultdict
from datetime import datetime, timedelta

from app.estimation import build_estimate
from app.factory_twin import ZONE
from app.ml_duration import learned_durations, ModelUnavailable
from app.schemas import OrderInput
from capacity_fixture import documented_test_resources

class HybridForecastTests(unittest.TestCase):
    def setUp(self):
        self.resources = documented_test_resources()
        self.capacity_patch = patch('app.estimation.load_resources', return_value=self.resources)
        self.capacity_patch.start()
        self.addCleanup(self.capacity_patch.stop)
        self.now=datetime(2026,12,17,9,tzinfo=ZONE)
        self.item={'product_type':'wardrobe','dimensions_mm':{'width':900,'height':2000,'depth':500},
                   'material':'laminated_chipboard','finish':'painted','quantity':1,'options':[]}

    def order(self,quantity=1,date='2099-01-01'):
        item={**self.item,'quantity':quantity}
        return OrderInput(customer={'name':'Hybrid verification'},requested_date=date,items=[item],allow_backorder=True)

    def test_trained_predictions_actually_control_the_completion_date(self):
        normal,_=build_estimate(self.order(),[],self.now)
        durations,meta=learned_durations()
        slower=copy.deepcopy(durations);slower['cutting']=60*80
        with patch('app.estimation.learned_durations',return_value=(slower,copy.deepcopy(meta))):
            changed,_=build_estimate(self.order(),[],self.now)
        self.assertEqual(normal.method,'ml_simpy_hybrid')
        self.assertFalse(normal.model_info['historical_total_leadtime_model_used'])
        self.assertGreater(changed.scheduled_completion,normal.scheduled_completion)
        cut=next(op for op in normal.timeline if op['station']=='cutting')
        self.assertGreater(cut['hours'], 0)
        self.assertEqual(normal.model_info['stage_predictions_minutes']['cutting'], durations['cutting'])

    def test_requested_date_does_not_change_prediction(self):
        early,_=build_estimate(self.order(date='2027-01-01'),[],self.now)
        late,_=build_estimate(self.order(),[],self.now)
        self.assertEqual(early.scheduled_completion,late.scheduled_completion)

    def test_existing_orders_delay_the_same_new_order(self):
        empty,_=build_estimate(self.order(),[],self.now)
        busy,_=build_estimate(self.order(),[[self.item] for _ in range(8)],self.now)
        self.assertGreater(busy.scheduled_completion,empty.scheduled_completion)
        self.assertEqual(busy.model_info['backlog_orders'],8)

    def test_every_unit_finishes_before_the_single_order_date(self):
        estimate,_=build_estimate(self.order(quantity=3),[],self.now)
        self.assertEqual(len(estimate.timeline),21)
        self.assertEqual(estimate.production_summary['units'],3)
        self.assertEqual(estimate.scheduled_completion,max(datetime.fromisoformat(op['finish']) for op in estimate.timeline))
        for op in estimate.timeline:
            if op['station']=='drying':self.assertGreaterEqual(op['hours'],48)
        daily=defaultdict(float)
        for op in estimate.timeline:
            for seg in op['work_segments']:
                daily[op['station'],seg['start'][:10]]+=seg['hours']
        self.assertTrue(all(hours<=8+1e-7 for hours in daily.values()))

    def test_no_formula_fallback_when_model_is_unavailable(self):
        with patch('app.estimation.learned_durations',side_effect=ModelUnavailable('missing')):
            with self.assertRaises(ModelUnavailable):build_estimate(self.order(),[],self.now)

    def test_1001_units_are_scheduled_not_one_whole_batch_in_one_drying_slot(self):
        # Explicit legacy stress fixture: two slots, one unit per rack.
        resources=copy.deepcopy(self.resources)
        estimate,_=build_estimate(self.order(quantity=1001),[],self.now,resources=resources,plan_capacity=False)
        self.assertEqual(estimate.production_summary['units'],1001)
        self.assertEqual(len(estimate.timeline),7007)
        self.assertGreaterEqual((estimate.scheduled_completion-self.now).total_seconds()/86400,1001)

if __name__=='__main__':unittest.main()
