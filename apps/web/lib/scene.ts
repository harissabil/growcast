// Logika murni scene per minggu. Tidak bergantung pada three.js supaya mudah diuji.
import type { PenanamanScene, SceneSpec, StatusBedengan } from "./api";

export const SKALA_AWAL = 0.15; // ukuran tanaman saat tanam, 100% saat panen (PRD)

export interface KeadaanBedengan {
  komoditas: string | null;
  /** 0,15 sampai 1 saat tumbuh, null bila tidak ada tanaman */
  pertumbuhan: number | null;
  status: StatusBedengan;
  rusak: boolean;
}

export function indeksPenanaman(spec: SceneSpec): Map<string, PenanamanScene[]> {
  const m = new Map<string, PenanamanScene[]>();
  for (const p of spec.penanaman) {
    const daftar = m.get(p.kode) ?? [];
    daftar.push(p);
    m.set(p.kode, daftar);
  }
  return m;
}

export function keadaan(
  spec: SceneSpec,
  indeks: Map<string, PenanamanScene[]>,
  kode: string,
  minggu: number,
): KeadaanBedengan {
  const st = spec.status.find((s) => s.kode === kode && s.dari <= minggu && minggu <= s.sampai);
  const status = st?.status ?? "aktif";
  // Tanaman tampil dari minggu tanam sampai panen terakhir, lalu hilang sampai siklus berikutnya.
  const p = (indeks.get(kode) ?? []).find((x) => x.tanam <= minggu && minggu <= x.panen_akhir);
  if (!p) return { komoditas: null, pertumbuhan: null, status, rusak: false };
  const umur = Math.max(1, p.panen - p.tanam);
  const t = Math.min(1, (minggu - p.tanam) / umur);
  return {
    komoditas: p.komoditas,
    pertumbuhan: SKALA_AWAL + (1 - SKALA_AWAL) * t,
    status,
    rusak: p.rusak_pct > 0,
  };
}

export function daftarKomoditas(spec: SceneSpec): string[] {
  return [...new Set(spec.penanaman.map((p) => p.komoditas))].sort();
}

/** Koordinat lokal (x timur, y utara) ke three.js (x, -z). */
export function keThree(x: number, y: number): [number, number] {
  return [x, -y];
}
