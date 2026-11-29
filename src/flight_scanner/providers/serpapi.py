"""Google Flights results via SerpApi (self-serve signup, free tier).

Docs: https://serpapi.com/google-flights-api
Auth: `api_key` query parameter.
"""
from __future__ import annotations

import sys

from ..models import Fare, Query
from .base import Provider

URL = "https://serpapi.com/search.json"


class SerpApiGoogleFlights(Provider):
    name = "serpapi"
    key_env = "SERPAPI_API_KEY"

    def search(self, query: Query) -> list[Fare]:
        params = {
            "engine": "google_flights",
            "departure_id": query.origin,
            "arrival_id": query.destination,
            "outbound_date": query.depart.isoformat(),
            "type": "2",  # one way
            "adults": query.adults,
            "currency": query.currency,
            "gl": "in",
            "hl": "en",
            "api_key": self.api_key,
        }
        resp = self.client.get(URL, params=params)
        resp.raise_for_status()
        return self._parse(query, resp.json())

    def _parse(self, query: Query, data: dict) -> list[Fare]:
        if data.get("error"):
            print(f"  serpapi {query.origin}->{query.destination} {query.depart}: {data['error']}",
                  file=sys.stderr)
        fares = []
        for group in ("best_flights", "other_flights"):
            for offer in data.get(group, []):
                if "price" not in offer:
                    continue
                legs = offer.get("flights", [])
                airlines = ", ".join(dict.fromkeys(l.get("airline", "?") for l in legs))
                fares.append(
                    Fare(self.name, query.origin, query.destination, query.depart,
                         float(offer["price"]), query.currency, summary=airlines)
                )
        return fares
