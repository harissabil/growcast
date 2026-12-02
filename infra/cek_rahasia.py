"""Cek rahasia sebelum commit dan di CI. Repo ini publik.

Memindai semua berkas yang akan masuk git (terlacak + belum terlacak yang tidak
di-ignore) untuk pola kunci, token, kredensial, dan nama berkas terlarang.
Yang dicetak hanya nama berkas, nomor baris, dan jenis temuan, bukan isinya.

Jalankan: python infra/cek_rahasia.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

POLA = {
    "kunci Google API": r"AIza[0-9A-Za-z_\-]{35}",
    "kunci privat": r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    "service account Google": r"\"private_key(?:_id)?\"\s*:",
    "token OAuth Google": r"ya29\.[0-9A-Za-z_\-]{20,}",
    "client secret OAuth": r"GOCSPX-[0-9A-Za-z_\-]{20,}",
    "kunci AWS": r"AKIA[0-9A-Z]{16}",
    "token GitHub": r"gh[pousr]_[0-9A-Za-z]{36,}",
    "token Slack": r"xox[abprs]-[0-9A-Za-z\-]{10,}",
    "kunci Anthropic atau OpenAI": r"sk-(?:ant-)?[0-9A-Za-z_\-]{32,}",
    "URL database dengan sandi": r"(?:postgres(?:ql)?|mysql)://[^\s:/@]+:[^\s@/]+@",
    "isian rahasia": r"(?i)(?:password|passwd|secret|api[_-]?key|token)\s*[=:]\s*[\"'][^\"'\s]{8,}[\"']",
}
BERKAS_TERLARANG = re.compile(
    r"(?:^|/)(?:\.env(?:\..+)?|.*\.pem|.*\.p12|.*\.key|credentials.*\.json|"
    r".*service[-_]?account.*\.json|application_default_credentials\.json|.*-sa\.json)$"
)
DIIZINKAN = {".env.example"}
LEWATI = re.compile(r"(?:^|/)(?:pnpm-lock\.yaml|uv\.lock)$|\.(?:png|jpg|jpeg|ico|woff2?)$")


def berkas_repo() -> list[str]:
    hasil = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )  # fmt: skip
    return [b for b in hasil.stdout.splitlines() if b]


def periksa(daftar: list[str]) -> list[str]:
    temuan = []
    pola = {nama: re.compile(p) for nama, p in POLA.items()}
    for b in daftar:
        nama = b.rsplit("/", 1)[-1]
        if BERKAS_TERLARANG.search(b) and nama not in DIIZINKAN:
            temuan.append(f"{b}: nama berkas terlarang")
            continue
        if LEWATI.search(b) or nama == "cek_rahasia.py":
            continue
        try:
            teks = (ROOT / b).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        for i, baris in enumerate(teks.splitlines(), 1):
            for jenis, p in pola.items():
                if p.search(baris):
                    temuan.append(f"{b}:{i}: kemungkinan {jenis}")
    return temuan


def main() -> int:
    temuan = periksa(berkas_repo())
    if temuan:
        print("Rahasia terdeteksi. Hapus sebelum commit:", file=sys.stderr)
        for t in temuan:
            print(f"  {t}", file=sys.stderr)
        return 1
    print("Tidak ada rahasia terdeteksi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
