// Bentuk tanaman per komoditas untuk tampilan Realistis, plus tata tanam di bedengan.
// Ini gambaran visual, bukan parameter agronomi (jarak tanam resmi ada di tabel komoditas).

import type { AturanTanam } from "@/lib/penempatan";
import { type EmpatFase, empatFase } from "./tanaman";

export interface BentukTanaman extends AturanTanam {
  /** Pembuat geometri untuk fase bibit, muda, dewasa, dan panen. */
  fase: EmpatFase;
}

/** Baris tanaman per lebar bedengan 1 m dan jarak dalam baris (m), untuk penempatan visual. */
const ATURAN: Record<string, AturanTanam> = {
  pakcoy: { baris: 4, jarak: 0.25 },
  sawi: { baris: 4, jarak: 0.25 },
  selada_keriting: { baris: 4, jarak: 0.25 },
  bayam: { baris: 4, jarak: 0.18 },
  kangkung: { baris: 4, jarak: 0.18 },
  bawang_daun: { baris: 4, jarak: 0.2 },
  bawang_merah: { baris: 5, jarak: 0.18 },
  bawang_putih: { baris: 5, jarak: 0.18 },
  kubis: { baris: 2, jarak: 0.5 },
  kembang_kol: { baris: 2, jarak: 0.5 },
  cabai_merah_keriting: { baris: 2, jarak: 0.5 },
  cabai_rawit: { baris: 2, jarak: 0.5 },
  tomat: { baris: 2, jarak: 0.55 },
  terung: { baris: 2, jarak: 0.6 },
  mentimun: { baris: 2, jarak: 0.5 },
  buncis: { baris: 2, jarak: 0.4 },
  kacang_panjang: { baris: 2, jarak: 0.4 },
  kentang: { baris: 2, jarak: 0.3 },
  wortel: { baris: 4, jarak: 0.15 },
  jahe: { baris: 3, jarak: 0.25 },
  padi_sawah: { baris: 5, jarak: 0.2 },
  jagung: { baris: 2, jarak: 0.4 },
  kedelai: { baris: 3, jarak: 0.25 },
  semangka: { baris: 1, jarak: 0.9 },
  melon: { baris: 1, jarak: 0.8 },
};

const cache = new Map<string, BentukTanaman>();

export function bentukTanaman(komoditas: string): BentukTanaman {
  let b = cache.get(komoditas);
  if (!b) {
    b = { ...(ATURAN[komoditas] ?? ATURAN.pakcoy), fase: empatFase(komoditas) };
    cache.set(komoditas, b);
  }
  return b;
}
