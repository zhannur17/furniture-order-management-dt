import unittest
from unittest.mock import patch
from datetime import datetime,timedelta
from pydantic import ValidationError
from app.catalog import PRODUCTS
from app.schemas import Item,OrderInput
from app.estimation import build_estimate
from app.factory_twin import ZONE
from app.technology import construction
from capacity_fixture import documented_test_resources

class ProductConfigurationTests(unittest.TestCase):
    def setUp(self):
        capacity_patch=patch('app.estimation.load_resources',return_value=documented_test_resources())
        capacity_patch.start()
        self.addCleanup(capacity_patch.stop)

    def item(self,kind='wardrobe',parameters=None,**overrides):
        d={'product_type':kind,'dimensions_mm':{'width':900,'height':2000,'depth':500},'material':'laminated_chipboard','finish':'painted','quantity':1,'product_parameters':parameters or {}}
        d.update(overrides);return Item.model_validate(d)

    def test_kitchen_and_wardrobe_have_different_parameters(self):
        kitchen={p['key'] for p in PRODUCTS['kitchen']['parameters_schema']};wardrobe={p['key'] for p in PRODUCTS['wardrobe']['parameters_schema']}
        self.assertIn('layout',kitchen);self.assertNotIn('layout',wardrobe)
        self.assertIn('hanging_sections',wardrobe);self.assertNotIn('hanging_sections',kitchen)
        with self.assertRaises(ValidationError):self.item('kitchen',{'hanging_sections':2})

    def test_bed_uses_sleeping_dimensions_and_kitchen_long_run_is_allowed(self):
        bed=self.item('bed',dimensions_mm={'width':1600,'height':1000,'depth':2000})
        self.assertEqual(bed.dimensions_mm.depth,2000)
        self.item('kitchen',dimensions_mm={'width':6000,'height':2400,'depth':600})
        with self.assertRaises(ValidationError):self.item('kitchen_cabinet',dimensions_mm={'width':6000,'height':2400,'depth':600})

    def test_conditional_kitchen_parameter_only_for_corner_layout(self):
        self.assertNotIn('return_length_mm',self.item('kitchen').product_parameters)
        self.assertIn('return_length_mm',self.item('kitchen',{'layout':'corner'}).product_parameters)

    def test_configuration_is_validated_not_silently_accepted(self):
        for params in ({'door_count':-1},{'door_count':2.5},{'door_system':'invalid'},{'kitchen_only':1}):
            with self.assertRaises(ValidationError):self.item(parameters=params)

    def test_more_drawers_increase_engineering_work_not_fake_learned_features(self):
        a=construction(self.item(parameters={'drawer_count':0}).model_dump());b=construction(self.item(parameters={'drawer_count':8}).model_dump())
        self.assertGreater(b['workload_factors']['assembly'],a['workload_factors']['assembly'])
        self.assertIn('NOT learned',b['basis'])

    def test_72_hour_coating_minimum_is_enforced_in_forecast(self):
        item=self.item(coating_min_drying_hours=72)
        order=OrderInput(customer={'name':'Test'},requested_date='2099-01-01',items=[item],allow_backorder=True)
        e,_=build_estimate(order,[],datetime(2026,12,17,9,tzinfo=ZONE))
        drying=next(op for op in e.timeline if op['station']=='drying')
        self.assertGreaterEqual(datetime.fromisoformat(drying['finish'])-datetime.fromisoformat(drying['start']),timedelta(hours=72))
        with self.assertRaises(ValidationError):self.item(coating_min_drying_hours=0)

    def test_completed_backlog_stages_do_not_get_simulated_again(self):
        item=self.item().model_dump();start=datetime(2026,12,17,9,tzinfo=ZONE)
        payload=OrderInput(customer={'name':'Test'},requested_date='2099-01-01',items=[self.item()],allow_backorder=True)
        full,_=build_estimate(payload,[[item] for _ in range(12)],start)
        done={**item,'_completed_stages':['cutting','assembly','puttying','sanding','painting','drying']}
        remaining,_=build_estimate(payload,[[done] for _ in range(12)],start)
        self.assertLess(remaining.scheduled_completion,full.scheduled_completion)

    def test_active_whole_order_drying_envelope_is_not_repeated_per_unit(self):
        start=datetime(2026,12,17,9,tzinfo=ZONE)
        item=self.item(quantity=1001).model_dump()
        active={**item,'_completed_stages':['cutting','assembly','puttying','sanding','painting'],'_active_stage':'drying','_active_stage_not_before':(start+timedelta(days=1002)).isoformat()}
        payload=OrderInput(customer={'name':'Test'},requested_date='2099-01-01',items=[self.item()],allow_backorder=True)
        result,_=build_estimate(payload,[[active]],start)
        self.assertLess((result.scheduled_completion-start).days,1100)
        self.assertGreaterEqual((result.scheduled_completion-start).days,1002)

if __name__=='__main__':unittest.main()
