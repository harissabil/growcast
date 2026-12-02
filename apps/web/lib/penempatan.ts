// Posisi tanaman di bedengan untuk tampilan Realistis. Logika murni (tanpa three.js), teruji.
// Jumlah tanaman dibatasi supaya lahan 5 ha tetap ringan: bila melebihi batas, jarak dalam
// baris diperbesar. Ini gambaran visual, angka panen tetap dari mesin simulasi.

import type { BedenganScene } from "./api";

export interface AturanTanam {
  /** Jumlah baris tanaman melintang bedengan selebar 1 m (diskalakan dengan lebar). */
  baris: number;
  /** Jarak antartanaman dalam baris (m). */
  jarak: number;
}

export interface Slot {
  /** Posisi lokal (x timur, y utara) dalam meter, berselang [x0, y0, x1, y1, ...]. */
  xy: Float32Array;
  /** Indeks bedengan pemilik tiap tanaman. */
  bed: Uint32Array;
  /** Rotasi acak (rad) per tanaman. */
  putar: Float32Array;
  /** Posisi sepanjang bedengan, 0 di ujung x0 sampai 1 di ujung x1. */
  sepanjang: Float32Array;
  /** Posisi melintang relatif lebar bedengan, -0,5 sampai 0,5. */
  melintang: Float32Array;
}

const TEPI = 0.15; // jarak tanaman pertama dari ujung bedengan (m)

function jumlah(b: BedenganScene, a: AturanTanam, jarak: number): number {
  const panjang = b.x1 - b.x0 - 2 * TEPI;
  if (panjang <= 0) return 0;
  const baris = Math.max(1, Math.round(a.baris * b.lebar));
  return baris * (Math.floor(panjang / jarak) + 1);
}

/**
 * Slot tanaman per komoditas. `pasangan` berisi [indeks bedengan, komoditas] untuk setiap
 * komoditas yang pernah ditanam di bedengan itu.
 */
export function slotTanaman(
  bedengan: BedenganScene[],
  pasangan: [number, string][],
  aturan: (komoditas: string) => AturanTanam,
  maks: number,
): Map<string, Slot> {
  let total = 0;
  for (const [i, c] of pasangan) total += jumlah(bedengan[i], aturan(c), aturan(c).jarak);
  const faktor = total > maks ? total / maks : 1;

  const sementara = new Map<string, { xy: number[]; bed: number[]; putar: number[]; t: number[]; u: number[] }>();
  let biji = 1;
  for (const [i, c] of pasangan) {
    const b = bedengan[i];
    const a = aturan(c);
    const jarak = a.jarak * faktor;
    const panjang = b.x1 - b.x0 - 2 * TEPI;
    if (panjang <= 0) continue;
    const baris = Math.max(1, Math.round(a.baris * b.lebar));
    const n = Math.floor(panjang / jarak) + 1;
    const sisa = (panjang - (n - 1) * jarak) / 2;
    const sud = (b.sudut_deg * Math.PI) / 180;
    const cos = Math.cos(sud);
    const sin = Math.sin(sud);
    const isi = sementara.get(c) ?? { xy: [], bed: [], putar: [], t: [], u: [] };
    for (let r = 0; r < baris; r++) {
      // Baris tanaman di 80% tengah lebar bedengan.
      const o = baris === 1 ? 0 : (r / (baris - 1) - 0.5) * b.lebar * 0.8;
      const geser = r % 2 ? jarak / 2 : 0; // zig-zag antarbaris
      for (let k = 0; k < n; k++) {
        const xr = b.x0 + TEPI + sisa + k * jarak + (geser && k === n - 1 ? 0 : geser);
        const yr = b.y + o;
        isi.xy.push(xr * cos - yr * sin, xr * sin + yr * cos);
        isi.bed.push(i);
        isi.t.push((xr - b.x0) / (b.x1 - b.x0));
        isi.u.push(o / b.lebar);
        biji = (biji * 16807) % 2147483647;
        isi.putar.push((biji / 2147483647) * Math.PI * 2);
      }
    }
    sementara.set(c, isi);
  }
  const hasil = new Map<string, Slot>();
  for (const [c, v] of sementara) {
    hasil.set(c, {
      xy: Float32Array.from(v.xy),
      bed: Uint32Array.from(v.bed),
      putar: Float32Array.from(v.putar),
      sepanjang: Float32Array.from(v.t),
      melintang: Float32Array.from(v.u),
    });
  }
  return hasil;
}
