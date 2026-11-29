from __future__ import annotations

import argparse
from datetime import date

from .providers import PROVIDERS, get_provider
from .scanner import scan


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Find the cheapest fares over a date range.")
    p.add_argument("origin", help="IATA code, e.g. LHR")
    p.add_argument("destination", help="IATA code, e.g. JFK")
    p.add_argument("start", type=date.fromisoformat, help="first departure date, YYYY-MM-DD")
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--adults", type=int, default=1)
    p.add_argument("--currency", default="USD")
    p.add_argument("--provider", choices=sorted(PROVIDERS))
    p.add_argument("--max-price", type=float, help="only show fares at or below this")
    args = p.parse_args(argv)

    fares = scan(get_provider(args.provider), args.origin, args.destination, args.start,
                 args.days, args.adults, args.currency)
    if args.max_price is not None:
        fares = [f for f in fares if f.price <= args.max_price]
    if not fares:
        print("No fares found.")
        return
    for f in fares:
        print(f"{f.depart}  {f.origin}->{f.destination}  {f.price:>9.2f} {f.currency}  "
              f"[{f.provider}] {f.summary}")


if __name__ == "__main__":
    main()
