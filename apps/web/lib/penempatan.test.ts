import { describe, expect, it } from "vitest";
import type { BedenganScene } from "./api";
import { slotTanaman } from "./penempatan";

const bed = (kode: string, x0: number, x1: number, y: number, sudut = 0): BedenganScene => ({
  kode,
  template: "bedengan_mulsa",
  x0,
  x1,
  y,
  lebar: 1,
  sudut_deg: sudut,
  dikunci: false,
});

describe("slot tanaman", () => {
  it("tanaman berada di dalam bedengan", () => {
    const b = [bed("B01-1", 0, 10, 5)];
    const s = slotTanaman(b, [[0, "kubis"]], () => ({ baris: 2, jarak: 0.5 }), 10_000).get("kubis");
    expect(s).toBeDefined();
    const n = s!.bed.length;
    expect(n).toBeGreaterThan(30);
    for (let i = 0; i < n; i++) {
      const x = s!.xy[i * 2];
      const y = s!.xy[i * 2 + 1];
      expect(x).toBeGreaterThanOrEqual(0);
      expect(x).toBeLessThanOrEqual(10);
      expect(Math.abs(y - 5)).toBeLessThanOrEqual(0.5);
      expect(s!.sepanjang[i]).toBeGreaterThan(0);
      expect(s!.sepanjang[i]).toBeLessThan(1);
      expect(Math.abs(s!.melintang[i])).toBeLessThanOrEqual(0.4 + 1e-6);
    }
  });

  it("bedengan berputar ikut diputar", () => {
    const b = [bed("B01-1", 0, 10, 0, 90)];
    const s = slotTanaman(b, [[0, "a"]], () => ({ baris: 1, jarak: 1 }), 10_000).get("a")!;
    // Sudut 90 derajat: sumbu panjang bedengan menghadap utara.
    expect(Math.abs(s.xy[0])).toBeLessThan(1e-4);
    expect(s.xy[1]).toBeGreaterThan(0);
  });

  it("jumlah dibatasi untuk lahan besar", () => {
    const b = Array.from({ length: 400 }, (_, i) => bed(`B${i}-1`, 0, 14, i * 1.6));
    const pas = b.map((_, i) => [i, "roset"] as [number, string]);
    const s = slotTanaman(b, pas, () => ({ baris: 4, jarak: 0.25 }), 20_000).get("roset")!;
    expect(s.bed.length).toBeLessThanOrEqual(20_000 * 1.1);
    expect(s.bed.length).toBeGreaterThan(10_000);
  });

  it("bedengan terlalu pendek dilewati, hasil deterministik", () => {
    const b = [bed("B01-1", 0, 0.2, 0), bed("B01-2", 1, 5, 0)];
    const a = slotTanaman(b, [[0, "a"], [1, "a"]], () => ({ baris: 2, jarak: 0.5 }), 1000).get("a")!;
    const c = slotTanaman(b, [[0, "a"], [1, "a"]], () => ({ baris: 2, jarak: 0.5 }), 1000).get("a")!;
    expect([...a.bed].every((i) => i === 1)).toBe(true);
    expect([...a.putar]).toEqual([...c.putar]);
  });
});
