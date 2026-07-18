# Portfolio Monitor — Project Plan (v1)

Living planning doc. Update this as decisions change; don't let it drift from reality.

## Working preferences (read this first)

The AI/agent design work — MCP tool design, the agent loop, prompt/response design,
the "failing forward" and response-as-instruction patterns — is being built solo by
the project owner first. Claude reviews and critiques that work rather than writing
it upfront. Everything else (scaffolding, boilerplate, deployment config, Supabase
schema, FastAPI routing, frontend components, cron setup) is fair game to build
together or get direct help on.

## What this is

An MCP server exposing portfolio tools (holdings, prices, allocation, drift,
rebalancing math, contribution tracking), wired to an agent with a chat interface,
plus a dashboard with charts. Deployed publicly so it's demoable, not just a local
script.

## Single-user vs. multi-user

**Multi-user from the start**, even though the owner is the only real user initially.

- Costs almost nothing extra at this scale (Supabase already does per-user rows via
  `user_id`; auth is a few hours with Supabase Auth).
- Turns this into "a product with signup, auth, and per-user data isolation" instead
  of "a script I run" — a materially stronger portfolio piece.
- Lets it be demoed live to anyone without exposing personal financial data — they
  sign up and add their own holdings.

Auth via Supabase Auth (email/password or magic link). Each user's holdings/targets
scoped by `user_id`. MCP tools receive `user_id` bound server-side from the
authenticated session — **not** chosen by the model from free text (prompt-injection
risk otherwise; see Open questions).

## How this differs from Fidelity

Fidelity gives you data. This gives you an agent that reasons over your data and
talks to you about it.

| Fidelity | This project |
|---|---|
| Static pie chart | Agent explains *why* you're drifted ("tech allocation grew because NVDA is up 40% this quarter") |
| You have to log in and look | Proactively pings you when a threshold crosses |
| Generic rebalancing boilerplate | Exact trades against *your own* stated target allocation |
| No memory of goals across sessions | Agent holds context ("stay under X% in any single stock") and reasons against it consistently |
| Single brokerage view | Could aggregate across accounts later (Plaid) |
| No natural-language interface | Ask in plain English, agent composes the answer from multiple tool calls |

Honest limitation: Fidelity's data is more authoritative/real-time than manual entry
in v1. The value here is the reasoning/agent layer, not better data than a
brokerage — same relationship as "a spreadsheet vs. an analyst."

## Market data

### Live prices — `get_live_prices`

**Finnhub.** 60 calls/min free tier, real-time (not delayed) US quotes. Alpha
Vantage's 25 calls/day is unworkable once chat + dashboard + cron all hit it;
Twelve Data's 8/min is tighter than Finnhub for no real benefit.

- **Caching:** cache prices for a short window (~1 min) in the shared
  `price_cache` Supabase table, so chatbot/dashboard/cron aren't all hitting
  Finnhub independently. One price-fetching code path used by all three.
- **Failure handling ("failing forward"):** `get_live_prices` should degrade
  gracefully — return the last-cached price with a `stale: true` flag rather than
  erroring the whole tool call out. The tool response tells the agent what
  happened, so it can say "prices are a few minutes stale" instead of crashing.

### Historical prices — `get_performance`

Finnhub's free tier does **not** include historical candles (that requires the
paid Market Data Basic plan, ~$49.99/mo — not worth it for this project). Decision,
made 2026-07-17:

- **Don't pay for historical data.** Free options are sufficient:
  - **Stooq** — free daily EOD CSV, no API key, no meaningful rate limit
    (`https://stooq.com/q/d/l/?s=aapl.us&i=d`). Covers US stocks/ETFs and indices
    (`^spx` for S&P 500 benchmark). No SLA, but stable enough for a nightly pull.
  - **Twelve Data** free tier (800 calls/day, 8/min) as a keyed backup/alternative —
    `time_series` endpoint has years of daily history.
  - **Alpha Vantage** (25 calls/day) is fine for historical since only a handful of
    nightly calls are needed — the tight limit only killed it for *live* quotes.
- **Approach:** the GitHub Actions cron job snapshots each user's actual portfolio
  value daily into Supabase (exact performance line, computed from real holdings ×
  real closes) and pulls the S&P 500 benchmark series from Stooq/Twelve Data once a
  day in the same job. Finnhub stays scoped to live quotes only.
- **Backfill:** since purchase dates/shares are known, the owner's own portfolio
  history prior to launch can be backfilled from Stooq historical closes for their
  specific tickers.

## FastMCP + transport

FastMCP wraps a plain Python function with a decorator and handles MCP protocol
plumbing (tool schemas, request/response format).

```python
from fastmcp import FastMCP

mcp = FastMCP("portfolio-monitor")

@mcp.tool()
def get_holdings(user_id: str) -> dict:
    """Returns current portfolio holdings for a user."""
    ...
```

The MCP server is internal, not user-facing: frontend → FastAPI backend → Claude
API (with `mcp_servers` attached) → FastMCP server's tools → back up the chain.
Users only ever see the frontend.

**Transport:** must run in **Streamable HTTP** mode
(`mcp.run(transport="streamable-http")`) since this is a deployed web app — stdio
only works for a local subprocess (e.g. Claude Desktop), not a hosted service.

## Deployment

- **Frontend:** Vercel (React/Vite dashboard + chat UI).
- **Backend:** Render, **one service** — FastMCP mounted inside the same FastAPI
  process as the API (simplest for v1, backend calls `localhost` internally). Split
  into two services later only if there's an actual reason to (e.g. wanting the MCP
  server reusable by something other than this backend).
- **Cron:** GitHub Actions (free, scheduled, calls the deployed Render endpoints
  directly — no separate hosting needed).
- **Database:** Supabase (already hosted).

## Supabase schema

Using `auth.users` for identity — no duplicate users table. Everything else
references `auth.users.id` as `user_id`. RLS enabled on every user-scoped table
(`user_id = auth.uid()`); `price_cache` is the one shared/global table (a quote is
the same for everyone, so cache it once).

```sql
create table holdings (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) not null,
  ticker text not null,
  shares numeric not null,
  cost_basis numeric not null,
  account_type text default 'roth_ira',
  purchased_at date,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table target_allocations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) not null,
  ticker text,             -- nullable: target by ticker OR asset_class, not both
  asset_class text,
  target_percent numeric not null,
  updated_at timestamptz default now(),
  constraint one_target_type check (
    (ticker is not null and asset_class is null) or
    (ticker is null and asset_class is not null)
  )
);

create table contribution_history (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) not null,
  amount numeric not null,
  contributed_at date not null,
  tax_year int not null,
  created_at timestamptz default now()
);

-- shared across ALL users, not user-scoped
create table price_cache (
  ticker text primary key,
  price numeric not null,
  fetched_at timestamptz not null,
  is_stale boolean default false
);

create table alerts_log (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) not null,
  alert_type text not null,   -- 'drift' | 'contribution_limit' | 'stale_price'
  message text not null,
  sent_at timestamptz default now()
);
```

RLS policy pattern (repeat per user-scoped table, not needed on `price_cache`):

```sql
alter table holdings enable row level security;

create policy "Users can only access their own holdings"
  on holdings for all
  using (auth.uid() = user_id);
```

Design notes:
- `target_allocations` supports either a specific ticker or a broader asset class
  via the check constraint — `compute_drift` must handle both shapes.
- `alerts_log` isn't strictly required for v1 functionality, but without it the
  cron job can't tell "did I already alert this user about this drift yesterday"
  and risks spamming — build it from the start.

## Architecture

```
┌─────────────────┐
│  Vercel frontend │  React dashboard + chat UI
└────────┬─────────┘
         │ HTTPS
┌────────▼─────────┐
│  FastAPI backend  │  Render
│  - Auth check      │
│  - Calls Claude API │
│    with MCP server   │
│    attached           │
└────────┬─────────┘
         │
┌────────▼─────────┐      ┌──────────────────┐
│  MCP server        │◄────┤ Price API         │
│  (FastMCP, Python)  │     │ Finnhub (live,     │
│  get_holdings,       │     │  ~1 min cache)     │
│  compute_drift, etc.  │     │ Stooq/Twelve Data  │
│                        │     │  (historical, cron)│
└────────┬─────────┘      └──────────────────┘
         │
┌────────▼─────────┐
│  Supabase          │  holdings, targets, price_cache,
│  (Postgres)        │  contribution_history, alerts_log
└──────────────────┘

┌──────────────────┐
│ GitHub Actions cron│  Daily: compute_drift + check_contribution_room
│ (proactive check)  │  per user, snapshot portfolio value,
│                     │  pull S&P benchmark, send alerts if triggered
└──────────────────┘
```

## What gets built (checklist)

### 1. MCP server (Python, FastMCP)
- `get_holdings(user_id)` — positions: ticker, shares, cost basis
- `get_live_prices(tickers)` — current prices (Finnhub, cached, stale-fallback)
- `get_target_allocation(user_id)` — user's stated target %s
- `compute_allocation(user_id)` — current allocation by ticker/asset class
- `compute_drift(user_id)` — current vs. target, flags what's outside threshold
- `suggest_rebalance_trades(user_id)` — exact trades to close the gap (calculator, not advice)
- `get_performance(user_id, period)` — return over time vs. S&P 500 benchmark
- `check_contribution_room(user_id)` — YTD contributions vs. $7,000 (2026) Roth limit

### 2. Backend (FastAPI)
- Supabase auth verification
- Endpoint: chat message → Claude API with MCP server attached → response
- Endpoints for dashboard chart data (holdings, allocation, performance history) —
  bypass the agent for static charts

### 3. Frontend (React + Vite, Vercel)
- Chat panel
- Dashboard: allocation donut (current vs. target), drift bar chart, performance
  line chart (vs. S&P), contribution room progress bar, holdings table
- Recharts
- Signup/login (Supabase Auth), add-holdings form

### 4. Data layer (Supabase/Postgres)
- `holdings`, `target_allocations`, `contribution_history`, `price_cache`, `alerts_log`

### 5. Proactive monitoring (GitHub Actions cron)
- Daily: `compute_drift` + `check_contribution_room` per user, portfolio value
  snapshot, S&P benchmark pull
- If threshold crossed → email/Slack webhook alert
- No LLM call needed — direct tool calls + a rules check

### 6. Docs
- `README.md` — what it is, screenshot, live link
- `JOURNEY.md` — design decisions (why rebalance suggestions are calculator-only,
  response-as-instruction patterns used, what would change next time)

## Build order

1. MCP server + Supabase schema, hardcode one user — prove tool logic works
2. FastAPI backend wired to Claude API + MCP server — chat working end-to-end,
   terminal/Postman testing only
3. Frontend dashboard (static charts first, no chat yet)
4. Wire chat UI into frontend
5. Add auth + multi-user support
6. Add GitHub Actions cron + alerting
7. (v2, optional) Swap manual entry for Plaid Investments API

## Open questions / risks to revisit

- **`user_id` binding:** tool signatures showing `user_id: str` need the backend to
  bind it from the authenticated session server-side, not let the model fill it in
  from conversation text — otherwise a user could prompt-inject their way into
  reading someone else's portfolio. Design belongs to the solo MCP-tool-design pass.
- **Stooq reliability:** no formal SLA. If it becomes flaky, fall back to Twelve
  Data or Alpha Vantage for the historical pull without changing the schema.

## Stack summary

Python + FastMCP · FastAPI · Supabase (Postgres + Auth) · React + Vite + Recharts ·
Vercel (frontend) · Render (backend) · GitHub Actions (cron) · Finnhub (live prices)
· Stooq/Twelve Data (historical prices) · Claude API (agent)
