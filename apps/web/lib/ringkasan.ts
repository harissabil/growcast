// Teks strip ringkasan dari daftar Angka backend. Fungsi murni.

import type { Angka } from "./api";
import { persen } from "./format";

export function nilai(daftar: Angka[], nama: string): number | null {
  return daftar.find((a) => a.nama === nama)?.nilai ?? null;
}

/** Label balik modal: peluang dalam horizon dan rentang P10 sampai P90 dari Monte Carlo. */
export function labelBalikModal(ringkasan: Angka[], horizon: number): string {
  const peluang = nilai(ringkasan, "peluang_balik_modal");
  const p10 = nilai(ringkasan, "balik_modal_p10");
  const p90 = nilai(ringkasan, "balik_modal_p90");
  const bagian = [`Balik modal, peluang ${persen(peluang)} dalam ${horizon} minggu`];
  if (p10 !== null) {
    const ujung = p90 === null ? `lebih dari ${horizon} minggu` : `ke-${p90}`;
    bagian.push(`(rentang minggu ke-${p10} sampai ${ujung})`);
  }
  return bagian.join(" ");
}
