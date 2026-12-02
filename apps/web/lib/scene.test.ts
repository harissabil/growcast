import { describe, expect, it } from "vitest";
import type { SceneSpec } from "./api";
import { indeksPenanaman, keadaan, keThree, SKALA_AWAL } from "./scene";

const spec = {
  penanaman: [
    { kode: "B01-1", komoditas: "daun_a", tanam: 2, panen: 7, panen_akhir: 7, selesai: 7, rusak_pct: 0 },
  ],
  status: [{ kode: "B01-1", status: "bera", dari: 10, sampai: 12 }],
} as unknown as SceneSpec;

describe("keadaan bedengan", () => {
  const idx = indeksPenanaman(spec);
  it("kosong sebelum tanam", () => {
    expect(keadaan(spec, idx, "B01-1", 1).pertumbuhan).toBeNull();
  });
  it("15% saat tanam, 100% saat panen", () => {
    expect(keadaan(spec, idx, "B01-1", 2).pertumbuhan).toBeCloseTo(SKALA_AWAL);
    expect(keadaan(spec, idx, "B01-1", 7).pertumbuhan).toBe(1);
  });
  it("hilang setelah panen", () => {
    expect(keadaan(spec, idx, "B01-1", 8).komoditas).toBeNull();
  });
  it("status per rentang minggu", () => {
    expect(keadaan(spec, idx, "B01-1", 11).status).toBe("bera");
  });
  it("y ke -z", () => {
    expect(keThree(3, 4)).toEqual([3, -4]);
  });
});
