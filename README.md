# Growcast

3D land feasibility and crop planning simulator for idle agricultural land in West Java.

## Problem

Owners of idle land rarely know whether it is worth farming. A feasibility study means a consultant, spreadsheets, and a single profit number that hides crop suitability, planting schedules, and price or weather risk.

## Solution

Draw the parcel on a satellite map and optionally add field photos. Growcast enriches it with terrain, climate, and soil data, then simulates a 52-week planting plan in 3D: which crops fit, where the beds go, what it costs, and how likely it is to pay back. A chat copilot changes the plan ("put chili on rows 3 to 5", "flood in week 6") and shows the difference.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/architecture.png">
  <img alt="Growcast architecture" src="docs/architecture.png">
</picture>

## How it works

- **Enrichment:** Open-Meteo elevation and 10-year climate normals, SoilGrids pH and texture, all cached per parcel.
- **Simulation:** trapezoid suitability curves per crop, scanline bed layout around exclusion zones, `scipy.optimize.linprog` (HiGHS) allocation under area and capital limits, then weekly cash flow for three management models.
- **Risk:** 500-run Monte Carlo over yield, price volatility, and weather events. Output is P10/P50/P90 profit and payback week, seeded from the scenario ID so results repeat.
- **Photos:** Gemini Vision returns schema-validated JSON (trees, buildings, standing water). Findings are projected from EXIF GPS and heading into local coordinates and only become exclusion zones after the user confirms them.
- **Copilot:** Gemini calls 13 tools that wrap the simulation API. It never computes numbers; every figure traces back to Python code. Each change creates a child scenario, so nothing is overwritten.

## Quick start

Requires Node.js 22+, `pnpm`, Python 3.12+, and `uv`.

```bash
# API  (http://127.0.0.1:8000)
cd services/api && uv sync && uv run uvicorn app.main:app --reload

# Web  (http://localhost:3000)
pnpm --dir apps/web install && pnpm --dir apps/web dev
```

Without cloud credentials the API uses an in-memory store and a rule-based chat parser. See the `.env.example` files for optional settings (Google Maps key, Neon, Vertex AI).

## Checks

```bash
python infra/cek_rahasia.py                                              # secret scan
cd services/api && uv run ruff check . && uv run mypy app && uv run pytest
pnpm --dir apps/web lint && pnpm --dir apps/web typecheck && pnpm --dir apps/web test
```

`main` is protected: open a pull request, let CI pass, and squash-merge. Merging deploys automatically.

## Docs

- [Product requirements](docs/prd.md) (Indonesian)
- [Progress tracker](docs/progress.md) (Indonesian)
- [Contributor and agent guide](CLAUDE.md) (Indonesian)
