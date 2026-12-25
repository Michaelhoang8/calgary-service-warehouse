import json
import unittest

import numpy as np

from ticket import waiting


class TicketTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.services = waiting.load()

    def test_with_nobody_waiting_both_ways_agree(self):
        waited = np.array([0, 1, 1, 4, 9])
        done = np.ones(5, bool)
        np.testing.assert_allclose(waiting.finished_only(waited, done), waiting.everyone(waited, done))
        self.assertEqual(waiting.days_until(waiting.everyone(waited, done)), 4)

    def test_a_worked_example_by_hand(self):
        # Five tickets. Two done on day 1, one still waiting after day 2, one done on day 3, one still waiting.
        waited, done = np.array([1, 1, 2, 3, 5]), np.array([True, True, False, True, False])
        # Day 1: 3/5 left. Day 3: half of the two still in line are done, so 3/10 left.
        np.testing.assert_allclose(waiting.everyone(waited, done), [0, 0.4, 0.4, 0.7, 0.7, 0.7])
        self.assertIsNone(waiting.days_until(waiting.everyone(waited, done)))
        self.assertEqual(waiting.days_until(waiting.finished_only(waited, done)), 3)

    def test_nothing_from_the_future_gets_in(self):
        came, took = np.array([0, 0, 5]), np.array([3, 9, 1])
        waited, done = waiting.seen_on(came, took, 4)
        self.assertEqual((waited.tolist(), done.tolist()), ([3, 3], [True, False]))

    def test_it_gets_a_made_up_answer_right_when_the_obvious_way_does_not(self):
        random = np.random.default_rng(1)
        came = np.sort(random.integers(0, 120, 20000))
        took = random.geometric(1 / 40, 20000)
        truth = np.log(0.2) / np.log(1 - 1 / 40)
        got = waiting.answers(came, took, 120)
        self.assertLess(abs(got["everyone"] - truth), 4)
        self.assertLess(got["finished"], 0.8 * truth)

    def test_the_committed_answers_are_current(self):
        saved = json.loads((waiting.HERE / "results.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["score"], waiting.score(self.services))
        for service in saved["services"]:
            came, took = self.services[service["name"]]
            for date, answer in service["checks"].items():
                today = int((np.datetime64(date) - waiting.DAY).astype(int))
                self.assertEqual(answer, waiting.answers(came, took, today))


if __name__ == "__main__":
    unittest.main()
