import json

from fpl.status import mark_bigquery, needs_run


def _store(tmp_path, day="2027-01-05", snapshot="2027-01-05"):
    (tmp_path / "status").mkdir()
    (tmp_path / "status" / "status.json").write_text(json.dumps({
        "generated_at": f"{day}T06:30:00+00:00",
        "last_snapshot": {"snapshot_date": snapshot},
        "bigquery": {"state": "not finished"},
    }))
    return tmp_path


def test_a_finished_day_needs_no_second_run(tmp_path):
    store = _store(tmp_path)
    mark_bigquery(store, "ok")
    assert not needs_run(store, "2027-01-05")


def test_a_bigquery_failure_is_recorded_and_run_again(tmp_path):
    store = _store(tmp_path)
    mark_bigquery(store, "failed")
    assert json.loads((store / "status" / "status.json").read_text())["bigquery"]["state"] == "failed"
    assert needs_run(store, "2027-01-05")


def test_runs_when_bigquery_never_finished(tmp_path):
    assert needs_run(_store(tmp_path), "2027-01-05")


def test_runs_when_the_morning_never_happened(tmp_path):
    store = _store(tmp_path, day="2027-01-04", snapshot="2027-01-04")
    mark_bigquery(store, "ok")
    assert needs_run(store, "2027-01-05")


def test_runs_when_there_is_no_status_file(tmp_path):
    assert needs_run(tmp_path, "2027-01-05")
