"""Adapter Gemini lewat Vertex AI (function calling).

Kredensial memakai Application Default Credentials: di Cloud Run dari service account,
di laptop dari `gcloud auth application-default login`. Tidak ada kunci API di kode
atau di repo. Aktif hanya bila GROWCAST_GEMINI_MODEL diisi.
"""

from __future__ import annotations

import os
from typing import Any

from app.ai.model import KeluaranModel, Konten, PanggilanTool

NAMA = "gemini"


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

    def giliran(
        self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]
    ) -> KeluaranModel:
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
