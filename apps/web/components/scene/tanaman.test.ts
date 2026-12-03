import { describe, expect, it } from "vitest";
import { AMBANG_FASE, KOMODITAS_TANAMAN, empatFase, faseDari } from "./tanaman";

// 25 komoditas MVP (urutan sama dengan tabel komoditas).
const KOMODITAS = [
  "pakcoy", "sawi", "selada_keriting", "bayam", "kangkung", "bawang_daun", "kubis", "kembang_kol",
  "cabai_merah_keriting", "cabai_rawit", "tomat", "terung", "mentimun", "buncis", "kacang_panjang",
  "bawang_merah", "bawang_putih", "kentang", "wortel", "jahe", "padi_sawah", "jagung", "kedelai",
  "semangka", "melon",
];

/** Batas segitiga per tanaman supaya puluhan ribu instance tetap ringan. */
const MAKS_SEGITIGA = 1400;

describe("geometri tanaman", () => {
  it("setiap komoditas punya bentuk sendiri", () => {
    expect([...KOMODITAS_TANAMAN].sort()).toEqual([...KOMODITAS].sort());
  });

  it.each(KOMODITAS)("%s: empat fase valid dan dalam anggaran segitiga", (k) => {
    const fase = empatFase(k);
    expect(fase).toHaveLength(4);
    let tinggiSebelum = 0;
    fase.forEach((buat, i) => {
      const g = buat();
      const pos = g.attributes.position;
      expect(pos.count % 3).toBe(0);
      expect(pos.count / 3).toBeLessThanOrEqual(MAKS_SEGITIGA);
      expect(g.attributes.color.count).toBe(pos.count);
      for (let j = 0; j < pos.array.length; j++) expect(Number.isFinite(pos.array[j])).toBe(true);
      g.computeBoundingBox();
      const tinggi = g.boundingBox!.max.y;
      // bibit lebih pendek daripada tanaman dewasa
      if (i === 2) expect(tinggi).toBeGreaterThan(tinggiSebelum);
      if (i === 0) tinggiSebelum = tinggi;
    });
  });
});

describe("fase dari pertumbuhan", () => {
  it("memetakan pertumbuhan ke fase sesuai ambang", () => {
    expect(faseDari(0).fase).toBe(0);
    expect(faseDari(AMBANG_FASE[0] - 0.01).fase).toBe(0);
    expect(faseDari(AMBANG_FASE[0]).fase).toBe(1);
    expect(faseDari(AMBANG_FASE[1]).fase).toBe(2);
    expect(faseDari(AMBANG_FASE[2]).fase).toBe(3);
    expect(faseDari(1).fase).toBe(3);
  });

  it("skala dalam fase naik dari 0,75 ke 1", () => {
    expect(faseDari(0).skala).toBeCloseTo(0.75);
    expect(faseDari(1).skala).toBeCloseTo(1, 2);
    expect(faseDari(0.4).skala).toBeGreaterThan(faseDari(0.25).skala);
  });
});
