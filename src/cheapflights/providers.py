"""Where prices come from. A provider is anything with `name` and `search(route) -> list[Fare]`."""

import json
import random
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from .models import Fare, Route


class ProviderError(Exception):
    """The price source could not answer."""


class TravelpayoutsProvider:
    """One-way fares from the Aviasales Data API.

    These are fares other people found in roughly the last 48 hours, not a live search,
    so a price can be gone by the time you click through.
    """

    name = "travelpayouts"
    URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"

    def __init__(self, token: str, timeout: float = 20):
        if not token:
            raise ProviderError("Set TRAVELPAYOUTS_TOKEN, or use --provider sample")
        self._token = token
        self._timeout = timeout

    def search(self, route: Route) -> list[Fare]:
        query = urllib.parse.urlencode(
            {
                "origin": route.origin,
                "destination": route.destination,
                "departure_at": route.depart,
                "currency": route.currency.lower(),
                "one_way": "true",
                "sorting": "price",
                "limit": 30,
            }
        )
        request = urllib.request.Request(
            f"{self.URL}?{query}", headers={"X-Access-Token": self._token}
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as error:
            raise ProviderError(f"Travelpayouts answered HTTP {error.code}") from error
        except (OSError, ValueError) as error:
            raise ProviderError(f"Could not read from Travelpayouts: {error}") from error
        if not payload.get("success"):
            raise ProviderError(f"Travelpayouts error: {payload.get('error') or 'unknown'}")
        return sorted((self._fare(item) for item in payload["data"]), key=lambda f: f.price)

    @staticmethod
    def _fare(item: dict) -> Fare:
        link = item.get("link") or ""
        return Fare(
            price=float(item["price"]),
            airline=item.get("airline") or "??",
            departs_at=datetime.fromisoformat(item["departure_at"]),
            stops=int(item.get("transfers") or 0),
            link=f"https://www.aviasales.com{link}" if link else "",
        )


class SampleProvider:
    """Made-up fares for trying the tool without a token. Never real prices."""

    name = "sample"

    def __init__(self, seed: int | None = None):
        self._random = random.Random(seed)

    def search(self, route: Route) -> list[Fare]:
        base = 80 + sum(map(ord, route.origin + route.destination)) % 400
        day = route.depart if len(route.depart) == 10 else f"{route.depart}-15"
        fares = [
            Fare(
                price=round(base * self._random.uniform(0.75, 1.4), 2),
                airline=airline,
                departs_at=datetime.fromisoformat(f"{day}T{hour:02}:00:00+00:00"),
                stops=stops,
            )
            for airline, hour, stops in (("S1", 6, 0), ("S2", 13, 1), ("S3", 21, 0))
        ]
        return sorted(fares, key=lambda f: f.price)
