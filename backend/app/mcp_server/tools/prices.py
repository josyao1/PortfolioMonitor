from datetime import datetime, timezone

from fastmcp.exceptions import ToolError

from app import config
from app.mcp_server.server import mcp
from app.services.finnhub import FinnhubError, fetch_quote
from app.services.supabase_client import get_supabase

STALE_AFTER_SECONDS = 60


@mcp.tool()
def get_live_prices(tickers: list[str] | None = None) -> dict:
    """Get current market prices for a set of tickers.

    Defaults to every ticker in the user's current holdings, but can price
    any ticker Claude asks for — including one the user doesn't own yet
    (e.g. to evaluate a hypothetical trade). Prices are refreshed roughly
    once a minute; each result is flagged `stale` if a fresh quote couldn't
    be fetched just now, so treat a stale price as approximate.

    Args:
        tickers: Optional list of tickers to price, e.g. ["VOO", "AAPL"].
            Defaults to every ticker in the user's current holdings.
    """
    # SECTION 1 — resolve which tickers to price.
    # If `tickers` is None: query the user's `holdings` table
    # (DEV_USER_ID-scoped, same as get_holdings) for distinct tickers.
    # If `tickers` is given: use those directly, no user scoping —
    # any ticker is fair game (that's the point of making this dynamic).
    if tickers is None:
        if not config.DEV_USER_ID:
            raise ToolError("Server is missing DEV_USER_ID; holdings cannot be looked up.")
        rows = (
            get_supabase()
            .table("holdings")
            .select("ticker")
            .eq("user_id", config.DEV_USER_ID)
            .execute()
            .data
        )
        tickers = sorted({row["ticker"] for row in rows})
    else:
        tickers = [ticker.upper() for ticker in tickers]  # normalize to uppercase

    if not tickers:
        return {"prices": [], "note": "No tickers to price — the user has no holdings yet."}

    # SECTION 1B — cash equivalents don't have a real market price to fetch.
    # Finnhub has no symbol for a money-market sweep, so any ticker classified
    # as asset_class 'cash' in `securities` resolves to $1.00/unit directly —
    # it never reaches the cache or Finnhub. Anything not found in `securities`
    # (e.g. a hypothetical ticker Claude is pricing that we've never seeded)
    # just falls through to the normal live-quote path below.
    securities_rows = (
        get_supabase()
        .table("securities")
        .select("ticker, asset_class")
        .in_("ticker", tickers)
        .execute()
        .data
    )
    asset_class_by_ticker = {row["ticker"]: row["asset_class"] for row in securities_rows}

    result: dict[str, dict] = {}
    priceable_tickers: list[str] = []
    for ticker in tickers:
        if asset_class_by_ticker.get(ticker) == "cash":
            result[ticker] = {
                "ticker": ticker,
                "price": 1.00,
                "stale": False,
                "age_seconds": 0,
                "note": "Cash equivalents are priced at $1.00/unit; not fetched from Finnhub.",
            }
        else:
            priceable_tickers.append(ticker)

    # SECTION 2 — check price_cache for each resolved ticker.
    # price_cache is SHARED across users (prices aren't user data),
    # keyed by ticker — not by user_id. Fresh = fetched_at within ~1 min.
    # This check happens per ticker, not once for the whole batch —
    # some may be fresh, some stale, in the same call.
    #
    # (price_cache has one row per ticker, so a single .in_() query covers
    # every ticker's cache state at once — no loop needed for the read.)
    cache_rows = (
        get_supabase()
        .table("price_cache")
        .select("ticker, price, fetched_at")
        .in_("ticker", priceable_tickers)
        .execute()
        .data
    )
    cache_by_ticker = {row["ticker"]: row for row in cache_rows}

    now = datetime.now(timezone.utc)
    needs_fetch: list[str] = []
    for ticker in priceable_tickers:
        cached = cache_by_ticker.get(ticker)
        if cached is None:
            needs_fetch.append(ticker)
            continue
        age = (now - datetime.fromisoformat(cached["fetched_at"])).total_seconds()
        if age <= STALE_AFTER_SECONDS:
            result[ticker] = {
                "ticker": ticker,
                "price": float(cached["price"]),
                "stale": False,
                "age_seconds": round(age),
            }
        else:
            needs_fetch.append(ticker)

    # SECTION 3 — for tickers that are missing or stale, call Finnhub.
    # One ticker at a time (no bulk quote endpoint on the free tier).
    # On success: upsert price_cache with the new price + fetched_at.
    for ticker in needs_fetch:
        try:
            price = fetch_quote(ticker)
        except FinnhubError:
            # SECTION 4 — fall back to whatever's already in price_cache,
            # even if stale. Per-ticker: one ticker's API failure doesn't
            # take down the rest of the response. Mark the entry so Claude
            # (and the user) can tell it's not fresh.
            cached = cache_by_ticker.get(ticker)
            if cached is None:
                result[ticker] = {
                    "ticker": ticker,
                    "price": None,
                    "stale": True,
                    "note": "Finnhub fetch failed and no cached price exists for this ticker.",
                }
            else:
                age = (now - datetime.fromisoformat(cached["fetched_at"])).total_seconds()
                result[ticker] = {
                    "ticker": ticker,
                    "price": float(cached["price"]),
                    "stale": True,
                    "age_seconds": round(age),
                    "note": "Finnhub fetch failed just now; showing the last known price.",
                }
            continue

        try:
            get_supabase().table("price_cache").upsert(
                {"ticker": ticker, "price": price, "fetched_at": now.isoformat()}
            ).execute()
        except Exception:
            # price_cache.ticker has a foreign key on securities(ticker) —
            # a ticker Claude asks about that we've never seeded into
            # securities can be priced live but can't be cached yet.
            result[ticker] = {
                "ticker": ticker,
                "price": price,
                "stale": False,
                "age_seconds": 0,
                "note": "Priced live but not cached — this ticker isn't in the securities table yet.",
            }
            continue

        result[ticker] = {"ticker": ticker, "price": price, "stale": False, "age_seconds": 0}

    # SECTION 5 — build the response.
    # A list of per-ticker results (ticker, price, stale flag/age) plus a
    # top-level note.
    return {
        "prices": [result[ticker] for ticker in tickers],
        "note": (
            "Prices are live market quotes cached for about a minute. "
            "'stale': true means a fresh quote couldn't be fetched just now — "
            "treat that price as approximate."
        ),
    }
