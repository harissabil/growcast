from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

_API_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _API_DIR.parents[1]
# Muat .env.local dari root repo (Neon Postgres + Object Storage) dan .env di services/api (GCP/Vertex AI).
load_dotenv(_REPO_ROOT / ".env.local")
load_dotenv(_API_DIR / ".env")

from app import db, storage, store  # noqa: E402
from app.routers import chat, ekspor, foto, lahan, skenario  # noqa: E402


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    if db.aktif():
        with suppress(Exception):
            store.inisialisasi_db()
    yield


app = FastAPI(title="Growcast API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("GROWCAST_CORS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(lahan.router)
app.include_router(foto.router)
app.include_router(skenario.router)
app.include_router(chat.router)
app.include_router(ekspor.router)


class PindahSesiMasuk(BaseModel):
    session_id: str
    user_id: str


@app.get("/sehat")
def sehat() -> dict[str, object]:
    return {
        "status": "ok",
        "postgres": db.cek_koneksi() if db.aktif() else False,
        "object_storage": storage.cek_bucket() if storage.aktif() else False,
    }


@app.post("/akun/pindah-sesi")
def pindah_sesi(body: PindahSesiMasuk) -> dict[str, int]:
    """Pindahkan lahan sesi anonim ke akun user setelah login (FR-1002)."""
    jumlah = 0
    for lh in store.LAHAN.values():
        if lh.session_id == body.session_id and not lh.user_id:
            lh.user_id = body.user_id
            jumlah += 1
    db_count = db.pindah_sesi_ke_user(body.session_id, body.user_id)
    return {"dipindahkan": max(jumlah, db_count)}


@app.get("/komoditas")
def daftar_komoditas() -> list[dict[str, object]]:
    return [
        {
            "id": k.id,
            "nama": k.nama,
            "kelompok": k.kelompok,
            "bisa_dipilih": k.bisa_dipilih,
            "status_data": k.status_data,
        }
        for k in store.komoditas().values()
    ]
