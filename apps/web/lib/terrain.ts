// Permukaan lahan dari heightmap scene spec (FR-701). Logika murni tanpa three.js.
import type { SceneSpec, Titik } from "./api";

type Terrain = SceneSpec["terrain"];

export function adaTerrain(t: Terrain): boolean {
  return t.lebar > 1 && t.tinggi > 1 && t.elevasi.length === t.lebar * t.tinggi;
}

/** Elevasi terendah, dipakai sebagai nol scene. */
export function dasar(t: Terrain): number {
  return adaTerrain(t) ? Math.min(...t.elevasi) : 0;
}

/** Tinggi (m) di titik lokal (x timur, y utara) relatif terhadap elevasi terendah. Bilinear. */
export function tinggiDi(t: Terrain, x: number, y: number, nol = dasar(t)): number {
  if (!adaTerrain(t)) return 0;
  const c = Math.min(Math.max((x - t.x0) / t.grid_m, 0), t.lebar - 1);
  const r = Math.min(Math.max((t.y0 - y) / t.grid_m, 0), t.tinggi - 1);
  const c0 = Math.min(Math.floor(c), t.lebar - 2);
  const r0 = Math.min(Math.floor(r), t.tinggi - 2);
  const fc = c - c0;
  const fr = r - r0;
  const z = (rr: number, cc: number) => t.elevasi[rr * t.lebar + cc];
  const atas = z(r0, c0) * (1 - fc) + z(r0, c0 + 1) * fc;
  const bawah = z(r0 + 1, c0) * (1 - fc) + z(r0 + 1, c0 + 1) * fc;
  return atas * (1 - fr) + bawah * fr - nol;
}

export function diDalam(p: Titik, poli: Titik[]): boolean {
  let dalam = false;
  for (let i = 0, j = poli.length - 1; i < poli.length; j = i++) {
    const [xi, yi] = poli[i];
    const [xj, yj] = poli[j];
    if (yi > p[1] !== yj > p[1] && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) dalam = !dalam;
  }
  return dalam;
}

/**
 * Segitiga permukaan (koordinat three.js: x, tinggi, -y) dari sel heightmap yang menyentuh
 * polygon lahan (pusat atau salah satu sudutnya di dalam), supaya bedengan tepi tidak melayang. Mengembalikan posisi datar (Float32Array, 9 angka per segitiga).
 */
export function segitigaPermukaan(t: Terrain, batas: Titik[]): Float32Array {
  if (!adaTerrain(t)) return new Float32Array();
  const nol = dasar(t);
  const out: number[] = [];
  const titik = (r: number, c: number) => {
    const x = t.x0 + c * t.grid_m;
    const y = t.y0 - r * t.grid_m;
    return [x, t.elevasi[r * t.lebar + c] - nol, -y];
  };
  for (let r = 0; r < t.tinggi - 1; r++) {
    for (let c = 0; c < t.lebar - 1; c++) {
      const xa = t.x0 + c * t.grid_m;
      const ya = t.y0 - r * t.grid_m;
      const g = t.grid_m;
      const cek: Titik[] = [
        [xa + g / 2, ya - g / 2],
        [xa, ya],
        [xa + g, ya],
        [xa, ya - g],
        [xa + g, ya - g],
      ];
      if (!cek.some((p) => diDalam(p, batas))) continue;
      const a = titik(r, c);
      const b = titik(r + 1, c);
      const cc = titik(r, c + 1);
      const d = titik(r + 1, c + 1);
      out.push(...a, ...b, ...cc, ...cc, ...b, ...d);
    }
  }
  return new Float32Array(out);
}
