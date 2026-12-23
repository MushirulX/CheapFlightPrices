import re
from dataclasses import dataclass
from datetime import datetime

_AIRPORT = re.compile(r"[A-Z]{3}")
_WHEN = re.compile(r"\d{4}-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?")


@dataclass(frozen=True)
class Route:
    """One trip to watch. `depart` is a day (2027-02-14) or a whole month (2027-02).

    With `back`, prices are for the whole return trip. Without it, they are one way.
    """

    origin: str
    destination: str
    depart: str
    currency: str = "USD"
    back: str | None = None

    def __post_init__(self):
        for field in ("origin", "destination", "currency"):
            code = getattr(self, field).upper()
            if not _AIRPORT.fullmatch(code):
                raise ValueError(f"{field} must be a 3-letter code, got {getattr(self, field)!r}")
            object.__setattr__(self, field, code)
        if self.origin == self.destination:
            raise ValueError("origin and destination are the same")
        for field in ("depart", "back"):
            when = getattr(self, field)
            if when is not None and not _WHEN.fullmatch(when):
                raise ValueError(f"{field} must look like 2027-02 or 2027-02-14, got {when!r}")
        if self.back:
            if len(self.back) != len(self.depart):
                raise ValueError("depart and back must both be days, or both be months")
            if self.back < self.depart:
                raise ValueError("back is before depart")

    def __str__(self):
        trip = f"{self.origin} -> {self.destination}, {self.depart}"
        return f"{trip}, back {self.back}" if self.back else trip


@dataclass(frozen=True)
class Fare:
    price: float
    airline: str
    departs_at: datetime
    stops: int
    link: str = ""
    returns_at: datetime | None = None
