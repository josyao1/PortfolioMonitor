from fastmcp.exceptions import ToolError

from app import config
from app.mcp_server.server import mcp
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
def compute_allocation():
    """TODO(you): description."""
    # TODO(you): current portfolio mix by ticker and by asset class
    # (needs holdings + live prices + securities.asset_class).
    raise NotImplementedError


@mcp.tool()
def compute_drift():
    """TODO(you): description."""
    # TODO(you): actual vs target. Remember targets are per-ticker OR
    # per-asset-class — both kinds must work in one call.
    raise NotImplementedError


@mcp.tool()
def suggest_rebalance_trades():
    """TODO(you): description."""
    # TODO(you): pure calculator, not advice — decide how the description
    # and response make that boundary clear to the model.
    raise NotImplementedError
