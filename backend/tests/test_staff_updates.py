"""Order-level staff reports use the same working windows as the reference forecast."""
import os
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

os.environ.setdefault('DATABASE_URL', 'sqlite://')
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import db
from app.errors import OrderError
from app.main import StageUpdate, change_production, read_production
from app.production import ZONE, apply_action, snapshot
from app.reference_profile import reference_profile
from app.reference_twin import simulate_reference


def fixture(order_id='TEST-1', quantity=1):
    start = datetime(2026, 12, 23, 10, tzinfo=ZONE)
    chair = dict(product_type='chair', material='solid_wood', finish='painted',
                 quantity=quantity, coating_min_drying_hours=24)
    return db.Order(order_id=order_id, created_at=start, customer={'name':'Test'},
                    requested_date=date(2099,1,1), items=[chair], allow_backorder=True,
                    status='confirmed', committed_date=date(2099,1,1), confirmed_at=start,
                    estimate={'model_info':{'resource_configuration':reference_profile()}})


class StaffCalendarTests(unittest.TestCase):
    def test_holiday_then_cutting_setup_and_break(self):
        order=fixture()
        holiday=datetime(2027,1,1,10,tzinfo=ZONE)
        opening=datetime(2027,1,5,9,50,tzinfo=ZONE)
        for attempt in (holiday, opening-timedelta(minutes=1)):
            result=snapshot(order, attempt)
            self.assertFalse(result['can_start'])
            self.assertEqual(result['stages'][0]['not_before'], opening.isoformat())
            with self.assertRaises(OrderError):
                apply_action(order, 'start', 'cutting', attempt)
        apply_action(order,'start','cutting',opening,resource_ids=['band_saw'])
        lunch=opening.replace(hour=13,minute=10)
        resumed=lunch.replace(minute=50)
        self.assertEqual(snapshot(order,lunch)['stages'][0]['paused_until'],resumed.isoformat())
        for action,devices in [('complete',None), ('assign',['table_saw'])]:
            with self.assertRaises(OrderError):
                apply_action(order,action,'cutting',lunch,resource_ids=devices)
        result=apply_action(order,'complete','cutting',resumed)
        self.assertEqual(result['current_stage'],'assembly')
        self.assertNotIn('paused_until', result['stages'][0])
        self.assertTrue(result['can_start'])

    def test_staffed_finish_cannot_precede_start_and_can_coincide_with_shift_end(self):
        order=fixture()
        start=datetime(2026,12,23,16,15,tzinfo=ZONE)
        apply_action(order,'start','cutting',start)
        with self.assertRaises(OrderError):
            apply_action(order,'complete','cutting',start)
        self.assertFalse(snapshot(order,start.replace(hour=17))['can_complete'])
        end=start.replace(hour=17,minute=0)
        view=apply_action(order,'complete','cutting',end)
        self.assertFalse(view['can_start'])
        self.assertEqual(view['stages'][1]['not_before'],datetime(2026,12,24,9,5,tzinfo=ZONE).isoformat())

    def test_tunnel_cannot_cross_lunch_or_holidays_and_matches_simpy(self):
        for start in (datetime(2026,12,24,12,30,tzinfo=ZONE), datetime(2026,12,31,16,30,tzinfo=ZONE)):
            with self.subTest(start=start):
                order=fixture(quantity=51)
                t=start-timedelta(hours=1)
                for stage in ('cutting','assembly','puttying','sanding','painting'):
                    apply_action(order,'start',stage,t)
                    t+=timedelta(minutes=5)
                    apply_action(order,'complete',stage,t)
                with self.assertRaises(OrderError):
                    apply_action(order,'start','drying',start+timedelta(minutes=10))
                view=apply_action(order,'start','drying',start)
                jobs=[{'id':i, 'hours':{'drying':1}, 'cure_hours':24} for i in range(51)]
                result, _=simulate_reference(jobs,start,reference_profile(),production_calendar=True)
                finish=max(r['finish'] for r in result.values())
                self.assertEqual(view['stages'][5]['not_before'],finish.isoformat())
                apply_action(order,'complete','drying',finish)

    def test_distinct_stage_devices_only(self):
        now=datetime(2026,12,23,10,tzinfo=ZONE)
        for ids in (['band_saw','band_saw'], ['spray_gun_1'], ['unknown']):
            with self.assertRaises(OrderError) as caught:
                apply_action(fixture(),'start','cutting',now,resource_ids=ids)
            self.assertEqual(caught.exception.code,'invalid_workstations')
        with self.assertRaises(OrderError) as caught:
            apply_action(fixture(),'start','cutting',now,resource_ids=['band_saw','table_saw','planer'])
        self.assertEqual(caught.exception.code,'worker_limit')

    def test_reports_share_capacity_and_persist_per_order_after_reloading(self):
        engine=create_engine('sqlite://')
        self.addCleanup(engine.dispose)
        now=datetime(2026,12,23,10,tzinfo=ZONE)
        def send(key,action,ids=None):
            nonlocal now
            now+=timedelta(minutes=1)
            payload=StageUpdate(stage='cutting',action=action,resource_ids=ids)
            with Session(engine) as session, patch('app.main.utc_now',return_value=now):
                return change_production(key,payload,session)

        with patch.object(db,'engine',engine),patch.object(db,'LOCAL_SQLITE',True):
            db.initialize_schema()
            with Session(engine) as session:
                session.add_all([fixture('TEST-1'),fixture('TEST-2')])
                session.commit()
            send('TEST-1','start',['band_saw'])
            with self.assertRaises(OrderError) as caught:
                send('TEST-2','start',['band_saw'])
            self.assertEqual(caught.exception.code,'workstation_busy')
            send('TEST-2','start',['table_saw'])
            with self.assertRaises(OrderError) as caught:
                send('TEST-1','assign',['band_saw','planer'])
            self.assertEqual(caught.exception.code,'worker_limit')
            send('TEST-1','complete')
            send('TEST-2','assign',['band_saw','planer'])
            with Session(engine) as session, patch('app.main.utc_now',return_value=now):
                first=read_production('TEST-1',session)
                second=read_production('TEST-2',session)
            self.assertEqual(first['current_stage'],'assembly')
            self.assertEqual(first['stages'][0]['resource_ids'],['band_saw'])
            self.assertEqual(second['current_stage'],'cutting')
            self.assertEqual(second['stages'][0]['status'],'active')
            self.assertEqual(second['stages'][0]['resource_ids'],['band_saw','planer'])
            self.assertEqual(second['stages'][0]['resource_history'][0]['resource_ids'],['table_saw'])
            self.assertEqual(send('TEST-2','assign',[])['stages'][0]['resource_ids'],[])


if __name__ == '__main__':
    unittest.main()
