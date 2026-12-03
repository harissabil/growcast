# Growcast

Simulasi studi kelayakan dan rencana tanam 3D untuk pemilik lahan tidur di Jawa Barat.

Pemilik lahan menandai batas lahan di peta satelit (atau mengisi koordinat per titik), menambahkan foto lapangan untuk analisis Vision AI, lalu melihat lahan dalam simulasi 3D interaktif lengkap dengan asisten AI streaming untuk menguji skenario modal, komoditas, dan kejadian (banjir, hama, perubahan harga).

## Struktur Proyek

```text
apps/web/           Frontend Next.js 16 (App Router, React 19, Three.js / R3F)
services/api/       Backend FastAPI (mesin simulasi Python, Vertex AI, Neon Postgres & Storage)
docs/               Dokumentasi produk (prd.md, progress.md)
fixtures/           Lahan contoh dan data cadangan demo offline
infra/              Dockerfile Cloud Run dan pemindai rahasia (cek_rahasia.py)
neon.ts             Konfigurasi layanan Neon (Postgres + Object Storage)
```

## Stack Utama

- **Frontend:** Next.js 16, React 19, TypeScript strict, React Three Fiber, Google Maps JS API
- **Backend & Simulasi:** Python 3.12, FastAPI, NumPy, SciPy (HiGHS LP), Shapely, pyproj, fpdf2
- **AI:** Vertex AI (`gemini-3.8-flash` streaming untuk chat function calling, `gemini-3.1-flash-lite` untuk Vision) — semua angka tetap dihitung deterministik di mesin simulasi Python
- **Data & Penyimpanan:** Neon Postgres (`psycopg` v3), Neon Object Storage (S3 path-style), Open-Meteo (elevasi & iklim), ISRIC SoilGrids WCS (tanah 0–30 cm)

## Menjalankan Secara Lokal

### 1. Backend (`services/api`)

```bash
cd services/api
uv sync
uv run uvicorn app.main:app --reload
```

### 2. Frontend (`apps/web`)

```bash
pnpm --dir apps/web install
pnpm --dir apps/web dev
```

Buka `http://localhost:3000` (API berjalan di `http://127.0.0.1:8000`).

## Pengujian & Pemeriksaan

```bash
# Backend
cd services/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest

# Frontend
pnpm --dir apps/web lint && pnpm --dir apps/web typecheck && pnpm --dir apps/web test && pnpm --dir apps/web build

# Keamanan repo publik
python infra/cek_rahasia.py
```

## Dokumentasi

- [PRD Growcast](docs/prd.md)
- [Pelacak Progres](docs/progress.md)
- [Panduan Coding Agent](CLAUDE.md)
