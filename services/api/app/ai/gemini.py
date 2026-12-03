"""Adapter Gemini lewat Vertex AI (function calling).

Kredensial memakai Application Default Credentials: di Cloud Run dari service account,
di laptop dari `gcloud auth application-default login`. Tidak ada kunci API di kode
atau di repo. Aktif hanya bila GROWCAST_GEMINI_MODEL diisi.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from app.ai.model import KeluaranModel, Konten, PanggilanTool

NAMA = "gemini"
log = logging.getLogger(__name__)

_TANGGAL_KUOTA: str = ""
_HITUNG_HARIAN: int = 0


def batas_harian() -> int:
    try:
        return max(1, int(os.environ.get("GROWCAST_BATAS_GEMINI_HARIAN", "150")))
    except ValueError:
        return 150


def catat_dan_cek_kuota() -> tuple[int, int, bool]:
    """Catat 1 panggilan Vertex AI harian. Kembalikan (terpakai, batas, peringatan_80pct)."""
    global _TANGGAL_KUOTA, _HITUNG_HARIAN
    hari = datetime.now(UTC).date().isoformat()
    if hari != _TANGGAL_KUOTA:
        _TANGGAL_KUOTA = hari
        _HITUNG_HARIAN = 0
    batas = batas_harian()
    if batas <= _HITUNG_HARIAN:
        log.warning(
            "ALARM KUOTA GEMINI: Batas harian %s/%s tercapai. Beralih ke mode lokal.",
            _HITUNG_HARIAN,
            batas,
        )
        raise RuntimeError(f"Batas harian Vertex AI ({batas} panggilan/hari) telah tercapai.")
    _HITUNG_HARIAN += 1
    peringatan = int(batas * 0.8) <= _HITUNG_HARIAN
    if peringatan:
        log.warning(
            "PERINGATAN KUOTA GEMINI: Pemakaian harian sudah %s/%s (>= 80%%).",
            _HITUNG_HARIAN,
            batas,
        )
    return _HITUNG_HARIAN, batas, peringatan


def dikonfigurasi() -> bool:
    return bool(os.environ.get("GROWCAST_GEMINI_MODEL")) and bool(
        os.environ.get("GOOGLE_CLOUD_PROJECT")
    )


class ModelGemini:
    nama = NAMA

    def __init__(self) -> None:
        from google import genai

        self.model = os.environ["GROWCAST_GEMINI_MODEL"]
        self.klien = genai.Client(
            vertexai=True,
            project=os.environ["GOOGLE_CLOUD_PROJECT"],
            location=os.environ.get("GOOGLE_CLOUD_LOCATION", "global"),
        )

    def _siapkan(
        self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]
    ) -> tuple[list[Any], Any]:
        from google.genai import types

        isi: list[types.Content] = []
        for k in konten:
            if k.peran == "user":
                isi.append(
                    types.Content(role="user", parts=[types.Part.from_text(text=k.teks or "")])
                )
            elif k.peran == "model":
                if k.mentah is not None:
                    isi.append(k.mentah)
                else:
                    bagian = [types.Part.from_text(text=k.teks)] if k.teks else []
                    bagian += [
                        types.Part.from_function_call(name=p.nama, args=p.args) for p in k.panggilan
                    ]
                    isi.append(types.Content(role="model", parts=bagian))
            else:
                isi.append(
                    types.Content(
                        role="tool",
                        parts=[
                            types.Part.from_function_response(
                                name=k.nama_tool or "", response={"hasil": k.data, "teks": k.teks}
                            )
                        ],
                    )
                )
        cfg = types.GenerateContentConfig(
            system_instruction=sistem,
            temperature=0.1,
            tools=[
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=t["name"],
                            description=t["description"],
                            parameters_json_schema=t["parameters"],
                        )
                        for t in tools
                    ]
                )
            ],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        return isi, cfg

    def giliran(
        self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]
    ) -> KeluaranModel:
        isi, cfg = self._siapkan(sistem, konten, tools)
        catat_dan_cek_kuota()
        r = self.klien.models.generate_content(model=self.model, contents=isi, config=cfg)
        kandidat = r.candidates[0].content if r.candidates else None
        panggilan = [
            PanggilanTool(nama=fc.name or "", args=dict(fc.args or {}))
            for fc in (r.function_calls or [])
        ]
        teks = None
        if kandidat and kandidat.parts:
            teks = "".join(p.text for p in kandidat.parts if p.text and not p.thought) or None
        return KeluaranModel(teks=teks, panggilan=panggilan, mentah=kandidat)

    def giliran_stream(
        self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]
    ) -> Iterator[tuple[str, Any]]:
        """Stream token teks dari Gemini Vertex AI; yield ('delta', str) lalu ('done', KeluaranModel)."""
        from google.genai import types

        isi, cfg = self._siapkan(sistem, konten, tools)
        catat_dan_cek_kuota()
        potongan_teks: list[str] = []
        semua_part: list[Any] = []
        panggilan: list[PanggilanTool] = []
        for chunk in self.klien.models.generate_content_stream(
            model=self.model, contents=isi, config=cfg
        ):
            kandidat = chunk.candidates[0].content if chunk.candidates else None
            if kandidat and kandidat.parts:
                for p in kandidat.parts:
                    semua_part.append(p)
                    if p.text and not p.thought:
                        potongan_teks.append(p.text)
                        yield ("delta", p.text)
            for fc in chunk.function_calls or []:
                panggilan.append(PanggilanTool(nama=fc.name or "", args=dict(fc.args or {})))
        mentah = types.Content(role="model", parts=semua_part) if semua_part else None
        teks = "".join(potongan_teks) or None
        yield ("done", KeluaranModel(teks=teks, panggilan=panggilan, mentah=mentah))
