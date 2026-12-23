import copy
import json
import sys
import unittest
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from forecast import predict


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.request=json.loads((ROOT/'example-order.json').read_text())
        cls.result=predict(cls.request)

    def test_whole_order_respects_every_unit_and_curing(self):
        result=self.result
        self.assertEqual(len(result['timeline']),3*7)
        self.assertEqual(result['simulation']['runs'],1)
        final=datetime.fromisoformat(result['forecast_completion'])
        for row in result['timeline']:
            self.assertLessEqual(datetime.fromisoformat(row['finish']),final)
            if row['stage']=='drying':
                self.assertGreaterEqual(row['hours'],48)
                self.assertFalse(row['work_segments'])
        paths=defaultdict(list)
        for row in result['timeline']:paths[(row['item_id'],row['unit'])].append(row)
        for path in paths.values():
            for a,b in zip(path,path[1:]):
                self.assertLessEqual(datetime.fromisoformat(a['finish']),datetime.fromisoformat(b['start']))

    def test_eight_hour_shifts_and_capacity(self):
        totals=defaultdict(float)
        for row in self.result['timeline']:
            for segment in row['work_segments']:
                start=datetime.fromisoformat(segment['start']);end=datetime.fromisoformat(segment['finish'])
                self.assertLess(start.weekday(),5)
                self.assertGreaterEqual(start.hour,9)
                self.assertLessEqual(end.hour+end.minute/60+end.second/3600,17)
                totals[(row['stage'],start.date())]+=segment['hours']
        for value in totals.values():self.assertLessEqual(value,8+1e-7)
        for stage in {r['stage'] for r in self.result['timeline']}:
            events=[]
            for row in self.result['timeline']:
                if row['stage']==stage:
                    events.extend([(datetime.fromisoformat(row['start']),1),(datetime.fromisoformat(row['finish']),-1)])
            active=0;limit=2 if stage=='drying' else 1
            for _,delta in sorted(events,key=lambda e:(e[0],e[1])):
                active+=delta;self.assertLessEqual(active,limit)

    def test_passive_drying_over_weekend(self):
        request=copy.deepcopy(self.request)
        request['as_of']='2026-12-18T09:00:00+05:00'
        request['items']=request['items'][:1];request['items'][0]['units']=1
        result=predict(request)
        drying=next(r for r in result['timeline'] if r['stage']=='drying')
        start=datetime.fromisoformat(drying['start']);end=datetime.fromisoformat(drying['finish'])
        self.assertEqual(end-start,timedelta(hours=48))
        self.assertEqual(end.weekday(),6)
        packing=next(r for r in result['timeline'] if r['stage']=='packing')
        self.assertEqual(datetime.fromisoformat(packing['start']).weekday(),0)

    def test_invalid_coverage_and_missing_curing_are_rejected(self):
        for update in ('unsupported','curing','prefix','timezone'):
            request=copy.deepcopy(self.request)
            if update=='unsupported':request['items'][0]['source_item']='wardrobe'
            if update=='curing':request['coating_min_drying_hours']={}
            if update=='prefix':request['items'][0]['completed_stages']=['painting']
            if update=='timezone':request['as_of']='2026-12-17T09:00:00'
            with self.assertRaises(ValueError):predict(request)

    def test_repeated_inference_is_deterministic(self):
        self.assertEqual(self.result,predict(self.request))


if __name__=='__main__':unittest.main()
