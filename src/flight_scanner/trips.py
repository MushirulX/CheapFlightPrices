"""Price a whole family itinerary: cheapest fare per leg over its date window,
plus a per-ticket fee allowance, minus any coupon, totalled per traveller.

Usage: flight-trips trips.json [--provider serpapi]
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import date

from .providers import PROVIDERS, get_provider
from .scanner import scan


def price_trips(config: dict, provider) -> dict:
    cur = config.get("currency", "INR")
    fee = float(config.get("fee_per_ticket", 0))
    rows, per_person = [], defaultdict(float)
    for leg in config["legs"]:
        start, end = date.fromisoformat(leg["from"]), date.fromisoformat(leg["to"])
        fares = scan(provider, leg["origin"], leg["destination"], start,
                     days=(end - start).days + 1, currency=cur)
        best = fares[0] if fares else None
        total = best.price + fee if best else None
        rows.append({**leg, "fare": best, "total": total})
        if total is not None:
            per_person[leg["traveller"]] += total
    grand = sum(per_person.values()) - float(config.get("coupon_discount", 0))
    return {"currency": cur, "fee": fee, "rows": rows,
            "per_person": dict(per_person), "grand_total": grand}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("config")
    p.add_argument("--provider", choices=sorted(PROVIDERS))
    args = p.parse_args(argv)
    with open(args.config) as f:
        config = json.load(f)
    r = price_trips(config, get_provider(args.provider))
    cur = r["currency"]
    for row in r["rows"]:
        f = row["fare"]
        leg = f"{row['traveller']:<6} {row['origin']}->{row['destination']}"
        if f is None:
            print(f"{leg}  no fares found for {row['from']}..{row['to']}")
        else:
            print(f"{leg}  {f.depart}  fare {f.price:,.0f} + fees {r['fee']:,.0f}"
                  f" = {row['total']:,.0f} {cur}  [{f.summary}]")
    for who, amt in r["per_person"].items():
        print(f"Total {who}: {amt:,.0f} {cur}")
    print(f"GRAND TOTAL (after coupon): {r['grand_total']:,.0f} {cur}")


if __name__ == "__main__":
    main()
