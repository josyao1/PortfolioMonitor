# MCP Tools

The MCP server exposes 8 read/compute tools over the user's portfolio data — no write tools. Data mutation (adding holdings, editing targets, logging contributions) is a frontend forms concern, not something chat can do; see `docs/PLAN.md` for that split. All 8 tools are scoped to `DEV_USER_ID` in v1 (hardcoded single user; real per-user scoping via auth lands at build step 5).

They're mounted at `/mcp` (FastMCP, Streamable HTTP) inside the same FastAPI process the frontend talks to. Both planned chat panels — the "numbers" panel (strictly reports computed facts) and the "advice" panel (same data, different system prompt, allowed to editorialize with disclaimers) — call this same set of 8 tools. Neither panel gets its own tools; the difference is entirely in how the chat layer is allowed to talk about what these return.

## Status

| Tool | Status | File |
|---|---|---|
| `get_holdings` | ✅ done | `tools/holdings.py` |
| `get_target_allocation` | ✅ done | `tools/allocation.py` |
| `get_live_prices` | ✅ done | `tools/prices.py` |
| `compute_allocation` | ✅ done | `tools/allocation.py` |
| `compute_drift` | ✅ done | `tools/allocation.py` |
| `suggest_rebalance_trades` | 🔲 stub | `tools/allocation.py` |
| `get_performance` | 🔲 stub | `tools/performance.py` |
| `check_contribution_room` | 🔲 stub | `tools/contributions.py` |

## How they compose

```
get_holdings          get_live_prices
     |                      |
     |                      v
     |               compute_allocation ---> compute_drift ---> suggest_rebalance_trades
     |                                             ^
     |                                             |
     +---------- get_target_allocation ------------+

get_performance          — independent (portfolio_snapshots + benchmark_prices)
check_contribution_room  — independent (contributions)
```

`@mcp.tool()` registers a function but returns it unchanged — it's still a plain Python function underneath, so tools compose by calling each other directly rather than duplicating logic. `compute_allocation` calls `get_live_prices(...)` directly; `compute_drift` calls both `compute_allocation()` and `get_target_allocation()` directly. `suggest_rebalance_trades` will do the same with `compute_drift()`.

---

## `get_holdings`

**What it does:** returns the user's current holdings, rolled up into per-ticker positions (total shares, average cost per share, asset class) with the individual purchase lots behind each one. No prices or market values — just what's owned and what was paid for it.

**Params:** `ticker` (optional) — limit to one ticker.

**Use case:** "What do I own?" / "How many shares of GOOGL do I have and what did I pay?" Also the data source `compute_allocation` and `compute_drift` build on indirectly (via the `holdings` table, not by calling this tool directly — those two only need total shares, not the lot-level detail).

**Note it returns:** flags that share counts/cost basis are user-entered, not a brokerage feed — so accuracy is only as good as manual entry.

---

## `get_target_allocation`

**What it does:** returns the percentages the user *wants* their portfolio split into — split into `by_ticker` and `by_asset_class` (each target row is exactly one or the other, never both, enforced by a DB check constraint).

**Params:** `ticker` (optional) — limit to one ticker's target; asset-class targets are unaffected by this filter.

**Use case:** "What's my target allocation?" This is a goal, not current reality — `compute_allocation` is the current-reality counterpart.

**Current real data:** 3 asset-class-level targets (`us_equity` 78.57%, `intl_equity` 7.96%, `cash` 13.47%), no ticker-level targets. Seeded as a placeholder mirroring the portfolio's actual mix at the time, since the user hadn't yet formed real target opinions.

---

## `get_live_prices`

**What it does:** returns current market prices for a set of tickers, cached for ~1 minute in a shared `price_cache` table (prices aren't user-specific). Falls back to a stale cached price (flagged `stale: true`) if a fresh Finnhub fetch fails, rather than erroring out.

**Params:** `tickers` (optional list) — defaults to every ticker in the user's holdings; can also price a ticker the user doesn't own (for evaluating a hypothetical trade).

**Cash handling:** any ticker whose `securities.asset_class` is `cash` (e.g. the synthetic `CASH_USD` position representing the money-market sweep) resolves straight to `$1.00/unit` and never touches Finnhub — Finnhub has no real symbol for a cash sweep, and cash doesn't fluctuate.

**Use case:** "What's VOO trading at right now?" / "If I bought AAPL today, what would it cost?" Also the base pricing layer `compute_allocation` composes directly.

---

## `compute_allocation`

**What it does:** values every held position at today's live price (shares × price) and expresses each as a percentage of the total portfolio — both `by_ticker` and rolled up `by_asset_class`. This is what the user *actually* holds today, valued at current prices — the current-reality counterpart to `get_target_allocation`'s goal.

**Params:** none.

**Composes:** pulls holdings (ticker + shares + asset class) directly from Supabase, then calls `get_live_prices(tickers=...)` to price them.

**Fails forward:** a ticker with no price at all (Finnhub down, nothing cached) is excluded from the totals and named in the note, so percentages aren't silently wrong; a stale-but-present price is included but also named.

**Use case:** "What does my portfolio actually look like right now, by ticker and by asset class?"

---

## `compute_drift`

**What it does:** compares `compute_allocation` (actual) against `get_target_allocation` (goal), per ticker and per asset class. `drift_pct = actual_pct - target_pct` — positive means overweight, negative means underweight.

**Params:** none.

**Composes:** calls `compute_allocation()` and `get_target_allocation()` directly, matches rows up by ticker/asset class (both return the same shape on purpose so this is a plain dict lookup, not a reshape).

**Design choice:** driven from the *target* rows, not the actual ones — a target is what makes drift meaningful. Anything held with no target in that dimension is named in the note rather than compared against an invented 0% target.

**Use case:** "Am I off from what I said I wanted, and by how much?" This is the tool the "numbers" chat panel leans on most; it's also the direct input to `suggest_rebalance_trades`.

---

## `suggest_rebalance_trades` — 🔲 not yet built

**What it will do:** turn `compute_drift`'s gaps into concrete trade suggestions (sell $X of what's overweight, buy $Y of what's underweight) sized to close the drift.

**Deliberate scope:** "calculator, not advice" — it computes the math of what trades would flatten the drift, not a recommendation with market reasoning. That distinction is what keeps this tool (and the "numbers" chat panel that will use it) from crossing into actual financial advice; genuine opinion/advice was deliberately routed to the separate "advice" chat panel instead, not into this tool.

**Depends on:** `compute_drift` (done) — this is next in the build order since its only dependency is finished.

---

## `get_performance` — 🔲 not yet built

**What it will do:** chart the user's actual portfolio value over time (`portfolio_snapshots`, written daily by a GitHub Actions cron) against the S&P 500 benchmark (`benchmark_prices`, pulled daily from Stooq — Finnhub's free tier has no historical candles, so it's out of the live-quote path entirely).

**Open design question:** what window the caller can choose (last 30/90/365 days, since a given date, etc.) — noted in the stub as something to decide.

**Use case:** "How has my portfolio done vs. the market?" Independent of the allocation/drift chain — doesn't need holdings or prices, just the two history tables.

---

## `check_contribution_room` — 🔲 not yet built

**What it will do:** subtract the sum of a tax year's `contributions` from the $7,000 2026 Roth IRA limit to report remaining room (or how far over the limit the user already is).

**Open design questions** (noted in the stub): which tax year it defaults to, and whether the caller can pick a different one. `tax_year` is an explicit column on `contributions` (not derived from the date) since contributions made through mid-April count toward the prior tax year.

**Real-data note:** the user's actual 2026 contributions already sum to $7,500 — $500 over the $7,000 cap — so this tool returning a negative number isn't a bug when it's built.

**Use case:** "How much more can I contribute this year?" Independent of the allocation/drift chain — only touches `contributions`.
