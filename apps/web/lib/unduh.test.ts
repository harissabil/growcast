import { describe, expect, it } from "vitest";
import { gambarSeragam, namaBerkas } from "./unduh";

describe("nama berkas laporan", () => {
  it("sama dengan backend", () => {
    expect(namaBerkas("Lahan Pak Ujang")).toBe("growcast-lahan-pak-ujang.pdf");
    expect(namaBerkas("  ")).toBe("growcast-lahan.pdf");
  });
});

describe("deteksi tangkapan kosong", () => {
  const isi = (n: number, f: (i: number) => [number, number, number, number]) => {
    const a = new Uint8ClampedArray(n * 4);
    for (let i = 0; i < n; i++) a.set(f(i), i * 4);
    return a;
  };
  it("transparan atau satu warna dianggap kosong", () => {
    expect(gambarSeragam(isi(100, () => [0, 0, 0, 0]))).toBe(true);
    expect(gambarSeragam(isi(100, () => [255, 255, 255, 255]))).toBe(true);
    expect(gambarSeragam(new Uint8ClampedArray(0))).toBe(true);
  });
  it("scene berisi dianggap tidak kosong", () => {
    expect(gambarSeragam(isi(100, (i) => (i < 50 ? [226, 237, 223, 255] : [92, 64, 40, 255])))).toBe(false);
  });
});
