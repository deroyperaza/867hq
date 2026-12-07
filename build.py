"""Build data.json for the family board.

Sources
- FAMILY_ICS_URL: secret iCal address of the family Google Calendar.
- KID_FEEDS: optional, one "Kid|url" per line, e.g. Sprocket team feeds ("Luco|https://...ics").
  Every event in a kid feed belongs to that kid.
- SUGGESTIONS: optional JSON list of dates found in email (written by the daily email scan).
  A suggestion disappears once a matching event is on the calendar.
- FAMILY_GUESTS: optional, comma-separated emails added as guests by the "Add to calendar" button.
- KID_EMAILS: optional, one "Kid|email" per line; an event that invites that email belongs to that kid.

Local test:
    python3 build.py --raw sample-raw.json --suggestions suggestions.json --today 2026-11-25

An event reaches the board when its title names a kid, a kid is invited, the title has one
of that kid's activity words, or it is a family item (away, no school, half day...).
Who is taking: "(Sassy taking Vega)" in the title, or a description line "Driver: Sassy".
"""
import argparse, json, os, re, sys
from datetime import datetime, date, timedelta, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/New_York")
DAYS_AHEAD = 14

KIDS = {
    "Luco": {"emails": [], "words": ["bu15", "u15"]},
    "Naim": {"emails": [], "words": ["goalie", "piano", "bu13", "u13"]},
    "Vega": {"emails": [], "words": ["ballet", "abt", "hip hop", "dance", "jazz",
                                     "steps", "audition", "gymnastics", "acro", "peridance"]},
}
for _line in (os.environ.get("KID_EMAILS") or "").splitlines():
    if "|" in _line:
        _kid, _email = _line.split("|", 1)
        if _kid.strip() in KIDS:
            KIDS[_kid.strip()]["emails"].append(_email.strip().lower())
FAMILY_WORDS = ["away", "traveling", "travelling", "out of town", "no school", "half day",
                "half-day", "school closed", "early dismissal", "sassy off"]
DRIVERS = ["Sassy", "Sandra", "Deroy", "Jenna", "Megan", "Grammy", "Luco", "Abuela"]
ALIASES = {"Sandra": "Sassy"}


def word_in(word, text):
    return re.search(r"\b" + re.escape(word) + r"\b", text or "", re.I) is not None


def find_kids(title, attendees, feed_kid=None):
    if feed_kid:
        # A team feed can carry both boys (BU15 = Luco, BU13 = Naim): the team code wins.
        by_word = [k for k, v in KIDS.items() if any(word_in(w, title) for w in v["words"])]
        return by_word or [feed_kid]
    named = [k for k in KIDS if word_in(k, title)]
    if named:
        return named
    invited = [k for k, v in KIDS.items() if any(e in attendees for e in v["emails"])]
    if invited:
        return invited
    by_word = [k for k, v in KIDS.items() if any(word_in(w, title) for w in v["words"])]
    if by_word:
        return by_word
    if any(word_in(w, title) for w in FAMILY_WORDS):
        return ["Family"]
    return []


DINNER_RE = re.compile(r"^\s*(dinner|cena)\b", re.I)


def find_cook(title):
    """'Dinner (Sassy cooking)' -> Sassy; 'Dinner: takeout' -> Takeout; plain 'Dinner' -> None."""
    m = re.search(r"\(([^)]*?)\b(cooking|cooks|cocina)\b[^)]*\)", title, re.I)
    if m:
        for d in DRIVERS:
            if word_in(d, m.group(0)):
                return ALIASES.get(d, d)
        return m.group(1).strip().title() or None
    rest = DINNER_RE.sub("", title).strip(" :-–—")
    rest = re.sub(r"\s*\([^)]*\)", "", rest).strip()
    if not rest:
        return None
    for d in DRIVERS:
        if rest.lower() == d.lower():
            return ALIASES.get(d, d)
    return rest[:1].upper() + rest[1:]


def build_dinners(raw, today):
    start = datetime.combine(today, time(0), TZ)
    end = start + timedelta(days=DAYS_AHEAD)
    out = {}
    for ev in raw:
        if not DINNER_RE.match(ev["title"]):
            continue
        s, _ = to_local(ev["start"])
        if s < start or s >= end:
            continue
        day = s.date().isoformat()
        cook = find_cook(ev["title"])
        if day not in out or (cook and not out[day]["cook"]):
            out[day] = {"date": day, "cook": cook, "person": cook in DRIVERS,
                        "note": clean_note(ev.get("description", ""))}
    return sorted(out.values(), key=lambda x: x["date"])


def find_driver(title, description):
    m = re.search(r"\(([^)]*?)\b(taking|takes|drives|driving|lleva)\b[^)]*\)", title, re.I)
    if m:
        for d in DRIVERS:
            if word_in(d, m.group(0)):
                return ALIASES.get(d, d)
    m = re.search(r"^(driver|lleva|who'?s taking)\s*:\s*(\w+)", description or "", re.I | re.M)
    if m:
        name = m.group(2).capitalize()
        return ALIASES.get(name, name)
    return None


def clean_title(title, kids):
    t = re.sub(r"\s*\([^)]*\b(taking|takes|drives|driving|lleva)\b[^)]*\)", "", title, flags=re.I)
    for k in kids:
        t = re.sub(r"^\s*" + k + r"\s*[-–:/]\s*", "", t, flags=re.I)
        t = re.sub(r"\s*[-–/]\s*" + k + r"\s*$", "", t, flags=re.I)
    return t.strip() or title.strip()


def clean_note(description):
    if not description:
        return ""
    text = re.sub(r"<[^>]+>", " ", description)
    text = re.sub(r"https?://\S+", "", text)
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    lines = [l for l in lines if not re.match(r"^(driver|lleva|who'?s taking)\s*:", l, re.I)]
    return " · ".join(lines)[:180]


def short_place(location):
    if not location:
        return ""
    return re.split(r"[,\n]", location)[0].strip().rstrip(" -")


def to_local(value):
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=TZ)).astimezone(TZ), False
    if isinstance(value, date):
        return datetime.combine(value, time(0), TZ), True
    dt = datetime.fromisoformat(value)
    return (dt if dt.tzinfo else dt.replace(tzinfo=TZ)).astimezone(TZ), len(value) == 10


def from_ics(url, start, end, feed_kid=None):
    import urllib.request
    import icalendar, recurring_ical_events
    with urllib.request.urlopen(url, timeout=30) as r:
        cal = icalendar.Calendar.from_ical(r.read())
    out = []
    for ev in recurring_ical_events.of(cal).between(start, end):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        att = ev.get("ATTENDEE", [])
        att = att if isinstance(att, list) else [att]
        out.append({
            "title": str(ev.get("SUMMARY", "")),
            "start": ev.decoded("DTSTART"),
            "end": ev.decoded("DTEND") if ev.get("DTEND") else ev.decoded("DTSTART"),
            "location": str(ev.get("LOCATION", "")),
            "description": str(ev.get("DESCRIPTION", "")),
            "attendees": [str(a).replace("mailto:", "").lower() for a in att],
            "feed_kid": feed_kid,
        })
    return out


PICKUP_RE = re.compile(r"\bpick[\s-]?up\b", re.I)
NO_SCHOOL_RE = re.compile(r"no school|school closed|winter break|spring break|midwinter|recess|holiday", re.I)
ADULT_FROM_HOUR = 17           # parents' non-kid events from 5pm show on the board
TRAIN_KIDS = {"Luco", "Naim"}   # they take the train to practice on their own
PRACTICE_RE = re.compile(r"training|practice|conditioning", re.I)


def is_pickup(title):
    return bool(PICKUP_RE.search(title)) and (word_in("Vega", title) or word_in("school", title))


def pickup_driver(title, description):
    d = find_driver(title, description)
    if d:
        return d
    for name in DRIVERS:
        if word_in(name, title):
            return ALIASES.get(name, name)
    return None


def add_pickups(raw, events, today):
    """Vega is the only one still picked up: one line every school day."""
    start = datetime.combine(today, time(0), TZ)
    set_by = {}
    for ev in raw:
        if not is_pickup(ev["title"]):
            continue
        s, all_day = to_local(ev["start"])
        set_by[s.date().isoformat()] = {"driver": pickup_driver(ev["title"], ev.get("description", "")),
                                         "start": None if all_day else s.strftime("%H:%M"),
                                         "note": clean_note(ev.get("description", ""))}
    off = set()
    for e in events:
        if ("Family" in e["kids"] or "Vega" in e["kids"]) and NO_SCHOOL_RE.search(e["title"]):
            d = date.fromisoformat(e["date"])
            last = date.fromisoformat(e["endDate"] or e["date"])
            while d <= last:
                off.add(d.isoformat()); d += timedelta(days=1)
    for i in range(DAYS_AHEAD):
        d = (start + timedelta(days=i)).date()
        iso = d.isoformat()
        if d.weekday() >= 5 or iso in off:
            continue
        got = set_by.get(iso, {})
        events.append({"date": iso, "endDate": None, "start": got.get("start"), "end": None,
                       "kids": ["Vega"], "title": "School pickup", "where": "", "pickup": True,
                       "driver": got.get("driver"), "note": got.get("note", "")})
    events.sort(key=lambda x: (x["date"], x["start"] or ("14:59" if x.get("pickup") else "")))
    return events


def build_events(raw, today):
    start = datetime.combine(today, time(0), TZ)
    end = start + timedelta(days=DAYS_AHEAD)
    events, seen = [], {}
    for ev in raw:
        if DINNER_RE.match(ev["title"]) or is_pickup(ev["title"]):
            continue  # dinner and Vega's pickup have their own lines
        s, all_day = to_local(ev["start"])
        e, _ = to_local(ev.get("end") or ev["start"])
        if e <= start or s >= end:
            continue
        kids = find_kids(ev["title"], ev.get("attendees", []), ev.get("feed_kid"))
        adult = False
        if not kids:
            # Grown-ups' evening plans matter for logistics (who's home); daytime work stays off.
            if all_day or s.hour < ADULT_FROM_HOUR or ev.get("feed_kid"):
                continue
            kids, adult = (["Jenna"] if word_in("Jenna", ev["title"]) else ["Deroy"]), True
        end_date = None
        if all_day and (e.date() - s.date()).days > 1:
            end_date = (e.date() - timedelta(days=1)).isoformat()
        day = max(s, start).date().isoformat() if all_day else s.date().isoformat()
        item = {
            "date": day,
            "endDate": end_date,
            "start": None if all_day else s.strftime("%H:%M"),
            "end": None if all_day else e.strftime("%H:%M"),
            "kids": kids,
            "title": clean_title(ev["title"], kids),
            "where": short_place(ev.get("location", "")),
            "driver": find_driver(ev["title"], ev.get("description", "")),
            "note": clean_note(ev.get("description", "")),
        }
        if adult:
            item["adult"] = True
        if (not item["driver"] and set(kids) <= TRAIN_KIDS and PRACTICE_RE.search(ev["title"])):
            item["train"] = True
        # The same game can arrive from the family calendar and a team feed; keep one.
        key = (item["date"], item["start"], kids[0])
        if item["start"] and key in seen:
            kept = seen[key]
            kept["driver"] = kept["driver"] or item["driver"]
            continue
        seen[key] = item
        events.append(item)
    events.sort(key=lambda x: (x["date"], x["start"] or ""))
    return events


def open_suggestions(suggestions, events, today):
    """Drop suggestions that are past or already on the calendar."""
    keep = []
    for sg in suggestions:
        last = sg.get("endDate") or sg["date"]
        if last < today.isoformat():
            continue
        kids = set(sg.get("kids", []))
        words = set(re.findall(r"[a-z]{4,}", clean_title(sg["title"], list(kids)).lower()))
        on_cal = False
        for ev in events:
            if ev["date"] != sg["date"] or not kids & set(ev["kids"]):
                continue
            if sg.get("start") and ev["start"] == sg["start"]:
                on_cal = True
            elif words & set(re.findall(r"[a-z]{4,}", ev["title"].lower())):
                on_cal = True
        if not on_cal:
            keep.append(sg)
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", help="raw events JSON instead of the iCal feeds")
    ap.add_argument("--suggestions", help="suggestions JSON file (default: env SUGGESTIONS)")
    ap.add_argument("--today", help="YYYY-MM-DD, default today in New York")
    ap.add_argument("--out", default="site/data.json")
    a = ap.parse_args()
    today = date.fromisoformat(a.today) if a.today else datetime.now(TZ).date()
    s = datetime.combine(today, time(0), TZ)
    if a.raw:
        with open(a.raw) as f:
            raw = json.load(f)
    else:
        url = os.environ.get("FAMILY_ICS_URL")
        if not url:
            sys.exit("Set FAMILY_ICS_URL or pass --raw")
        # One calendar address per line: family, personal, work...
        raw = []
        for u in url.split():
            raw += from_ics(u, s, s + timedelta(days=DAYS_AHEAD))
        for line in (os.environ.get("KID_FEEDS") or "").splitlines():
            if "|" in line:
                kid, feed = line.split("|", 1)
                raw += from_ics(feed.strip(), s, s + timedelta(days=DAYS_AHEAD), kid.strip())
    if a.suggestions:
        with open(a.suggestions) as f:
            suggestions = json.load(f)
    else:
        suggestions = json.loads(os.environ.get("SUGGESTIONS") or "[]")
    events = add_pickups(raw, build_events(raw, today), today)
    data = {
        "updated": datetime.now(TZ).isoformat(timespec="minutes"),
        "from": today.isoformat(),
        "days": DAYS_AHEAD,
        "guests": [g.strip() for g in (os.environ.get("FAMILY_GUESTS") or "").split(",") if g.strip()],
        "events": events,
        "dinners": build_dinners(raw, today),
        "suggestions": sorted(open_suggestions(suggestions, events, today), key=lambda x: (x["date"], x.get("start") or "")),
    }
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{len(events)} events, {len(data['suggestions'])} suggestions -> {a.out}")


if __name__ == "__main__":
    main()
