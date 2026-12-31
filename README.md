# boostchess-tournaments

A small tool that gathers chess tournaments in India from public websites into
one tidy file, `data/events.json`. Old tournaments are kept, and you can add your
own tournaments or fix mistakes by editing two simple spreadsheet-style files.

> **Source: All India Chess Federation, aicf.in. Dates and details can contain
> errors; always check with AICF.**
> Events from the other sites are only *listed* there; they are not checked by
> AICF (see "Trust labels" below).

The same JSON file is used by both the website and the Android app, so a fix
made here shows up in both.

## What it does

1. Reads up to eight sources (see "The sources"), politely, one after the other.
2. Cleans each entry up (dates, codes, place, state, country).
3. **Keeps history.** A tournament is never deleted. If a site stops listing one,
   we keep it and mark it `gone_from_source`.
4. Adds your own tournaments from `data/manual/events.csv`.
5. Applies your fixes from `data/manual/overrides.csv`.
6. **Finds the same tournament on several sites and groups the records** (none is removed;
   see "Duplicates across sites").
7. Writes `data/events.json`, `data/meta.json`, the check list `data/review/dedup_review.csv`,
   the quality report `data/quality.json` and your daily to-do list `data/review.csv`
   (see "Daily review (10 minutes)").
8. Reads the venue, fees, prizes and other details from the Google Sheet into `data/details.json`
   (see "The details from the Google Sheet").

If a source looks broken (it fails, or gives less than half of last time), the tool
**keeps that source's previous events, notes the problem in `meta.json`, and carries
on with the other sources.** One broken site never stops the rest. Only if *every*
source fails does the run stop, writing nothing.

## The sources

**Adding a new source:** first read only the site's `robots.txt` and its terms / terms of use /
disclaimer pages (found with a web search, not by opening the site's other pages). No other page of
that site is fetched until both allow automated reading (a site with no terms page at all: say so). If either forbids it, or the pages need a login, the site is not
added, and the reason is written down (see `docs/STATE_SOURCES_T13.md`).

| Source | What we read | What we store |
|---|---|---|
| `aicf` | <https://aicf.in/all-events/> (the whole list, one request) | name, codes, dates, place, brochure link |
| `kca` | the Kerala Chess Association's events page, <https://www.keralachessassociation.com/events>: the *Upcoming & Ongoing* list, plus events in the *Completed* list that ended in the last 60 days (the previous year's list, through the page's own year menu, only when those 60 days reach back into it; older years are not read); an event's page only for upcoming events that are new or whose row changed | name, KCA event code (in `codes`, e.g. `736/CAK/2026`), dates, district (as `city`), state `Kerala`, venue, the event page link (`source_url`), brochure link, a registration link only if the page has a working one. The type label: **FIDE** gives `fide_rated` = `true` ("stated"); **STATE** gives the category `KCA state rated` and leaves `fide_rated` empty; **EVENT** adds nothing |
| `tnsca` | the Tamil Nadu State Chess Association calendar, <https://tamilchess.com/tournament-registration/>: this year's page (`?y=2026`, from the page's own year menu), next year's page when the menu offers it, and last year's page only in January and February; one request per page, then the event pages (see below). Upcoming events and those that ended in the last 60 days are kept | name, TNSCA event code (in `codes`, e.g. `RR-24/CBE/26-27`), dates, place (as `city`), state `Tamil Nadu`, the event page link (`source_url`). A row that is also in the page's *Fide Rated Events* table gives `fide_rated` = `true` ("stated"). From the event's own page: the brochure (*Download prospectus*) and a registration link when one is labelled |
| `ksca` | the Karnataka State Chess Association tournaments list, <https://karnatakachess.com/tournaments/>: page 1 and the next pages through the page's own *Next Events* link (at most 8 pages, about 12 events each); upcoming and ongoing events only, then the event pages (see below) | name, dates (the start from the page's machine-readable date, the end from its text), venue and address (as `place_text`), town (as `city`) and state from the address, the event page link (`source_url`), the category in `tags.categories` (*FIDE Rating Events*, *National Events*, *State Selection Tournaments*, *Monthly Tournaments*). An event filed under **FIDE Rating Events** gives `fide_rated` = `true` ("stated"). From the event's own page: the brochure (the embedded PDF) and a registration link when one is labelled |
| `upcsa` | the UP Chess Sports Association tournaments page, <https://upchess.org/tournament.php> (one request, no event pages) | name, dates, district or town (as `city`; often a district such as "Kanpur Nagar"), state `Uttar Pradesh`, the level (`State Level`, `National Level`; and the type when it is not "For All", e.g. `For Schools`) in `tags.categories`, the last day of the normal entry dates as `registration_deadline` (the late-fee dates are not used), the brochure link and a result link when the page has one. `cancelled` when the status says so. Nothing on the page says FIDE rated, so only the name can |
| `aoca` | the All Odisha Chess Association calendar, <https://odishachess.com/calendar/> (one request, no event pages): one table per season; only the left-hand, state-event columns (the right-hand columns are AICF's national championships in other states, which AICF's list already has). Upcoming events and those that ended in the last 60 days are kept; a row with only a section name and no organiser, dates or place (not scheduled yet) is not an event yet | name (a section alone, such as "Under 19 (Junior)", becomes "Odisha State Under 19 (Junior) Chess Championship"), the AICF event code(s) written as `505919/505920/OD(S)/2026` (in `codes`, which groups the record with AICF's; the first code gives the id `aoca-505919`), dates (`12-Nov-26`: a two-digit year is 20YY), the venue (as `place_text`), its town (as `city`) only when the venue line ends in one (`BBSR` is Bhubaneswar; a district such as "Kalahandi" never blocks a match), state `Odisha`, the organiser, the circular link (`brochure_url`) |
| `abca` | the All Bihar Chess Association calendars, <https://biharchess.org/>: the home page for its *Tournament Calendars* menu, then the newest two season pages it links to (`/calendar-2026-27/`, `/calendar-2025-26/`); no event pages, no circular files, never the player registration lists | name, dates, the *City* column (as `city`; a district town, so it never blocks a match), state `Bihar`, the circular link (`brochure_url`), the *Results & Standing* link (`results_url`, a Chess-Results page: it groups the record with the same Chess-Results record). **The 2026-27 page writes dates without a year** ("12-13 December"), and a season is not a year, so a year is taken only from the event itself: a year in the date cell, one year in the event's name ("..., 2026"; a season like "2026-27" is not one), or a full date in its circular's file name that is its first or last day (`...-03-05-2026.pdf`). They must agree. Otherwise the record has no dates, `dates_suspect` is set, the page's text stays in `raw_dates`, and `data/review.csv` asks you to read the circular. Kept: events with dates that are upcoming or ended in the last 60 days, and, from the newest season page, events without dates that have no results link yet (a results link means it has been played) |
| `chessfee` | the *Ongoing* and *Upcoming* pages of <https://www.chessfee.com/>; a tournament's details page only when it is new or its listing card changed | name, dates, venue, organiser, the tournament page link (`source_url`), the **Register Now** link (`register_url`), the category label (in `tags.categories`) |
| `chessresults_ind` | the Chess-Results list for India (`fed=IND`), using the page's own menu: *running (up to 3 weeks)*, *starting in the next 7 days* and *starting later*; a tournament page only when new or changed | name, dates, venue, organiser, tournament page link, a registration link if the page has a clearly labelled one. The **Rating calculation** row: "Rating international" (also with "Rating national") gives `fide_rated` = `true` ("stated"); "Rating national" alone or "not rated" gives `false` ("stated"); "-" (most pages) says nothing; if it disagrees with the name, the name's value stays. The brochure link: a file in *Download Files* named brochure / prospectus / circular / invitation, otherwise the only PDF there unless its name looks like results, pairings, starting rank, players, ranking, prizes, rules, minutes or a meeting (several PDFs and none named like a brochure: none). *Number of rounds* is not kept (no place for it in the schema). The *FIDE-Event-ID* row: FIDE uses AICF's event code for Indian events, so a 6-digit number there becomes one of the record's AICF `codes` when exactly one AICF event has that code and no other one (an AICF row with two codes is two sections listed together, so it is not used); the shared code then groups the two records. The number itself is kept in the snapshot (`data/sources/chessresults_ind.json`, `listing.fide_event_ids`) |
| `chessbase_calendar` | **switched off and not published since 28 Nov 2026**: ChessBase India's Terms of Use ask not to scrape the site in bulk without written permission (a request is drafted in `docs/PERMISSION_EMAILS.md`). The code stays; its last snapshot is kept in `archive/` (see `archive/README.md`). When on: the ChessBase India calendar, <https://chessbase.in/chess-calendar>: India and abroad, not online-only | name, dates, place, country, the event page link under `/chess-calendar/event/`, a brochure link |

Rules every source follows:

- We **check `robots.txt` at the start of every run**. If it does not allow a page,
  that source is skipped and the reason is written to `meta.json`.
- One clear name: `BoostchessBot (+https://github.com/sujith2krishna-cpu/boostchess-tournaments)`.
- Each source is fetched **at most once every 12 hours**, with at least **3 seconds between requests** to the same
  site, a time-out, **one retry**, and at most **60 requests per site per run**.
- We store **facts and links only**. We never copy descriptions, posters, brochure
  files or phone numbers. A brochure is just a link to the organiser's file.
- **We only link to registration pages.** Nobody registers or pays here: the
  *Register* button on the website simply opens the organiser's own page.
- Phone numbers and e-mail addresses found on a page are removed before anything is saved.

Things to know:

- **KSCA and TNSCA event pages** (since 28 Nov 2026; both sites' `robots.txt` and terms allow it):
  we read the own page of an event we already list that is not over, only when the event is new
  or its list line changed, at most 45 pages a run (soonest first; the rest wait for the next
  run). Only the event's own text is read, for the brochure link (a labelled link, or the only
  PDF) and a registration link (only when labelled). The organiser's phone and e-mail on those
  pages are never read. If a page cannot be read nothing changes, and a link once found is never
  removed.
- Chess-Results shows at most 50 tournaments per list, so a very busy day can hide some;
  they appear later.
- The KCA events page writes the year once, after the end date, and it is the end date's
  year. So when the start month comes later than the end month ("Dec 29 - Jan 02, 2026"),
  the tournament started in the year before: 29 Dec 2025 to 2 Jan 2026. Such an event is not
  flagged as suspect, and the page's own text stays in `raw_dates` so it can be checked.
- KCA gives a **district**, not a town, as the place (stored as `city`). When records are
  compared, a district matches the towns inside it (Ernakulam matches Kochi or Aluva), two
  different districts never match, and a town we do not know is "unknown", never "different".
  UPCSA's *District/City* is often a district too ("Lakhimpur Kheri" for Gola Gokaran Nath), so it
  is treated the same way: it never blocks a match with a different town name. The same goes for
  AOCA's venue towns ("Kalahandi") and ABCA's *City* column ("Banka").
- Chess-Results tournament pages are read only when a tournament is new or its line in the list
  changed. After a change in how those pages are read, the stored ones can be refreshed once, by
  hand: `python scripts/refresh_chessresults.py fetch <folder outside the repo>` (polite, stops
  before starting if more than 400 pages would be needed) and then `... apply <folder>`, then a
  normal build. The daily run never does this.
- The TNSCA calendar page without `?y=` shows **2017** in its *All Events* table, so we always ask
  for a year from the page's own menu. Its *Place* is sometimes a district rather than the town
  (`Chengalpattu` for suburbs of Chennai), and its spellings can differ from AICF's (`Pudukottai` /
  `Pudukkottai`, `Tirupattur` / `Tirupattur DT`); such records are not grouped automatically yet,
  use `pairs.csv` if they matter.
- The KSCA list writes the year only when it is not the current one ("December 30 @ 9:00 am -
  January 3, 2027 @ 6:00 pm"). An end without a year is in the start's year; if that puts the end
  before the start, the event is flagged as suspect and the text kept, never fixed. Events leave the
  list once they are over, so a finished KSCA event is kept with `gone_from_source` = `true`.
- Renamed towns count as one place when records are compared (`Bangalore` / `Bengaluru`,
  `Belgaum` / `Belagavi`, `Hubli` / `Hubballi`, `Bombay` / `Mumbai`, ...: `TOWN_RENAMES` in
  `scripts/dedup.py`, official renames only, plus two spellings TNSCA uses: `Pudukottai` /
  `Pudukkottai` and `Tirupattur DT` / `Tirupattur`). A district is never made the same as a town
  (TNSCA's `Chengalpattu` is not `Chennai`). A short AICF name can still be too vague to prove a
  match (`INVENTIVE 2.0 FIDE-rated Rapid Chess Tournament` has one distinctive word); use
  `pairs.csv` for those.
- The ChessBase calendar page only contains the month that is open by default (the
  other months are loaded by the page through a data service that its `robots.txt`
  asks robots not to use, so we do not use it). A run therefore sees the current
  month plus the first month of the next year pages. We do not guess the rest.

### Switching a source off

Open `config/sources.json` (on GitHub: open the file, click the pencil, change `true`
to `false`, commit):

```json
{
  "aicf": {"enabled": true},
  "chessfee": {"enabled": false},
  "chessresults_ind": {"enabled": true},
  "chessbase_calendar": {"enabled": true}
}
```

A switched-off source is not contacted at all. Its old events stay in the file.

A source we may not publish gets `"publish": false` as well (`{"enabled": false, "publish": false}`):
it is not contacted, and none of its records go into the published files (`events.json`, the
quality report, the review list, or another record's `also_listed_on`). Its snapshot must then
live outside `data/` (GitHub Pages publishes all of `data/`); we keep it in `archive/`, and a run
warns if it is still in `data/sources/`. Lines in `pairs.csv` or `overrides.csv` that name its
records stay (they only give a warning) and work again if it is switched back on.

### Duplicates across sites

Many tournaments are listed on two or three sites. **Every site's record stays in
`events.json`**; records of the same tournament are **grouped**, never removed or hidden.

- Every event has a `group_id`. In a group of several records one is the **primary**: the AICF
  record if there is one and its dates are not suspect; otherwise manual, then KCA, then TNSCA, then KSCA, then UPCSA, then AOCA, then ABCA, then chessfee,
  then Chess-Results, then ChessBase. The others get `merged_into` = the primary's `id`.
- **Website and app: show only events with `merged_into` = `null`** (and `hidden` = `false`).
  The primary lists the other sites in `also_listed_on` and fills its own gaps (registration,
  results and brochure links, city, state, organiser) from them. It never overwrites a value it
  already has. If the primary's dates are suspect and another record's are fine, the primary
  shows those dates and `dates_from` names the record they came from (`raw_dates` still shows
  what its own site wrote).

How two records from **different sites** are compared, in this order:

1. Different country: not the same.
2. Different state, or different city: not the same, but only when **both** are known. A
   missing state or city never blocks.
3. Start dates more than 1 day apart: not the same. End dates are not used (sites often get
   them wrong). Exception: when you have said in `pairs.csv` that two such records are the same
   (ChessBase 21 Nov, AICF 27 Nov), the other copies with either of those dates may join the group
   too; a third date still keeps a record out. The group then gets a **dates_disagree** line in
   `data/review.csv` (see "Daily review").
4. Names are cleaned up. First the **tails** that Chess-Results often adds at the end are
   dropped: "Organised by ...", a bracketed person's name like "(Mr. ...)", a date
   ("20th Dec 2026", "-> 27 Nov 2026 - 29 Nov 2026", "2 to 6 DEC") and a place that equals the
   event's own city ("... - Coimbatore"), only at the very end and never the whole name. Then:
   lower case, no punctuation, no dates written in the title ("29 NOV"),
   no years, no Indian state names, no "CITY - " in front, no filler words (chess, tournament,
   international, open, fide, rated, rating, edition, the, of, level, championship, prize fund,
   ...). The remaining words are compared as a **set**, in any order: shared words divided by
   all words. A name with fewer than 2 distinctive words can never prove "same" on its own,
   with one exception: when the **whole name is the same word for word** on both sites (like
   "International FIDE Rated Above 1800 Open Chess Tournament 2026") and the state or city is
   known and the same, the name counts as a full match.
5. **Section guard:** if the rating limit ("below 1800", "above 2100", "U1600"), the age group
   (U11, ...), the category letter ("Category B" vs "Category C") or the format (rapid vs
   blitz, when both say one) differ, they are **not** the same, whatever else matches.
6. **Strong proof:** the same AICF event code or the same Chess-Results page means the same
   tournament (this beats rules 2 to 5). An AICF code is read from another site's name next to
   the word "AICF" ("AICF Event Code: 502180/KL"), or in AICF's own full form anywhere
   (`499268/KA(R)/2026`: 6 digits, a state code, `(R)` or nothing, the year). The same brochure link beats the name (rule 4) only,
   because one brochure often covers several sections.
7. **Score** = 0.85 x name + 0.10 x place (same city 1, same state 0.5) + 0.05 x same end
   date. **0.80 or more: same group. 0.50 to 0.80: kept apart and flagged** with
   `flags.possible_duplicate_of` (the better-ranked record's `id`). Below 0.50: different.
   **Different academies are not flagged:** when both names name their own academy, club,
   foundation or association ("Vetrious Chess Academy ...", "Dragon Chess Academy ...") and those
   differ (one spelling of one name, like Vetri / Veteri, counts as the same), a 0.50-0.80 pair is
   not flagged, unless the venue or the organiser matches. A code, a Chess-Results page or a
   brochure link still proves "same", and `pairs.csv` still beats it all.

Two records from the same site are never grouped automatically, and a group never takes in two
records that a rule above calls different (so two sections cannot end up together through a
third record). If several AICF events share one code, that code proves nothing. When two pairs
have the same score, the one with the lower ids is decided first (`chessfee-1832` before
`chessfee-1876`), so the groups do not depend on the order the records were read in.

**Check list:** `data/review/dedup_review.csv` lists every *same* and *possible* pair, lowest
score first: both ids, sources, names, dates and places, the score, the decision and why.
Open it on GitHub to check the grouping.

**You decide:** `data/manual/pairs.csv` forces a pair to be the same or not, and beats all of
the above (see "How to say two events are (not) the same").

### Trust labels

- `listed_by` says who listed it: `aicf`, `kca`, `tnsca`, `ksca`, `upcsa`, `aoca`, `abca`, `chessfee`, `chess-results`,
  `chessbase`
  or `manual`. Names for people: `aicf` All India Chess Federation, `kca` Kerala Chess
  Association, `tnsca` Tamil Nadu State Chess Association, `ksca` Karnataka State Chess Association, `upcsa` UP Chess Sports Association, `aoca` All Odisha Chess Association, `abca` All Bihar Chess Association, `chessfee` chessfee, `chess-results` Chess-Results, `chessbase` ChessBase India
  (`SOURCE_LABELS` in `scripts/eventlib.py`; the website keeps its own copy).
- `verified` is `true` **only for AICF, KCA, TNSCA, KSCA, UPCSA, AOCA and ABCA (the state associations, affiliated to AICF)
  and manual events** (and for the primary of a group that contains one of them). The other
  sites' events are listed, not verified.
- Importance when values differ: override > manual > AICF > KCA > TNSCA > KSCA > UPCSA > AOCA > ABCA > the other sites.

## Running it

You need Python 3.

```powershell
pip install -r requirements.txt
python scripts/build_events.py
```

A source fetched less than 12 hours ago is skipped (add `--force` for a deliberate refresh).
`--summary-file` and `--github-output` are for the daily Action.
`--html some-saved-aicf-page.html` runs offline with a saved AICF page only.

To run the tests: `pip install -r requirements-dev.txt` and then `pytest`. The tests never use
the internet (a test that tries fails).

**Every pull request now shows a test check** (**Tests / pytest**, from
`.github/workflows/tests.yml`): it runs all the tests on the pull request's code. Never merge
while it is red. It only reads: it fetches no live site, uses no secrets, commits and publishes
nothing, and does not touch the daily data run. You can also start it by hand: **Actions** tab →
**Tests** → **Run workflow**.

At the end it prints a short summary per source and overall: events found, how
many are ongoing, upcoming or past today (Indian time), how many have a register
link, how many records were grouped as the same tournament, and possible duplicates.

## The daily run (GitHub Action)

Every **3 hours, at minute 17** (`17 */3 * * *`, a quiet minute, because GitHub drops busy-hour
schedules), GitHub runs `.github/workflows/daily.yml`. Each source is fetched only when its
last good fetch is **12 or more hours old**, so most runs fetch nothing: they test, publish and
check, and finish in about a minute. The steps:

1. runs the tests first (if one fails, nothing is fetched or committed);
2. runs `scripts/build_events.py` (all politeness rules above apply);
3. **commits the new data to `main` only if something real changed** (not just
   timestamps), as `github-actions[bot]`, with a message like
   `data: 2026-11-25 (+3 new, 2 changed; sources ok: aicf, chessfee, chessresults_ind, chessbase_calendar)`.
   Only the `data/` folder is ever committed;
4. publishes the `data/` folder on GitHub Pages (whether or not anything was committed) and
   checks the published files;
5. **stale-data alarm:** if even the newest successful fetch of any source is more than
   **30 hours** old, the run fails (the robot has stopped bringing in data);
6. **heartbeat:** if any source has had no successful fetch for 3 days, the run fails and
   names the source;
7. **missed-fetch alarm:** if a switched-on source has been **due for more than 6 hours**
   (due = 12 hours after its last good fetch) **without any fetch attempt**, the run fails and
   names the source. The run compares `meta.json` from *before* its own build with the time it
   started, so the first run after GitHub skipped some scheduled runs fails and tells you.
   (GitHub can only e-mail you when a run happens: if it stops running the schedule
   altogether, the next run that does happen raises this alarm.)

Every run has a **job summary** (open the run on GitHub, then *Summary*): per-source
counts, ongoing / upcoming / past, any problems, whether something was committed, and the
**data quality** table (see "Quality report"). A quality drop shows as a yellow warning on the
run; it does not fail it.

A change in `data/review.csv` or in the numbers of `data/quality.json` also counts as a real
change and is committed (a new day moves the 30-day window), so the files you open on GitHub
are up to date. Their times alone never cause a commit.

### Published addresses (for the website and the app)

- <https://sujith2krishna-cpu.github.io/boostchess-tournaments/events.json>
- <https://sujith2krishna-cpu.github.io/boostchess-tournaments/meta.json>
- <https://sujith2krishna-cpu.github.io/boostchess-tournaments/quality.json>
- <https://sujith2krishna-cpu.github.io/boostchess-tournaments/review.csv>
- <https://sujith2krishna-cpu.github.io/boostchess-tournaments/details.json>

Only the `data/` folder is published. GitHub Pages sends
`Access-Control-Allow-Origin: *`, so a web page can read the file straight from the browser;
every run checks that, that the file is valid JSON, and that its `schema_version` is the one this
code writes.

### Run it by hand

On GitHub: **Actions** tab, **Daily tournament data** on the left, **Run workflow** button
(branch `main`), **Run workflow**. Without ticking anything, it fetches only the sources that
are due (12 hours since their last good fetch); otherwise it just republishes. Tick
**force** for a deliberate refresh of every source now (the schedule never does this; please
use it rarely, the sites are small).

### What a failure e-mail means

GitHub e-mails you when a run fails. Open the run, then *Summary* and the red step:

| Red step | Meaning | What to do |
|---|---|---|
| **Run the tests** | The code or a test is broken. Nothing was fetched. | Fix the code (or revert the last change). |
| **Build the data** | *Every* source failed (or a manual file has a mistake: the message names the file and line). Nothing was written. | Fix the manual row; otherwise wait a day, then see `data/meta.json` → `sources` → `last_error`. |
| **Heartbeat**, "Stale data" | No source has been fetched for over 30 hours: the schedule has stopped or every source fails (the run still published the old data). | Open the Actions tab: are runs happening every 3 hours? If not, see "Pausing the schedule" (it may be switched off). If they run, read the summary of the last ones. |
| **Heartbeat**, "Missed fetch" | A source was due for over 6 hours and nothing tried to fetch it. Almost always GitHub skipped scheduled runs (it does this when it is busy); the run that raised the alarm has usually fetched it already. | Open the Actions tab: is there a run every 3 hours? A one-off gap needs nothing. If it keeps happening, tell the developer (the schedule may need more runs). If runs happen but fetch nothing, the 12-hour rule has a bug. |
| **Heartbeat**, "Source ... gone quiet" | One source has had no good fetch for 3 days (the run still published the data). | Look at that source's `last_error`: the site may have changed its pages or blocked us. Fix the module, or switch it off in `config/sources.json`. |
| **Check the published files** | A published file (`events.json`, `meta.json`, `quality.json`, `review.csv`, `details.json`) is wrong or not reachable, the review counts in `quality.json` do not match `review.csv`, or its per-state counts do not add up to its upcoming events. | Re-run the workflow; if it repeats, check Settings → Pages. |

If only *one* source fails the run still succeeds: you see a yellow warning on the run and a
**Problems** list in the summary. The failed source keeps its old events.

### Health report and alerts (GitHub issues)

GitHub e-mails you about these, so you hear when something goes wrong:

- **Weekly data health** (`.github/workflows/weekly.yml`, every Monday at 07:00 India time, and
  on its *Run workflow* button): one issue with that title gets a new comment each week (it is
  reopened if closed). Warnings come first in bold: a source that failed 2 runs in a row, a source
  with no new events for 14 days, upcoming events down by more than 20% since last week, or the
  daily data run not succeeding for 2 days. Then each source (OK or failing, last good read, events,
  change since last week), the totals (records, tournaments shown, upcoming, new this week) and
  what needs a decision (possible duplicates, upcoming events with no state, events with no date,
  upcoming events with no link), with the 20 soonest by name and why.
- **Data alert: ...** (the *alerts* job at the end of every daily data run): when a source fails
  2 runs in a row, or the daily run itself fails, an issue named after the problem is opened at
  once (or reopened; never two for one problem). It closes by itself after 2 runs without the
  problem.

Both only read the data and write issues (the built-in token, `issues: write`); they never change
data or publish anything. The weekly numbers for "last week" come from git history.

### Pausing the schedule

Actions tab → **Daily tournament data** → the **...** menu at the top right → **Disable workflow**
(turn it back on the same way). Nothing is lost while it is off. GitHub may also switch off
scheduled runs by itself if a repository has no activity for 60 days; if that e-mail ever comes,
press **Enable workflow**.

## The files

- `data/events.json`, `data/meta.json`: the result (what the website and the app read).
- `data/sources/<name>.json`: what each source last told us (history and what has
  been read already). Only the tool reads these.
- `data/manual/events.csv`, `data/manual/overrides.csv`, `data/manual/pairs.csv`: edited by you.
- `data/review/dedup_review.csv`: the duplicate check list (written by the tool).
- `data/quality.json`: how complete the data is (written by the tool, published).
- `data/review.csv`: your daily to-do list (written by the tool, published).
- `data/details.json`: the details from the Google Sheet (written by the tool, published).
- `config/sources.json`: which sources are switched on.
- `config/sheet.json`: the published address of the sheet's "For the site" tab (empty = switched off).

### `data/events.json`

```json
{
  "schema_version": 6,
  "generated_at": "2026-11-24T10:30:00+05:30",
  "events": [ { ...one event... } ]
}
```

Events are sorted by start date.

**Schema version 6** (web and Android must read this version). What changed:

- **Version 6:** new field `registration_deadline` (right after `results_url`): the last day to
  register, `YYYY-MM-DD`, or `null`. Set by you in `overrides.csv`, or by UPCSA (the end of its
  entry dates); a group's primary fills it from another record of the same tournament.
  `tags.fide_how` can also be `"manual"`: you set `fide_rated` in `overrides.csv`.
- **Version 5:** records of the same tournament from different sites are no longer folded into
  one event; **all records stay** and are grouped. New fields `group_id`, `merged_into`,
  `also_listed_on` (right after `verified`) and `dates_from` (after `raw_dates`).
  **Show only events whose `merged_into` is `null`.** `tags.fide_rated` can now also be `false`
  (the name says non-rated), and the new `tags.fide_how` says where a `true`/`false` comes from
  (see below). New counts in `meta.json`: `groups_count`, `merged_count`,
  `possible_duplicates_count`.

**How `fide_rated` is decided** (`true` still simply means "FIDE rated"):

| `fide_how` | When |
|---|---|
| `"manual"` | You set it in `overrides.csv` (`fide_rated` = yes / no). It wins over everything else. |
| `"stated"` | The name says so ("FIDE Rated", "Rating", "Rated", "FIDE RAPID", "FIDE Below 1800"; or "non-rated", "unrated", "not rated", which give `false`), or a site's own flag or label says so (KCA's FIDE label, TNSCA's and KSCA's FIDE lists, Chess-Results' *Rating calculation* row), or another site's record of the same tournament says so. Also an event that counts as rated by the inferred rules below and whose name puts "FIDE" next to Open, Chess, Tournament or TMT ("International Open FIDE Chess Tournament", "International FIDE Open"): this only changes the label from "inferred" to "stated", never a yes or no. |
| `"inferred"` | The name does not say "FIDE"/"rated", but uses words only FIDE-rated events use: "Grandmaster"/"GM" followed by Open, Tournament, Chess or Category; "IM norm", "GM norm", "norm tournament"; or "International" together with Open, Tournament, Chess or Rating, unless the name contains "school" anywhere (and not from the name of a day: "International Chess Day", "International Women's Day") (a school's name or a school championship; "FIDE"/"rated" in such a name still counts as stated). On AICF's list only: a "National", "State", "Asian" or "Zonal" championship (one of those words, later "Championship"), since AICF's championships are rated though their names never say so; on other sites the same words also name school and state-rated events, so there they count for nothing. Also a section of a festival whose sibling section is rated: siblings share the same brochure link, or the same name once the section part (category letter, rating limit, age group, format) is removed, with the same start date and city. |
| `null` | `fide_rated` is `null`: nothing says either way. |

A name that says non-rated / unrated / not rated is always `false`, whatever else it says. Only a
`true` is ever passed from a sibling section or from another record of the same tournament; a
`false` never is.
- **Version 4:** new field `results_url` (right after `register_url`): where the results are.
  For Chess-Results events it is the tournament page; for others it is empty until a link is
  known (you can add one in `overrides.csv`). It stays on the event after the event ends.

- **Version 3:** new fields `source_url`, `sources` (a list), `listed_by`,
  `verified`, `flags.possible_duplicate_of`, and `tags.categories`. `source`
  can now also be `chessfee`, `chessresults_ind` or `chessbase_calendar`.
- **Version 2:** `tags.age` is a **list** (`["U11"]`, `["U12","U18"]`, or `[]`), and
  every event has a `country`.

One event looks like this:

| Field | Meaning |
|---|---|
| `id` | `aicf-<first code>`, or `aicf-<short hash>` when AICF gave no code; `kca-<KCA code with / as ->` (e.g. `kca-736-CAK-2026`), `tnsca-<TNSCA code with / as ->` (e.g. `tnsca-RR-24-CBE-26-27`; two rows sharing a code get a short name hash added), `ksca-<WordPress post number>` (e.g. `ksca-7128`), `upcsa-<row number on the page>` (e.g. `upcsa-96`), `aoca-<first AICF code>` (e.g. `aoca-505919`; a short name hash when the row has no code), `abca-<short hash of season + name>` (e.g. `abca-d1fd24b5`), `chessfee-<number>`, `chessresults_ind-<number>`, `chessbase_calendar-<id>`; `manual-...` for your own. Never changes. |
| `codes` | The 6-digit AICF codes (some events have two); for a `kca` record its KCA code, like `736/CAK/2026`; for a `tnsca` record its TNSCA code, like `RR-24/CBE/26-27`. |
| `name` | Name of the tournament. |
| `start`, `end` | Dates as `YYYY-MM-DD`. `null` when the source's date is unreadable. |
| `place_text` | Place as a person would read it, e.g. `Banka, Bihar`. |
| `state`, `city` | Best guess from the place or title, or `null` when we are not sure. A missing Indian state is filled from: chessfee's label "TAMILNADU STATE LEVEL" (Tamil Nadu); the state letters of an AICF code in the name (`KA` in `499268/KA(R)/2026`); the venue text when it names **exactly one** town we know ("Hangal Road, Haveri": Karnataka); the name's own towns and state names; and last India's districts and sub-districts (see "How a missing state is filled"). A state that is set is never changed. |
| `country` | Two-letter country code (ISO 3166). `IN` for aicf, kca, tnsca, ksca, upcsa, aoca, abca, chessfee, chessresults_ind and manual (unless you say otherwise); for chessbase_calendar the event's own country, or `null` if unsure. |
| `brochure_url` | Link to the brochure, or `null`. |
| `source` | The site this record comes from. |
| `source_url` | The event's page on that source. |
| `sources` | **List** of `{source, source_url, register_url}`, one per site that lists the event (more than one only on a group's primary). |
| `listed_by`, `verified` | Trust labels (see above). |
| `group_id` | The `id` of the group's primary (its own `id` when no other site lists it). |
| `merged_into` | `null` for the record to show; otherwise the primary's `id` (this record is the same tournament on another site). |
| `also_listed_on` | On the primary: `[{source, source_url, register_url, results_url, brochure_url}]` for each other record in the group; `[]` otherwise. |
| `register_url` | The organiser's registration link, if a site shows one (or you add one). We only link to it. |
| `results_url` | Where to see results, e.g. the Chess-Results tournament page; `null` when not known. |
| `registration_deadline` | Last day to register (`YYYY-MM-DD`), or `null`. From `overrides.csv`, or UPCSA's entry dates. |
| `organiser` | Organiser's name when a site shows one. |
| `tags` | `formats` (`classical`, `rapid`, `blitz`), `fide_rated` (`true`, `false` when the name says non-rated, or `null`), `fide_how` (`"manual"`, `"stated"`, `"inferred"` or `null`, see "How `fide_rated` is decided"), `age` (list like `["U11"]`, `[]` when unknown), `open`, `girls` (`true` or `null`), `categories` (list of labels from the source, e.g. `"FIDE RAPID"`, `"TAMILNADU STATE LEVEL"`, `"youth"`, and `"abroad"` for an event outside India). Only set when there is evidence (the name, the site's category label, Chess-Results' time control, or another record in the same group); never guessed. |
| `flags` | `dates_suspect` (the dates look wrong), `code_expanded` (AICF wrote `472175/76`, we read it as `472175` and `472176`), `code_unclear`, `possible_duplicate_of` (an event `id`, or `null`). |
| `raw_dates` | The dates exactly as the source wrote them, kept when they look wrong (and for a KCA range across New Year, whose start year is read from the page's format). |
| `dates_from` | Set on a primary whose own dates were suspect: the `id` of the group record whose dates it now shows. `null` otherwise. |
| `first_seen`, `last_seen` | The first and last day we saw it on a source. |
| `gone_from_source` | `true` if no source lists it any more. |
| `cancelled`, `hidden` | `cancelled` is set by you in `overrides.csv` or by a source that says so; `hidden` by you (`hide`), or by the tool for an event that is not over and has **no start date** (it stays in the data and on `data/review.csv` until a date is known). The website should skip hidden events. |
| `note` | A free note from you. |
| `overridden` | Bookkeeping: the values that an override replaced (`"hidden": false` when you hid the event with `hide`). Ignore it. |

There is **no status field**. Whether an event is *ongoing*, *upcoming* or *past*
is worked out from `start` and `end` and today's date in Indian time
(`Asia/Kolkata`). An unusable end date counts as a one-day event. The helper
`status(event, today)` in `scripts/eventlib.py` shows the rule.

### `data/meta.json`

Counts for a quick health check: `generated_at`, `last_run_at` (the time of the latest
run, even one that fetched nothing; proof the robot is alive), `scraped_count`, `manual_count`,
`total`, `suspect_dates_count`, `missing_state_count`, `gone_from_source_count`,
`groups_count` (tournaments after grouping), `merged_count` (records with `merged_into` set),
`possible_duplicates_count`, and `sources`: for each source `enabled`, `status` (`ok`, `failed`, `skipped`,
`disabled`), `message` (why, when not ok), `count` (events currently listed),
`last_success` (time), `last_error` (`{at, message}`), `failures_in_a_row` (fetch attempts in a
row that failed or were blocked; 0 after a success; the alerts read it) and `next_due` (the
earliest time it will be fetched again).

### `data/quality.json` (quality report)

Written by every run. It looks only at the events the website shows (not hidden, not
cancelled, `merged_into` = `null`), by start date in Indian time, in two windows:
`next_30_days` (today up to today + 30) and `upcoming` (today or later).

- `overall` and `sources` (one entry per source): for each window `events`, and the count and
  percentage (`..._pct`) of `unknown_format`, `unknown_fide` (`fide_rated` is `null`),
  `no_state`, `suspect_dates`, `no_register_link`, `no_brochure`, and `fully_known`.
- **Fully known** = format, FIDE (yes or no), state and good dates are all known, and there is a
  register link or a brochure link.
- `target`: the goal is **95% fully known for the next 30 days**; `now_pct` and `met` say where
  we are.
- `alerts`: compared with the previous run, a source whose fully-known % fell by **10 points or
  more**, or whose number of upcoming events **halved** (only when both runs have at least 5
  events in that window).
- `review`: how many lines `data/review.csv` has, by kind: `missing`, `dates_disagree`,
  `possible_duplicates`.
- `states`: where coverage is thin. The shown upcoming events (`window` = `upcoming`, `events` in
  all) per Indian state and union territory in `by_state` (every one is listed, so a state with
  none shows `0`), plus `no_state` (an Indian event whose state is not known) and `abroad`. They
  add up to `overall.upcoming.events`; the published-files check fails if they do not.

### `data/details.json` (the details from the Google Sheet)

`{schema: 1, read_at, changed_at, ok, error, count, waiting: [ids], details: {listing_id: {...}}}`.
Each tournament has only the fields filled in the sheet: `name`, `start`, `end`, `venue`, `address`, `city`,
`organiser`, `sections`, `rounds` (a number), `time_control`, `entry_fee`, `other_fees`, `prize_fund`,
`register_by`, `note`. `read_at` is the last good read, `changed_at` the last real change, `waiting` the
tournaments whose row waits for a check. `ok: false` means the last read did not work (`error` says why in plain
words) and the details are the last good ones. `events.json` and its schema do not change because of the sheet.

## The details from the Google Sheet

What the brochures say (venue, fees, prizes, rounds, time control, last date) is kept in a Google Sheet. Its tab
**For the site** holds only the Ready rows and is published to the web as CSV; the address is in
`config/sheet.json`. `scripts/sheet_details.py` reads it on **every** run (every 3 hours, or **Run workflow** for
right now; the 12-hour rule is only for the tournament sites).

- The first line must have these columns: `listing_id, name, start, end, venue, address, city, organiser, sections,
  rounds, time_control, entry_fee, other_fees, prize_fund, register_by, note, waiting_ids`. Dates are `yyyy-mm-dd`.
  `waiting_ids` is a list of its own down the last column; it has nothing to do with the row it is on.
- Every value is made plain text (no HTML, no phone numbers, no e-mail addresses), at most 200 characters (the
  note 500); rounds are 1 to 30; dates must be real. A bad value is left out and named in the run's summary; the
  rest of the row is used. A `listing_id` that is not in `events.json` is left out and named. The same id twice:
  the first row is used.
- **A bad read never replaces good details.** If Google does not answer, the first line is wrong, or there are
  fewer than half of last time's rows, the old details stay and the reason is shown (run summary, a yellow
  warning, `error` in the file, and the Moderator page of the website). It never stops the tournament data.
- If you removed more than half of the rows **on purpose**, delete `data/details.json` on GitHub and press
  **Run workflow**: with no "last time" to compare with, the shorter sheet is accepted.
- To switch it off, empty the address: `{"csv_url": ""}`.

## Daily review (10 minutes)

The tool writes a to-do list for you every run: `data/review.csv`. It lists the shown events
that **start in the next 30 days and miss something**, soonest first; then the shown events that
**have no start date at all** and are not over (for example a Bihar calendar line "12-13 December"
with no year: the `missing` column quotes the page. Such an event is **hidden from players** until
it has a date. Read the circular and fill in `start_date` and
`end_date`); then the tournaments (not
yet over) whose grouped records **disagree about the start date by more than a day**
(`dates_disagree`); and after them any **possible duplicates** still to settle.

1. On GitHub, open `data/review.csv`. GitHub shows it as a table. The `missing` column says what
   is not known, for example `format, fide`.
2. For an event, open its `brochure_url` (or `source_url`, or a link in `also_listed_on`) and find
   the missing facts.
3. Copy the `line_to_add` cell. It is a ready line for `data/manual/overrides.csv`: the event id
   first, and a `?` in every column you need to fill.
4. Open `data/manual/overrides.csv`, click the pencil, paste the line at the bottom, and replace
   each `?` with what the brochure says (`fide_rated`: `yes` or `no`; `format`: `rapid`, or
   `rapid|blitz`; `state`: like `Kerala`; a register link starting with `https://`). Leave a
   column empty if the brochure does not say. A `?` you forget is only a warning: it is ignored
   until you fill it in.
5. Click **Commit changes**. The next run uses your values and the event leaves the list.

For a `dates_disagree` line: the `missing` column says which sites give which dates (and the
ids, also in `other_id`). Check the organiser's page or brochure, then paste `line_to_add` into
`overrides.csv` with the right `start_date` and `end_date` and a note saying where they come
from. Once the shown dates agree with the others, the line goes.

For a `possible_duplicate` line: check both events (`id` and `other_id`). If they are the same
tournament, paste `line_to_add` into `data/manual/pairs.csv` as it is; if not, change `same` to
`not_same` first.

If a line has a mistake (a date that does not exist, `fide_rated` = `maybe`, ...), the next run
stops and names the file and the line; nothing is lost. Fix the line and commit again.

## How to add an event yourself

You do not need to install anything. Do it on the GitHub website:

1. Open the repository on GitHub and go to the folder `data` → `manual`.
2. Click `events.csv`.
3. Click the pencil icon (**Edit this file**).
4. Go to the end of the file and add one new line for your tournament.
5. Click **Commit changes…** and confirm.

The next time the tool runs, your tournament appears in `events.json`.

Columns (in this order):
`id, name, start_date, end_date, place, state, country, link, brochure_url, format, age, note, results_url`

Only **name** and **start_date** are required. Example row:

```csv
id,name,start_date,end_date,place,state,country,link,brochure_url,format,age,note,results_url
pune-club-rapid-2027,Pune Club Rapid Under-11,05-01-2027,06-01-2027,"Pune, Maharashtra",,,https://example.org/register,,rapid,U11,Entry at the door,
us-masters-2027,US Masters,25-11-2027,29-11-2027,"Charlotte, North Carolina",,US,,,,,,
```

Tips:

- Dates can be `DD-MM-YYYY` (25-12-2026) or `YYYY-MM-DD` (2026-12-25).
  Leave `end_date` empty for a one-day event.
- `country` is a two-letter code (`IN`, `US`, `GB`, `CA`, `AU`, `DE`, ...). **Leave it
  empty for India.**
- `state`: for India it is checked against the list of Indian states and union
  territories; for `US`, `GB`, `CA` and `AU` against built-in lists (names or
  usual short codes); for any other country it is free text. It may be left empty;
  we try to work it out from `place`.
- `id` is optional. If you give one (letters, digits, dashes), you can later edit
  the row freely and the event stays the same event. Without an id, changing the
  name or start date creates a new event. It may not start with `aicf-`.
- If a value contains a comma, put it in double quotes, like `"Pune, Maharashtra"`.
- `format` can be `rapid`, `blitz`, `classical` (or e.g. `rapid/blitz`). `age`
  can be `U11` or `Under-11`, or several groups like `U12/U18`. `link` and
  `brochure_url` must start with `https://`.
- Please do not put phone numbers in a row; they are removed anyway.
- To remove an event you added, delete its line. (Git keeps the history of the file.)

## How to fix or hide an event (`overrides.csv`)

Events from the websites cannot be edited directly because they are re-read
every day. Instead, add a line to `data/manual/overrides.csv`. Columns:
`key, start_date, end_date, place, state, hide, cancelled, note, register_url, results_url,
fide_rated, format, age, registration_deadline`

- `key` is the event `id` (like `aicf-472290`) or the 6-digit AICF code (like `472290`).
- Fill in **only** what you want to change; leave the rest empty. Lines written before the last
  four columns existed (with fewer commas) still work.
- Write `yes` in `hide` to hide the event, or in `cancelled` to mark it cancelled.
- `fide_rated`: `yes` or `no`. `format`: `classical`, `rapid` or `blitz`; several with `|`
  (`rapid|blitz`). `age`: like `U-9`, several with `|` (`U-9|U-11`). `registration_deadline`:
  the last day to register, `DD-MM-YYYY` (or `YYYY-MM-DD`). These four win over everything the
  sites say (also over another site's record of the same tournament); `fide_how` becomes
  `"manual"`.
- A cell that is just `?` means "not filled in yet": it is ignored, with a warning.

```csv
key,start_date,end_date,place,state,hide,cancelled,note,register_url,results_url,fide_rated,format,age,registration_deadline
aicf-473594,03-04-2026,29-04-2026,,,,,Dates swapped on AICF page; checked brochure,,
aicf-111111,,,,,yes,,Duplicate listing,,
aicf-222222,,,,,,yes,Cancelled by organiser,,
aicf-333333,,,"Sagar, Madhya Pradesh",,,,,,
aicf-444444,,,,,,,,,,yes,rapid|blitz,U-9|U-11,05-12-2026
```

Order of importance: **override > manual event > AICF > other sites**. Delete the
line and the event goes back to what the sites say. A key that matches nothing is
only a warning.

## How to add a link yourself

Found the registration page or the results page for an event? Add a line to
`data/manual/overrides.csv` (on GitHub: open the file, pencil, add the line, **Commit changes**).
Leave every other column empty. The address must start with `https://` (or `http://`); if it
does not, the run stops and names the line.

Registration link:

```csv
aicf-473594,,,,,,,,https://example.org/register-for-kpk-open,
```

Results link:

```csv
aicf-473594,,,,,,,,,https://chess-results.com/tnr1234567.aspx?lan=1
```

(Both can go on the same line.) Your link wins over a link a site gives. For your own events
in `events.csv`, put the registration link in `link` and the results link in `results_url`.

## How to say two events are (not) the same (`pairs.csv`)

If the tool grouped two records that are different tournaments, or missed two that are the
same, add a line to `data/manual/pairs.csv` (on GitHub: open the file, pencil, add the line,
**Commit changes**). Columns: `id_a, id_b, decision, note`

- `id_a`, `id_b`: the two event ids (see `data/review/dedup_review.csv` or `events.json`).
- `decision`: `same`, `not_same`, or `undecided` (someone still has to check the pair; the line
  is kept but changes nothing, so the tool decides as usual until you change it).
- `note`: optional, why.

```csv
id_a,id_b,decision,note
aicf-486240,chessfee-1727,same,same brochure
aicf-482568,chessbase_calendar-6aaa7ca270d3171daede9af6,not_same,different sections
```

Your line beats the tool. An id that matches nothing is only a warning (the event may come back
later); a wrong `decision`, or the same id twice, stops the run and names the line.

## What happens when a row has a mistake

If a line in `events.csv` or `overrides.csv` has a problem (a date that does not
exist, an empty name, a misspelt state or country, a web address without `https://`, ...)
the tool **stops and writes nothing**. The old `events.json` stays as it was. It
prints a message in plain words that names the file, the line number and what is
wrong, for example:

```
data/manual/events.csv line 4: end_date 2027-02-03 is before start_date 2027-02-05.
```

Fix that line and run it again. (When an automatic daily run is added, the same
message will show in the run's log.)

If a **source's** date is wrong, the event is **not dropped**: it is kept, the text
the source wrote is saved in `raw_dates`, `flags.dates_suspect` is `true`, and
nothing is guessed. Use `overrides.csv` to correct it once you have checked the brochure.

## How a missing state is filled

An event with no state gets one only on evidence, never by a guess, and a state that is set is
never changed. In this order: chessfee's "TAMILNADU STATE LEVEL" label; the state letters of an
AICF code in the name; exactly one known town in the venue; the towns, state names and bracketed
state letters ("(TN)") in the name; and last **India's districts and sub-districts** (taluks,
tehsils, mandals) written in the name, the venue or the organiser.

That last step uses the **Local Government Directory (LGD)** of the Ministry of Panchayati Raj,
Government of India, under the **Government Open Data License - India**, through a GitHub mirror
of it (<https://github.com/planemad/india-local-government-directory>, retrieved from
<https://lgdirectory.gov.in/> on 11 March 2022). A copy is kept in `config/lgd/`, so nothing is
fetched by the daily run; see `config/lgd/README.md`. The data providers do not endorse this project.

- The places found must point to **exactly one** state. Two states (a Kollam venue and a
  Vizianagaram organiser): no state.
- A place that LGD lists in more than one state (Bilaspur, Udaipur, Aurangabad, Puttur, ...) never
  gives a state on its own; it only counts when a clear clue agrees ("Puttur, Dakshina Kannada":
  Karnataka; "Aurangabad, Maharashtra": Maharashtra).
- A place followed by a venue word ("Indore Stadium", "Delhi Public School") may be a venue's
  name: it is set aside only when two or more other places agree. "SILIGURI INDORE STADIUM" with
  the Darjeeling District Chess Association is West Bengal; the same venue line alone stays `null`.
- Place names that are also common words or people's names in titles (North, East, Nagar, Anand,
  Krishna, ...) and one-word sub-districts shorter than six letters ("Bara", "Bass") are not used.

## Notes

- Everything here is public information. There are no passwords, keys or tokens
  in this repository; please keep it that way.
- `last_seen`, `generated_at` and the times in `meta.json` change on every run; the
  rest of the files only change when something real changes. At the end of a run the
  tool says whether only those changed ("Changes vs last run"). A daily job can use
  `python scripts/build_events.py --github-output "$GITHUB_OUTPUT"`, which adds
  `real_changes=true` or `real_changes=false`, to skip a pointless commit.
