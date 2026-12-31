import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("functions_framework")
pytest.importorskip("google.cloud.billing_v1")
spec = importlib.util.spec_from_file_location("shutoff", Path(__file__).parents[1] / "billing_shutoff" / "main.py")
shutoff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shutoff)


def test_trips_only_past_the_budget():
    assert not shutoff.over_budget({"costAmount": 0.0, "budgetAmount": 1.0})
    assert not shutoff.over_budget({"costAmount": 1.0, "budgetAmount": 1.0})
    assert shutoff.over_budget({"costAmount": 1.01, "budgetAmount": 1.0})
