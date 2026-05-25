# app/models.py
import jdatetime

# periods
INTERVALS = [1, 3, 7, 30, 90]


def today_jdate_str() -> str:
    return jdatetime.date.today().strftime("%Y-%m-%d")


def add_days_jdate_str(base_date_str: str, days: int) -> str:
    y, m, d = map(int, base_date_str.split("-"))
    base = jdatetime.date(y, m, d)
    new_date = base + jdatetime.timedelta(days=days)
    return new_date.strftime("%Y-%m-%d")


def next_review_date(current_stage: int, from_date_str: str | None = None) -> tuple[str, int]:

    if current_stage >= len(INTERVALS):
        return "", -1

    if from_date_str is None:
        from_date_str = today_jdate_str()

    y, m, d = map(int, from_date_str.split("-"))
    base = jdatetime.date(y, m, d)

    interval_days = INTERVALS[current_stage]
    new_date = base + jdatetime.timedelta(days=interval_days)
    return new_date.strftime("%Y-%m-%d"), current_stage + 1
