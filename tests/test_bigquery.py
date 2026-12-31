from datetime import date

from fpl.bigquery import _months_to_load


def test_mid_month_reloads_only_this_month():
    assert _months_to_load(date(2027, 1, 20)) == [date(2027, 1, 1)]


def test_first_days_of_a_month_also_reload_the_last_one():
    assert _months_to_load(date(2027, 1, 2)) == [date(2026, 12, 1), date(2027, 1, 1)]
    assert _months_to_load(date(2027, 1, 4)) == [date(2027, 1, 1)]
