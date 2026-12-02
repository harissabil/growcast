// Bentuk tanaman per komoditas untuk tampilan Realistis, plus tata tanam di bedengan.
// Ini gambaran visual, bukan parameter agronomi (jarak tanam resmi ada di tabel komoditas).

import type * as THREE from "three";
import type { AturanTanam } from "@/lib/penempatan";
import { batang, jagung, jalar, kepala, roset, semak } from "./geometri";

export interface BentukTanaman extends AturanTanam {
  /** Geometri fase tumbuh. */
  tumbuh: () => THREE.BufferGeometry;
  /** Geometri saat berbuah (pertumbuhan >= 0,85), bila berbeda. */
  buah?: () => THREE.BufferGeometry;
}

const ROSET: BentukTanaman = {
  baris: 4,
  jarak: 0.25,
  tumbuh: () => roset({ n: 6, len: 0.2, wid: 0.11, lean: 0.62, cup: 0.5, curl: 0.25, c0: "#eef5e2", c1: "#2f7a2a" }),
};

const BENTUK: Record<string, BentukTanaman> = {
  pakcoy: ROSET,
  sawi: {
    ...ROSET,
    tumbuh: () => roset({ n: 6, len: 0.26, wid: 0.085, lean: 0.38, cup: 0.3, curl: 0.15, c0: "#d4e6ad", c1: "#5d9c2e" }),
  },
  selada_keriting: {
    ...ROSET,
    tumbuh: () =>
      roset({ n: 9, len: 0.15, wid: 0.15, lean: 1.0, cup: 0.2, curl: 0.35, ruff: 0.16, dalam: 4, seg: 6, c0: "#ecf5c8", c1: "#9bca44" }),
  },
  bayam: {
    ...ROSET,
    jarak: 0.18,
    tumbuh: () => roset({ n: 7, len: 0.18, wid: 0.09, lean: 0.55, cup: 0.3, curl: 0.2, c0: "#b9d68f", c1: "#3c7a2c" }),
  },
  kangkung: {
    ...ROSET,
    jarak: 0.18,
    tumbuh: () => roset({ n: 8, len: 0.28, wid: 0.05, lean: 0.35, cup: 0.2, curl: 0.2, c0: "#a9c47a", c1: "#4a8a35" }),
  },
  bawang_daun: { baris: 4, jarak: 0.2, tumbuh: () => batang(6, 0.55, "#f1f4ea", "#4d8d47") },
  bawang_merah: { baris: 5, jarak: 0.18, tumbuh: () => batang(7, 0.38, "#c98a8a", "#5f9a4a", 0.008) },
  bawang_putih: { baris: 5, jarak: 0.18, tumbuh: () => batang(6, 0.4, "#e8eadc", "#6a9a4f", 0.009) },
  kubis: { baris: 2, jarak: 0.5, tumbuh: () => kepala("#88ad78", "#b3cf98") },
  kembang_kol: { baris: 2, jarak: 0.5, tumbuh: () => kepala("#e6dcb8", "#f3ead0") },
  cabai_merah_keriting: {
    baris: 2,
    jarak: 0.5,
    tumbuh: () => semak({ tinggi: 0.75, tingkat: 4, daunPer: 5, len: 0.11, wid: 0.04, c0: "#7aa64a", c1: "#2f6b2a", ajir: true, biji: 3 }),
    buah: () =>
      semak({ tinggi: 0.75, tingkat: 4, daunPer: 5, len: 0.11, wid: 0.04, c0: "#7aa64a", c1: "#2f6b2a", ajir: true, biji: 3,
        buah: { warna: "#c62a1d", n: 14, bentuk: "panjang", ukuran: 0.035 } }),
  },
  cabai_rawit: {
    baris: 2,
    jarak: 0.5,
    tumbuh: () => semak({ tinggi: 0.65, tingkat: 4, daunPer: 6, len: 0.07, wid: 0.025, c0: "#7aa64a", c1: "#2f6b2a", ajir: true, biji: 4 }),
    buah: () =>
      semak({ tinggi: 0.65, tingkat: 4, daunPer: 6, len: 0.07, wid: 0.025, c0: "#7aa64a", c1: "#2f6b2a", ajir: true, biji: 4,
        buah: { warna: "#e0401f", n: 20, bentuk: "panjang", ukuran: 0.015 } }),
  },
  tomat: {
    baris: 2,
    jarak: 0.55,
    tumbuh: () => semak({ tinggi: 0.95, tingkat: 5, daunPer: 4, len: 0.16, wid: 0.06, c0: "#86ad55", c1: "#3c7430", ajir: true, biji: 5 }),
    buah: () =>
      semak({ tinggi: 0.95, tingkat: 5, daunPer: 4, len: 0.16, wid: 0.06, c0: "#86ad55", c1: "#3c7430", ajir: true, biji: 5,
        buah: { warna: "#d8381f", n: 8, bentuk: "bulat", ukuran: 0.035 } }),
  },
  terung: {
    baris: 2,
    jarak: 0.6,
    tumbuh: () => semak({ tinggi: 0.8, tingkat: 3, daunPer: 4, len: 0.2, wid: 0.1, c0: "#7f9e5e", c1: "#3f6338", biji: 6 }),
    buah: () =>
      semak({ tinggi: 0.8, tingkat: 3, daunPer: 4, len: 0.2, wid: 0.1, c0: "#7f9e5e", c1: "#3f6338", biji: 6,
        buah: { warna: "#4a2350", n: 5, bentuk: "panjang", ukuran: 0.05 } }),
  },
  mentimun: {
    baris: 2,
    jarak: 0.5,
    tumbuh: () => semak({ tinggi: 1.4, tingkat: 5, daunPer: 3, len: 0.16, wid: 0.12, c0: "#86ad55", c1: "#3c7430", ajir: true, biji: 7 }),
  },
  buncis: {
    baris: 2,
    jarak: 0.4,
    tumbuh: () => semak({ tinggi: 1.5, tingkat: 6, daunPer: 3, len: 0.1, wid: 0.07, c0: "#8db35d", c1: "#3f7a35", ajir: true, biji: 8 }),
  },
  kacang_panjang: {
    baris: 2,
    jarak: 0.4,
    tumbuh: () => semak({ tinggi: 1.6, tingkat: 6, daunPer: 3, len: 0.1, wid: 0.06, c0: "#8db35d", c1: "#3f7a35", ajir: true, biji: 9 }),
  },
  kentang: {
    baris: 2,
    jarak: 0.3,
    tumbuh: () => semak({ tinggi: 0.45, tingkat: 3, daunPer: 6, len: 0.12, wid: 0.06, c0: "#7c9f53", c1: "#355f2e", biji: 10 }),
  },
  wortel: { baris: 4, jarak: 0.15, tumbuh: () => batang(9, 0.32, "#d78b3a", "#4f8a3a", 0.006) },
  jahe: { baris: 3, jarak: 0.25, tumbuh: () => batang(5, 0.6, "#c7b27a", "#4f8a3a", 0.01) },
  padi_sawah: { baris: 5, jarak: 0.2, tumbuh: () => batang(10, 0.8, "#86a85a", "#c9c46a", 0.006) },
  jagung: { baris: 2, jarak: 0.4, tumbuh: jagung },
  kedelai: {
    baris: 3,
    jarak: 0.25,
    tumbuh: () => semak({ tinggi: 0.5, tingkat: 3, daunPer: 4, len: 0.08, wid: 0.05, c0: "#8db35d", c1: "#3f7a35", biji: 12 }),
  },
  semangka: { baris: 1, jarak: 0.9, tumbuh: () => jalar(null), buah: () => jalar("#2f5d2a") },
  melon: { baris: 1, jarak: 0.8, tumbuh: () => jalar(null), buah: () => jalar("#c9c38a") },
};

export function bentukTanaman(komoditas: string): BentukTanaman {
  return BENTUK[komoditas] ?? ROSET;
}

/** Ambang pertumbuhan saat buah mulai tampil. */
export const AMBANG_BUAH = 0.85;
