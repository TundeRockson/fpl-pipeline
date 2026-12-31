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
    load.add_argument("--news", default="news/parsed.csv")

    news = sub.add_parser("parse-news", help="parse news lines not seen before; Claude is used once access is set up")
    news.add_argument("--database", default="fpl.duckdb")
    news.add_argument("--cache", default="news/parsed.csv")

    ev = sub.add_parser("eval-news", help="score the rules, and optionally the model, against hand labels")
    ev.add_argument("--labels", default="evals/news_labels.csv")
    ev.add_argument("--model", action="store_true", help="also score the model (needs ANTHROPIC_API_KEY)")
    ev.add_argument("--min-accuracy", type=float, help="exit 1 if any rules field scores below this")

    bq = sub.add_parser("publish-bigquery", help="copy raw tables to BigQuery and run dbt build there")
    bq.add_argument("--database", default="fpl.duckdb")
    bq.add_argument("--project", required=True)

    rel = sub.add_parser("release", help="write the open dataset: Parquet files and a data dictionary")
    rel.add_argument("--database", default="fpl.duckdb")
    rel.add_argument("--out", default="release")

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
        elif args.command == "parse-news":
            from fpl.news import parse_new_lines
            result = parse_new_lines(args.database, args.cache)
        elif args.command == "eval-news":
            from fpl.news import evaluate
            result = evaluate(args.labels, use_model=args.model)
            if args.min_accuracy is not None and min(result["rules"]["accuracy"].values()) < args.min_accuracy:
                print(json.dumps(result, indent=2, default=str))
                print(f"rules accuracy fell below {args.min_accuracy}", file=sys.stderr)
                return 1
        elif args.command == "publish-bigquery":
            from fpl.bigquery import publish
            result = publish(args.database, args.project)
        elif args.command == "release":
            from fpl.release import build_release
            result = build_release(args.database, args.out)
        elif args.command == "freeze":
            from fpl.forecast import freeze
            result = freeze(args.database, args.out)
        else:
            from fpl.load import load_duckdb
            result = load_duckdb(args.database, args.snapshots, args.history, args.forecasts, args.news)
    except SchemaDrift as err:
        print(f"schema drift: {err}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
