"""The details from the Google Sheet (scripts/sheet_details.py): made-up rows, never the real sheet."""
import json
import re
from datetime import timedelta

import pytest
import requests

import sheet_details as sd
import verify_published as vp
from conftest import NOW, ROOT, fx

URL = "https://docs.google.com/spreadsheets/d/e/MADE-UP/pub?gid=1&single=true&output=csv"
KNOWN = {"aicf-900001", "aicf-900002", "chessfee-9003", "kca-1-CAK-2027", *(f"aicf-{n}" for n in range(910000, 910040))}
HEADER = ",".join(sd.COLUMNS)
LATER = NOW + timedelta(hours=3)


def iso(when=NOW):
    return when.isoformat()


def table(*rows, header=HEADER):
    """Rows as dicts -> CSV text."""
    import csv
    import io
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    out.write(header + "\r\n")
    for row in rows:
        writer.writerow([row.get(c, "") for c in sd.COLUMNS])
    return out.getvalue()


def one(**fields):
    return {"listing_id": "aicf-900001", **fields}


def many(count, **fields):
    return table(*({"listing_id": f"aicf-{910000 + n}", "venue": f"Hall {n}", **fields} for n in range(count)))


def built(text, previous=None, now=NOW):
    def read():
        if isinstance(text, Exception):
            raise text
        return text
    return sd.build(previous, read, lambda: KNOWN, iso(now))


class Answer:
    def __init__(self, body=b"", status=200, content_type="text/csv; charset=utf-8", location=None):
        self.body, self.status_code = body, status
        self.headers = {"content-type": content_type, **({"location": location} if location else {})}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def iter_content(self, size):
        for i in range(0, len(self.body), size):
            yield self.body[i:i + size]


def web_of(*answers):
    """A fake requests.get: gives the answers in order (an exception is raised) and keeps the calls."""
    calls, queue = [], list(answers)

    def get(url, **options):
        calls.append((url, options))
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    get.calls = calls
    return get


# ---- the file ---------------------------------------------------------------------------
def test_the_made_up_sheet_gives_only_the_filled_fields_and_the_waiting_list():
    doc, changed, notes = built(fx("sheet_details.csv"))
    assert list(doc) == ["schema", "read_at", "changed_at", "ok", "error", "count", "waiting", "details"]
    assert doc["schema"] == 1 and doc["ok"] is True and doc["error"] is None and doc["count"] == 3 and changed
    assert doc["read_at"] == doc["changed_at"] == iso()
    assert doc["details"]["aicf-900001"] == {
        "name": "Made-up Lake Open 2027", "start": "2027-01-16", "end": "2027-01-17", "venue": "Lake View Hall",
        "address": "12 Lake Road, Lakepur 500001", "city": "Lakepur", "organiser": "Lakepur Chess Club",
        "sections": "Open, Under-15", "rounds": 9, "time_control": "25 min + 10 sec",
        "entry_fee": "₹3,000 until 31 Dec; ₹3,300 from 1 Jan", "other_fees": "₹200 spot entry",
        "prize_fund": "₹6,00,000", "register_by": "2027-01-15", "note": "No spot entry."}
    assert "address" not in doc["details"]["aicf-900002"]  # an empty box is not a field
    # the last column is a list of its own: it says nothing about the row it sits on, once each
    assert doc["waiting"] == ["kca-1-CAK-2027", "aicf-900001"]
    assert notes == ["row 3: the waiting id 'not-in-the-list' is not in the published list"]


# ---- cleaning -----------------------------------------------------------------------------
@pytest.mark.parametrize("field, raw, kept", [
    ("venue", "  Town \n Hall\t ", "Town Hall"),
    ("venue", "<b>Town</b> Hall<script>alert(1)</script>", "Town Hall"),
    ("venue", "Town\u200b Hall\x07", "Town Hall"),
    ("sections", "Below 1600 < 1800", "Below 1600 < 1800"),
    ("venue", "Hall, call 98422 05003", "Hall"),
    ("note", "Ask made.up@example.com or Ph: +91 98422-05003", "Ask or"),
    ("sections", "Under-8 (born on or after 1 Jan 2018)", "Under-8 (born from 1 Jan 2018)"),
    ("prize_fund", "₹20,00,000", "₹20,00,000"),
    ("note", "No fee for 1400-1499. 10% late fee after 10 Jan.", "No fee for 1400-1499. 10% late fee after 10 Jan."),
    ("note", "Call 9842 1400-1499. 10 boards", ". 10 boards"),
    ("rounds", "9", 9), ("rounds", "1", 1), ("rounds", "30", 30),
    ("register_by", "2027-01-15", "2027-01-15"),
    ("venue", "x" * 200, "x" * 200), ("note", "x" * 500, "x" * 500),
])
def test_values_are_plain_text_without_contact_details(field, raw, kept):
    assert sd.clean_value(field, raw) == (kept, None)
    assert sd.clean_value(field, kept) == (kept, None)  # cleaning twice changes nothing


@pytest.mark.parametrize("field, raw, why", [
    ("rounds", "0", "whole number"), ("rounds", "31", "whole number"), ("rounds", "7.5", "whole number"),
    ("rounds", "nine", "whole number"), ("rounds", "-3", "whole number"),
    ("register_by", "2027-02-30", "real date"), ("register_by", "15-01-2027", "real date"),
    ("start", "soon", "real date"), ("end", "2027-1-5", "real date"),
    ("venue", "x" * 201, "too long"), ("note", "x" * 501, "too long"),
    ("venue", "98422 05003", "nothing left"), ("entry_fee", "#REF!", "spreadsheet error"),
])
def test_a_bad_value_is_left_out_and_named_and_the_rest_of_the_row_stays(field, raw, why):
    doc, _, notes = built(table(one(city="Lakepur", **{field: raw})))
    assert doc["ok"] and doc["details"] == {"aicf-900001": {"city": "Lakepur"}}
    assert len(notes) == 1 and notes[0].startswith(f"aicf-900001: {field} ") and why in notes[0]
    assert "98422" not in notes[0]


def test_unknown_and_repeated_ids_are_named_and_the_first_row_wins():
    doc, _, notes = built(table(one(venue="First"), {"listing_id": "aicf-1", "venue": "Nowhere"},
                                one(venue="Second", city="Late"), {"venue": "No id"},
                                {"listing_id": "call 98422 05003", "venue": "X"}, {"listing_id": "aicf-900002"}))
    assert doc["details"] == {"aicf-900001": {"venue": "First"}} and doc["count"] == 1
    text = "\n".join(notes)
    assert "row 3: 'aicf-1' is not in the published list" in text and "row 4: aicf-900001 is in the sheet twice" in text
    assert "row 5: no listing_id" in text and "aicf-900002: the row has no usable value" in text
    assert "98422" not in text and len(notes) == 5


def test_columns_may_move_or_grow_but_every_one_must_be_there():
    names = list(reversed(sd.COLUMNS)) + ["my own column"]
    text = ",".join(names) + "\n" + ",".join({"listing_id": "aicf-900001", "venue": "Hall"}.get(n, "") for n in names)
    assert built(text)[0]["details"] == {"aicf-900001": {"venue": "Hall"}}


# ---- a bad read never replaces good details ------------------------------------------------
@pytest.mark.parametrize("bad, reason", [
    (sd.SheetError("Google Sheets did not answer (HTTP 500)."), "did not answer"),
    (ValueError("anything"), "could not be read (ValueError)"),
    ("", "first line"),
    ("<html><body>Sign in</body></html>", "first line"),
    (table(one(venue="X"), header=HEADER.replace("venue", "hall")), "check: venue"),
    (table(one(venue="X"), header=HEADER + ",venue"), "check: venue"),
    (HEADER + '\naicf-900001,"never closed', "table is broken"),
    (many(4), "only 4 usable Ready rows, fewer than half of the 10"),
    (HEADER + "\n", "only 0 usable"),
])
def test_after_a_bad_read_the_old_details_stay_with_the_reason(bad, reason):
    good, _, _ = built(many(10))
    doc, changed, _ = built(bad, good, LATER)
    assert doc["ok"] is False and reason in doc["error"] and not changed
    assert doc["details"] == good["details"] and doc["count"] == 10 and doc["waiting"] == good["waiting"]
    assert doc["read_at"] == good["read_at"] and doc["changed_at"] == good["changed_at"]  # the last GOOD read
    again, changed, _ = built(many(10), doc, LATER + timedelta(hours=3))
    assert again["ok"] is True and again["error"] is None and not changed


def test_exactly_half_the_rows_is_still_a_good_read():
    good, _, _ = built(many(10))
    doc, changed, _ = built(many(5), good, LATER)
    assert doc["ok"] and doc["count"] == 5 and changed


def test_only_a_new_read_time_is_not_a_change_but_a_value_or_a_waiting_id_is():
    first, changed, _ = built(many(3))
    assert changed
    same, changed, _ = built(many(3), first, LATER)
    assert not changed and same["read_at"] == iso(LATER) and same["changed_at"] == iso()
    other, changed, _ = built(many(3, city="Newtown"), same, LATER)
    assert changed and other["changed_at"] == iso(LATER)
    assert built(many(3, waiting_ids="aicf-900001"), first, LATER)[1]


def test_a_broken_or_missing_old_file_is_no_reason_to_stop():
    for old in (None, [], {"schema": 2}, {"schema": 1, "details": [], "waiting": []}):
        doc, changed, _ = built(many(2), old)
        assert doc["ok"] and doc["count"] == 2 and changed


# ---- fetching -----------------------------------------------------------------------------
def test_it_follows_google_only_with_a_timeout():
    get = web_of(Answer(status=307, location="https://doc-0s-sheets.googleusercontent.com/pub/x"),
                 Answer(b"\xef\xbb\xbfhello"))
    assert sd.fetch_csv(URL, get) == "hello"
    assert [c[0] for c in get.calls] == [URL, "https://doc-0s-sheets.googleusercontent.com/pub/x"]
    assert all(c[1]["timeout"] and c[1]["allow_redirects"] is False for c in get.calls)


@pytest.mark.parametrize("url", [
    "http://docs.google.com/x", "https://example.com/x", "https://docs.google.com.example.com/x",
    "https://docs.google.com@example.com/x", "https://user@docs.google.com/x", "https://docs.google.com:8443/x",
    "file:///etc/passwd", "nonsense"])
def test_any_other_address_is_refused_before_a_request(url):
    get = web_of()
    with pytest.raises(sd.SheetError, match="docs.google.com"):
        sd.fetch_csv(url, get)
    assert get.calls == []


@pytest.mark.parametrize("location", ["https://example.com/a", "http://docs.google.com/a", "https://evilgoogle.com/a",
                                      "https://googleusercontent.com.example.com/a"])
def test_a_redirect_away_from_google_is_not_followed(location):
    get = web_of(Answer(status=302, location=location))
    with pytest.raises(sd.SheetError, match="away from Google"):
        sd.fetch_csv(URL, get)
    assert len(get.calls) == 1


def test_one_retry_for_a_network_problem_then_a_plain_reason():
    waits = []
    get = web_of(requests.ConnectionError("down"), Answer(b"ok"))
    assert sd.fetch_csv(URL, get, waits.append) == "ok" and waits == [sd.RETRY_SECONDS]
    get = web_of(Answer(status=500), Answer(status=503))
    with pytest.raises(sd.SheetError, match=r"did not answer \(HTTP 503\)"):
        sd.fetch_csv(URL, get, waits.append)
    assert len(get.calls) == 2


def test_too_big_too_slow_a_web_page_and_a_redirect_loop_are_refused():
    with pytest.raises(sd.SheetError, match="too big"):
        sd.fetch_csv(URL, web_of(Answer(b"x" * (sd.MAX_BYTES + 1))))
    with pytest.raises(sd.SheetError, match="still published"):
        sd.fetch_csv(URL, web_of(Answer(b"<html>", content_type="text/html")))
    with pytest.raises(sd.SheetError, match="kept sending"):
        sd.fetch_csv(URL, web_of(*[Answer(status=302, location=URL)] * 9))
    with pytest.raises(sd.SheetError, match="UTF-8"):
        sd.fetch_csv(URL, web_of(Answer(b"\xff\xfe\x00")))
    ticks = iter(range(0, 1000, 50))
    with pytest.raises(sd.SheetError, match="did not answer"):
        sd.fetch_csv(URL, web_of(*[Answer(b"x" * 200_000)] * 2), lambda s: None, lambda: next(ticks))


# ---- the whole step -------------------------------------------------------------------------
@pytest.fixture
def folder(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "events.json").write_text(json.dumps({"schema_version": 6, "events": [{"id": i} for i in sorted(KNOWN)]}))
    return data


def config(tmp_path, url):
    path = tmp_path / "sheet.json"
    path.write_text(json.dumps({"csv_url": url}))
    return path


def test_an_empty_address_is_switched_off(folder, tmp_path):
    get = web_of()
    doc, changed, _ = sd.run(folder, config(tmp_path, " "), get=get, now=NOW)
    assert get.calls == [] and not changed and doc["details"] == {} and "switched off" in doc["error"]
    assert json.loads((folder / "details.json").read_text("utf-8")) == doc


def test_a_run_writes_details_and_touches_nothing_else(folder, tmp_path):
    before = (folder / "events.json").read_bytes()
    body = fx("sheet_details.csv").encode()
    doc, changed, _ = sd.run(folder, config(tmp_path, URL), get=web_of(Answer(body)), now=NOW)
    assert changed and doc["count"] == 3
    assert sorted(p.name for p in folder.iterdir()) == ["details.json", "events.json"]
    assert (folder / "events.json").read_bytes() == before
    raw = (folder / "details.json").read_bytes()
    assert b"\r" not in raw and "₹" in raw.decode("utf-8")


def test_the_command_never_fails_and_says_what_happened(folder, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    out, summary = tmp_path / "out.txt", tmp_path / "summary.md"
    options = ["--data-dir", str(folder), "--github-output", str(out), "--summary-file", str(summary)]
    assert sd.main(options + ["--csv", str(ROOT / "tests" / "fixtures" / "sources" / "sheet_details.csv")]) == 0
    assert "real_changes=true\ncommit_message=data: " in out.read_text()
    assert "(sheet details: 3 tournaments, 2 waiting)" in out.read_text()
    assert "3 Ready rows used, 2 waiting" in summary.read_text("utf-8") and "not-in-the-list" in summary.read_text("utf-8")
    out.unlink()
    assert sd.main(options + ["--csv", str(tmp_path / "nothing.csv")]) == 0
    assert "real_changes=false" in out.read_text() and "::warning title=Google Sheet::" in capsys.readouterr().out
    assert "The last good details stay (3 tournaments)" in summary.read_text("utf-8")
    # no events.json, a broken config, an unwritable folder: still 0
    assert sd.main(["--data-dir", str(tmp_path / "events-missing"), "--csv", str(tmp_path / "x")]) == 0
    monkeypatch.setattr(sd, "write", lambda *a: 1 / 0)
    assert sd.main(options + ["--csv", str(tmp_path / "x")]) == 0


# ---- the committed files, the published file and the workflow -------------------------------------
# No test here reads data/details.json or the address in config/sheet.json: the tests run before
# every build, so a problem with the sheet would stop the tournament data.
def test_a_wrong_address_in_the_config_is_only_a_reason_in_the_file(folder, tmp_path):
    get = web_of()
    doc, changed, _ = sd.run(folder, config(tmp_path, "PASTE_LINK_HERE"), get=get, now=NOW)
    assert get.calls == [] and not changed and "is not a https://docs.google.com link" in doc["error"]
    (tmp_path / "sheet.json").write_text("{ broken")
    assert "missing or broken" in sd.run(folder, tmp_path / "sheet.json", get=get, now=NOW)[0]["error"]


def test_a_value_that_becomes_a_tag_or_a_number_only_after_cleaning_is_cleaned_too():
    for raw in ("<<b>script>x</script>", "98<i>422</i>05003 Hall", "a <b<i>> c"):
        value, _ = sd.clean_value("venue", raw)
        assert value is None or sd.plain_text(value) == value and not sd._TAG.search(value) and "05003" not in value


CORS = {"access-control-allow-origin": "*"}


def published(**changes):
    doc, _, _ = built(fx("sheet_details.csv"))
    return json.dumps({**doc, **changes})


def test_the_published_check_reads_the_details():
    problems, shown, read = vp.check_file("details.json", 200, CORS, published())
    assert problems == [] and "3 tournaments, 2 waiting" in "\n".join(shown) and read["count"] == 3
    problems, shown, _ = vp.check_file("details.json", 200, CORS, published(ok=False, error="Google is asleep."))
    assert problems == [] and "NOT READ NOW: Google is asleep." in "\n".join(shown)  # shown, not a failure
    events = {"events": [{"id": i} for i in KNOWN - {"chessfee-9003"}]}
    assert vp.check_together({"events.json": events, "details.json": read}) == [
        "details.json: chessfee-9003 is not in events.json"]
    assert vp.check_together({"events.json": {"events": [{"id": i} for i in KNOWN]}, "details.json": read}) == []


@pytest.mark.parametrize("changes, expected", [
    ({"schema": 2}, "schema is not 1"), ({"count": 9}, "count is 9"), ({"details": []}, "count is 3"),
    ({"ok": False, "error": None}, "no error is given"),
    ({"details": {"aicf-900001": {"phone": "x"}}, "count": 1}, "should not be there"),
    ({"details": {"aicf-900001": {"venue": "<b>x</b>"}}, "count": 1}, "should not be there"),
    ({"details": {"aicf-900001": {"venue": "98422 05003"}}, "count": 1}, "should not be there"),
])
def test_the_published_check_names_a_wrong_details_file(changes, expected):
    problems, _, read = vp.check_file("details.json", 200, CORS, published(**changes))
    assert expected in problems[0] and read is None


def test_the_workflow_reads_the_sheet_every_run_and_it_can_never_stop_the_data():
    workflow = (ROOT / ".github" / "workflows" / "daily.yml").read_text("utf-8")
    step = workflow[workflow.index("- name: Read the details from the Google Sheet"):workflow.index("- name: Commit the data")]
    assert workflow.index("scripts/build_events.py") < workflow.index("scripts/sheet_details.py") < workflow.index("git commit")
    assert "continue-on-error: true" in step and "if: steps.build.outcome == 'success'\n" in step
    assert "real_changes" not in step  # not only when the tournament list changed
    assert "steps.sheet.outputs.real_changes == 'true'" in workflow
    assert "docs.google.com" not in workflow  # the address lives in config/sheet.json


def test_events_json_and_its_schema_are_untouched_by_the_sheet():
    source = (ROOT / "scripts" / "build_events.py").read_text("utf-8")
    assert "sheet_details" not in source and re.search(r"SCHEMA_VERSION = 6\b", (ROOT / "scripts" / "eventlib.py").read_text("utf-8"))
