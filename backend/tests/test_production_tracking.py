"""Production events are persisted facts, not a replay of forecast timestamps."""
import copy
import json
import os
import unittest
from datetime import datetime, timedelta, date
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault('DATABASE_URL','sqlite://')
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session
from app import db
from app.errors import OrderError
from app.production import apply_action, snapshot, mark_in_production, require_all_completed, ZONE
from app.main import ProductionUpdate, update_status
from app.factory_resources import default_resources
from app.reference_profile import reference_profile
from capacity_fixture import documented_test_resources


class ProductionTrackingTests(unittest.TestCase):
    def setUp(self):
        self.resources=documented_test_resources()
        self.capacity_patch=patch('app.production.load_resources',return_value=self.resources,create=True)
        self.capacity_patch.start()
        self.addCleanup(self.capacity_patch.stop)
        self.now=datetime(2026,12,18,16,tzinfo=ZONE)  # Friday
        self.item={'product_type':'wardrobe','dimensions_mm':{'width':900,'height':2000,'depth':500},
                   'material':'mdf','finish':'painted','quantity':2,'options':[],'coating_min_drying_hours':48}

    def order(self,status='confirmed',finish='painted'):
        item={**copy.deepcopy(self.item),'finish':finish}
        return SimpleNamespace(order_id='TEST-1',status=status,items=[item],production=None,
                               estimate={},completed_date=None)

    def through_painting(self,order):
        now=self.now
        for stage in ('cutting','assembly','puttying','sanding','painting'):
            apply_action(order,'start',stage,now)
            now+=timedelta(minutes=1)
            apply_action(order,'complete',stage,now)
        return now

    def test_estimate_is_planned_only_and_does_not_invent_execution(self):
        order=self.order('estimated')
        view=snapshot(order,self.now)
        self.assertEqual(view['tracking_source'],'manual_manager_updates')
        self.assertFalse(view['can_start'])
        self.assertTrue(all(row['started_at'] is None and row['completed_at'] is None for row in view['stages']))
        with self.assertRaises(OrderError):apply_action(order,'start','cutting',self.now)

    def test_manager_cannot_reduce_published_package_hold(self):
        profile = reference_profile()
        order = self.order()
        order.items[0].update(product_type="chair", material="solid_wood", quantity=1,
                              coating_min_drying_hours=1)
        order.estimate = {"model_info": {"resource_configuration": profile}}
        start = self.through_painting(order)
        apply_action(order, "start", "drying", start)
        self.assertEqual(order.production["coating_min_drying_hours"], 24)
        with self.assertRaises(OrderError):
            apply_action(order, "complete", "drying", start + timedelta(hours=24))
        apply_action(order, "complete", "drying", start + timedelta(hours=24, minutes=25))
        self.assertEqual(order.production["current_stage"], "packing")

    def catalog_order(self):
        order = self.order()
        order.items[0].update(
            product_type="dining_table", material="solid_wood", quantity=7,
            dimensions_mm={"width": 2000, "height": 700, "depth": 600},
            product_parameters={"top_shape": "oval", "extendable": True, "seats": 4},
            coating_min_drying_hours=24,
        )
        order.estimate = {"model_info": {
            "resource_configuration": reference_profile(),
            "catalog_planning": True,
            "stage_predictions_minutes": {"drying": 240},
        }}
        return order

    def test_seven_tables_require_one_continuous_hold_and_weekday_packing(self):
        order = self.catalog_order()
        start = self.through_painting(order)
        view = apply_action(order, "start", "drying", start)
        self.assertEqual(view["drying_ambient_units"], 7)
        self.assertEqual(view["drying_tunnel_units"], 0)
        self.assertIsNone(view["drying_stage_capacity"])
        self.assertEqual(view["drying_stage_min_elapsed_hours"], 24)
        deadline = start + timedelta(hours=24)
        with self.assertRaises(OrderError):
            apply_action(order, "complete", "drying", deadline - timedelta(seconds=1))
        view = apply_action(order, "complete", "drying", deadline)
        self.assertEqual(view["current_stage"], "packing")
        self.assertFalse(view["can_start"])
        monday = datetime(2026, 12, 21, 9, tzinfo=ZONE)
        apply_action(order, "start", "packing", monday)
        apply_action(order, "complete", "packing", monday + timedelta(minutes=8))
        self.assertEqual(order.status, "completed")

    def test_mixed_drying_follows_last_chair_batch_or_longest_ambient_hold(self):
        for ambient_hours in (36, 120):
            with self.subTest(ambient_hours=ambient_hours):
                order = self.catalog_order()
                order.items[0]["coating_min_drying_hours"] = ambient_hours
                order.items.extend([
                    {"product_type": "chair", "material": "solid_wood", "finish": "painted",
                     "quantity": 51, "coating_min_drying_hours": 1},
                    {"product_type": "wardrobe", "material": "mdf", "finish": "raw", "quantity": 70},
                ])
                self.through_painting(order)
                start = self.now.replace(minute=30)
                # The first staffed batch ends on Friday at 16:55. The second
                # ends on Monday at 09:25 and is followed by a 24-hour hold.
                chair_end = datetime(2026, 12, 22, 9, 25, tzinfo=ZONE)
                deadline = max(start + timedelta(hours=ambient_hours), chair_end)
                view = apply_action(order, "start", "drying", start)
                self.assertEqual(view["drying_stage_units"], 58)
                self.assertEqual(view["drying_tunnel_units"], 51)
                self.assertEqual(view["drying_ambient_units"], 7)
                self.assertIsNone(view["drying_stage_capacity"])
                self.assertEqual(datetime.fromisoformat(view["stages"][5]["not_before"]), deadline)
                with self.assertRaises(OrderError):
                    apply_action(order, "complete", "drying", deadline - timedelta(seconds=1))
                apply_action(order, "complete", "drying", deadline)

    def test_ambient_holds_use_saved_durations_without_borrowing_chair_lacquer(self):
        for finish, material in (("veneer", "solid_wood"), ("painted", "mdf")):
            with self.subTest(finish=finish, material=material):
                order = self.catalog_order()
                order.items[0].update(product_type="chair", finish=finish, material=material,
                                      coating_min_drying_hours=2)
                view = snapshot(order, self.now)
                self.assertEqual(view["coating_min_drying_hours"], 2)
                self.assertEqual(view["drying_stage_min_elapsed_hours"], 4)
                order.estimate["timeline"] = [
                    {"station": "drying", "phase": "ambient", "hours": hours}
                    for hours in (4.5, 6, 5)
                ]
                self.assertEqual(snapshot(order, self.now)["drying_stage_min_elapsed_hours"], 6)

    def test_legacy_unsupported_order_requires_catalog_recalculation(self):
        order = self.catalog_order()
        del order.estimate["model_info"]["catalog_planning"]
        view = snapshot(order, self.now)
        self.assertTrue(view["drying_capacity_missing"])
        self.assertIsNone(view["drying_stage_min_elapsed_hours"])

    def test_sequential_route_no_status_bypass(self):
        order=self.order()
        mark_in_production(order,self.now)
        self.assertTrue(all(row['status']=='pending' for row in order.production['stages']))
        with self.assertRaises(OrderError):apply_action(order,'start','painting',self.now)
        with self.assertRaises(OrderError):apply_action(order,'complete','cutting',self.now)
        with self.assertRaises(OrderError):require_all_completed(order)
        apply_action(order,'start','cutting',self.now)
        self.assertEqual(order.status,'in_production')
        self.assertEqual(order.production['current_stage'],'cutting')

    def test_drying_cannot_complete_before_configured_actual_wait(self):
        order=self.order()
        now=self.through_painting(order)
        apply_action(order,'start','drying',now)
        deadline=now+timedelta(hours=48)
        self.assertEqual(datetime.fromisoformat(order.production['stages'][5]['not_before']),deadline)
        with self.assertRaises(OrderError) as raised:
            apply_action(order,'complete','drying',deadline-timedelta(seconds=1))
        self.assertEqual(raised.exception.code,'drying_not_finished')
        self.assertEqual(order.production['stages'][5]['status'],'active')
        apply_action(order,'complete','drying',deadline)  # Sunday: passive cure ends
        view=snapshot(order,deadline)
        self.assertFalse(view['can_start'])  # packing waits until working shift
        monday=datetime(2026,12,21,9,tzinfo=ZONE)
        apply_action(order,'start','packing',monday)
        apply_action(order,'complete','packing',monday+timedelta(minutes=15))
        self.assertEqual(order.status,'completed')
        self.assertEqual(order.completed_date,monday.date())
        self.assertEqual(order.production['percent_complete'],100)
        require_all_completed(order)

    def test_no_fabricated_history_for_legacy_completed_orders(self):
        order=self.order('completed')
        view=snapshot(order,self.now)
        self.assertTrue(view['legacy_untracked'])
        self.assertIsNone(view['current_stage'])
        self.assertFalse(view['can_start'])
        self.assertTrue(all(row['started_at'] is None and row['completed_at'] is None for row in view['stages']))

    def test_raw_route_skips_coating_and_can_finish_after_its_required_stages(self):
        order=self.order(finish='raw')
        self.assertEqual([r['stage'] for r in snapshot(order,self.now)['stages']],['cutting','assembly','packing'])
        now=self.now
        for stage in ('cutting','assembly','packing'):
            apply_action(order,'start',stage,now)
            now+=timedelta(minutes=1)
            apply_action(order,'complete',stage,now)
        self.assertEqual(order.status,'completed')

    def test_outside_shift_does_not_start_a_worker_operation(self):
        order=self.order()
        saturday=datetime(2026,12,19,10,tzinfo=ZONE)
        with self.assertRaises(OrderError) as raised:apply_action(order,'start','cutting',saturday)
        self.assertEqual(raised.exception.code,'stage_not_ready')
        self.assertIsNone(order.production['stages'][0]['started_at'])

    def test_json_roundtrip_preserves_exact_recorded_timestamps(self):
        order=self.order()
        apply_action(order,'start','cutting',self.now)
        order.production=json.loads(json.dumps(order.production))
        view=snapshot(order,self.now+timedelta(hours=1))
        self.assertEqual(view['stages'][0]['started_at'],self.now.isoformat())
        self.assertIsNone(view['stages'][0]['completed_at'])

    def test_nullable_add_column_migration_keeps_existing_rows(self):
        engine=create_engine('sqlite://')
        with engine.begin() as connection:
            connection.execute(text('CREATE TABLE furniture_orders (order_id TEXT PRIMARY KEY, status TEXT, items JSON)'))
            connection.execute(text("INSERT INTO furniture_orders VALUES ('KEEP-1','confirmed','[]')"))
        with patch.object(db,'engine',engine),patch.object(db,'LOCAL_SQLITE',True):
            db.initialize_schema()
            db.initialize_schema()  # safe to repeat after restart
        with engine.connect() as connection:
            self.assertIn('production',{c['name'] for c in inspect(connection).get_columns('furniture_orders')})
            self.assertEqual(connection.execute(text('SELECT order_id,production FROM furniture_orders')).one(),('KEEP-1',None))
        engine.dispose()

    def test_saved_events_survive_new_session_and_completed_prefix_is_removed_from_backlog(self):
        engine=create_engine('sqlite://')
        with patch.object(db,'engine',engine),patch.object(db,'LOCAL_SQLITE',True):
            db.initialize_schema()
        with Session(engine) as session:
            order=db.Order(order_id='TEST-DB',created_at=self.now,customer={'name':'Test'},requested_date=date(2099,1,1),
                           items=[self.item],allow_backorder=True,status='confirmed',estimate={},comparison=None,
                           committed_date=date(2099,1,1),confirmed_at=self.now,completed_date=None)
            session.add(order)
            apply_action(order,'start','cutting',self.now)
            apply_action(order,'complete','cutting',self.now+timedelta(minutes=1))
            session.commit()
        with Session(engine) as session:
            saved=session.get(db.Order,'TEST-DB')
            self.assertEqual(saved.production['stages'][0]['status'],'completed')
            self.assertEqual(saved.production['stages'][0]['completed_at'],(self.now+timedelta(minutes=1)).isoformat())
            items=db.active_items(session)
            self.assertEqual(items[0][0]['_completed_stages'],['cutting'])
            self.assertNotIn('_completed_stages',saved.items[0])  # no mutation of stored item data
        engine.dispose()

    def test_patch_completed_cannot_bypass_drying_guard(self):
        order=self.order(status='in_production')
        class FakeSession:
            def begin(self):return self
            def __enter__(self):return self
            def __exit__(self,*args):return False
        with patch('app.main.get_order',return_value=order),patch('app.main.lock_workload'),patch('app.main.utc_now',return_value=self.now):
            with self.assertRaises(OrderError) as raised:
                update_status('TEST-1',ProductionUpdate(status='completed'),FakeSession())
        self.assertEqual(raised.exception.code,'production_incomplete')
        self.assertEqual(order.status,'in_production')

    def test_1001_units_cannot_all_finish_drying_in_48_hours_with_two_racks(self):
        order=self.order()
        order.items[0]['quantity']=1001
        now=self.through_painting(order)
        apply_action(order,'start','drying',now)
        view=snapshot(order,now)
        self.assertEqual(view['drying_stage_capacity'],2)
        self.assertEqual(view['drying_stage_units'],1001)
        self.assertGreaterEqual(view['drying_stage_min_elapsed_hours']/24,1001)
        self.assertGreaterEqual((datetime.fromisoformat(view['stages'][5]['not_before'])-now).total_seconds()/86400,1001)
        with self.assertRaises(OrderError):apply_action(order,'complete','drying',now+timedelta(hours=48))

    def test_custom_floor_and_saved_larger_per_unit_span_are_both_respected(self):
        order=self.order()
        order.items[0]['quantity']=5
        order.items[0]['coating_min_drying_hours']=12
        order.estimate={'model_info':{'station_capacities':{'drying':2},'resource_configuration':self.resources},'timeline':[
            {'station':'drying','start':self.now.isoformat(),'finish':(self.now+timedelta(hours=48)).isoformat()}]}
        now=self.through_painting(order)
        apply_action(order,'start','drying',now)
        # 5 units * 12 h, 2 slots => >=36 h, while the saved planned envelope is 48 h.
        self.assertEqual(order.production['coating_min_drying_hours'],12)
        self.assertEqual(order.production['drying_stage_min_elapsed_hours'],48)
        with self.assertRaises(OrderError):apply_action(order,'complete','drying',now+timedelta(hours=36))

    def test_unknown_drying_capacity_never_falls_back_to_old_two_slots_or_cached_deadline(self):
        order=self.order()
        now=self.through_painting(order)
        apply_action(order,'start','drying',now)
        recorded_start=order.production['stages'][5]['started_at']
        # A formerly calculated envelope is stored, but its inventory is now unsupported.
        self.assertEqual(order.production['drying_stage_capacity'],2)
        with patch('app.production.load_resources',return_value=default_resources()):
            view=snapshot(order,now+timedelta(days=3000))
            self.assertTrue(view['drying_capacity_missing'])
            self.assertIsNone(view['drying_stage_capacity'])
            self.assertIsNone(view['drying_stage_min_elapsed_hours'])
            self.assertIsNone(view['stages'][5]['not_before'])
            self.assertEqual(view['stages'][5]['started_at'],recorded_start)
            self.assertFalse(view['can_complete'])
            with self.assertRaises(OrderError):
                apply_action(order,'complete','drying',now+timedelta(days=3000))
        self.assertEqual(order.production['stages'][5]['status'],'active')
        self.assertIsNone(order.production['stages'][5]['completed_at'])

    def test_drying_does_not_reuse_timeline_from_a_different_inventory_source(self):
        order=self.order()
        order.items[0].update(quantity=5,coating_min_drying_hours=12)
        old_inventory=copy.deepcopy(self.resources)
        old_inventory['evidence_note']='TEST FIXTURE ONLY: an older, different inventory reference.'
        order.estimate={'model_info':{'station_capacities':{'drying':2},'resource_configuration':old_inventory},
                        'timeline':[{'station':'drying','start':self.now.isoformat(),
                                     'finish':(self.now+timedelta(days=1000)).isoformat()}]}
        now=self.through_painting(order)
        apply_action(order,'start','drying',now)
        self.assertEqual(order.production['drying_stage_min_elapsed_hours'],36)
        self.assertEqual(order.production['drying_stage_capacity'],2)

if __name__=='__main__':unittest.main()
