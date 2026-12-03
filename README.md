# Growcast

Geospatial 3D land feasibility and crop planning simulator for idle agricultural land in West Java, Indonesia.

Landowners trace a parcel boundary on satellite imagery (or enter WGS84 coordinates), optionally upload field photos for structured Vision AI obstacle extraction, and inspect a 52-week interactive 3D planting simulation backed by a deterministic Python optimization and risk engine.

**Live instance:** https://43.133.133.39.sslip.io

## Core Design Invariants

- **Deterministic numeric engine:** LLMs never compute financial, agronomic, or spatial numbers. Every figure returned in the UI, PDF report, or chat response is produced by pure functions in `services/api/app/sim` with traceable formulas and data sources.
- **Immutable scenario branching:** Every parameter change, crop override, or shock event creates a new child scenario (`induk_id`) rather than mutating state in place.
- **Reproducible risk modeling:** Monte Carlo simulations (500 iterations) use `numpy.random.default_rng` seeded from the scenario ID.
- **Stable bed identifiers:** Planting beds use `B{row:02d}-{plot}` IDs (north-to-south, west-to-east) and preserve IDs, locks, and status across layout regenerations whenever polygon intersection exceeds 70%.

## Architecture

```text
+-----------------------------------+        HTTPS / SSE        +----------------------------------------+
| apps/web (Next.js 16 / React 19)  | <-----------------------> | services/api (FastAPI / Python 3.12)   |
| - Google Maps polygon & EXIF      |                           | - Simulation Engine (NumPy/SciPy/Shapely)|
| - Three.js / R3F on-demand 3D     |                           | - Geospatial Enrichment (Open-Meteo,   |
| - Streaming AI Copilot & Gantt    |                           |   ISRIC SoilGrids WCS, local cache)    |
+-----------------------------------+                           | - Vertex AI (Gemini chat + Vision)     |
                                                                | - fpdf2 Feasibility Report Generator   |
                                                                +-------------------+--------------------+
                                                                                    |
                                                                      +-------------+-------------+
                                                                      |                           |
                                                             Neon Postgres (psycopg3)    Neon Object Storage (S3)
```

## Simulation Pipeline

The simulation engine (`services/api/app/sim`) runs seven pure-function stages over local metric coordinates (meters east/north from parcel centroid; mapped to Three.js as `(x, -z)`):

1. **Suitability (`kesesuaian.py`):** Evaluates 25 West Java commodities using trapezoidal response curves (elevation, temperature, annual rainfall, soil pH, slope, drainage). Commodities scoring `< 0.4` are excluded unless explicitly forced.
2. **Bed Layout (`tata_letak.py`):** Scanline row generation with a 1.2 m boundary setback, confirmed Vision/manual exclusion zones cut out via Shapely, 14 m max plot length with 0.6 m gaps, and contour-aligned row orientation when slope exceeds 8%.
3. **Allocation (`optimasi.py`):** Linear programming via SciPy HiGHS (`linprog`) maximizing user priority (`laba_total`, `cepat_balik_modal`, or `risiko_rendah`) subject to area, capital, per-crop concentration caps, and locked-bed lower bounds.
4. **Scheduling (`jadwal.py`):** 52-week horizon with two staggered planting waves (1-week offset), bed capacity checks, and repeat-harvest windows.
5. **Financials (`keuangan.py`):** Weekly cashflow and bill of quantities (RAB) across three management models: self-managed (`kelola_sendiri`), profit-sharing (`bagi_hasil`), and land lease (`sewa`).
6. **Risk (`risiko.py`):** 500-run Monte Carlo sampling triangular yield variation, lognormal price volatility, and seasonal weather/pest hazard probabilities to output P10/P50/P90 profit and break-even week percentiles.
7. **Shocks & Recovery (`kejadian.py`):** Models flood, drought, pest, disease, or price-drop events on targeted beds/weeks and compares recovery options (replant, short-cycle switch, or fallow).

## Tech Stack

| Layer | Implementation |
| --- | --- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript strict, CSS Modules |
| Mapping & EXIF | Google Maps JavaScript API, custom browser EXIF parser (`apps/web/lib/exif.ts`) |
| 3D Visualization | Three.js via `@react-three/fiber` v9 & `@react-three/drei`, `frameloop="demand"`, `InstancedMesh` |
| Backend API | Python 3.12, FastAPI, Uvicorn, Pydantic v2 |
| Computation & PDF | NumPy, SciPy (HiGHS), Shapely, pyproj, rasterio, fpdf2 |
| Geospatial Data | Open-Meteo Elevation & Climate (10-year normals), ISRIC SoilGrids 250m WCS |
| AI & Vision | Google Vertex AI (`gemini-3.8-flash` SSE tool-calling chat, `gemini-3.1-flash-lite` structured JSON Vision) |
| Persistence | Neon Postgres (`psycopg` v3 pooled/unpooled), Neon Object Storage (S3 path-style SigV4) |
| Infrastructure | Ubuntu VPS, Nginx (Let's Encrypt TLS), systemd, GitHub Actions CI/CD |

## Repository Structure

```text
apps/web/                 Next.js frontend
  app/                    Routes: / (studio & wizard), /lahan/[id] (3D workspace)
  components/peta/        Satellite polygon editor, coordinate input, photo upload & 2D confirmation
  components/scene/       R3F 3D terrain, beds, growth-phase crops, Vision objects, camera presets
  components/chat/        Streaming Markdown Copilot panel & suggestion controls
  components/ringkasan/   KPI strip, Gantt schedule, cashflow chart, scenario comparison drawer
  lib/                    Typed API client, EXIF parser, local projection, terrain & placement math
services/api/             FastAPI backend
  app/sim/                7-stage deterministic simulation engine
  app/enrich/             Open-Meteo elevation/climate & SoilGrids WCS enrichment + caching
  app/ai/                 Vertex AI Gemini client, 13 simulation tools, Vision AI schema & projection
  app/routers/            REST & SSE endpoints (lahan, foto, skenario, chat, ekspor)
  app/ekspor/             6-page A4 PDF feasibility report generator
  data/                   Commodity parameters (komoditas.csv), FAO ECOCROP curves, fonts
  tests/                  Unit, property, API, and chatbot tool-routing test suite
docs/                     Product requirements (prd.md) and milestone tracker (progress.md)
fixtures/                 Offline fallback parcel and mock scene data
infra/                    Dockerfiles and secret scanner (cek_rahasia.py)
```

## Local Development

### Prerequisites

- Node.js 22+ and `pnpm` 10+
- Python 3.12+ and `uv`

### 1. Backend (`services/api`)

```bash
cd services/api
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload
```

### 2. Frontend (`apps/web`)

```bash
cp apps/web/.env.example apps/web/.env.local
pnpm --dir apps/web install
pnpm --dir apps/web dev
```

Frontend runs at `http://localhost:3000` and expects the API at `http://127.0.0.1:8000` by default.

### Key Environment Variables

| Variable | Scope | Purpose |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | Web | Backend base URL (default: `http://localhost:8000`) |
| `NEXT_PUBLIC_MAPS_KEY` | Web | HTTP-referrer-restricted Google Maps JS key (optional; falls back to manual coordinate editor) |
| `DATABASE_URL` / `DATABASE_URL_UNPOOLED` | API | Neon Postgres pooled query URL and direct DDL migration URL (optional; falls back to in-memory store) |
| `NEON_STORAGE_*` | API | S3-compatible Neon Object Storage credentials for uploaded field photos |
| `GOOGLE_CLOUD_PROJECT` / `GROWCAST_GEMINI_MODEL` | API | Vertex AI project and model IDs (uses ADC; falls back to deterministic rule parser when unset) |
| `GROWCAST_CORS` | API | Comma-separated allowed frontend origins |

Never commit `.env*` files or service account JSON keys.

## Verification & Workflow

Enable the repository pre-commit hook (runs the secret scanner plus `ruff` on staged Python files):

```bash
git config core.hooksPath .githooks
```

Run the full verification suite locally before opening a pull request:

```bash
# Secret scan
python infra/cek_rahasia.py

# Backend
cd services/api
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run pytest

# Frontend
pnpm --dir apps/web lint
pnpm --dir apps/web typecheck
pnpm --dir apps/web test
pnpm --dir apps/web build
```

`main` is protected by a branch ruleset. All changes must be submitted via pull request, pass `.github/workflows/ci.yml`, and squash-merge to `main`, which triggers `.github/workflows/deploy.yml` to build and restart the production services on the VPS.

## Documentation

- [Product Requirements Document (ID)](docs/prd.md)
- [Development Progress Tracker (ID)](docs/progress.md)
- [Engineering & Agent Guidelines (ID)](CLAUDE.md)
