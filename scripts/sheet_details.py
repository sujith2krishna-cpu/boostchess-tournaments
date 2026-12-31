#!/usr/bin/env python3
"""Read the tournament details from Sujith's own Google Sheet into data/details.json.

    python scripts/sheet_details.py
    python scripts/sheet_details.py --csv tests/fixtures/sources/sheet_details.csv --data-dir somewhere

The sheet holds what the organisers' brochures say (venue, fees, prizes, rounds, time control,
last date). One tab of it, "For the site", is published as CSV; its address is in
config/sheet.json ("csv_url"; empty = switched off). It holds only the rows that are Ready.

This runs after every build (the 12-hour rule is for the tournament sites, not for our own
sheet). It never stops the tournament data: every problem ends in a plain sentence in
details.json ("ok": false, "error") and in the run summary, the last good details stay, and the
exit code is always 0.

details.json: {schema, read_at, changed_at, ok, error, count, waiting: [ids],
               details: {listing_id: {only the filled fields}}}
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

import daily  # noqa: E402
from eventlib import DATA_DIR, IST, ROOT, USER_AGENT, clean_text, strip_phones  # noqa: E402

CONFIG_PATH = ROOT / "config" / "sheet.json"
FILE_NAME = "details.json"
SCHEMA = 1

COLUMNS = ("listing_id", "name", "start", "end", "venue", "address", "city", "organiser", "sections",
           "rounds", "time_control", "entry_fee", "other_fees", "prize_fund", "register_by", "note",
           "waiting_ids")
FIELDS = COLUMNS[1:-1]  # what a tournament can have in details.json
DATE_FIELDS = frozenset({"start", "end", "register_by"})
LIMITS = {"note": 500}
SHORT_LIMIT = 200
MAX_ROUNDS = 30

SHEET_HOST = "docs.google.com"
MAX_BYTES = 2_000_000
MAX_REDIRECTS = 5
TIMEOUT_SECONDS = 30   # for one answer to start, and between two pieces of it
TOTAL_SECONDS = 60     # for the whole file
RETRY_SECONDS = 5
MAX_NAMED = 40         # lines in the run summary

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._~()\-]{0,79}")
_ISO_DATE = re.compile(r"\d{4}-\d\d-\d\d")
_TAG = re.compile(r"<[/!?]?[A-Za-z][^<>]*>|<!--.*?-->", re.S)
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b\u200e\u200f\u2028-\u202e\u2060-\u2069\ufeff]")
# (the joiners U+200C and U+200D stay: Hindi and Marathi words need them)
_SHEET_ERROR = re.compile(r"#(?:REF!|N/A|VALUE!|NAME\?|DIV/0!|NUM!|NULL!|ERROR!|SPILL!)|Loading\.\.\.", re.I)
# "no fee for 1400-1499. 10% off": a rating range that ends a sentence, not the start of a phone number
_RANGE_END = re.compile(r"(?<=\b[0-3]\d{3}-[0-3]\d{3}\.)\s+")
_SCRIPT = re.compile(r"(?is)<(script|style)\b[^>]*>.*?</\1\s*>")


class SheetError(Exception):
    """The sheet could not be used this time; the message is shown to the moderators."""


# --------------------------------------------------------------------------
# Fetching: only Google, a time limit, a size limit, one retry
# --------------------------------------------------------------------------
def _host(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
        return ""
    return (parsed.hostname or "").lower()


def check_address(url: str) -> None:
    if _host(url) != SHEET_HOST:
        raise SheetError("The sheet address in config/sheet.json is not a https://docs.google.com link.")


def google_host(url: str) -> bool:
    host = _host(url)
    return host.endswith((".google.com", ".googleusercontent.com"))


def _fetch_once(url: str, get, clock) -> str:
    started = clock()
    for _ in range(MAX_REDIRECTS + 1):
        with get(url, headers={"User-Agent": USER_AGENT, "Accept": "text/csv"}, timeout=TIMEOUT_SECONDS,
                 allow_redirects=False, stream=True) as answer:
            if answer.status_code in (301, 302, 303, 307, 308):
                url = urljoin(url, answer.headers.get("location") or "")
                if not google_host(url):
                    raise SheetError("The sheet address leads away from Google, so it was not read.")
                continue
            if answer.status_code != 200:
                raise requests.RequestException(f"HTTP {answer.status_code}")
            if "csv" not in (answer.headers.get("content-type") or "").lower():
                raise SheetError("Google did not send a table. Is the tab still published to the web as CSV?")
            body = b""
            for piece in answer.iter_content(65536):
                body += piece
                if len(body) > MAX_BYTES:
                    raise SheetError("The sheet is too big (over 2 MB), so it was not read.")
                if clock() - started > TOTAL_SECONDS:
                    raise requests.Timeout("too slow")
            try:
                return body.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise SheetError("The sheet's text could not be read (it is not UTF-8).") from None
    raise SheetError("The sheet address kept sending us somewhere else, so it was not read.")


def fetch_csv(url: str, get=None, sleep=time.sleep, clock=time.monotonic) -> str:
    """The published tab as text. A network problem is tried once more; a wrong answer is not."""
    check_address(url)
    get = get or requests.get
    for attempt in (1, 2):
        try:
            return _fetch_once(url, get, clock)
        except requests.RequestException as exc:
            if attempt == 1:
                sleep(RETRY_SECONDS)
                continue
            text = str(exc) if str(exc).startswith("HTTP ") else type(exc).__name__
            raise SheetError(f"Google Sheets did not answer ({text}).") from exc
    raise AssertionError("not reached")


# --------------------------------------------------------------------------
# Cleaning (pure)
# --------------------------------------------------------------------------
def plain_text(value) -> str:
    """One line of plain text: no HTML, no control or invisible characters, no phone numbers,
    e-mail addresses or dates of birth."""
    text = _TAG.sub(" ", _SCRIPT.sub(" ", str(value or "")))
    return " ".join(p for p in map(strip_phones, _RANGE_END.split(clean_text(_CONTROL.sub(" ", text)))) if p)


def real_date(text: str) -> str | None:
    if not _ISO_DATE.fullmatch(text):
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None


def clean_value(field: str, raw):
    """(the value or None, what is wrong with it or None). An empty box is (None, None)."""
    if not str(raw or "").strip():
        return None, None
    text = plain_text(raw)
    for _ in range(3):  # what is published is always already clean (cleaning it again changes nothing)
        if plain_text(text) == text:
            break
        text = plain_text(text)
    else:
        return None, "could not be made plain text"
    if _SHEET_ERROR.fullmatch(text):
        return None, "is a spreadsheet error"
    if field in DATE_FIELDS:
        day = real_date(text)
        return day, None if day else "is not a real date (yyyy-mm-dd)"
    if field == "rounds":
        if re.fullmatch(r"\d{1,2}", text) and 1 <= int(text) <= MAX_ROUNDS:
            return int(text), None
        return None, f"is not a whole number from 1 to {MAX_ROUNDS}"
    if not text:
        return None, "has nothing left after taking out phone numbers and e-mail addresses"
    limit = LIMITS.get(field, SHORT_LIMIT)
    if len(text) > limit:
        return None, f"is too long ({len(text)} characters, at most {limit})"
    return text, None


def _shown_id(raw) -> str:
    """An id for the run summary (public): plain, short, never a phone number."""
    return "'" + (plain_text(raw)[:60] or "?") + "'"


def read_table(text: str) -> list[dict]:
    """The rows as {column: cell}. The header must have every column (any order, extra ones ignored)."""
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error:
        raise SheetError("The sheet's table is broken, so it was not read.") from None
    header = [clean_text(c).lower() for c in rows[0]] if rows else []
    missing = [c for c in COLUMNS if header.count(c) != 1]
    if missing:
        raise SheetError("The first line of the sheet's site tab is not the expected one (check: "
                         + ", ".join(missing[:4]) + ("…" if len(missing) > 4 else "") + ").")
    place = {c: header.index(c) for c in COLUMNS}
    return [{c: (cells[i] if i < len(cells) else "") for c, i in place.items()} for cells in rows[1:]]


def clean_rows(rows: list[dict], known_ids) -> tuple[dict, list[str], list[str]]:
    """(details, waiting ids, one line per thing that was left out)."""
    details: dict[str, dict] = {}
    waiting: list[str] = []
    notes: list[str] = []
    seen: set[str] = set()
    for number, cells in enumerate(rows, start=2):
        # waiting_ids is a list of its own down the last column: nothing to do with its row
        wait = str(cells["waiting_ids"] or "").strip()
        if wait:
            if not _ID.fullmatch(wait) or wait not in known_ids:
                notes.append(f"row {number}: the waiting id {_shown_id(wait)} is not in the published list")
            elif wait not in waiting:
                waiting.append(wait)
        listing = str(cells["listing_id"] or "").strip()
        if not listing:
            if any(str(cells[f] or "").strip() for f in FIELDS):
                notes.append(f"row {number}: no listing_id, so the row was left out")
            continue
        if not _ID.fullmatch(listing) or listing not in known_ids:
            notes.append(f"row {number}: {_shown_id(listing)} is not in the published list, so the row was left out")
            continue
        if listing in seen:
            notes.append(f"row {number}: {listing} is in the sheet twice; the first row is used")
            continue
        seen.add(listing)
        found = {}
        for field in FIELDS:
            value, problem = clean_value(field, cells[field])
            if problem:
                notes.append(f"{listing}: {field} {problem}, so it was left out")
            elif value is not None:
                found[field] = value
        if found:
            details[listing] = found
        else:
            notes.append(f"{listing}: the row has no usable value")
    return details, waiting, notes


# --------------------------------------------------------------------------
# The file
# --------------------------------------------------------------------------
def load_json(path: Path):
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def good_previous(doc) -> dict:
    """The last details.json, or an empty one when there is none (or it is broken)."""
    if isinstance(doc, dict) and doc.get("schema") == SCHEMA and isinstance(doc.get("details"), dict) \
            and isinstance(doc.get("waiting"), list):
        return doc
    return {"schema": SCHEMA, "read_at": None, "changed_at": None, "ok": False, "error": None, "count": 0,
            "waiting": [], "details": {}}


def document(previous: dict, now_iso: str, details: dict, waiting: list, error: str | None) -> tuple[dict, bool]:
    """(the new details.json, did the details or the waiting list really change?)"""
    changed = details != previous["details"] or waiting != previous["waiting"]
    return {"schema": SCHEMA, "read_at": now_iso if error is None else previous.get("read_at"),
            "changed_at": now_iso if changed else previous.get("changed_at"),
            "ok": error is None, "error": error, "count": len(details), "waiting": waiting,
            "details": details}, changed


def build(previous, read, known_ids, now_iso: str) -> tuple[dict, bool, list[str]]:
    """The next details.json from the last one. `read()` gives the CSV text, or None = switched off.

    A read that fails, a wrong header or fewer than half of last time's rows never replaces good
    details: the old ones stay, with ok false and the reason."""
    previous = good_previous(previous)
    try:
        text = read()
        if text is None:  # switched off on purpose: no sheet details at all
            return *document(previous, now_iso, {}, [], "The sheet is switched off (config/sheet.json has "
                                                        "no address)."), []
        ids = known_ids()
        details, waiting, notes = clean_rows(read_table(text), ids)
        before = len(previous["details"])
        if len(details) * 2 < before:
            raise SheetError(f"The sheet has only {len(details)} usable Ready rows, fewer than half of the "
                             f"{before} of last time.")
    except SheetError as exc:
        return *document(previous, now_iso, previous["details"], previous["waiting"], str(exc)), []
    except Exception as exc:  # whatever happens here, the tournament data goes on
        return *document(previous, now_iso, previous["details"], previous["waiting"],
                         f"The sheet could not be read ({type(exc).__name__})."), []
    return *document(previous, now_iso, details, waiting, None), notes


def dump(doc: dict) -> bytes:
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_bytes(dump(doc))
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink()


def published_ids(data_dir: Path) -> set[str]:
    events = (load_json(data_dir / "events.json") or {}).get("events")
    ids = {e["id"] for e in events or [] if isinstance(e, dict) and isinstance(e.get("id"), str)}
    if not ids:
        raise SheetError("The tournament list could not be read, so the sheet was not matched to it.")
    return ids


def commit_message(doc: dict, now_iso: str) -> str:
    return f"data: {now_iso[:10]} (sheet details: {doc['count']} tournaments, {len(doc['waiting'])} waiting)"


def summary_markdown(doc: dict, changed: bool, notes: list[str]) -> str:
    lines = ["", "### Details from the Google Sheet", ""]
    if doc["ok"]:
        lines.append(f"{doc['count']} Ready rows used, {len(doc['waiting'])} waiting for a check. "
                     + ("**The details changed.**" if changed else "Nothing changed."))
    else:
        lines.append(f"**Not read:** {doc['error']} "
                     + (f"The last good details stay ({doc['count']} tournaments)." if doc["count"] else ""))
    if notes:
        lines += ["", f"Left out ({len(notes)}):"] + [f"- {n}" for n in notes[:MAX_NAMED]]
        if len(notes) > MAX_NAMED:
            lines.append(f"- … and {len(notes) - MAX_NAMED} more")
    return "\n".join(lines) + "\n"


def run(data_dir=DATA_DIR, config_path=CONFIG_PATH, csv_file=None, now=None, get=None,
        sleep=time.sleep) -> tuple[dict, bool, list[str]]:
    data_dir = Path(data_dir)
    now_iso = (now or datetime.now(IST)).astimezone(IST).replace(microsecond=0).isoformat()

    def read():
        if csv_file:
            return Path(csv_file).read_text("utf-8-sig")
        config = load_json(Path(config_path))
        if not isinstance(config, dict) or not isinstance(config.get("csv_url"), str):
            raise SheetError('config/sheet.json is missing or broken (it should be {"csv_url": "..."}).')
        url = config["csv_url"].strip()
        return fetch_csv(url, get, sleep) if url else None

    doc, changed, notes = build(load_json(data_dir / FILE_NAME), read, lambda: published_ids(data_dir), now_iso)
    write(data_dir / FILE_NAME, doc)
    return doc, changed, notes


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Read the Google Sheet's details into data/details.json.")
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--config", default=str(CONFIG_PATH))
    parser.add_argument("--csv", help="read this saved CSV file instead of the sheet (offline)")
    parser.add_argument("--github-output", metavar="FILE")
    parser.add_argument("--summary-file", metavar="FILE")
    args = parser.parse_args(argv)
    try:
        doc, changed, notes = run(args.data_dir, args.config, args.csv)
        text = summary_markdown(doc, changed, notes)
        print(text)
        if not doc["ok"] and daily.running_in_github():
            print(f"::warning title=Google Sheet::{doc['error']}")
        daily.write_summary(args.summary_file, text)
        if args.github_output:
            with open(args.github_output, "a", encoding="utf-8") as handle:
                handle.write(f"real_changes={'true' if changed else 'false'}\n")
                handle.write(f"commit_message={commit_message(doc, datetime.now(IST).isoformat())}\n")
    except Exception as exc:  # the sheet never fails the run
        print(f"The sheet step went wrong ({type(exc).__name__}); the tournament data goes on.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
