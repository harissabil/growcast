import { describe, expect, it } from "vitest";
import { luasHa, luasM2, nilaiSatuan, persen, rupiah, selisihSatuan, tanggalMinggu } from "./format";

describe("format id-ID", () => {
  it("rupiah", () => {
    expect(rupiah(24_500_000)).toBe("Rp24,5 juta");
    expect(rupiah(-3_200_000)).toBe("-Rp3,2 juta (rugi)");
    expect(rupiah(null)).toBe("tidak tersedia");
  });
  it("luas", () => {
    expect(luasM2(4865)).toBe("4.865 m²");
    expect(luasHa(4865)).toBe("0,49 ha");
  });
  it("persen", () => {
    expect(persen(0.734)).toBe("73%");
  });
  it("tanggal minggu", () => {
    expect(tanggalMinggu("2026-12-07", 1)).toBe("14 Desember 2026");
  });
  it("nilai dan selisih per satuan", () => {
    expect(nilaiSatuan(12, "minggu")).toBe("minggu ke-12");
    expect(nilaiSatuan(1.234, "rasio")).toBe("1,23");
    expect(selisihSatuan(-2_000_000, "Rp")).toBe("-Rp2 juta");
    expect(selisihSatuan(3, "minggu")).toBe("+3 minggu");
    expect(selisihSatuan(0.05, "porsi")).toBe("+5 poin persen");
    expect(selisihSatuan(0, "Rp")).toBe("tetap");
  });
});
