"""Queue formulas, calendar, forecast hygiene and agreement between Python and the browser."""

import json
import shutil
import subprocess
import unittest
from datetime import date, timedelta

from pipeline import phones
from pipeline.source import ROOT


class QueueFormulas(unittest.TestCase):
    def test_erlang_c_matches_the_standard_worked_example(self):
        # 100 calls per half hour, 3 minutes each, 14 agents: 88.8% within 20 seconds, 7.8 second average wait.
        r = phones.erlang_c(200, 180, 14)
        self.assertAlmostEqual(r["in_time"], 0.888, places=3)
        self.assertAlmostEqual(r["wait"], 7.8, places=1)
        self.assertEqual(phones.erlang_c(200, 180, 10)["in_time"], 0.0)

    def test_endless_patience_turns_erlang_a_into_erlang_c(self):
        self.assertAlmostEqual(phones.erlang_a(200, 180, 14, 1e9)["wait"], phones.erlang_c(200, 180, 14)["wait"], places=3)

    def test_people_who_leave_plus_people_served_equals_people_who_called(self):
        # Agents can never answer more than they have time for, however long the queue.
        r = phones.erlang_a(200, 180, 5, 300)
        self.assertLessEqual((1 - r["gave_up"]) * 200 * 180 / 3600, 5 + 1e-9)
        self.assertAlmostEqual(r["gave_up"], r["wait"] / 300)

    def test_staffing_is_the_fewest_that_meets_the_limit(self):
        n = phones.agents_for(170, 360, 1400, 0.05)
        self.assertLessEqual(phones.erlang_a(170, 360, n, 1400)["gave_up"], 0.05)
        self.assertGreater(phones.erlang_a(170, 360, n - 1, 1400)["gave_up"], 0.05)
        self.assertEqual(phones.agents_for(0, 360, 1400, 0.05), 0)

    def test_large_floors_do_not_overflow(self):
        self.assertLess(phones.erlang_a(20_000, 400, 2_300, 900)["gave_up"], 0.02)


class Calendar(unittest.TestCase):
    def test_moving_holidays(self):
        days = phones.holidays(2022)
        for d in (date(2022, 2, 21), date(2022, 4, 15), date(2022, 5, 23), date(2022, 8, 1), date(2022, 9, 5), date(2022, 9, 30), date(2022, 10, 10)):
            self.assertIn(d, days)
        self.assertNotIn(date(2020, 9, 30), phones.holidays(2020))


class Forecast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = phones.read()

    def test_every_row_is_plausible_and_in_order(self):
        dates = [r["date"] for r in self.history]
        self.assertEqual(dates, sorted(set(dates)))
        self.assertTrue(all(r["offered"] >= 0 and r["wait"] >= 0 for r in self.history))
        self.assertEqual(sum(r["offered"] for r in self.history), 6_093_711)

    def test_the_future_cannot_leak_into_a_forecast(self):
        origin = date(2019, 6, 1)
        changed = [{**r, "offered": r["offered"] * 9} if r["date"] > origin else r for r in self.history]
        self.assertEqual(phones.forecast(self.history, origin, 28), phones.forecast(changed, origin, 28))

    def test_it_beats_a_four_week_average_and_knows_christmas(self):
        r = phones.backtest(self.history, date(2018, 1, 1), date(2018, 12, 1))
        self.assertLess(r["error"], r["simple_error"])
        ahead = phones.forecast(self.history, date(2019, 12, 1), 28)
        self.assertLess(ahead[date(2019, 12, 25)], ahead[date(2019, 12, 18)] / 2)

    def test_published_view_matches_the_code(self):
        text = (ROOT / "web/phone-data.js").read_text(encoding="utf-8")
        self.assertEqual(json.loads(text.removeprefix("window.PHONES=").rstrip(";\n")), json.loads(json.dumps(phones.review())))


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class Browser(unittest.TestCase):
    def test_browser_and_python_agree(self):
        cases = [(200, 180, 14, 1200), (170, 360, 18, 1432), (60, 600, 6, 300), (400, 240, 30, 900)]
        script = f"const q=require('./web/phones.js');console.log(JSON.stringify({json.dumps(cases)}.map(c=>[q.erlangA(...c),q.agentsFor(c[0],c[1],c[3],.05)])))"
        out = json.loads(subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
        for case, (got, agents) in zip(cases, out):
            want = phones.erlang_a(*case)
            self.assertAlmostEqual(got["gaveUp"], want["gave_up"], places=10)
            self.assertAlmostEqual(got["wait"], want["wait"], places=7)
            self.assertEqual(agents, phones.agents_for(case[0], case[1], case[3], 0.05))


if __name__ == "__main__":
    unittest.main()
