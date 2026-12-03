from __future__ import annotations

import json
from collections.abc import Iterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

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
    store.simpan_lahan(store.LAHAN[lahan_id])
    return b


@router.post("/{lahan_id}/chat/stream")
def kirim_pesan_stream(lahan_id: str, body: chat.Masuk) -> StreamingResponse:
    if lahan_id not in store.LAHAN:
        raise HTTPException(status_code=404, detail="Lahan tidak ditemukan.")
    if body.skenario_id not in store.SKENARIO:
        raise HTTPException(status_code=422, detail="Skenario tidak ditemukan.")

    def gen() -> Iterator[str]:
        for tipe, isi in chat.giliran_stream(lahan_id, body):
            if tipe == "delta" and isinstance(isi, str):
                yield f"event: delta\ndata: {json.dumps({'teks': isi})}\n\n"
            elif tipe == "reset":
                yield "event: reset\ndata: {}\n\n"
            elif tipe == "done" and isinstance(isi, chat.Balasan):
                store.LAHAN[lahan_id].skenario_aktif = isi.skenario_id
                store.simpan_lahan(store.LAHAN[lahan_id])
                yield f"event: done\ndata: {isi.model_dump_json()}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{lahan_id}/chat", response_model=list[chat.PesanChat])
def riwayat(lahan_id: str) -> list[chat.PesanChat]:
    if lahan_id not in store.LAHAN:
        raise HTTPException(status_code=404, detail="Lahan tidak ditemukan.")
    return chat.PERCAKAPAN.get(lahan_id, chat.Percakapan()).pesan
