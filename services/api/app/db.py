"""Persistensi Neon Postgres (F-03, M10).

Mengikuti praktik terbaik Neon:
- DATABASE_URL_UNPOOLED (direct) dipakai untuk migrasi skema (DDL).
- DATABASE_URL (pooled via PgBouncer) dipakai untuk kueri aplikasi.
Bila DATABASE_URL kosong atau GROWCAST_NO_DB=1, backend berjalan murni di memori (untuk unit test).
"""

from __future__ import annotations

import os
from typing import Any

import psycopg

SKEMA_SQL = """
CREATE TABLE IF NOT EXISTS gc_lahan (
    id TEXT PRIMARY KEY,
    session_id TEXT,
    user_id TEXT,
    nama TEXT NOT NULL,
    data JSONB NOT NULL,
    dibuat TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS gc_skenario (
    id TEXT PRIMARY KEY,
    lahan_id TEXT NOT NULL REFERENCES gc_lahan(id) ON DELETE CASCADE,
    induk_id TEXT,
    nama TEXT NOT NULL,
    data JSONB NOT NULL,
    dibuat TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS gc_foto (
    id TEXT PRIMARY KEY,
    lahan_id TEXT NOT NULL REFERENCES gc_lahan(id) ON DELETE CASCADE,
    object_key TEXT,
    data JSONB NOT NULL,
    dibuat TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS gc_temuan (
    id TEXT PRIMARY KEY,
    foto_id TEXT NOT NULL REFERENCES gc_foto(id) ON DELETE CASCADE,
    lahan_id TEXT NOT NULL REFERENCES gc_lahan(id) ON DELETE CASCADE,
    data JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_gc_lahan_session ON gc_lahan(session_id);
CREATE INDEX IF NOT EXISTS idx_gc_lahan_user ON gc_lahan(user_id);
CREATE INDEX IF NOT EXISTS idx_gc_skenario_lahan ON gc_skenario(lahan_id);
CREATE INDEX IF NOT EXISTS idx_gc_foto_lahan ON gc_foto(lahan_id);
CREATE INDEX IF NOT EXISTS idx_gc_temuan_lahan ON gc_temuan(lahan_id);
"""


def aktif() -> bool:
    if os.environ.get("GROWCAST_NO_DB") == "1":
        return False
    return bool(os.environ.get("DATABASE_URL"))


def url_pooled() -> str:
    return os.environ["DATABASE_URL"]


def url_direct() -> str:
    return os.environ.get("DATABASE_URL_UNPOOLED") or os.environ["DATABASE_URL"]


def pastikan_skema() -> bool:
    """Jalankan migrasi skema idempoten lewat koneksi direct (unpooled)."""
    if not aktif():
        return False
    with psycopg.connect(url_direct(), autocommit=True, connect_timeout=8) as conn:
        conn.execute(SKEMA_SQL)
    return True


def cek_koneksi() -> bool:
    """Uji kueri ringan lewat koneksi pooled."""
    if not aktif():
        return False
    try:
        with psycopg.connect(url_pooled(), connect_timeout=6) as conn:
            row = conn.execute("SELECT 1").fetchone()
            return row is not None and row[0] == 1
    except Exception:
        return False


def simpan_lahan_db(
    lahan_id: str,
    nama: str,
    session_id: str | None,
    user_id: str | None,
    payload_json: str,
) -> None:
    if not aktif():
        return
    with psycopg.connect(url_pooled(), autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO gc_lahan (id, session_id, user_id, nama, data)
            VALUES (%s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                session_id = EXCLUDED.session_id,
                user_id = EXCLUDED.user_id,
                nama = EXCLUDED.nama,
                data = EXCLUDED.data
            """,
            (lahan_id, session_id, user_id, nama, payload_json),
        )


def simpan_skenario_db(
    skenario_id: str,
    lahan_id: str,
    induk_id: str | None,
    nama: str,
    payload_json: str,
) -> None:
    if not aktif():
        return
    with psycopg.connect(url_pooled(), autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO gc_skenario (id, lahan_id, induk_id, nama, data)
            VALUES (%s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                nama = EXCLUDED.nama,
                data = EXCLUDED.data
            """,
            (skenario_id, lahan_id, induk_id, nama, payload_json),
        )


def simpan_foto_db(
    foto_id: str,
    lahan_id: str,
    object_key: str | None,
    payload_json: str,
) -> None:
    if not aktif():
        return
    with psycopg.connect(url_pooled(), autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO gc_foto (id, lahan_id, object_key, data)
            VALUES (%s, %s, %s, %s::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                object_key = EXCLUDED.object_key,
                data = EXCLUDED.data
            """,
            (foto_id, lahan_id, object_key, payload_json),
        )


def simpan_temuan_db(temuan_id: str, foto_id: str, lahan_id: str, payload_json: str) -> None:
    if not aktif():
        return
    with psycopg.connect(url_pooled(), autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO gc_temuan (id, foto_id, lahan_id, data)
            VALUES (%s, %s, %s, %s::jsonb)
            ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data
            """,
            (temuan_id, foto_id, lahan_id, payload_json),
        )


def hapus_temuan_db(temuan_id: str) -> None:
    if not aktif():
        return
    with psycopg.connect(url_pooled(), autocommit=True) as conn:
        conn.execute("DELETE FROM gc_temuan WHERE id = %s", (temuan_id,))


def hapus_lahan_db(lahan_id: str) -> None:
    """Hapus lahan; skenario, foto, dan temuan ikut terhapus lewat ON DELETE CASCADE."""
    if not aktif():
        return
    with psycopg.connect(url_pooled(), autocommit=True) as conn:
        conn.execute("DELETE FROM gc_lahan WHERE id = %s", (lahan_id,))


def pindah_sesi_ke_user(session_id: str, user_id: str) -> int:
    """Pindahkan semua lahan dari sesi anonim ke akun user (FR-1002)."""
    if not aktif():
        return 0
    with psycopg.connect(url_pooled(), autocommit=True) as conn:
        cur = conn.execute(
            """
            UPDATE gc_lahan
            SET user_id = %s,
                data = jsonb_set(data, '{user_id}', to_jsonb(%s::text), true)
            WHERE session_id = %s AND (user_id IS NULL OR user_id = '')
            """,
            (user_id, user_id, session_id),
        )
        return int(cur.rowcount or 0)


def muat_semua() -> dict[str, list[dict[str, Any]]]:
    """Muat data dari Postgres ke memori saat startup agar seluruh endpoint sinkron."""
    hasil: dict[str, list[dict[str, Any]]] = {
        "lahan": [],
        "skenario": [],
        "foto": [],
        "temuan": [],
    }
    if not aktif():
        return hasil
    with psycopg.connect(url_pooled()) as conn:
        for tabel, kunci in (
            ("gc_lahan", "lahan"),
            ("gc_skenario", "skenario"),
            ("gc_foto", "foto"),
            ("gc_temuan", "temuan"),
        ):
            rows = conn.execute(f"SELECT data FROM {tabel}").fetchall()
            hasil[kunci] = [r[0] for r in rows if isinstance(r[0], dict)]
    return hasil
