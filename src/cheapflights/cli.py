"""Track flight prices and get told when a route is cheap."""

import argparse
import os
import sys
import tomllib

from .alerts import reasons
from .models import Route
from .providers import ProviderError, SampleProvider, TravelpayoutsProvider
from .store import Store


def _provider(name: str):
    if name == "sample":
        return SampleProvider()
    return TravelpayoutsProvider(os.environ.get("TRAVELPAYOUTS_TOKEN", ""))


def check(route: Route, provider, store: Store, target: float | None = None) -> bool:
    """Look up a route, print the result and save it. True if it's worth a look."""
    fares = provider.search(route)
    if not fares:
        print(f"{route}: no fares found")
        return False
    best = fares[0]
    past = [price for _, price in store.history(provider.name, route)]
    store.add(provider.name, route, best)
    stops = "direct" if best.stops == 0 else f"{best.stops} stop{'s' if best.stops > 1 else ''}"
    back = f", back {best.returns_at:%d %b}" if best.returns_at else ""
    note = " [sample data, not a real price]" if provider.name == "sample" else ""
    print(
        f"{route}: {best.price:.2f} {route.currency}, {best.airline}, "
        f"{best.departs_at:%d %b %H:%M}{back}, {stops}{note}"
    )
    why = reasons(best.price, past, target)
    for reason in why:
        print(f"  CHEAP: {reason}")
    if why and best.link:
        print(f"  {best.link}")
    return bool(why)


def load_watchlist(path: str) -> list[tuple[Route, float | None]]:
    with open(path, "rb") as file:
        entries = tomllib.load(file).get("route", [])
    if not entries:
        raise ValueError(f"{path} has no [[route]] entries")
    return [
        (
            Route(e["from"], e["to"], e["depart"], e.get("currency", "USD"), e.get("back")),
            e.get("below"),
        )
        for e in entries
    ]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cheapflights", description=__doc__)
    parser.add_argument("--db", default="cheapflights.db", help="price history file")
    parser.add_argument("--provider", choices=["travelpayouts", "sample"], default="travelpayouts")
    commands = parser.add_subparsers(dest="command", required=True)

    route = argparse.ArgumentParser(add_help=False)
    route.add_argument("origin", help="airport or city code, such as BOM")
    route.add_argument("destination")
    route.add_argument("depart", help="2027-02 for a whole month, or 2027-02-14")
    route.add_argument("--back", help="return month or day, for a return trip")
    route.add_argument("--currency", default="USD")

    one = commands.add_parser("check", parents=[route], help="check one route now")
    one.add_argument("--below", type=float, help="your target price")
    commands.add_parser("history", parents=[route], help="show past prices for a route")
    many = commands.add_parser("run", help="check every route in a watchlist")
    many.add_argument("watchlist")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        with Store(args.db) as store:
            if args.command == "run":
                provider = _provider(args.provider)
                failed = 0
                for route, target in load_watchlist(args.watchlist):
                    try:
                        check(route, provider, store, target)
                    except ProviderError as error:  # one bad route shouldn't stop the others
                        print(f"{route}: {error}", file=sys.stderr)
                        failed += 1
                return 1 if failed else 0

            route = Route(args.origin, args.destination, args.depart, args.currency, args.back)
            if args.command == "history":
                rows = store.history(args.provider, route)
                for at, price in rows:
                    print(f"{at:%Y-%m-%d %H:%M}  {price:>9.2f} {route.currency}")
                if not rows:
                    print("No checks saved for this route yet.")
                return 0
            check(route, _provider(args.provider), store, args.below)
            return 0
    except KeyError as error:
        print(f"error: a watchlist route is missing {error}", file=sys.stderr)
    except (ProviderError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
