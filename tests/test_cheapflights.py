import io
import json
import urllib.error
from datetime import UTC, datetime, timedelta

import pytest

from cheapflights import cli
from cheapflights.alerts import reasons
from cheapflights.models import Fare, Route
from cheapflights.providers import ProviderError, SampleProvider, TravelpayoutsProvider
from cheapflights.store import Store

ROUTE = Route("bom", "dxb", "2027-02")
FARE = Fare(120.0, "S1", datetime(2027, 2, 3, 6, tzinfo=UTC), 0)


def test_route_normalises_codes():
    assert (ROUTE.origin, ROUTE.destination, ROUTE.currency) == ("BOM", "DXB", "USD")


@pytest.mark.parametrize(
    "args", [("BO", "DXB", "2027-02"), ("BOM", "BOM", "2027-02"), ("BOM", "DXB", "2027-13")]
)
def test_route_rejects_bad_input(args):
    with pytest.raises(ValueError):
        Route(*args)


def test_history_is_ordered_and_keeps_providers_apart():
    start = datetime(2027, 1, 1, tzinfo=UTC)
    with Store(":memory:") as store:
        store.add("sample", ROUTE, FARE, start + timedelta(days=1))
        store.add("sample", ROUTE, Fare(90, "S2", FARE.departs_at, 1), start)
        store.add("travelpayouts", ROUTE, Fare(10, "XX", FARE.departs_at, 0), start)
        assert [price for _, price in store.history("sample", ROUTE)] == [90, 120]


def test_no_alert_without_enough_history():
    assert reasons(50, [100, 100]) == []


def test_alert_reasons():
    assert reasons(100, [], target=100) == ["at or under your target of 100.00"]
    assert reasons(80, [100, 100, 110]) == ["lowest of 4 checks", "20% below the usual 100.00"]
    assert reasons(99, [100, 100, 98]) == []


def _answer(monkeypatch, payload):
    seen = {}

    def urlopen(request, timeout):
        seen["url"], seen["headers"] = request.full_url, dict(request.header_items())
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    return seen


def test_travelpayouts_parses_and_sorts(monkeypatch):
    item = {"airline": "EK", "departure_at": "2027-02-03T06:00:00+05:30", "transfers": 1}
    data = [{**item, "price": 200, "link": "/search/x"}, {**item, "price": 150}]
    seen = _answer(monkeypatch, {"success": True, "data": data})
    fares = TravelpayoutsProvider("secret").search(ROUTE)
    assert [f.price for f in fares] == [150, 200]
    assert fares[1].link == "https://www.aviasales.com/search/x"
    assert "secret" not in seen["url"]
    assert "secret" in seen["headers"].values()


def test_travelpayouts_errors(monkeypatch):
    with pytest.raises(ProviderError, match="TRAVELPAYOUTS_TOKEN"):
        TravelpayoutsProvider("")
    _answer(monkeypatch, {"success": False, "error": "bad route"})
    with pytest.raises(ProviderError, match="bad route"):
        TravelpayoutsProvider("t").search(ROUTE)

    def refuse(*_, **__):
        raise urllib.error.HTTPError("u", 401, "no", {}, None)

    monkeypatch.setattr("urllib.request.urlopen", refuse)
    with pytest.raises(ProviderError, match="401"):
        TravelpayoutsProvider("t").search(ROUTE)


def test_sample_prices_are_labelled(tmp_path, capsys):
    db = str(tmp_path / "x.db")
    assert SampleProvider(1).search(ROUTE) == SampleProvider(1).search(ROUTE)
    args = ["--db", db, "--provider", "sample"]
    assert cli.main([*args, "check", "BOM", "DXB", "2027-02", "--below", "99999"]) == 0
    out = capsys.readouterr().out
    assert "not a real price" in out and "CHEAP" in out
    assert cli.main([*args, "history", "BOM", "DXB", "2027-02"]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 1


def test_run_continues_after_a_failed_route(tmp_path, monkeypatch, capsys):
    class Flaky(SampleProvider):
        def search(self, route):
            if route.origin == "BOM":
                raise ProviderError("down")
            return super().search(route)

    monkeypatch.setattr(cli, "_provider", lambda name: Flaky())
    db = str(tmp_path / "x.db")
    assert cli.main(["--db", db, "run", "watchlist.example.toml"]) == 1
    out = capsys.readouterr()
    assert "down" in out.err and "DEL -> SIN" in out.out


def test_missing_token_is_a_clean_error(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("TRAVELPAYOUTS_TOKEN", raising=False)
    assert cli.main(["--db", str(tmp_path / "x.db"), "check", "BOM", "DXB", "2027-02"]) == 2
    assert "TRAVELPAYOUTS_TOKEN" in capsys.readouterr().err
