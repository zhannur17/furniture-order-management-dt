"""A published research profile enables a conditional, complete chair forecast.

The fixture is the explicit composite reference itself, not an assertion that
these separate published sources describe one observed factory.
"""
from copy import deepcopy
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault('DATABASE_URL','sqlite://')
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import db
from app.estimation import build_estimate
from app.factory_resources import capacities, is_documented, load_resources, normalize_resources
from app.factory_twin import ZONE
from app.reference_profile import PROFILE_ID, reference_profile, is_reference_profile
from app.schemas import OrderInput


class ReferenceProfileTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,17,9,tzinfo=ZONE)
        # Validate requested dates against the same clock as the historical simulation.
        clock = self.enterContext(patch('app.schemas.datetime', wraps=datetime))
        clock.now.side_effect = lambda tz=None: self.now.astimezone(tz)
        self.config=reference_profile()

    def order(self,quantity=1,*,requested='2027-02-03',floor=24,finish='painted'):
        return OrderInput(customer={'name':'Reference profile regression'},requested_date=requested,
            items=[{'product_type':'chair','dimensions_mm':{'width':450,'height':650,'depth':700},
                    'material':'solid_wood','finish':finish,'quantity':quantity,
                    'coating_min_drying_hours':floor}])

    def estimate(self,quantity=1,**options):
        return build_estimate(self.order(quantity,**options),[],self.now,resources=self.config)[0]

    def test_source_inventory_and_choices_do_not_forge_manager_confirmation(self):
        self.assertTrue(is_reference_profile(self.config))
        self.assertTrue(is_documented(self.config))
        self.assertFalse(self.config['confirmed_by_manager'])
        self.assertTrue(self.config['not_actual_factory'])
        self.assertFalse(self.config['accuracy_verified'])
        self.assertEqual([self.config['stations'][s]['machines'] for s in ('cutting','assembly','painting')],[4,2,3])
        self.assertTrue(all(self.config['stations'][s]['machines'] is None for s in ('puttying','sanding','packing')))
        self.assertEqual(self.config['drying_mode'],'batch_tunnel')
        self.assertEqual(self.config['units_per_rack'],50)
        self.assertEqual(self.config['drying_cycle_minutes'],25)
        self.assertEqual(self.config['packing_min_hours'],24)
        self.assertIsNone(self.config['holding_capacity'])
        self.assertEqual(len(self.config['sources']),3)

    def test_tampered_counts_are_not_accepted_as_the_published_profile(self):
        modified=deepcopy(self.config)
        modified['drying_racks']=8
        self.assertFalse(is_reference_profile(modified))
        self.assertFalse(is_documented(modified))
        # A known profile selector resolves the immutable published definition;
        # arbitrary extra quantities do not override that definition.
        restored=normalize_resources(modified)
        self.assertEqual(restored['drying_racks'],1)
        self.assertTrue(is_reference_profile(restored))

    def test_saved_selector_loads_the_reference_without_old_default_counts(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'resources.json'
            path.write_text(json.dumps({'profile_id':PROFILE_ID,'revision':7}),encoding='utf8')
            with patch.dict(os.environ,{'SYLVA_FACTORY_RESOURCES_FILE':str(path)}):
                config=load_resources()
            self.assertTrue(is_reference_profile(config))
            self.assertEqual(config['revision'],7)
            self.assertNotIn('unverified_legacy_configuration_discarded',config)
            self.assertFalse(config['confirmed_by_manager'])

    def test_manual_stages_have_worker_constraints_without_fabricated_machine_inventory(self):
        effective,workers=capacities(self.config)
        for stage in ('puttying','sanding','packing'):
            self.assertIsNone(self.config['stations'][stage]['machines'])
            self.assertEqual(effective[stage],workers[stage])
        self.assertEqual(workers['drying'],1)

    def test_thousand_chairs_have_a_conditional_full_completion_date(self):
        estimate=self.estimate(1000)
        self.assertIsNotNone(estimate.scheduled_completion)
        self.assertEqual(estimate.method,'ml_simpy_hybrid')
        self.assertTrue(estimate.model_info['reference_profile'])
        self.assertTrue(estimate.model_info['conditional_forecast'])
        self.assertEqual(estimate.deadline_plan['status'],'reference_profile')
        self.assertIsNone(estimate.deadline_plan['candidate'])
        self.assertEqual(estimate.production_summary['units'],1000)
        self.assertEqual(sum(event['station']=='packing' for event in estimate.timeline),1000)
        self.assertEqual(estimate.scheduled_completion,max(datetime.fromisoformat(event['finish']) for event in estimate.timeline))
        self.assertIsNone(estimate.production_summary['holding_capacity_observed'])
        self.assertGreater(estimate.production_summary['required_peak_holding_chairs'],0)
        self.assertLess(estimate.simulation.duration_seconds,10)
        self.assertFalse(estimate.model_info['end_to_end_accuracy_verified'])

    def test_packing_floor_is_outside_the_tunnel_and_bigger_order_floor_is_kept(self):
        estimate=self.estimate(floor=72)
        tunnel=next(row for row in estimate.timeline if row.get('phase')=='tunnel')
        hold=next(row for row in estimate.timeline if row.get('phase')=='post_cure')
        packing=next(row for row in estimate.timeline if row['station']=='packing')
        self.assertEqual(datetime.fromisoformat(tunnel['finish'])-datetime.fromisoformat(tunnel['start']),timedelta(minutes=25))
        self.assertEqual(hold['start'],tunnel['finish'])
        self.assertGreaterEqual(datetime.fromisoformat(packing['start']),datetime.fromisoformat(tunnel['finish'])+timedelta(hours=72))

    def test_requested_date_is_a_constraint_and_does_not_move_the_forecast(self):
        before=self.estimate(requested='2026-12-18',floor=72)
        later=self.estimate(requested='2099-01-01',floor=72)
        self.assertEqual(before.scheduled_completion,later.scheduled_completion)
        self.assertFalse(before.deadline_plan['requested_date_feasible'])
        self.assertEqual(before.deadline_plan['recommended_commitment'], before.p80.isoformat())

    def test_wardrobe_is_not_fitted_into_a_fifty_chair_tunnel(self):
        request=OrderInput(customer={'name':'Unsupported wardrobe'},requested_date='2027-02-03',
            items=[{'product_type':'wardrobe','dimensions_mm':{'width':900,'height':2000,'depth':500},
                    'material':'mdf','finish':'painted','quantity':1}])
        estimate,comparison=build_estimate(request,[],self.now,resources=self.config)
        self.assertEqual(estimate.scheduled_completion.date(), estimate.p80)
        self.assertEqual(estimate.deadline_plan['status'], 'catalog_planning')
        self.assertTrue(estimate.model_info['catalog_planning'])
        self.assertIsNone(estimate.model_info['station_capacities']['drying'])
        self.assertEqual(estimate.simulation.runs, 200)
        self.assertEqual([event['phase'] for event in estimate.timeline if event['station'] == 'drying'], ['ambient'])
        self.assertIsNone(comparison)

    def test_raw_chair_has_no_fictitious_tunnel_or_curing_operations(self):
        estimate=self.estimate(finish='raw',floor=0)
        self.assertFalse(any(event['station']=='drying' for event in estimate.timeline))
        self.assertEqual(estimate.production_summary['batch_count'],0)
        self.assertEqual(estimate.production_summary['required_peak_holding_chairs'],0)

    def test_reference_queue_excludes_preexisting_actual_factory_orders(self):
        engine=create_engine('sqlite://')
        db.Base.metadata.create_all(engine)
        item=self.order().items[0].model_dump(mode='json')
        with Session(engine) as session:
            for suffix,profile in [('actual',{}),('research',{'profile_id':PROFILE_ID})]:
                session.add(db.Order(order_id='QUEUE-'+suffix,created_at=self.now,
                    customer={'name':suffix},requested_date=self.now.date()+timedelta(days=60),
                    items=[deepcopy(item)],allow_backorder=True,status='confirmed',
                    estimate={'model_info':{'resource_configuration':profile}},comparison=None,
                    committed_date=self.now.date()+timedelta(days=60),confirmed_at=self.now,
                    completed_date=None,production=None))
            session.commit()
            result=db.active_items(session,profile_id=PROFILE_ID)
            self.assertEqual(len(result),1)
            actual=db.active_items(session,exclude_profiles=True)
            self.assertEqual(len(actual),1)
            self.assertEqual(session.query(db.Order).count(),2)
        engine.dispose()

    def test_active_curing_backlog_is_in_the_reported_external_holding_requirement(self):
        booked=self.order(100).items[0].model_dump()
        booked.update(_completed_stages=['cutting','assembly','puttying','sanding','painting'],
            _active_stage='drying',_active_stage_not_before=(self.now+timedelta(hours=72)).isoformat())
        target=self.order(finish='raw',floor=0)
        estimate,_=build_estimate(target,[[booked]],self.now,resources=self.config)
        self.assertGreaterEqual(estimate.production_summary['required_peak_holding_chairs'],100)

    def test_research_tunnel_is_not_assigned_to_a_legacy_actual_order(self):
        from app.production import drying_envelope
        order=SimpleNamespace(items=[self.order().items[0].model_dump()],estimate={'model_info':{}},
            production=None,status='confirmed')
        with patch('app.production.load_resources',return_value=self.config):
            view=drying_envelope(order)
        self.assertIsNone(view['drying_stage_capacity'])
        self.assertTrue(view['drying_capacity_missing'])


if __name__=='__main__':unittest.main()
