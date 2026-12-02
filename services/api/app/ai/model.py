"""Antarmuka model chat yang dipakai orkestrator (Gemini atau aturan)."""

from __future__ import annotations

from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field


class PanggilanTool(BaseModel):
    nama: str
    args: dict[str, Any] = Field(default_factory=dict)


class Konten(BaseModel):
    """Satu entri percakapan yang dikirim ke model."""

    peran: Literal["user", "model", "tool"]
    teks: str | None = None
    panggilan: list[PanggilanTool] = Field(default_factory=list)  # untuk peran model
    nama_tool: str | None = None  # untuk peran tool
    data: dict[str, Any] | None = None  # hasil tool
    minggu: int | None = None  # minggu yang dilihat saat user mengirim pesan
    mentah: Any = Field(
        default=None, exclude=True
    )  # konten asli dari model (mis. tanda pikiran Gemini)


class KeluaranModel(BaseModel):
    teks: str | None = None
    panggilan: list[PanggilanTool] = Field(default_factory=list)
    mentah: Any = Field(default=None, exclude=True)


class ModelChat(Protocol):
    nama: str

    def giliran(
        self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]
    ) -> KeluaranModel: ...
