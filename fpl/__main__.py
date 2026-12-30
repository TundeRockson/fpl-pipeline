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

    args = parser.parse_args(argv)
    try:
        if args.command == "snapshot":
            result = take_snapshot(args.out, args.date)
        else:
            result = backfill_live(args.out)
    except SchemaDrift as err:
        print(f"schema drift: {err}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
