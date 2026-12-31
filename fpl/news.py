"""Turn FPL's free-text player news into fields.

Two parsers. The rules handle FPL's usual templates ("Knee injury - Expected back 3 Jan"). The
model (Claude) is the challenger, and in the pipeline it only sees lines the rules can't read.
Both are scored on the same hand-labeled lines by `python -m fpl eval-news`.
"""

import csv
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field

REASONS = ("injury", "illness", "fitness", "suspension", "international_duty", "loan_out", "left_club", "other")
FIELDS = ("reason", "body_part", "expected_return", "chance_of_playing", "club")
MODEL = os.environ.get("FPL_NEWS_MODEL", "claude-haiku-5-5")
MAX_CALLS = int(os.environ.get("FPL_NEWS_MAX_CALLS", "40"))
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


class ParsedNews(BaseModel):
    reason: Literal[REASONS]
    body_part: Optional[str] = Field(description="lowercase, e.g. knee or hamstring; null if not named")
    expected_return: Optional[date] = Field(description="the return or suspension end date; null if not given")
    chance_of_playing: Optional[int] = Field(description="percentage if given, e.g. 75; null otherwise")
    club: Optional[str] = Field(description="the club the player joined or returned to; null otherwise")


def _resolve_date(day, month, added):
    """'3 Jan' written in December means next January."""
    month = MONTHS[month[:3].lower()]
    year = added.year + (1 if month < added.month - 1 else 0)
    return date(year, month, int(day))


# --- rules ---

_MOVE = re.compile(r"^has (?:joined|returned to)\s+(?P<club>.+?)(?:\s+(?P<how>on loan|permanently).*)?\.?$", re.I)
_STATUS = re.compile(r"^(?P<what>.+?) - (?:expected back (?P<d>\d{1,2}) (?P<m>[a-z]{3})"
                     r"|(?P<pct>\d{1,3})% chance of playing|unknown return date)$", re.I)
_SUSPENDED = re.compile(r"^suspended until (?P<d>\d{1,2}) (?P<m>[a-z]{3})", re.I)


def parse_rules(news, added):
    """Return a ParsedNews, or None when no rule matches."""
    text = " ".join(news.split())
    if m := _MOVE.match(text):
        loan = (m["how"] or "").lower() == "on loan"
        return ParsedNews(reason="loan_out" if loan else "left_club", body_part=None,
                          expected_return=None, chance_of_playing=None, club=m["club"].strip())
    if m := _SUSPENDED.match(text):
        return ParsedNews(reason="suspension", body_part=None, chance_of_playing=None, club=None,
                          expected_return=_resolve_date(m["d"], m["m"], added))
    if m := _STATUS.match(text):
        what = m["what"].lower()
        if "illness" in what:
            reason, part = "illness", None
        elif "match fitness" in what:
            reason, part = "fitness", None
        elif what.endswith(" injury") or what in ("knock", "concussion"):
            reason = "injury"
            part = what.removesuffix(" injury")
            part = {"unspecified": None, "knock": None, "concussion": "head"}.get(part, part)
        else:
            reason, part = "other", None
        return ParsedNews(reason=reason, body_part=part, club=None,
                          expected_return=_resolve_date(m["d"], m["m"], added) if m["d"] else None,
                          chance_of_playing=int(m["pct"]) if m["pct"] else None)
    return None


# --- model ---

PROMPT = """You read one line of player news from Fantasy Premier League and fill in fields.

News: {news}
Date the news was posted: {added}

Rules:
- reason: injury, illness, fitness (lack of match fitness), suspension, international_duty,
  loan_out (joined another club on loan), left_club (left permanently, released, or a loan
  player returned to his parent club), or other (anything else, such as not in the squad or
  ineligible to face his parent club).
- body_part: lowercase body part if named ("hamstring", "knee"); "head" for a concussion; null otherwise.
- expected_return: an "expected back" or "suspended until" date as YYYY-MM-DD, using the posted
  date to choose the year; null if none is given.
- chance_of_playing: the percentage if one is given, else null.
- club: the club he joined or returned to, as written; null otherwise."""


class ModelParser:
    def __init__(self, max_calls=MAX_CALLS):
        from anthropic import Anthropic

        self.client = Anthropic()
        self.max_calls = max_calls
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0

    def __call__(self, news, added):
        if self.calls >= self.max_calls:
            raise CallCapReached(self.max_calls)
        self.calls += 1
        response = self.client.messages.parse(
            model=MODEL,
            max_tokens=300,
            messages=[{"role": "user", "content": PROMPT.format(news=news, added=added.isoformat())}],
            output_format=ParsedNews,
        )
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise ValueError(f"model stopped with {response.stop_reason}")
        return response.parsed_output

    def usage(self):
        return {"model": MODEL, "calls": self.calls, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens}


class CallCapReached(RuntimeError):
    pass


def model_configured():
    """True with an API key, or with a GitHub token file and federation rule set up."""
    token_file = os.environ.get("ANTHROPIC_IDENTITY_TOKEN_FILE")
    federated = bool(os.environ.get("ANTHROPIC_FEDERATION_RULE_ID") and token_file and Path(token_file).is_file())
    return bool(os.environ.get("ANTHROPIC_API_KEY")) or federated


# --- the pipeline step ---

CACHE_COLUMNS = ["news", "added_date", *FIELDS, "parser", "parsed_at", "error"]


def _row(news, added, parsed, parser, error=""):
    values = parsed.model_dump() if parsed else dict.fromkeys(FIELDS)
    return {"news": news, "added_date": added.isoformat(), **{k: "" if v is None else v for k, v in values.items()},
            "parser": parser, "parsed_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(), "error": error}


def parse_new_lines(database, cache_path, use_model=None):
    """Parse news lines not yet in the cache. Each (line, posted date) pair is parsed once, ever,
    so the model is only paid for once per line. Lines neither parser can read go to review."""
    import duckdb

    cache_path = Path(cache_path)
    cached = []
    if cache_path.exists():
        with open(cache_path, newline="") as f:
            cached = list(csv.DictReader(f))
    seen = {(r["news"], r["added_date"]) for r in cached if r["parser"] != "review"}

    # read from raw so this can run before dbt builds anything
    con = duckdb.connect(str(database), read_only=True)
    lines = con.execute("""
        select distinct
            json_extract_string(payload, '$.news') as news,
            cast(cast(json_extract_string(payload, '$.news_added') as timestamptz) as date) as added
        from raw.snapshot_players
        where coalesce(json_extract_string(payload, '$.news'), '') <> ''
            and json_extract_string(payload, '$.news_added') is not null
    """).fetchall()
    con.close()

    if use_model is None:
        use_model = model_configured()
    model = ModelParser() if use_model else None

    new_rows, counts = [], {"rules": 0, "model": 0, "review": 0}
    for news, added in sorted(lines):
        if (news, added.isoformat()) in seen:
            continue
        parsed = parse_rules(news, added)
        parser, error = "rules", ""
        if parsed is None and model is not None:
            try:
                parsed, parser = model(news, added), "model"
            except CallCapReached as err:
                error = f"call cap of {err} reached"
            except Exception as err:  # noqa: BLE001, anything that stops a row sends it to review
                error = str(err)[:200]
        if parsed is None:
            parser, error = "review", error or "no rule matched and the model was not used"
        counts[parser] += 1
        new_rows.append(_row(news, added, parsed, parser, error))

    kept = [r for r in cached if r["parser"] != "review"
            or (r["news"], r["added_date"]) not in {(n["news"], n["added_date"]) for n in new_rows}]
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CACHE_COLUMNS)
        writer.writeheader()
        writer.writerows(sorted(kept + new_rows, key=lambda r: (r["added_date"], r["news"])))
    load_cache(database, cache_path)
    return {"new_lines": len(new_rows), **counts, **({"usage": model.usage()} if model else {})}


def load_cache(database, cache_path):
    """Put the parsed news cache in raw.news_parsed, or an empty table if there's none yet."""
    import duckdb

    con = duckdb.connect(str(database))
    con.execute("create schema if not exists raw")
    if cache_path and Path(cache_path).is_file():
        con.execute("create or replace table raw.news_parsed as select * from read_csv(?, header = true, "
                    "all_varchar = true)", [str(cache_path)])
    else:
        con.execute("create or replace table raw.news_parsed ("
                    + ", ".join(f"{c} varchar" for c in CACHE_COLUMNS) + ")")
    con.close()


# --- evaluation ---

def _normalise(field, value):
    if value in (None, ""):
        return None
    value = str(value).strip()
    if field == "chance_of_playing":
        return int(float(value))
    if field in ("body_part", "club", "reason"):
        return value.lower()
    return value[:10]


def evaluate(labels_path, use_model=False):
    """Score the rules, and the model if asked, field by field against hand labels."""
    with open(labels_path, newline="") as f:
        reader = csv.DictReader(f)
        labels = [r for r in reader if r.get("reason")]
    # only score the fields the labels file has columns for
    fields = [f for f in FIELDS if f in reader.fieldnames]
    parsers = {"rules": parse_rules}
    model = None
    if use_model:
        model = ModelParser(max_calls=len(labels))
        parsers["model"] = model

    results = {}
    for name, parse in parsers.items():
        correct = dict.fromkeys(fields, 0)
        unparsed, misses = 0, []
        for label in labels:
            added = date.fromisoformat(label["added_date"])
            parsed = parse(label["news"], added)
            if parsed is None:
                unparsed += 1
                misses.append({"news": label["news"], "field": "all", "got": None})
                continue
            got = parsed.model_dump()
            for field in fields:
                if _normalise(field, got[field]) == _normalise(field, label.get(field)):
                    correct[field] += 1
                else:
                    misses.append({"news": label["news"], "field": field, "got": got[field],
                                   "expected": label.get(field)})
        n = len(labels)
        results[name] = {"lines": n, "unparsed": unparsed,
                         "accuracy": {f: round(c / n, 3) for f, c in correct.items()},
                         "all_fields_right": round(sum(
                             1 for label in labels if not any(m["news"] == label["news"] for m in misses)) / n, 3),
                         "misses": misses[:25]}
    if model:
        results["model"]["usage"] = model.usage()
    return results
