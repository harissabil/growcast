import { describe, expect, it } from "vitest";
import { bacaExifDariBuffer } from "./exif";

describe("bacaExifDariBuffer", () => {
  it("mengembalikan kosong untuk berkas bukan JPEG", () => {
    const buf = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]).buffer;
    expect(bacaExifDariBuffer(buf)).toEqual({ lat: null, lon: null, arah: null, diambil: null });
  });

  it("mengembalikan kosong untuk JPEG tanpa APP1 EXIF", () => {
    const buf = new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 0x00, 0x04, 0x00, 0x00, 0xff, 0xd9]).buffer;
    expect(bacaExifDariBuffer(buf)).toEqual({ lat: null, lon: null, arah: null, diambil: null });
  });
});
