"""Daily fare scan: search every leg in plan.json on Google Flights (via SerpApi),
build self-transfer combinations, append to reports/history.csv and write
reports/Flight_Fares_latest.xlsx plus a dated copy.

Usage: flight-daily [--plan plan.json] [--coupons coupons.json] [--out reports]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime

import httpx

URL = "https://serpapi.com/search.json"
FMT = "%Y-%m-%d %H:%M"


@dataclass
class Option:
    group: str
    date: str
    itinerary: str
    departs: str
    arrives: str
    tickets: int
    fares: list[float]
    minutes: int | None = None
    note: str = ""
    key: str = field(default="")

    @property
    def fare(self) -> float:
        return sum(self.fares)


class QuotaExceeded(Exception):
    pass


def serp(client, origin, dest, day, adults, cur, log):
    params = {"engine": "google_flights", "departure_id": origin, "arrival_id": dest,
              "outbound_date": day, "type": "2", "adults": adults, "currency": cur,
              "gl": "in", "hl": "en", "api_key": os.environ.get("SERPAPI_API_KEY", "")}
    r = client.get(URL, params=params)
    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    err = data.get("error")
    if err:
        log.append(f"{origin}-{dest} {day} x{adults}: {err}")
        if "run out of searches" in err.lower() or r.status_code == 429:
            raise QuotaExceeded(err)
        if r.status_code == 401:
            raise SystemExit(f"SerpApi rejected the key: {err}")
    else:
        log.append(f"{origin}-{dest} {day} x{adults}: ok")
    offers = []
    for o in data.get("best_flights", []) + data.get("other_flights", []):
        legs = o.get("flights") or []
        if "price" not in o or not legs:
            continue
        offers.append({
            "price": float(o["price"]),
            "dep": legs[0]["departure_airport"].get("time", ""),
            "arr": legs[-1]["arrival_airport"].get("time", ""),
            "minutes": o.get("total_duration"),
            "itin": " > ".join(
                f"{l.get('airline', '?')} {l.get('flight_number', '')} "
                f"{l['departure_airport']['id']}-{l['arrival_airport']['id']}" for l in legs),
        })
    offers.sort(key=lambda x: x["price"])
    return offers


def short(t: str) -> str:
    try:
        return datetime.strptime(t, FMT).strftime("%d-%b %H:%M")
    except ValueError:
        return t


def scan(plan, client, log):
    """Return (options, complete). Stops early, keeping what it has, if the quota runs out."""
    options: list[Option] = []
    try:
        _scan(plan, client, log, options)
        complete = True
    except QuotaExceeded as e:
        log.append(f"STOPPED EARLY - SerpApi quota exhausted: {e}")
        complete = False
    for g in plan["groups"]:
        mine = sorted([o for o in options if o.group == g["id"]], key=lambda o: o.fare)
        for i, o in enumerate(mine, start=1):
            o.key = f"{g['id']}-{i}"
    return options, complete


def _scan(plan, client, log, options):
    today = date.today().isoformat()
    cur, n = plan["currency"], plan.get("offers_per_search", 5)
    gap = plan.get("min_self_transfer_minutes", 240)
    for g in plan["groups"]:
        for day in g["dates"]:
            if day < today:
                continue
            if g["kind"] == "single":
                for o in serp(client, g["origin"], g["destination"], day, g["adults"], cur, log)[:n]:
                    options.append(Option(g["id"], day, o["itin"], short(o["dep"]), short(o["arr"]),
                                          1, [o["price"]], o["minutes"]))
                continue
            for hub in g["hubs"]:
                first = serp(client, g["origin"], hub, day, g["adults"], cur, log)
                second = serp(client, hub, g["destination"], day, g["adults"], cur, log)
                combos = []
                for a in first:
                    for b in second:
                        try:
                            wait = (datetime.strptime(b["dep"], FMT) - datetime.strptime(a["arr"], FMT))
                        except ValueError:
                            continue
                        mins = int(wait.total_seconds() // 60)
                        if mins >= gap:
                            combos.append((a["price"] + b["price"], a, b, mins))
                combos.sort(key=lambda x: x[0])
                for _, a, b, mins in combos[:2]:
                    options.append(Option(
                        g["id"], day, f"{a['itin']}  +  {b['itin']}", short(a["dep"]), short(b["arr"]),
                        2, [a["price"], b["price"]], None,
                        f"Two tickets; self-transfer in {hub}, {mins // 60}h{mins % 60:02d} gap"))


def append_history(path, run_day, plan, options):
    fee = plan["fee_per_ticket"]
    best = {}
    for g in plan["groups"]:
        mine = [o for o in options if o.group == g["id"]]
        if mine:
            o = min(mine, key=lambda o: o.fare)
            best[g["id"]] = (o, o.fare + g["adults"] * o.tickets * fee)
    rows = []
    if os.path.exists(path):
        with open(path, newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["run_date"] != run_day]
    for gid, (o, total) in best.items():
        rows.append({"run_date": run_day, "group": gid, "travel_date": o.date, "itinerary": o.itinerary,
                     "fare": f"{o.fare:.0f}", "total_incl_fees": f"{total:.0f}"})
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["run_date", "group", "travel_date", "itinerary", "fare", "total_incl_fees"])
        w.writeheader()
        w.writerows(rows)
    return rows


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--plan", default="plan.json")
    p.add_argument("--coupons", default="coupons.json")
    p.add_argument("--out", default="reports")
    args = p.parse_args(argv)
    if not os.environ.get("SERPAPI_API_KEY"):
        raise SystemExit("SERPAPI_API_KEY is not set")
    plan = json.load(open(args.plan))
    coupons = json.load(open(args.coupons)) if os.path.exists(args.coupons) else []
    os.makedirs(args.out, exist_ok=True)
    log: list[str] = []
    with httpx.Client(timeout=60) as client:
        options, complete = scan(plan, client, log)
    run_day = date.today().isoformat()
    history = append_history(os.path.join(args.out, "history.csv"), run_day, plan, options)
    from .report import write_report
    for name in ("Flight_Fares_latest.xlsx", f"Flight_Fares_{run_day}.xlsx"):
        write_report(os.path.join(args.out, name), run_day, plan, options, coupons, history, log)
    searches = sum(1 for l in log if not l.startswith("STOPPED"))
    print(f"{run_day}: {len(options)} options from {searches} searches"
          + ("" if complete else "  (INCOMPLETE: SerpApi quota ran out)"))
    for g in plan["groups"]:
        mine = [o for o in options if o.group == g["id"]]
        if mine:
            o = min(mine, key=lambda o: o.fare)
            print(f"  {g['id']:<3} best {o.fare:>9,.0f} {plan['currency']}  {o.date}  {o.itinerary}")
        else:
            print(f"  {g['id']:<3} no options found")
    for l in log:
        if not l.endswith(": ok"):
            print("  note:", l)


if __name__ == "__main__":
    main()
