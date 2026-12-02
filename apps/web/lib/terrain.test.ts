import { describe, expect, it } from "vitest";
import type { SceneSpec, Titik } from "./api";
import { diDalam, tinggiDi } from "./terrain";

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
});

describe("permukaan lahan terpotong", () => {
  const luasSegitiga = (p: Float32Array) => {
    let s = 0;
    for (let i = 0; i < p.length; i += 9) {
      // proyeksi ke bidang x, -z (y lokal)
      const [ax, ay, bx, by, cx, cy] = [p[i], -p[i + 2], p[i + 3], -p[i + 5], p[i + 6], -p[i + 8]];
      s += Math.abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2;
    }
    return s;
  };
  it("luas permukaan sama dengan luas polygon, tidak melewati batas", async () => {
    const { permukaanLahan } = await import("./terrain");
    const segi: Titik[] = [
      [3, 17],
      [17, 15],
      [14, 3],
      [5, 6],
    ];
    const p = permukaanLahan(t, segi);
    // luas polygon (shoelace)
    let luas = 0;
    for (let i = 0; i < segi.length; i++) {
      const [x1, y1] = segi[i];
      const [x2, y2] = segi[(i + 1) % segi.length];
      luas += x1 * y2 - x2 * y1;
    }
    expect(luasSegitiga(p)).toBeCloseTo(Math.abs(luas) / 2, 3);
    for (let i = 0; i < p.length; i += 3) {
      expect(p[i]).toBeGreaterThanOrEqual(3 - 1e-6);
      expect(p[i]).toBeLessThanOrEqual(17 + 1e-6);
    }
  });
  it("tinggi mengikuti bidang heightmap", async () => {
    const { permukaanLahan } = await import("./terrain");
    const p = permukaanLahan(t, [
      [2, 18],
      [18, 18],
      [18, 2],
      [2, 2],
    ]);
    for (let i = 0; i < p.length; i += 3) expect(p[i + 1]).toBeCloseTo(p[i] / 10, 5); // naik 1 m per 10 m
  });
});
