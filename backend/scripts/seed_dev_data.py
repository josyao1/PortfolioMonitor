# One-off seed of the owner's real Roth IRA data, reconstructed from a
# Fidelity Activity History export (see JOURNEY.md for the reconciliation).
# Re-runnable: clears this user's rows first, so running twice is safe.
from app import config
from app.services.supabase_client import get_supabase


def main() -> None:
    sb = get_supabase()
    uid = config.DEV_USER_ID
    if not uid:
        raise SystemExit("DEV_USER_ID is not set")

    for table in ("holdings", "target_allocations", "contributions", "portfolio_snapshots"):
        sb.table(table).delete().eq("user_id", uid).execute()

    securities = [
        {"ticker": "BAI", "name": "iShares AI Innovation ETF", "asset_class": "us_equity"},
        {"ticker": "GOOGL", "name": "Alphabet Inc Cap Stk Cl A", "asset_class": "us_equity"},
        {"ticker": "SMH", "name": "VanEck Semiconductor ETF", "asset_class": "us_equity"},
        {
            "ticker": "TSM",
            "name": "Taiwan Semiconductor Manufacturing Sponsored ADS",
            "asset_class": "intl_equity",
        },
        {"ticker": "VRT", "name": "Vertiv Holdings Co Com Cl A", "asset_class": "us_equity"},
        {"ticker": "CASH_USD", "name": "Cash & Money Market", "asset_class": "cash"},
    ]
    sb.table("securities").upsert(securities).execute()

    # Reconciled against Fidelity's own per-lot "Purchase history" view
    # (exact match) for BAI/SMH/TSM. GOOGL and VRT each have one lot older
    # than the 365-day export window, approximated at 2026-01-23 (earliest
    # date in the export) using the known aggregate average cost.
    lots = [
        # BAI - 7 lots, exact from CSV, ties to $6,189.05 / $49.51 avg
        ("BAI", 25, 46.80, "2026-05-15"),
        ("BAI", 5, 50.35, "2026-05-29"),
        ("BAI", 50, 50.78, "2026-06-01"),
        ("BAI", 20, 50.95, "2026-06-01"),
        ("BAI", 10, 49.50, "2026-06-04"),
        ("BAI", 5, 50.00, "2026-06-04"),
        ("BAI", 10, 46.43, "2026-06-05"),
        # GOOGL - 10 sh pre-window (approximated), 3 sh exact from CSV
        ("GOOGL", 10, 255.762, "2026-01-23"),
        ("GOOGL", 3, 348.35, "2026-06-11"),
        # SMH - 2 lots, exact from CSV, ties to $1,442.19 / $480.73 avg
        ("SMH", 2, 425.95, "2026-02-25"),
        ("SMH", 1, 590.29, "2026-05-27"),
        # TSM - 1 lot, exact from CSV, ties to $1,222.80 / $407.60 avg
        ("TSM", 3, 407.60, "2026-05-08"),
        # VRT - entirely pre-window (approximated)
        ("VRT", 1, 168.30, "2026-01-23"),
        # CASH_USD - synthetic lot for the money market sweep, no real
        # "purchase date" so dated to seed time. Named CASH_USD (not the
        # more obvious CASH) because CASH collides with a real NASDAQ
        # ticker (Pathward Financial) — get_live_prices would price this
        # position off a random stock instead of treating it as $1/unit.
        ("CASH_USD", 2020.04, 1.00, "2026-07-19"),
    ]
    holdings = [
        {
            "user_id": uid,
            "ticker": ticker,
            "shares": shares,
            "cost_per_share": cost,
            "purchased_at": date,
        }
        for ticker, shares, cost, date in lots
    ]
    sb.table("holdings").insert(holdings).execute()

    # tax_year taken directly from Fidelity's "CASH CONTRIBUTION CURRENT
    # YEAR" label, not inferred from the date.
    contributions = [
        {"user_id": uid, "amount": 4000, "contributed_at": "2026-04-10", "tax_year": 2026},
        {"user_id": uid, "amount": 3000, "contributed_at": "2026-05-05", "tax_year": 2026},
        {"user_id": uid, "amount": 500, "contributed_at": "2026-05-12", "tax_year": 2026},
    ]
    sb.table("contributions").insert(contributions).execute()

    # Placeholder target: mirrors today's actual asset-class mix (from
    # current market values, not cost basis), so drift starts at 0% until
    # the user forms a real opinion on target weights.
    target_allocations = [
        {"user_id": uid, "asset_class": "us_equity", "target_pct": 78.57},
        {"user_id": uid, "asset_class": "intl_equity", "target_pct": 7.96},
        {"user_id": uid, "asset_class": "cash", "target_pct": 13.47},
    ]
    sb.table("target_allocations").insert(target_allocations).execute()

    print(
        f"seeded {len(securities)} securities, {len(holdings)} lots, "
        f"{len(contributions)} contributions, {len(target_allocations)} target allocations"
    )


if __name__ == "__main__":
    main()
