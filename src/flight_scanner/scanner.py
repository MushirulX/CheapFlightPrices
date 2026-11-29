from __future__ import annotations

from datetime import date, timedelta

from .models import Fare, Query
from .providers.base import Provider


def scan(provider: Provider, origin: str, destination: str, start: date,
         days: int = 7, adults: int = 1, currency: str = "USD") -> list[Fare]:
    """Search each departure date in [start, start+days) and return the
    cheapest fare per day, sorted by price."""
    cheapest: list[Fare] = []
    for offset in range(days):
        q = Query(origin.upper(), destination.upper(), start + timedelta(days=offset),
                  adults, currency)
        fares = provider.search(q)
        if fares:
            cheapest.append(min(fares, key=lambda f: f.price))
    return sorted(cheapest, key=lambda f: f.price)
