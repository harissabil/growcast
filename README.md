# Growcast

3D land feasibility and crop planning simulator for idle agricultural land in West Java.

Draw a parcel on satellite imagery, optionally add field photos, and get a 52-week 3D planting simulation with crop allocation, cash flow, and risk estimates. An AI copilot edits scenarios through tool calls into the simulation engine.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/architecture.png">
  <img alt="Growcast architecture" src="docs/architecture.png">
</picture>

## Design notes

- **The LLM never computes numbers.** Gemini picks tools and explains results; every figure comes from deterministic Python in `services/api/app/sim`.
- **Scenarios are immutable.** Each change creates a child scenario instead of mutating state.
- **Reproducible risk.** Monte Carlo runs are seeded from the scenario ID.

## Quick start

Requires Node.js 22+, `pnpm`, Python 3.12+, and `uv`.

```bash
# API  (http://127.0.0.1:8000)
cd services/api && uv sync && uv run uvicorn app.main:app --reload

# Web  (http://localhost:3000)
pnpm --dir apps/web install && pnpm --dir apps/web dev
```

Without cloud credentials the API uses an in-memory store and a rule-based chat parser. See `.env.example` files for optional settings (Google Maps key, Neon, Vertex AI).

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
