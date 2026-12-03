"""Layanan skenario yang dipakai bersama endpoint /aksi dan chatbot."""

from __future__ import annotations

import time

from app import aksi, store
from app.sim import pipeline


def jalankan_aksi(
    induk: store.Skenario, body: aksi.Aksi
) -> tuple[store.Skenario, list[aksi.Selisih], pipeline.EvaluasiKejadian | None, float]:
    """Buat skenario anak dari aksi. Skenario induk tidak pernah diubah.

    ValueError bila argumen aksi tidak valid untuk skenario induk.
    """
    anak_id = store.id_baru()
    inp = aksi.terapkan(induk.input, induk.hasil, body, anak_id)
    t = time.perf_counter()
    h = pipeline.jalankan(inp, store.komoditas())
    durasi = time.perf_counter() - t
    sk = store.Skenario(
        id=anak_id,
        lahan_id=induk.lahan_id,
        induk_id=induk.id,
        nama=f"Skenario {_urutan(induk.lahan_id)} ({body.tool.replace('_', ' ')})",
        input=inp,
        hasil=h,
        dibuat=store.sekarang(),
    )
    # Wajib lewat simpan_skenario supaya ikut tersimpan di database. Dulu hanya ke memori,
    # sehingga skenario hasil chat hilang setiap server di-restart (deploy).
    store.simpan_skenario(sk)
    evaluasi = None
    if isinstance(body, aksi.SuntikKejadian):
        evaluasi = pipeline.evaluasi_kejadian(induk.input, inp.kejadian[-1], store.komoditas())
    return sk, aksi.selisih(induk.hasil.ringkasan, h.ringkasan), evaluasi, durasi


def _urutan(lahan_id: str) -> int:
    return 1 + sum(1 for s in store.SKENARIO.values() if s.lahan_id == lahan_id)
