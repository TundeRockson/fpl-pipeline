import copy
import json
from pathlib import Path

import pytest

from fpl.schemas import SchemaDrift, check_bootstrap, check_fixtures, check_live
from fpl.snapshot import gameweeks_to_capture

SAMPLES = Path(__file__).parent / "samples"


def load(name):
    return json.loads((SAMPLES / name).read_text())


def test_samples_pass():
    check_bootstrap(load("bootstrap-static.json"))
    check_fixtures(load("fixtures.json"))
    check_live(load("event-live.json"))


def test_missing_player_field_fails():
    payload = load("bootstrap-static.json")
    del payload["elements"][-1]["ep_next"]
    with pytest.raises(SchemaDrift, match="ep_next"):
        check_bootstrap(payload)


def test_missing_live_stat_fails():
    payload = load("event-live.json")
    del payload["elements"][0]["stats"]["starts"]
    with pytest.raises(SchemaDrift, match="starts"):
        check_live(payload)


def test_empty_fixtures_fail():
    with pytest.raises(SchemaDrift, match="no rows"):
        check_fixtures([])


def test_gameweeks_to_capture():
    events = [{"id": i, "is_current": i == 18} for i in range(1, 39)]
    assert gameweeks_to_capture(events) == [17, 18]
    events = [{"id": i, "is_current": i == 1} for i in range(1, 39)]
    assert gameweeks_to_capture(events) == [1]
    assert gameweeks_to_capture([{"id": 1, "is_current": False}]) == []
