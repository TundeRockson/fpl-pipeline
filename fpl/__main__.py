import argparse
import json
import sys

from fpl.schemas import SchemaDrift
from fpl.snapshot import backfill_live, take_snapshot


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m fpl")
    sub = parser.add_subparsers(dest="command", required=True)

    snap = sub.add_parser("snapshot", help="pull today's snapshot")
    snap.add_argument("--out", default="snapshots")
    snap.add_argument("--date", help="label for the snapshot folder, YYYY-MM-DD (default: today, UTC)")

    back = sub.add_parser("backfill-live", help="pull every finished gameweek this season")
    back.add_argument("--out", default="snapshots")

    hist = sub.add_parser("history", help="download past seasons from the vaastav dataset")
    hist.add_argument("--out", default="data")

    load = sub.add_parser("load-duckdb", help="load snapshots and history into a local DuckDB")
    load.add_argument("--database", default="fpl.duckdb")
    load.add_argument("--snapshots", default="snapshots")
    load.add_argument("--history", default="data/history")
    load.add_argument("--forecasts", default="forecasts")

    frz = sub.add_parser("freeze", help="save the next gameweek's forecast if its deadline hasn't passed")
    frz.add_argument("--database", default="fpl.duckdb")
    frz.add_argument("--out", default="forecasts")

    args = parser.parse_args(argv)
    try:
        if args.command == "snapshot":
            result = take_snapshot(args.out, args.date)
        elif args.command == "backfill-live":
            result = backfill_live(args.out)
        elif args.command == "history":
            from fpl.history import download_history
            result = download_history(args.out)
        elif args.command == "freeze":
            from fpl.forecast import freeze
            result = freeze(args.database, args.out)
        else:
            from fpl.load import load_duckdb
            result = load_duckdb(args.database, args.snapshots, args.history, args.forecasts)
    except SchemaDrift as err:
        print(f"schema drift: {err}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
