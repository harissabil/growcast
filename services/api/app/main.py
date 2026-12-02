from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import store
from app.routers import chat, ekspor, lahan, skenario

app = FastAPI(title="Growcast API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("GROWCAST_CORS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(lahan.router)
app.include_router(skenario.router)
app.include_router(chat.router)
app.include_router(ekspor.router)


@app.get("/sehat")
def sehat() -> dict[str, str]:
    return {"status": "ok"}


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
