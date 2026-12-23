# CheapFlightPrices

Watches flight routes, remembers every price it sees, and tells you when one is actually cheap.

## Try it

No account needed. `sample` makes up prices so you can see how it works:

```bash
pip install -e .
cheapflights --provider sample check BOM DXB 2027-02 --below 200
```

## Use real prices

Real fares come from the [Aviasales Data API](https://support.travelpayouts.com/hc/en-us/articles/203956163). Get a token from your Travelpayouts profile, then:

```bash
export TRAVELPAYOUTS_TOKEN=your-token
cheapflights check BOM DXB 2027-02 --below 150     # any day in February
cheapflights check BOM DXB 2027-02-14              # one day
cheapflights check BOM DXB 2027-02-14 --back 2027-02-21   # return trip
cheapflights history BOM DXB 2027-02               # every price seen so far
```

Return prices cover the whole trip, and their history is kept apart from one-way prices.

These are fares other travellers found in roughly the last 48 hours, not a live search. Check the price before you get excited.

## Watch several routes

```bash
cp watchlist.example.toml watchlist.toml
cheapflights run watchlist.toml
```

Run it once a day with cron to build up a history.

## What counts as cheap

- The price is at or under your target.
- It's the lowest price seen so far.
- It's at least 10% below the usual (median) price.

The last two need at least three earlier checks, because one or two prices can't tell you what's normal.

## How it's built

| File | Job |
|---|---|
| `providers.py` | Where prices come from. Add a source by writing a class with `name` and `search(route)`. |
| `store.py` | Price history in one SQLite file |
| `alerts.py` | Decides whether a price is cheap |
| `cli.py` | The commands |

It has no runtime dependencies, only Python 3.11 or newer.

```bash
pip install pytest ruff
pytest && ruff check .
```

## Next

- Email or Telegram alerts
- A price chart per route
