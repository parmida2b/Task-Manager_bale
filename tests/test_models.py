import unittest

from app.models import (
    SCORE_BY_STAGE,
    add_days_jdate_str,
    compute_streak,
    next_review_date,
    points_for_review,
)


class TestLeitnerDates(unittest.TestCase):
    def test_next_review_stage_zero(self):
        new_date, new_stage = next_review_date(0, "1404-01-01")
        self.assertEqual(new_stage, 1)
        self.assertEqual(new_date, add_days_jdate_str("1404-01-01", 1))

    def test_next_review_final_stage(self):
        new_date, new_stage = next_review_date(len(SCORE_BY_STAGE), "1404-06-01")
        self.assertEqual(new_stage, -1)
        self.assertEqual(new_date, "")

    def test_add_days_negative(self):
        self.assertEqual(add_days_jdate_str("1404-03-10", -1), "1404-03-09")


class TestScoring(unittest.TestCase):
    def test_points_for_review(self):
        self.assertEqual(points_for_review(0), SCORE_BY_STAGE[0])
        self.assertEqual(points_for_review(4), SCORE_BY_STAGE[4])
        self.assertEqual(points_for_review(99), SCORE_BY_STAGE[-1])


class TestStreak(unittest.TestCase):
    def test_same_day_no_change(self):
        self.assertEqual(compute_streak("1404-01-05", "1404-01-05", 3), 3)

    def test_consecutive_day(self):
        self.assertEqual(compute_streak("1404-01-04", "1404-01-05", 3), 4)

    def test_broken_streak(self):
        self.assertEqual(compute_streak("1404-01-01", "1404-01-05", 5), 1)

    def test_first_streak(self):
        self.assertEqual(compute_streak(None, "1404-01-05", 0), 1)


if __name__ == "__main__":
    unittest.main()
