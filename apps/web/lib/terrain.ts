// Permukaan lahan dari heightmap scene spec (FR-701). Logika murni; dari three.js hanya
// ShapeUtils (triangulasi), tanpa scene atau renderer.
import { ShapeUtils, Vector2 } from "three";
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

type Titik3 = [number, number, number]; // x lokal, y lokal, tinggi

function luasBertanda(p: Titik[]): number {
  let s = 0;
  for (let i = 0; i < p.length; i++) {
    const [x1, y1] = p[i];
    const [x2, y2] = p[(i + 1) % p.length];
    s += x1 * y2 - x2 * y1;
  }
  return s / 2;
}

/** Sutherland-Hodgman: potong polygon `subjek` dengan segitiga cembung `klip` (berlawanan jarum jam). */
function potongDenganSegitiga(subjek: Titik[], klip: Titik[]): Titik[] {
  let out = subjek;
  for (let i = 0; i < 3 && out.length; i++) {
    const [ax, ay] = klip[i];
    const [bx, by] = klip[(i + 1) % 3];
    const sisi = (p: Titik) => (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax);
    const masuk = out;
    out = [];
    for (let k = 0; k < masuk.length; k++) {
      const p = masuk[k];
      const q = masuk[(k + 1) % masuk.length];
      const sp = sisi(p);
      const sq = sisi(q);
      if (sp >= 0) out.push(p);
      if ((sp >= 0) !== (sq >= 0)) {
        const t = sp / (sp - sq);
        out.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]);
      }
    }
  }
  return out;
}

/** Tinggi di titik p pada bidang segitiga a-b-c (barisentrik). */
function tinggiBidang(p: Titik, a: Titik3, b: Titik3, c: Titik3): number {
  const d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
  const wa = ((b[1] - c[1]) * (p[0] - c[0]) + (c[0] - b[0]) * (p[1] - c[1])) / d;
  const wb = ((c[1] - a[1]) * (p[0] - c[0]) + (a[0] - c[0]) * (p[1] - c[1])) / d;
  return wa * a[2] + wb * b[2] + (1 - wa - wb) * c[2];
}

/**
 * Permukaan lahan dari heightmap, dipotong tepat di batas polygon (tanpa tepi bergerigi).
 * Sel yang seluruhnya di dalam polygon dipakai utuh; sel di tepi dipotong per segitiga lalu
 * ditriangulasi ulang. Keluaran: posisi three.js (x, tinggi, -y), 9 angka per segitiga.
 */
export function permukaanLahan(t: Terrain, batas: Titik[]): Float32Array {
  if (!adaTerrain(t)) return new Float32Array();
  const nol = dasar(t);
  const poli = luasBertanda(batas) < 0 ? [...batas].reverse() : batas;
  const out: number[] = [];
  const g = t.grid_m;
  const simpul = (r: number, c: number): Titik3 => [t.x0 + c * g, t.y0 - r * g, t.elevasi[r * t.lebar + c] - nol];
  const keluarkan = (p: Titik, z: number) => out.push(p[0], z, -p[1]);
  for (let r = 0; r < t.tinggi - 1; r++) {
    for (let c = 0; c < t.lebar - 1; c++) {
      const a = simpul(r, c);
      const b = simpul(r + 1, c);
      const cc = simpul(r, c + 1);
      const d = simpul(r + 1, c + 1);
      const sudut: Titik[] = [a, b, cc, d].map((v) => [v[0], v[1]]);
      const xMin = a[0];
      const xMaks = cc[0];
      const yMin = b[1];
      const yMaks = a[1];
      const adaVerteks = poli.some(([x, y]) => x > xMin && x < xMaks && y > yMin && y < yMaks);
      const semuaDalam = sudut.every((p) => diDalam(p, poli));
      for (const [p, q, s] of [
        [a, b, cc],
        [cc, b, d],
      ] as [Titik3, Titik3, Titik3][]) {
        if (semuaDalam && !adaVerteks) {
          for (const v of [p, q, s]) keluarkan([v[0], v[1]], v[2]);
          continue;
        }
        // Segitiga sel berlawanan jarum jam di bidang lokal (y ke utara).
        const tri: Titik[] = [
          [p[0], p[1]],
          [q[0], q[1]],
          [s[0], s[1]],
        ];
        if (luasBertanda(tri) < 0) tri.reverse();
        const potong = potongDenganSegitiga(poli, tri);
        if (potong.length < 3 || Math.abs(luasBertanda(potong)) < 1e-6) continue;
        const kontur = potong.map(([x, y]) => new Vector2(x, y));
        for (const [i, j, k] of ShapeUtils.triangulateShape(kontur, [])) {
          for (const v of [potong[i], potong[j], potong[k]]) keluarkan(v, tinggiBidang(v, p, q, s));
        }
      }
    }
  }
  return new Float32Array(out);
}
