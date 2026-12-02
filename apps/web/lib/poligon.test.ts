import { describe, expect, it } from "vitest";
import { type LonLat, luasM2, salingMemotong, uraiKoordinat, validasi } from "./poligon";

// Lahan contoh yang sama dengan tests/fixtures/lahan_contoh.geojson di backend (luas 6.061,58 m²).
const CONTOH: LonLat[] = [
  [107.0, -6.76],
  [107.00072, -6.76004],
  [107.00068, -6.76066],
  [107.0003, -6.76078],
  [106.99996, -6.7606],
];

describe("poligon lahan", () => {
  it("luas cocok dengan backend dalam 0,1%", () => {
    expect(luasM2(CONTOH)).toBeGreaterThan(6061.58 * 0.999);
    expect(luasM2(CONTOH)).toBeLessThan(6061.58 * 1.001);
  });
  it("bentuk dasi kupu-kupu terdeteksi memotong", () => {
    const kupu: LonLat[] = [
      [107, -6.76],
      [107.001, -6.761],
      [107.001, -6.76],
      [107, -6.761],
    ];
    expect(salingMemotong(kupu)).toBe(true);
    expect(validasi(kupu)).toBe("Garis batas lahan saling memotong.");
    expect(salingMemotong(CONTOH)).toBe(false);
  });
  it("validasi jumlah titik dan luas", () => {
    expect(validasi(CONTOH.slice(0, 2))).toBe("Batas lahan butuh minimal 3 titik.");
    expect(validasi(CONTOH)).toBeNull();
    const kecil: LonLat[] = [
      [107, -6.76],
      [107.00005, -6.76],
      [107.00005, -6.76005],
    ];
    expect(validasi(kecil)).toBe("Luas lahan kurang dari 100 m².");
    const besar: LonLat[] = [
      [107, -6.76],
      [107.003, -6.76],
      [107.003, -6.763],
      [107, -6.763],
    ];
    expect(validasi(besar)).toBe("Luas lahan lebih dari 5 ha.");
  });
  it("koordinat manual lat, lon per baris", () => {
    const { titik, salah } = uraiKoordinat("-6.76, 107.0\n-6.76004 107.00072\n\nbukan angka\n-6.76066;107.00068");
    expect(titik).toEqual([
      [107.0, -6.76],
      [107.00072, -6.76004],
      [107.00068, -6.76066],
    ]);
    expect(salah).toEqual([4]);
  });
});
