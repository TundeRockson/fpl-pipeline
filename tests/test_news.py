from datetime import date

from fpl.news import parse_rules

POSTED = date(2026, 12, 20)


def test_injury_with_return_date_rolls_into_next_year():
    parsed = parse_rules("Hamstring injury - Expected back 6 Jan", POSTED)
    assert (parsed.reason, parsed.body_part, parsed.expected_return) == ("injury", "hamstring", date(2027, 1, 6))


def test_chance_of_playing():
    parsed = parse_rules("Illness - 75% chance of playing", POSTED)
    assert (parsed.reason, parsed.body_part, parsed.chance_of_playing) == ("illness", None, 75)


def test_loan_with_typos_and_extra_spaces():
    parsed = parse_rules("has joined  Real Salt Lake on loan for the rest of the seaon.", POSTED)
    assert (parsed.reason, parsed.club) == ("loan_out", "Real Salt Lake")


def test_suspension():
    assert parse_rules("Suspended until 5 Jan", POSTED).expected_return == date(2027, 1, 5)


def test_unknown_template_is_left_for_the_model():
    assert parse_rules("not included in squad.", POSTED) is None
