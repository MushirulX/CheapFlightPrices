"""Price history in a single SQLite file."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from .models import Fare, Route

_SCHEMA = """
CREATE TABLE IF NOT EXISTS checks (
    id INTEGER PRIMARY KEY,
    checked_at TEXT NOT NULL,
    provider TEXT NOT NULL,
    origin TEXT NOT NULL,
    destination TEXT NOT NULL,
    depart TEXT NOT NULL,
    currency TEXT NOT NULL,
    price REAL NOT NULL,
    airline TEXT NOT NULL,
    departs_at TEXT NOT NULL,
    back TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS checks_route
    ON checks (provider, origin, destination, depart, currency, checked_at);
"""


class Store:
    def __init__(self, path: str | Path):
        self._db = sqlite3.connect(path)
        self._db.executescript(_SCHEMA)
        columns = {row[1] for row in self._db.execute("PRAGMA table_info(checks)")}
        if "back" not in columns:  # files made before return trips existed
            with self._db:
                self._db.execute("ALTER TABLE checks ADD COLUMN back TEXT NOT NULL DEFAULT ''")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._db.close()

    def add(self, provider: str, route: Route, fare: Fare, at: datetime | None = None) -> None:
        at = at or datetime.now(UTC)
        with self._db:
            self._db.execute(
                "INSERT INTO checks (checked_at, provider, origin, destination, depart, currency,"
                " price, airline, departs_at, back) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    at.isoformat(timespec="seconds"),
                    provider,
                    route.origin,
                    route.destination,
                    route.depart,
                    route.currency,
                    fare.price,
                    fare.airline,
                    fare.departs_at.isoformat(),
                    route.back or "",
                ),
            )

    def history(self, provider: str, route: Route) -> list[tuple[datetime, float]]:
        """Cheapest price at each past check, oldest first. Providers are never mixed."""
        rows = self._db.execute(
            "SELECT checked_at, price FROM checks WHERE provider = ? AND origin = ?"
            " AND destination = ? AND depart = ? AND currency = ? AND back = ?"
            " ORDER BY checked_at, id",
            (
                provider,
                route.origin,
                route.destination,
                route.depart,
                route.currency,
                route.back or "",
            ),
        )
        return [(datetime.fromisoformat(at), price) for at, price in rows]
