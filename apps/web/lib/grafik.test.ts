import { describe, expect, it } from "vitest";
import { jalur, pisahkanLabel, skalaX, skalaY } from "./grafik";

describe("grafik", () => {
  it("skala Y selalu memuat nol", () => {
    const s = skalaY([5, 10], 0, 100);
    expect(s.min).toBe(0);
    expect(s.ke(0)).toBe(100);
    expect(s.ke(10)).toBe(0);
  });

  it("skala Y data datar tidak membagi nol", () => {
    const s = skalaY([0, 0], 0, 100);
    expect(Number.isFinite(s.ke(0))).toBe(true);
  });

  it("jalur SVG", () => {
    const x = skalaX(2, 0, 20);
    expect(jalur([0, 1, 2], x, (v) => v)).toBe("M0.0,0.0 L10.0,1.0 L20.0,2.0");
  });

  it("label yang bertumpuk dipisahkan dan urutan dipertahankan", () => {
    const y = pisahkanLabel([50, 52, 10], 20, 0, 200);
    expect(y[2]).toBe(10);
    expect(Math.abs(y[1] - y[0])).toBeGreaterThanOrEqual(20);
    expect(y[0]).toBeLessThan(y[1]);
  });

  it("label tetap di dalam batas bawah", () => {
    const y = pisahkanLabel([99, 100, 100], 20, 0, 100);
    expect(Math.max(...y)).toBeLessThanOrEqual(100);
    const urut = [...y].sort((a, b) => a - b);
    expect(urut[1] - urut[0]).toBeGreaterThanOrEqual(20);
    expect(urut[2] - urut[1]).toBeGreaterThanOrEqual(20);
  });
});
