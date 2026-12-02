import { describe, expect, it } from "vitest";
import type { SceneSpec, Titik } from "./api";
import { diDalam, segitigaPermukaan, tinggiDi } from "./terrain";

// Bidang naik 1 m per 10 m ke timur. Grid 3 x 3 sel tiap 10 m, pojok barat laut di (0, 20).
const t: SceneSpec["terrain"] = {
  grid_m: 10,
  x0: 0,
  y0: 20,
  lebar: 3,
  tinggi: 3,
  elevasi: [100, 101, 102, 100, 101, 102, 100, 101, 102],
};

describe("terrain", () => {
  it("bilinear relatif ke elevasi terendah", () => {
    expect(tinggiDi(t, 0, 20)).toBe(0);
    expect(tinggiDi(t, 15, 5)).toBeCloseTo(1.5);
    expect(tinggiDi(t, 99, 0)).toBe(2); // di luar grid dijepit ke tepi
  });
  it("tanpa heightmap datar", () => {
    expect(tinggiDi({ ...t, elevasi: [] }, 5, 5)).toBe(0);
  });
  it("point in polygon", () => {
    const kotak: Titik[] = [
      [0, 0],
      [10, 0],
      [10, 10],
      [0, 10],
    ];
    expect(diDalam([5, 5], kotak)).toBe(true);
    expect(diDalam([15, 5], kotak)).toBe(false);
  });
  it("hanya sel yang menyentuh polygon yang jadi segitiga", () => {
    const dalamSelKiriAtas: Titik[] = [
      [2, 18],
      [8, 18],
      [8, 12],
      [2, 12],
    ];
    const pos = segitigaPermukaan(t, dalamSelKiriAtas);
    expect(pos.length).toBe(2 * 9); // satu sel, dua segitiga
    expect(pos[2]).toBe(-20); // y utara 20 -> z -20
    // polygon yang memuat sudut bersama (10, 10) menyentuh keempat sel
    const sudut: Titik[] = [
      [8, 12],
      [12, 12],
      [12, 8],
      [8, 8],
    ];
    expect(segitigaPermukaan(t, sudut).length).toBe(4 * 2 * 9);
  });
});
