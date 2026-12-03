"""Local Footy Sweep Bot data preparation."""
import argparse
import csv
import hashlib
import io
import json
import os
import subprocess
import tempfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

DATA = Path(__file__).resolve().parent / "data"
LONDON = ZoneInfo("Europe/London")
FPL = "https://fantasy.premierleague.com/api/"
EFL = "https://multi-club-matches.webapi.gc.eflservices.co.uk/v2/matches"
CSV_BASE = "https://www.football-data.co.uk/"
LEAGUES = {"E0": "Premier League", "E1": "Championship"}


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "FootySweepBot/1.0"}), timeout=30) as response:
        return response.read()


def save(name, payload):
    DATA.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=DATA, delete=False) as tmp:
        tmp.write(payload)
    os.replace(tmp.name, DATA / name)


def snapshot(name, source, records):
    save(name, json.dumps(dict(source=source, fetched_at=datetime.now(timezone.utc).isoformat(),
                               records=records), indent=2).encode())
    print(f"{len(records)} records in {DATA / name}")


def weekend(day):
    offset = (day.weekday() - 4) % 7
    return day - timedelta(days=offset) if offset < 4 else None


def fixtures(start, end):
    if end < start:
        raise ValueError("End precedes start")
    # Fetch complete weekends before testing membership, including Monday at either boundary.
    first = weekend(start) or start
    last = (weekend(end) + timedelta(days=3)) if weekend(end) else end
    rounds = defaultdict(list)

    def add(code, kickoff, home, away):
        local = kickoff.astimezone(LONDON)
        friday = weekend(local.date())
        if friday and first <= local.date() <= last:
            rounds[friday].append(dict(league=LEAGUES[code], kickoff=local.isoformat(), home=home, away=away))

    names = {t["id"]: t["name"] for t in json.loads(fetch(FPL + "bootstrap-static/"))["teams"]}
    schedule = json.loads(fetch(FPL + "fixtures/"))
    scheduled = [date.fromisoformat(m["kickoff_time"][:10]) for m in schedule if m["kickoff_time"]]
    if not scheduled or end < min(scheduled) or start > max(scheduled):
        raise ValueError("Requested dates fall outside the published Premier League season")
    if first < min(scheduled) or last > max(scheduled):
        first, last = max(first, min(scheduled)), min(last, max(scheduled))
        print(f"Limiting calendar to published Premier League dates {first} through {last}")
    for match in schedule:
        if match["kickoff_time"]:
            add("E0", datetime.fromisoformat(match["kickoff_time"]), names[match["team_h"]], names[match["team_a"]])

    day = first
    while day <= last:
        stop = min(last, day + timedelta(days=6))
        # Split at the season boundary even for a short query.
        if day.month == 6:
            stop = min(stop, date(day.year, 6, 30))
        utc_start = datetime.combine(day, datetime.min.time(), LONDON).astimezone(timezone.utc)
        utc_end = datetime.combine(stop, datetime.max.time(), LONDON).astimezone(timezone.utc)
        query = urlencode({"from": utc_start.strftime("%Y-%m-%d %H:%M:%SZ"), "to": utc_end.strftime("%Y-%m-%d %H:%M:%SZ"),
                           "competitionID": 10, "seasonID": day.year - (day.month < 7), "page.size": 100})
        try:
            matches = json.loads(fetch(EFL + "?" + query))["data"]
        except HTTPError as exc:
            if exc.code != 404 or b"No matches found" not in exc.read():
                raise
            matches = []
        for item in matches:
            m = item["attributes"]
            if m["kickOffDateUTC"] and not m["postponementReason"] and m["matchPeriod"] not in ("Postponed", "Cancelled"):
                add("E1", datetime.fromisoformat(m["kickOffDateUTC"]).replace(tzinfo=timezone.utc),
                    m["homeTeam"]["name"], m["awayTeam"]["name"])
        day = stop + timedelta(days=1)
    records = [dict(friday=str(f), status="expected", fixtures=sorted(rows, key=lambda r: r["kickoff"]))
               for f, rows in sorted(rounds.items()) if len({r["league"] for r in rows}) == 2]
    snapshot("expected-rounds.json", [FPL, EFL], records)


def read_csv(url):
    return csv.DictReader(io.StringIO(fetch(url).decode("utf-8-sig", errors="replace")))


def history(season):
    if not (season.isascii() and season.isdigit() and len(season) == 4):
        raise ValueError("Use season code such as 2627")
    records = []
    sources = []
    for code, league in LEAGUES.items():
        url = f"{CSV_BASE}mmz4281/{season}/{code}.csv"
        sources.append(url)
        for row in read_csv(url):
            if row["FTR"] in ("H", "D", "A"):
                records.append(dict(league=league, date=row["Date"], home=row["HomeTeam"], away=row["AwayTeam"],
                                    home_goals=int(row["FTHG"]), away_goals=int(row["FTAG"]),
                                    home_shots=row.get("HS"), away_shots=row.get("AS"), result=row["FTR"]))
    snapshot(f"results-{season}.json", sources, records)


def form(home, away, before):
    games = []
    for path in DATA.glob("results-*.json"):
        for row in json.loads(path.read_text())["records"]:
            day = datetime.strptime(row["date"], "%d/%m/%Y").date()
            if day < before:
                games.append((day, row))
    games.sort(key=lambda pair: pair[0], reverse=True)
    result = {}
    for team in (home, away):
        recent = [r for _, r in games if team in (r["home"], r["away"])]
        if not recent:
            raise ValueError(f"No previous games for {team!r}; use a results-feed club name")
        result[team] = recent[:5]
    result["head_to_head"] = [r for _, r in games if {r["home"], r["away"]} == {home, away}][:5]
    print(json.dumps(result, indent=2))


def odds_api():
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        raise ValueError("Set ODDS_API_KEY to request current bookmaker prices")
    base = "https://api.the-odds-api.com/v4/sports/"
    records = []
    for sport in ("soccer_epl", "soccer_efl_champ"):
        query = urlencode(dict(apiKey=key, regions="uk", markets="h2h", oddsFormat="decimal"))
        try:
            events = json.loads(fetch(base + sport + "/odds/?" + query))
        except (HTTPError, URLError) as exc:
            raise ValueError(f"Odds API request failed for {sport}: {getattr(exc, 'code', 'network error')}") from None
        records.extend(events)
    snapshot("bookmaker-odds.json", base, records)


def odds():
    url = CSV_BASE + "fixtures.csv"
    records = []
    for r in read_csv(url):
        if r["Div"] not in LEAGUES:
            continue
        books = {}
        for book in ("B365", "BF", "BFD", "PP", "BW", "WH", "Avg"):
            prices = [r.get(book + x) for x in "HDA"]
            if all(prices):
                books[book] = dict(zip(("home", "draw", "away"), map(float, prices)))
        records.append(dict(league=LEAGUES[r["Div"]], date=r["Date"], home=r["HomeTeam"], away=r["AwayTeam"], prices=books))
    snapshot("odds.json", url, records)


def import_image(path, layout):
    raw = path.read_bytes()
    if not raw.startswith(b"\xff\xd8\xff"):
        raise ValueError("Expected a JPEG image")
    ident = hashlib.sha256(raw).hexdigest()
    save(ident + ".jpg", raw)
    image = DATA / (ident + ".jpg")
    parts = {}
    sides = ["left", "right"] if layout == "standings" else ["fixture-sheet"]
    for side in sides:
        args = ["magick", str(image), "-auto-orient"]
        if side in ("left", "right"):
            args += ["-gravity", "West" if side == "left" else "East", "-crop", "50%x100%", "+repage"]
        args += ["-channel", "RGB", "-separate", "+channel", "-evaluate-sequence", "max", "-threshold", "65%", "png:-"]
        pixels = subprocess.check_output(args)
        parts[side] = subprocess.check_output(["tesseract", "stdin", "stdout", "--tessdata-dir",
                                               str(DATA / "tessdata"), "-l", "eng", "--psm", "6"], input=pixels).decode()
    snapshot(ident + "-" + layout + ".json", image.name, parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("fixtures")
    p.add_argument("start", type=date.fromisoformat)
    p.add_argument("end", type=date.fromisoformat)
    subs.add_parser("odds").add_argument("--live", action="store_true")
    p = subs.add_parser("form")
    p.add_argument("home")
    p.add_argument("away")
    p.add_argument("--before", type=date.fromisoformat, required=True)
    subs.add_parser("history").add_argument("season")
    p = subs.add_parser("import-jpg")
    p.add_argument("path", type=Path)
    p.add_argument("--layout", choices=("standings", "fixtures"), required=True)
    args = parser.parse_args()
    try:
        if args.command == "fixtures":
            fixtures(args.start, args.end)
        elif args.command == "odds":
            odds_api() if args.live else odds()
        elif args.command == "form":
            form(args.home, args.away, args.before)
        elif args.command == "history":
            history(args.season)
        else:
            import_image(args.path, args.layout)
    except (OSError, ValueError, KeyError, URLError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Error: {exc}\n")
