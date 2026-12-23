"""Checks for the Kazakhstan reference workshop's offline holiday list."""
import json
import unittest
from datetime import date, timedelta

from app.work_calendar import calendar_info, holiday_dates


class WorkCalendarTests(unittest.TestCase):
    def test_weekdays_after_applying_2026_holiday_list(self):
        days = (date(2026, 1, 1) + timedelta(days=i) for i in range(365))
        count = sum(d.weekday() < 5 and d not in holiday_dates() for d in days)
        self.assertEqual(count, 247)
        self.assertIn(date(2026, 5, 27), holiday_dates())
        self.assertNotIn(date(2026, 3, 16), holiday_dates())
        self.assertNotIn(date(2026, 8, 31), holiday_dates())

    def test_new_year_boundary(self):
        self.assertNotIn(date(2026, 12, 31), holiday_dates())
        days = [date(2027, 1, i) for i in range(1, 9)]
        self.assertEqual([d.day for d in days if d.weekday() < 5 and d not in holiday_dates()],
                         [5, 6, 8])

    def test_march_2027_observed_nauryz_and_constitution_day(self):
        self.assertEqual(sorted(d.day for d in holiday_dates() if (d.year, d.month) == (2027, 3)),
                         [8, 15, 21, 22, 23, 24])

    def test_may_2027_observed_days_and_later_fixed_holidays(self):
        dates = sorted(d for d in holiday_dates() if d.year == 2027 and d.month >= 4)
        self.assertEqual([(d.month, d.day) for d in dates if d.weekday() < 5],
                         [(5, 3), (5, 7), (5, 10), (7, 6), (10, 25), (12, 16)])
        self.assertEqual([d for d in dates if d.weekday() >= 5],
                         [date(2027, 5, 1), date(2027, 5, 9)])

    def test_coverage_and_metadata(self):
        self.assertIsInstance(holiday_dates(), frozenset)
        info = json.loads(json.dumps(calendar_info()))
        self.assertEqual(info["holiday_dates"], sorted(d.isoformat() for d in holiday_dates()))
        self.assertTrue(all("2026-01-01" <= d <= "2027-12-31" for d in info["holiday_dates"]))
        self.assertEqual(info["coverage_end"], "2027-12-31")
        self.assertIn("Qurban Ait", info["limitations"])
        self.assertIn("working Saturdays", info["limitations"])
        self.assertTrue(info["sources"])
