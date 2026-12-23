"""Meaningful resource-contention checks for more than 1000 orders."""
import sys
import unittest
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from forecast import predict

class BulkTests(unittest.TestCase):
    def request(self,repeats,capacity=2):
        return {'as_of':'2026-12-17T09:00:00+05:00','order_repetitions':repeats,
                'coating_min_drying_hours':{'painted':48},'station_capacities':{'drying':capacity},
                'items':[{'id':'chair','source_item':'arm chair','units':1,'quantity_source_units':1,'finish':'painted'}]}

    def test_1001_orders_share_resources_and_keep_all_routes(self):
        result=predict(self.request(1001))
        batch=result['batch']
        self.assertEqual(batch['order_count'],1001)
        self.assertEqual(len(batch['order_completions']),1001)
        self.assertEqual(len(result['timeline']),1001*7)
        events=[]
        for event in result['timeline']:
            if event['stage']=='drying':
                self.assertGreaterEqual(event['hours'],48)
                events.extend([(datetime.fromisoformat(event['start']),1),(datetime.fromisoformat(event['finish']),-1)])
            for segment in event['work_segments']:
                start=datetime.fromisoformat(segment['start']);finish=datetime.fromisoformat(segment['finish'])
                self.assertLess(start.weekday(),5)
                self.assertEqual(start.date(),finish.date())
                self.assertGreaterEqual(start.hour,9)
                self.assertLessEqual(finish.hour+finish.minute/60+finish.second/3600,17)
        active=0
        for _,delta in sorted(events):
            active+=delta
            self.assertLessEqual(active,2)
        self.assertEqual(active,0)
        # 1001 units * 48 h / 2 finite racks: cannot clear in under 1001 days.
        self.assertGreaterEqual(batch['calendar_days_until_last'],1001)

    def test_more_drying_slots_reduce_queue_but_do_not_change_ml_prediction(self):
        one=predict(self.request(8,1));four=predict(self.request(8,4))
        self.assertGreater(one['simpy_completion'],four['simpy_completion'])
        self.assertEqual(one['ml_order_completion'],four['ml_order_completion'])

if __name__=='__main__':unittest.main()
