# Portfolio Monitor

An agentic Roth IRA / portfolio monitor: an MCP server of portfolio tools (holdings,
prices, allocation, drift, rebalancing math, contribution tracking) wired to a
Claude-powered chat agent, plus a dashboard with charts. Multi-user, deployed
publicly.

See [`docs/PLAN.md`](docs/PLAN.md) for the full project plan, architecture, and
build order, [`docs/GLOSSARY.md`](docs/GLOSSARY.md) for plain-language definitions
of the finance/investing terms used throughout, [`docs/MCP_TOOLS.md`](docs/MCP_TOOLS.md)
for what each of the 8 MCP tools does and how they compose, and `JOURNEY.md`
(coming later) for design-decision writeups.

## Structure

```
frontend/   React + Vite + TypeScript + Recharts dashboard & chat UI (Vercel)
backend/    FastAPI + FastMCP server (Render)
docs/       Planning docs
```

## Status

Barebones scaffolding only — no Supabase, API keys, or MCP tools wired up yet.

## Local development

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Backend

```bash
cd backend
python3.10 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
