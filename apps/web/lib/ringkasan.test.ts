import { describe, expect, it } from "vitest";
import type { Angka } from "./api";
import { labelBalikModal } from "./ringkasan";

const a = (nama: string, nilai: number | null): Angka => ({
  nama,
  nilai,
  satuan: "minggu",
  rumus: "",
  sumber: [],
  asumsi: true,
});

describe("label balik modal", () => {
  it("rentang lengkap", () => {
    const r = [a("peluang_balik_modal", 0.78), a("balik_modal_p10", 17), a("balik_modal_p90", 26)];
    expect(labelBalikModal(r, 52)).toBe("Balik modal, peluang 78% dalam 52 minggu (rentang minggu ke-17 sampai ke-26)");
  });
  it("sebagian putaran belum balik modal", () => {
    const r = [a("peluang_balik_modal", 0.6), a("balik_modal_p10", 17), a("balik_modal_p90", null)];
    expect(labelBalikModal(r, 52)).toBe(
      "Balik modal, peluang 60% dalam 52 minggu (rentang minggu ke-17 sampai lebih dari 52 minggu)",
    );
  });
  it("tidak ada yang balik modal", () => {
    const r = [a("peluang_balik_modal", 0), a("balik_modal_p10", null), a("balik_modal_p90", null)];
    expect(labelBalikModal(r, 52)).toBe("Balik modal, peluang 0% dalam 52 minggu");
  });
});
