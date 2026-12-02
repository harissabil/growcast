// Fungsi murni untuk grafik SVG: skala dan penempatan label ujung garis.

export interface Skala {
  min: number;
  maks: number;
  ke: (v: number) => number;
}

/** Skala linear dari [min, maks] data (selalu memuat 0) ke [bawah, atas] piksel. */
export function skalaY(nilai: number[], atas: number, bawah: number): Skala {
  let min = Math.min(0, ...nilai);
  let maks = Math.max(0, ...nilai);
  if (min === maks) {
    min -= 1;
    maks += 1;
  }
  return { min, maks, ke: (v) => bawah - ((v - min) / (maks - min)) * (bawah - atas) };
}

export function skalaX(n: number, kiri: number, kanan: number): (i: number) => number {
  const langkah = n > 0 ? (kanan - kiri) / n : 0;
  return (i) => kiri + i * langkah;
}

export function jalur(nilai: number[], x: (i: number) => number, y: (v: number) => number): string {
  return nilai.map((v, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
}

/**
 * Geser posisi label agar tidak bertumpuk (jarak minimum `jarak`), tetap di dalam [atas, bawah].
 * Urutan keluaran sama dengan urutan masukan.
 */
export function pisahkanLabel(posisi: number[], jarak: number, atas: number, bawah: number): number[] {
  const urut = posisi.map((y, i) => ({ y, i })).sort((a, b) => a.y - b.y);
  for (let k = 0; k < urut.length; k++) {
    urut[k].y = Math.max(urut[k].y, atas, k > 0 ? urut[k - 1].y + jarak : atas);
  }
  for (let k = urut.length - 1; k >= 0; k--) {
    const batas = k < urut.length - 1 ? urut[k + 1].y - jarak : bawah;
    urut[k].y = Math.min(urut[k].y, batas);
  }
  const hasil = new Array<number>(posisi.length);
  for (const u of urut) hasil[u.i] = u.y;
  return hasil;
}
