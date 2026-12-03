"""Penyimpanan objek S3-kompatibel menggunakan Neon Object Storage.

Menggunakan path-style addressing dan SigV4 sesuai spesifikasi Neon Object Storage.
Variabel lingkungan yang dibaca:
- AWS_ACCESS_KEY_ID
- AWS_SECRET_ACCESS_KEY
- AWS_ENDPOINT_URL_S3
- AWS_REGION
Bucket default: uploads (dideklarasikan di neon.ts).
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

BUCKET_DEFAULT = "uploads"


def aktif() -> bool:
    if os.environ.get("GROWCAST_NO_STORAGE") == "1":
        return False
    return bool(
        os.environ.get("AWS_ENDPOINT_URL_S3")
        and os.environ.get("AWS_ACCESS_KEY_ID")
        and os.environ.get("AWS_SECRET_ACCESS_KEY")
    )


def nama_bucket() -> str:
    return os.environ.get("NEON_STORAGE_BUCKET", BUCKET_DEFAULT)


@lru_cache(maxsize=1)
def _klien() -> Any:
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=os.environ["AWS_ENDPOINT_URL_S3"],
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        config=Config(s3={"addressing_style": "path"}, signature_version="s3v4"),
    )


def simpan_objek(kunci: str, data: bytes, content_type: str) -> bool:
    if not aktif():
        return False
    _klien().put_object(
        Bucket=nama_bucket(),
        Key=kunci,
        Body=data,
        ContentType=content_type,
    )
    return True


def ambil_objek(kunci: str) -> bytes | None:
    if not aktif():
        return None
    try:
        res = _klien().get_object(Bucket=nama_bucket(), Key=kunci)
        body: bytes = res["Body"].read()
        return body
    except Exception:
        return None


def hapus_objek(kunci: str) -> bool:
    if not aktif():
        return False
    try:
        _klien().delete_object(Bucket=nama_bucket(), Key=kunci)
        return True
    except Exception:
        return False


def cek_bucket() -> bool:
    if not aktif():
        return False
    try:
        _klien().head_bucket(Bucket=nama_bucket())
        return True
    except Exception:
        return False
