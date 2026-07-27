from fastmcp.exceptions import ToolError

from app import config
from app.mcp_server.server import mcp
from app.mcp_server.tools.prices import get_live_prices
from app.services.supabase_client import get_supabase

# WRONG (both attempts): `from backend.app import config`
# This crashed the whole server at import time — not just this tool.
# tools/__init__.py imports every module eagerly, so one bad import took
# all 8 tools down (verified by trying to boot uvicorn). uvicorn runs
# with `backend/` as the working directory, so the top-level importable
# package is `app`, not `backend.app`. Every other tool file imports it
# as `from app import config` — matched above.


@mcp.tool()
def get_target_allocation(ticker: str | None = None) -> dict:
    """Get the user's target Roth IRA allocation.

    Returns the percentages the user WANTS their portfolio split into —
    either by specific ticker or by asset class (a row is always exactly
    one, never both). This is a goal the user set, not their current
    portfolio — use compute_allocation for what they actually hold today.

    Args:
        ticker: Optional. Limit the result to one ticker's target, e.g.
            "VOO". Asset-class-level targets are unaffected by this filter.
    """
    if not config.DEV_USER_ID:
        raise ToolError("Server is missing DEV_USER_ID; target allocations cannot be looked up.")

    query = (
        get_supabase()
        .table("target_allocations")
        .select("ticker, asset_class, target_pct")
        .eq("user_id", config.DEV_USER_ID)
    )
    if ticker is not None:
        query = query.eq("ticker", ticker.upper())
    rows = query.execute().data

    by_ticker = [
        {"ticker": row["ticker"], "target_pct": row["target_pct"]}
        for row in rows
        if row["ticker"] is not None
    ]
    by_asset_class = [
        {"asset_class": row["asset_class"], "target_pct": row["target_pct"]}
        for row in rows
        if row["asset_class"] is not None
    ]

    if not by_ticker and not by_asset_class:
        return {
            "by_ticker": [],
            "by_asset_class": [],
            "note": "No target allocation set yet — the user hasn't defined what they want their portfolio to look like.",
        }

    return {
        "by_ticker": by_ticker,
        "by_asset_class": by_asset_class,
        "note": "This is the user's goal, not their current portfolio — use compute_allocation for what they actually hold.",
    }


@mcp.tool()
def compute_allocation() -> dict:
    """Get the user's current portfolio mix, by ticker and by asset class.

    Values every held position at today's live price (shares x price) and
    expresses each as a percentage of the total portfolio — both per ticker
    and rolled up per asset class. This is what the user ACTUALLY holds
    today, not a goal — use get_target_allocation for what they want, and
    compute_drift for the gap between the two.
    """
    if not config.DEV_USER_ID:
        raise ToolError("Server is missing DEV_USER_ID; allocation cannot be computed.")

    # PATTERN: pull positions rolled up by ticker, same shape as get_holdings
    # but we only need total_shares + asset_class here — no lots, no cost
    # basis. This tool is about current market value, not what was paid.
    rows = (
        get_supabase()
        .table("holdings")
        .select("ticker, shares, securities(asset_class)")
        .eq("user_id", config.DEV_USER_ID)
        .execute()
        .data
    )

    if not rows:
        return {
            "by_ticker": [],
            "by_asset_class": [],
            "note": "No holdings recorded yet. The user needs to add their purchase lots before allocation can be computed.",
        }

    total_shares_by_ticker: dict[str, float] = {}
    asset_class_by_ticker: dict[str, str] = {}
    for row in rows:
        ticker = row["ticker"]
        total_shares_by_ticker[ticker] = total_shares_by_ticker.get(ticker, 0.0) + float(
            row["shares"]
        )
        asset_class_by_ticker[ticker] = row["securities"]["asset_class"]

    # PATTERN: compose tools directly. @mcp.tool() registers the function
    # but returns it unchanged — it's still a plain Python function
    # underneath, so calling get_live_prices(...) here reuses its
    # cache/Finnhub/cash-special-case logic instead of duplicating it.
    # Passing the exact ticker list (not None) prices these holdings
    # specifically, not "whatever's in the DB right now" — those happen to
    # be the same set today, but the parameter should say what it means.
    tickers = sorted(total_shares_by_ticker)
    price_result = get_live_prices(tickers=tickers)
    price_by_ticker = {p["ticker"]: p for p in price_result["prices"]}

    # PATTERN: fail forward per-ticker, not for the whole call. A position
    # with no price at all (Finnhub fetch failed AND no cached fallback —
    # see get_live_prices) can't contribute a market value, so it's
    # excluded from the totals and named in the note rather than silently
    # dropped or crashing the whole computation. A *stale* price is still
    # usable (get_live_prices already flags approximate), so it's included
    # but also named, so the caller knows the percentages aren't all
    # equally fresh.
    market_value_by_ticker: dict[str, float] = {}
    unpriced_tickers: list[str] = []
    stale_tickers: list[str] = []
    for ticker in tickers:
        price_info = price_by_ticker.get(ticker)
        price = price_info["price"] if price_info else None
        if price is None:
            unpriced_tickers.append(ticker)
            continue
        if price_info.get("stale"):
            stale_tickers.append(ticker)
        market_value_by_ticker[ticker] = total_shares_by_ticker[ticker] * price

    total_value = sum(market_value_by_ticker.values())

    if total_value <= 0:
        return {
            "by_ticker": [],
            "by_asset_class": [],
            "note": (
                "Could not price any holdings right now (Finnhub fetch failed with no "
                "cached fallback) — allocation cannot be computed."
            ),
        }

    # PATTERN: two roll-ups from one set of market values. by_ticker is the
    # raw per-position mix; by_asset_class groups the same values by
    # securities.asset_class. Same shape as get_target_allocation's
    # by_ticker/by_asset_class split on purpose — compute_drift (next tool)
    # needs to compare actual vs. target like-for-like without reshaping
    # either side.
    by_ticker = [
        {
            "ticker": ticker,
            "market_value": round(value, 2),
            "pct": round(value / total_value * 100, 2),
        }
        for ticker, value in sorted(market_value_by_ticker.items())
    ]

    value_by_asset_class: dict[str, float] = {}
    for ticker, value in market_value_by_ticker.items():
        asset_class = asset_class_by_ticker[ticker]
        value_by_asset_class[asset_class] = value_by_asset_class.get(asset_class, 0.0) + value

    by_asset_class = [
        {
            "asset_class": asset_class,
            "market_value": round(value, 2),
            "pct": round(value / total_value * 100, 2),
        }
        for asset_class, value in sorted(value_by_asset_class.items())
    ]

    # PATTERN: build the note out of whichever caveats actually apply this
    # call, instead of one static string — an empty portfolio, a fully
    # fresh one, and one with a stale/missing ticker are different enough
    # situations that Claude should be told which one it's looking at.
    notes = [
        "This is what the user currently holds, valued at today's prices — not a "
        "goal. Use get_target_allocation for the goal, compute_drift for the gap "
        "between the two."
    ]
    if unpriced_tickers:
        notes.append(
            f"Excluded from totals (no price available): {', '.join(unpriced_tickers)}. "
            "Percentages reflect only the priced portion of the portfolio."
        )
    if stale_tickers:
        notes.append(
            f"Priced from a stale cache (Finnhub fetch failed just now): "
            f"{', '.join(stale_tickers)}."
        )

    return {
        "by_ticker": by_ticker,
        "by_asset_class": by_asset_class,
        "total_value": round(total_value, 2),
        "note": " ".join(notes),
    }


@mcp.tool()
def compute_drift() -> dict:
    """Get the gap between the user's actual and target allocation.

    Compares compute_allocation (what they hold today) against
    get_target_allocation (what they said they want), per ticker and per
    asset class. drift_pct = actual_pct - target_pct: positive means
    overweight (holding more than the target), negative means underweight.
    Only rows that have a target are compared — a target is required to
    have an opinion about drift; use compute_allocation directly to see the
    current mix with no goal attached.
    """
    # PATTERN: compose the two tools this one sits on top of, same as
    # compute_allocation composes get_live_prices. Both return
    # by_ticker/by_asset_class in the same shape on purpose (see
    # compute_allocation's comments) — that's what makes matching them up
    # below a plain dict lookup instead of a reshape.
    actual = compute_allocation()
    if not actual["by_ticker"] and not actual["by_asset_class"]:
        return {
            "by_ticker": [],
            "by_asset_class": [],
            "note": f"Can't compute drift: {actual['note']}",
        }

    target = get_target_allocation()
    if not target["by_ticker"] and not target["by_asset_class"]:
        return {
            "by_ticker": [],
            "by_asset_class": [],
            "note": f"Can't compute drift: {target['note']}",
        }

    actual_pct_by_ticker = {row["ticker"]: row["pct"] for row in actual["by_ticker"]}
    actual_pct_by_asset_class = {
        row["asset_class"]: row["pct"] for row in actual["by_asset_class"]
    }

    # PATTERN: drive the comparison from the TARGET rows, not the actual
    # ones. A target is what makes drift meaningful — a ticker/asset class
    # held with no target has nothing to drift from, so it's handled
    # separately below (named, not silently ignored) rather than compared
    # against an invented 0% target.
    by_ticker = [
        {
            "ticker": row["ticker"],
            "target_pct": row["target_pct"],
            "actual_pct": actual_pct_by_ticker.get(row["ticker"], 0.0),
            "drift_pct": round(
                actual_pct_by_ticker.get(row["ticker"], 0.0) - row["target_pct"], 2
            ),
        }
        for row in target["by_ticker"]
    ]
    by_asset_class = [
        {
            "asset_class": row["asset_class"],
            "target_pct": row["target_pct"],
            "actual_pct": actual_pct_by_asset_class.get(row["asset_class"], 0.0),
            "drift_pct": round(
                actual_pct_by_asset_class.get(row["asset_class"], 0.0) - row["target_pct"], 2
            ),
        }
        for row in target["by_asset_class"]
    ]

    # PATTERN: only flag "held but untargeted" within a dimension that has
    # at least one target already (partial coverage worth knowing about).
    # If a dimension has zero targets at all, its by_X list above is
    # already empty — that's self-evident and doesn't need restating for
    # every held ticker/asset class.
    untargeted_tickers = (
        sorted(set(actual_pct_by_ticker) - {row["ticker"] for row in target["by_ticker"]})
        if target["by_ticker"]
        else []
    )
    untargeted_asset_classes = (
        sorted(
            set(actual_pct_by_asset_class)
            - {row["asset_class"] for row in target["by_asset_class"]}
        )
        if target["by_asset_class"]
        else []
    )

    notes = [
        "drift_pct = actual_pct - target_pct: positive means overweight (holding more "
        "than the target), negative means underweight."
    ]
    if untargeted_asset_classes:
        notes.append(
            f"Held but no target set for these asset classes, so they're excluded above: "
            f"{', '.join(untargeted_asset_classes)}."
        )
    if untargeted_tickers:
        notes.append(
            f"Held but no ticker-level target set for: {', '.join(untargeted_tickers)} "
            "(may still be covered by an asset-class target)."
        )

    return {
        "by_ticker": by_ticker,
        "by_asset_class": by_asset_class,
        "note": " ".join(notes),
    }


@mcp.tool()
def suggest_rebalance_trades():
    """TODO(you): description."""
    # TODO(you): pure calculator, not advice — decide how the description
    # and response make that boundary clear to the model.
    raise NotImplementedError
