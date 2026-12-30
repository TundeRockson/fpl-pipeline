"""The fields the pipeline relies on. A missing field fails the run before anything is written."""

REQUIRED = {
    "bootstrap": {
        "top": ["events", "teams", "elements", "element_types"],
        "events": ["id", "deadline_time", "finished", "is_current", "is_next"],
        "teams": ["id", "code", "name", "short_name", "strength"],
        "elements": [
            "id", "code", "web_name", "team", "element_type", "status",
            "now_cost", "selected_by_percent", "ep_next",
            "news", "news_added", "chance_of_playing_next_round",
            "minutes", "total_points", "expected_goals", "expected_assists",
        ],
    },
    "fixtures": {
        "rows": ["id", "event", "kickoff_time", "team_h", "team_a",
                 "team_h_difficulty", "team_a_difficulty", "finished"],
    },
    "live": {
        "top": ["elements"],
        "elements": ["id", "stats"],
        "stats": ["minutes", "total_points", "goals_scored", "assists",
                  "expected_goals", "expected_assists", "starts"],
    },
}


class SchemaDrift(Exception):
    pass


def _missing(row, fields):
    return [f for f in fields if f not in row]


def _check_rows(rows, fields, where):
    if not rows:
        raise SchemaDrift(f"{where}: no rows")
    # check every row, since the API sometimes drops a field on a few players only
    for row in rows:
        gone = _missing(row, fields)
        if gone:
            raise SchemaDrift(f"{where}: missing {gone}")


def check_bootstrap(payload):
    spec = REQUIRED["bootstrap"]
    gone = _missing(payload, spec["top"])
    if gone:
        raise SchemaDrift(f"bootstrap: missing {gone}")
    for key in ("events", "teams", "elements"):
        _check_rows(payload[key], spec[key], f"bootstrap.{key}")


def check_fixtures(payload):
    _check_rows(payload, REQUIRED["fixtures"]["rows"], "fixtures")


def check_live(payload):
    spec = REQUIRED["live"]
    gone = _missing(payload, spec["top"])
    if gone:
        raise SchemaDrift(f"live: missing {gone}")
    _check_rows(payload["elements"], spec["elements"], "live.elements")
    _check_rows([e["stats"] for e in payload["elements"]], spec["stats"], "live.stats")
