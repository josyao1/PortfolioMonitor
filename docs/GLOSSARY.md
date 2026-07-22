# Glossary

Plain-language definitions for the finance/investing terms this project deals
with, each tied back to where it actually lives in this codebase. Written for
someone who isn't deeply into investing — if a definition here is unclear or
wrong, fix it; that's the point of the file.

## The basics

**Roth IRA** — a US retirement account. You contribute money that's already
been taxed, it grows tax-free, and (under normal rules) you don't pay tax
withdrawing it in retirement. Contributions are capped per year (see
*Contribution limit* below) — unlike a regular brokerage account, you can't
just deposit unlimited money into it.

**Ticker** — the short code identifying something you can buy, e.g. `GOOGL`
(Alphabet), `VOO` (an S&P 500 fund). Every ticker in this app has a row in the
`securities` table.

**Shares** — how many units of a ticker you own. If VOO trades at $520 and you
own 5 shares, that position is worth $2,600.

**Stock vs. ETF** — a **stock** (e.g. `GOOGL`, `TSM`) is ownership in one
company. An **ETF** (e.g. `BAI`, `SMH`) is a basket of many holdings bundled
into one tradeable ticker — buying one share gives you a small slice of
everything inside it. Both are just rows in `securities`; the app doesn't
currently distinguish them beyond `asset_class`.

**ADR / ADS** (American Depositary Receipt / Share) — how a foreign company's
stock trades on a US exchange. `TSM` (Taiwan Semiconductor) is one — you're
buying a US-listed instrument that represents shares of a company that's
actually foreign, which is exactly why it's classified `intl_equity` rather
than `us_equity` even though you bought it through Fidelity like anything
else.

**Money market fund** — a cash-equivalent holding (near-zero risk, small
yield), what a brokerage account's uninvested cash usually sits in by default.
`SPAXX` in your Fidelity export is this — modeled in this app as the synthetic
`CASH_USD` security so it counts toward your allocation like any other holding
(named `CASH_USD` rather than the more obvious `CASH` because that symbol
collides with a real NASDAQ-traded stock).

**Dividend** — a cash payment some stocks/funds make to holders periodically.
"Dividend reinvestment" (`REINVESTMENT` rows in your Fidelity export) means
that cash was automatically used to buy more of the same fund rather than
sitting idle — small, easy to miss in a transaction history.

## Ownership: lots, positions, and cost basis

**Lot** — one purchase event: a specific number of shares bought on a specific
date at a specific price. If you bought BAI three separate times, that's three
lots. This is what a row in the `holdings` table represents — **not** "your
BAI position," but one purchase of it.

**Position** — your *total* holding in a ticker: all its lots added together.
"You have a 125-share BAI position" is a position; the seven rows in
`holdings` that sum to 125 shares are the lots behind it. `get_holdings`
does this rollup — see the earlier discussion of why that tool needed to
aggregate rows and `get_target_allocation` didn't (targets can't have
duplicate rows per ticker; holdings can and do).

**Cost basis** — what you actually paid for something. **Cost per share** is
the price paid for one lot; a position's **average cost basis** is the
weighted average across all its lots. This matters for computing gain/loss
(current value minus what you paid) and, outside a Roth, for tax purposes —
inside a Roth, growth isn't taxed, so cost basis here is mostly informational
rather than something the IRS cares about.

**Short-term / long-term** (the "Term" column Fidelity showed on BAI's
purchase history) — how long a lot was held before selling, which determines
the tax rate on any gain in a *taxable* account. Doesn't affect a Roth IRA the
same way since qualified withdrawals aren't taxed regardless of holding
period — you may see the label in Fidelity's UI, but it's not a concept this
app models.

## Allocation, drift, and rebalancing

**Asset class** — a broad category an investment belongs to (`us_equity`,
`intl_equity`, `bond`, `cash` in this app's `asset_classes` table). Coarser
than a ticker — many tickers can share one asset class.

**Target allocation** — the percentage split you *want*: "I want 70% US
equity, 20% international, 10% cash." A goal you set yourself; nothing pulls
this from Fidelity, because it isn't a fact about your account, it's a
decision about it. Lives in `target_allocations`, read by
`get_target_allocation`.

**Current / actual allocation** — the percentage split your portfolio
*actually* has right now, computed from your real holdings times their live
prices. This moves on its own as prices move, even if you don't buy or sell
anything. Computed by `compute_allocation` (not a straight table read, unlike
the target — it has to be calculated fresh each time).

**Drift** — the gap between target and actual: how far your real portfolio
has wandered from what you said you wanted. `compute_drift`'s whole job.

**Rebalancing** — buying/selling to close that gap and get back toward your
target. `suggest_rebalance_trades` calculates what trades would do that — it
is explicitly a **calculator, not advice**: it does the arithmetic, it
doesn't tell you whether you *should* rebalance.

**Benchmark** — a reference point to judge performance against, typically the
S&P 500 index here (via the `^spx` symbol on Stooq). "Is my portfolio doing
well" is a more honest question when compared to *would I have done
similarly just buying the market index* than in isolation.

## Contributions

**Contribution** — money you deposit into the Roth IRA (as opposed to money
that grows from investment gains). Tracked per-deposit in the `contributions`
table.

**Contribution limit** — the yearly cap on how much you're allowed to
contribute ($7,000 for 2026, this app's locked assumption). Contributing more
than the limit is a real IRS problem (excess-contribution penalty) — not
something this app enforces or advises on, just something `check_contribution_room`
surfaces so you can see where you stand.

**Tax year** (for a contribution) — which year's limit a given contribution
counts against. Not always the same as the calendar date it was made: the IRS
lets you contribute *for* a given tax year up until that following April's tax
deadline, so a deposit made in February could count toward either the current
or the prior year. This app doesn't infer it from the date — it's stored as
its own column, taken directly from what the brokerage itself labels a
contribution as counting toward.

## Where the real numbers came from

Your actual holdings/contributions were reconstructed from a Fidelity
"Activity History" export (see `backend/scripts/seed_dev_data.py`), cross-checked
against Fidelity's own per-lot "Purchase history" view where possible.
Fidelity's *transaction* history export is capped at 365 days, but per-lot
cost-basis records are kept for the life of a position (in that Purchase
history view) — two older lots (part of `GOOGL`, all of `VRT`) predated the
export window and were approximated using the position's known average cost
rather than an exact date.
