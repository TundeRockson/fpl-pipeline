"""Past seasons from the vaastav/Fantasy-Premier-League dataset, normalised to one set of columns."""

import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

# pinned to one commit, so a rebuild years from now reads exactly the same files
SOURCE_REPO = "https://github.com/vaastav/Fantasy-Premier-League"
SOURCE_COMMIT = "7ca01d3821a68ced454cd1f2195be40ed697629b"
BASE_URL = f"https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/{SOURCE_COMMIT}/data"
SEASONS = [f"{y}-{str(y + 1)[-2:]}" for y in range(2016, 2026)]

# every column we keep; seasons that don't have one get nulls
GAMEWEEK_COLUMNS = {
    "element": "Int64", "fixture": "Int64", "round": "Int64", "kickoff_time": "string",
    "opponent_team": "Int64", "was_home": "boolean", "team_h_score": "Int64", "team_a_score": "Int64",
    "minutes": "Int64", "starts": "Int64", "total_points": "Int64", "bonus": "Int64", "bps": "Int64",
    "goals_scored": "Int64", "assists": "Int64", "clean_sheets": "Int64", "goals_conceded": "Int64",
    "own_goals": "Int64", "penalties_saved": "Int64", "penalties_missed": "Int64", "saves": "Int64",
    "yellow_cards": "Int64", "red_cards": "Int64",
    "influence": "Float64", "creativity": "Float64", "threat": "Float64", "ict_index": "Float64",
    "expected_goals": "Float64", "expected_assists": "Float64",
    "expected_goal_involvements": "Float64", "expected_goals_conceded": "Float64",
    "value": "Int64", "selected": "Int64", "transfers_in": "Int64", "transfers_out": "Int64",
    "transfers_balance": "Int64",
}
PLAYER_COLUMNS = {
    "id": "Int64", "code": "Int64", "first_name": "string", "second_name": "string",
    "web_name": "string", "element_type": "Int64", "team": "Int64", "team_code": "Int64",
}


def _read_csv(url, session):
    response = session.get(url, timeout=120)
    response.raise_for_status()
    # the oldest seasons aren't UTF-8
    for encoding in ("utf-8", "latin-1"):
        try:
            return pd.read_csv(io.StringIO(response.content.decode(encoding)), low_memory=False)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"could not decode {url}")


def _conform(frame, columns, season):
    out = pd.DataFrame(index=frame.index)
    for name, dtype in columns.items():
        if name in frame:
            values = frame[name]
            if dtype == "boolean":
                values = values.map({True: True, False: False, "True": True, "False": False})
            elif dtype == "Int64":
                values = pd.to_numeric(values, errors="coerce").round()
            elif dtype == "Float64":
                values = pd.to_numeric(values, errors="coerce")
            out[name] = values.astype(dtype)
        else:
            out[name] = pd.Series(pd.NA, index=frame.index, dtype=dtype)
    out.insert(0, "season", season)
    return out


def download_history(out_dir, seasons=SEASONS):
    folder = Path(out_dir) / "history"
    folder.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    written = []
    for season in seasons:
        gameweeks = _read_csv(f"{BASE_URL}/{season}/gws/merged_gw.csv", session)
        players = _read_csv(f"{BASE_URL}/{season}/players_raw.csv", session)
        gw_path = folder / f"gameweeks_{season}.parquet"
        pl_path = folder / f"players_{season}.parquet"
        _conform(gameweeks, GAMEWEEK_COLUMNS, season).to_parquet(gw_path, index=False)
        _conform(players, PLAYER_COLUMNS, season).to_parquet(pl_path, index=False)
        written.append({"season": season, "gameweek_rows": len(gameweeks), "players": len(players)})
    manifest = {
        "source": SOURCE_REPO,
        "source_commit": SOURCE_COMMIT,
        "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seasons": written,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return written
