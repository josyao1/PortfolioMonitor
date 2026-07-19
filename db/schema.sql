-- PortfolioMonitor v1 schema
-- Run in the Supabase SQL editor (or psql against the Supabase db).
-- Design notes live in docs/PLAN.md.

-- ---------------------------------------------------------------
-- Shared reference tables
-- (readable by any authenticated user; written only by the backend
--  via the service role key, which bypasses RLS)
-- ---------------------------------------------------------------

-- Lookup table so securities and target_allocations can't drift apart
-- on spelling ("us_equity" vs "US Equity" would silently break
-- compute_drift's asset-class rollup).
create table asset_classes (
  name text primary key
);

insert into asset_classes (name) values
  ('us_equity'),
  ('intl_equity'),
  ('bond'),
  ('cash');

create table securities (
  ticker      text primary key,
  name        text not null,
  asset_class text not null references asset_classes (name)
);

-- Latest live quote per ticker (~1 min TTL). One row per ticker, not a
-- history. Staleness is computed at read time from fetched_at — no
-- stored stale flag.
create table price_cache (
  ticker     text primary key references securities (ticker),
  price      numeric not null check (price > 0),
  fetched_at timestamptz not null default now()
);

-- Daily benchmark closes (S&P 500 from Stooq via the nightly cron).
-- A history, one row per symbol per day — unlike price_cache.
create table benchmark_prices (
  symbol     text not null,
  price_date date not null,
  close      numeric not null check (close > 0),
  primary key (symbol, price_date)
);

-- ---------------------------------------------------------------
-- User-owned tables (RLS: user_id = auth.uid())
-- ---------------------------------------------------------------

-- Each row is one purchase lot, not a position. A position is
-- sum(shares) grouped by ticker; portfolio value on any past day D is
-- sum over lots with purchased_at <= D of shares * close(D).
create table holdings (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null references auth.users (id),
  ticker         text not null references securities (ticker),
  shares         numeric not null check (shares > 0),
  cost_per_share numeric not null check (cost_per_share >= 0),
  purchased_at   date not null,
  created_at     timestamptz not null default now()
);

create index holdings_user_idx on holdings (user_id);

-- A row targets EITHER a ticker OR an asset class, never both.
-- App-level invariant (not enforced here): a user's target_pct rows
-- should sum to 100.
create table target_allocations (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users (id),
  ticker      text references securities (ticker),
  asset_class text references asset_classes (name),
  target_pct  numeric not null check (target_pct > 0 and target_pct <= 100),
  created_at  timestamptz not null default now(),
  check (num_nonnulls(ticker, asset_class) = 1)
);

create unique index target_alloc_ticker_uniq
  on target_allocations (user_id, ticker) where ticker is not null;
create unique index target_alloc_class_uniq
  on target_allocations (user_id, asset_class) where asset_class is not null;

-- Roth contributions. tax_year is a column, not derived from the date:
-- contributions made through mid-April count toward the prior tax year.
create table contributions (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null references auth.users (id),
  amount         numeric not null check (amount > 0),
  contributed_at date not null,
  tax_year       int not null check (tax_year >= 2020),
  created_at     timestamptz not null default now()
);

create index contributions_user_year_idx on contributions (user_id, tax_year);

-- Daily total portfolio value, written by the cron. Backfilled
-- pre-launch rows (from Stooq closes) look identical to cron rows.
create table portfolio_snapshots (
  user_id       uuid not null references auth.users (id),
  snapshot_date date not null,
  total_value   numeric not null check (total_value >= 0),
  primary key (user_id, snapshot_date)
);

-- ---------------------------------------------------------------
-- Row level security
-- v1 note: the backend uses the service role key, which bypasses RLS
-- entirely — these policies only start mattering at step 5
-- (auth/multi-user, anon-key clients), but cost nothing to have now.
-- ---------------------------------------------------------------

alter table asset_classes       enable row level security;
alter table securities          enable row level security;
alter table price_cache         enable row level security;
alter table benchmark_prices    enable row level security;
alter table holdings            enable row level security;
alter table target_allocations  enable row level security;
alter table contributions       enable row level security;
alter table portfolio_snapshots enable row level security;

-- Shared tables: read-only for signed-in users (no insert/update/delete
-- policies — only the service role writes them).
create policy "authenticated read" on asset_classes
  for select to authenticated using (true);
create policy "authenticated read" on securities
  for select to authenticated using (true);
create policy "authenticated read" on price_cache
  for select to authenticated using (true);
create policy "authenticated read" on benchmark_prices
  for select to authenticated using (true);

-- User tables: full access to your own rows only.
create policy "own rows" on holdings
  for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "own rows" on target_allocations
  for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "own rows" on contributions
  for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "own rows" on portfolio_snapshots
  for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());

-- ---------------------------------------------------------------
-- Seed example (edit before running — commented out on purpose)
-- ---------------------------------------------------------------
-- insert into securities (ticker, name, asset_class) values
--   ('VOO',  'Vanguard S&P 500 ETF',            'us_equity'),
--   ('VXUS', 'Vanguard Total International ETF', 'intl_equity'),
--   ('BND',  'Vanguard Total Bond Market ETF',   'bond');
