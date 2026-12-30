"""Pull one day's snapshot and write it as gzipped JSON with a manifest."""

import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from fpl.client import FPLClient
from fpl.schemas import check_bootstrap, check_fixtures, check_live


def _write(folder, name, payload):
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    path = folder / f"{name}.json.gz"
    # mtime=0 so the same payload always gives the same bytes
    with gzip.GzipFile(path, "wb", mtime=0) as f:
        f.write(raw)
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def gameweeks_to_capture(events):
    """The current gameweek, plus the one before it in case its scores were still settling."""
    current = next((e["id"] for e in events if e["is_current"]), None)
    if current is None:
        return []
    return [gw for gw in (current - 1, current) if gw >= 1]


def take_snapshot(out_dir, snapshot_date=None, client=None):
    client = client or FPLClient()
    snapshot_date = snapshot_date or datetime.now(timezone.utc).date().isoformat()
    folder = Path(out_dir) / snapshot_date
    folder.mkdir(parents=True, exist_ok=True)

    bootstrap = client.bootstrap()
    check_bootstrap(bootstrap)
    fixtures = client.fixtures()
    check_fixtures(fixtures)

    files = [_write(folder, "bootstrap-static", bootstrap), _write(folder, "fixtures", fixtures)]
    gameweeks = gameweeks_to_capture(bootstrap["events"])
    for gw in gameweeks:
        live = client.gameweek_live(gw)
        check_live(live)
        files.append(_write(folder, f"event-{gw:02d}-live", live))

    manifest = {
        "snapshot_date": snapshot_date,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "current_gameweek": gameweeks[-1] if gameweeks else None,
        "players": len(bootstrap["elements"]),
        "players_with_news": sum(1 for e in bootstrap["elements"] if e["news"]),
        "fixtures": len(fixtures),
        "files": files,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def backfill_live(out_dir, client=None):
    """Every finished gameweek of the current season, for history the daily snapshots missed."""
    client = client or FPLClient()
    bootstrap = client.bootstrap()
    check_bootstrap(bootstrap)
    folder = Path(out_dir) / "season-backfill"
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for event in bootstrap["events"]:
        if not event["finished"]:
            continue
        live = client.gameweek_live(event["id"])
        check_live(live)
        written.append(_write(folder, f"event-{event['id']:02d}-live", live))
    manifest = {
        "snapshot_date": datetime.now(timezone.utc).date().isoformat(),
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": written,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return written
