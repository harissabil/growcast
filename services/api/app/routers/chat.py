from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import store
from app.ai import chat

router = APIRouter(prefix="/lahan", tags=["chat"])


@router.post("/{lahan_id}/chat", response_model=chat.Balasan)
def kirim_pesan(lahan_id: str, body: chat.Masuk) -> chat.Balasan:
    if lahan_id not in store.LAHAN:
        raise HTTPException(status_code=404, detail="Lahan tidak ditemukan.")
    try:
        b = chat.giliran(lahan_id, body)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    store.LAHAN[lahan_id].skenario_aktif = b.skenario_id
    return b


@router.get("/{lahan_id}/chat", response_model=list[chat.PesanChat])
def riwayat(lahan_id: str) -> list[chat.PesanChat]:
    if lahan_id not in store.LAHAN:
        raise HTTPException(status_code=404, detail="Lahan tidak ditemukan.")
    return chat.PERCAKAPAN.get(lahan_id, chat.Percakapan()).pesan
