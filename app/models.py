# app/models.py
import jdatetime

INTERVALS = [1, 3, 7, 30, 90]
# Points awarded when completing review at stage index (before advancing)
SCORE_BY_STAGE = [10, 12, 15, 20, 30]


def today_jdate_str() -> str:
    return jdatetime.date.today().strftime("%Y-%m-%d")


def add_days_jdate_str(base_date_str: str, days: int) -> str:
    y, m, d = map(int, base_date_str.split("-"))
    base = jdatetime.date(y, m, d)
    new_date = base + jdatetime.timedelta(days=days)
    return new_date.strftime("%Y-%m-%d")


def next_review_date(
    current_stage: int, from_date_str: str | None = None
) -> tuple[str, int]:
    if current_stage >= len(INTERVALS):
        return "", -1

    if from_date_str is None:
        from_date_str = today_jdate_str()

    y, m, d = map(int, from_date_str.split("-"))
    base = jdatetime.date(y, m, d)
    interval_days = INTERVALS[current_stage]
    new_date = base + jdatetime.timedelta(days=interval_days)
    return new_date.strftime("%Y-%m-%d"), current_stage + 1


def points_for_review(stage: int) -> int:
    if 0 <= stage < len(SCORE_BY_STAGE):
        return SCORE_BY_STAGE[stage]
    return SCORE_BY_STAGE[-1]


def compute_streak(last_date: str | None, today_str: str, current_streak: int) -> int:
    """Pure streak logic for tests and update_streak."""
    if last_date == today_str:
        return current_streak
    yesterday = add_days_jdate_str(today_str, -1)
    return current_streak + 1 if last_date == yesterday else 1
