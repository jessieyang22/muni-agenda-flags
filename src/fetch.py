"""Pull meetings and agenda items from the public Legistar Web API, with a local cache."""
import json, sys, time, pathlib, datetime as dt
import requests

BASE = "https://webapi.legistar.com/v1"
RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"
UA = {"User-Agent": "muni-agenda-flags/0.1 (research side project)"}

# client -> (issuer name, state, Census-style id used in ratios.py)
ISSUERS = {
    "seattle": "City of Seattle, WA",
    "oakland": "City of Oakland, CA",
    "sanjose": "City of San Jose, CA",
    "denver": "City and County of Denver, CO",
    "boston": "City of Boston, MA",
    "kingcounty": "King County, WA",
    "alameda": "City of Alameda, CA",
    "phoenix": "City of Phoenix, AZ",
    "milwaukee": "City of Milwaukee, WI",
    "pittsburgh": "City of Pittsburgh, PA",
    "columbus": "City of Columbus, OH",
}
START = dt.date(2025, 12, 5)
END = dt.date(2026, 12, 4)  # run date; later (scheduled) meetings are excluded


def get(url, params=None, tries=4):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=60)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 403, 404):
                return None
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    return None


def fetch_client(client):
    out = RAW / f"{client}.json"
    if out.exists():
        return json.loads(out.read_text())
    flt = (f"EventDate ge datetime'{START}' and EventDate le datetime'{END}'")
    events, skip = [], 0
    while True:  # server caps page size at 1000
        page = get(f"{BASE}/{client}/events", {"$filter": flt, "$top": 1000, "$skip": skip, "$orderby": "EventDate"})
        if not page:
            break
        events += page
        if len(page) < 1000:
            break
        skip += 1000
    for n, e in enumerate(events):
        items = get(f"{BASE}/{client}/events/{e['EventId']}/eventitems") or []
        e["EventItems"] = items
        time.sleep(0.15)
        if n % 50 == 0:
            print(f"  {client}: {n}/{len(events)} events", file=sys.stderr)
    out.write_text(json.dumps(events))
    return events


def fetch_all(clients=None):
    RAW.mkdir(parents=True, exist_ok=True)
    return {c: fetch_client(c) for c in (clients or ISSUERS)}


if __name__ == "__main__":
    for c, ev in fetch_all().items():
        print(c, len(ev), "events", sum(len(e["EventItems"]) for e in ev), "items")
