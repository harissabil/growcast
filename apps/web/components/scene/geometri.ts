// Geometri scene Realistis: daun per helai, tanaman per bentuk, profil bedengan, tajuk pohon.
// Ukuran dalam meter pada umur panen. Warna lewat vertex color (dunia nyata, bukan palet UI).

import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { acak } from "./acak";

interface OpsiDaun {
  len: number;
  wid: number;
  lean: number; // kemiringan dari tegak (rad)
  cup: number; // cekung melintang
  curl: number; // lengkung ujung ke bawah
  ruff?: number; // keriting tepi
  seg?: number;
  c0: string; // warna pangkal
  c1: string; // warna ujung
}

/** Satu helai daun: bidang yang dilengkungkan, lebar mengikuti sinus, gradasi pangkal ke ujung. */
export function daun(o: OpsiDaun): THREE.BufferGeometry {
  const g = new THREE.PlaneGeometry(1, 1, 2, o.seg ?? 4);
  const p = g.attributes.position;
  const warna: number[] = [];
  const c0 = new THREE.Color(o.c0);
  const c1 = new THREE.Color(o.c1);
  const tc = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const u = p.getX(i);
    const t = p.getY(i) + 0.5;
    const w = o.wid * Math.pow(Math.sin(Math.PI * (0.06 + t * 0.9)), 0.75) * (t < 0.3 ? 0.3 + t * 2.3 : 1);
    p.setXYZ(
      i,
      u * w,
      t * o.len,
      -Math.abs(u) * w * o.cup + o.curl * t * t * o.len + (o.ruff ?? 0) * Math.sin(u * 38 + t * 27) * w,
    );
    tc.copy(c0).lerp(c1, Math.min(1, t * 1.5));
    warna.push(tc.r, tc.g, tc.b);
  }
  g.setAttribute("color", new THREE.Float32BufferAttribute(warna, 3));
  g.rotateX(o.lean);
  return g;
}

/** Warnai geometri dengan gradasi menurut tinggi (untuk batang, buah, ajir). */
function warnai(g: THREE.BufferGeometry, c0: string, c1 = c0): THREE.BufferGeometry {
  const p = g.attributes.position;
  let lo = Infinity;
  let hi = -Infinity;
  for (let i = 0; i < p.count; i++) {
    lo = Math.min(lo, p.getY(i));
    hi = Math.max(hi, p.getY(i));
  }
  const a = new THREE.Color(c0);
  const b = new THREE.Color(c1);
  const tc = new THREE.Color();
  const w: number[] = [];
  for (let i = 0; i < p.count; i++) {
    tc.copy(a).lerp(b, hi > lo ? (p.getY(i) - lo) / (hi - lo) : 0);
    w.push(tc.r, tc.g, tc.b);
  }
  g.setAttribute("color", new THREE.Float32BufferAttribute(w, 3));
  return g;
}

function gabung(bagian: THREE.BufferGeometry[]): THREE.BufferGeometry {
  // Samakan atribut (posisi, normal, uv, warna) sebelum digabung.
  const siap = bagian.map((g) => (g.index ? g.toNonIndexed() : g));
  for (const g of siap) {
    if (!g.attributes.uv) g.setAttribute("uv", new THREE.Float32BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    if (!g.attributes.normal) g.computeVertexNormals();
  }
  const m = mergeGeometries(siap);
  m.computeVertexNormals();
  return m;
}

/** Roset: daun melingkar dari satu titik (pakcoy, sawi, selada). */
export function roset(o: OpsiDaun & { n: number; dalam?: number }): THREE.BufferGeometry {
  const bagian: THREE.BufferGeometry[] = [];
  for (let k = 0; k < o.n; k++) {
    const g = daun({ ...o, len: o.len * (0.8 + (0.2 * ((k * 3) % 4)) / 3), lean: o.lean + ((k % 3) - 1) * 0.1 });
    g.rotateY((k / o.n) * Math.PI * 2 + (k % 2) * 0.25);
    bagian.push(g);
  }
  const dalam = o.dalam ?? 3;
  for (let k = 0; k < dalam; k++) {
    const g = daun({ ...o, len: o.len * 0.62, wid: o.wid * 0.75, lean: o.lean * 0.35, curl: o.curl * 0.4 });
    g.rotateY((k / dalam) * Math.PI * 2 + 0.6);
    bagian.push(g);
  }
  return gabung(bagian);
}

/** Batang tegak ramping (bawang daun, bawang merah, padi). */
export function batang(n: number, len: number, c0: string, c1: string, tebal = 0.013): THREE.BufferGeometry {
  const bagian: THREE.BufferGeometry[] = [];
  for (let k = 0; k < n; k++) {
    const L = len * (0.8 + (0.2 * (k % 3)) / 2);
    const g = warnai(new THREE.CylinderGeometry(tebal * 0.7, tebal, L, 5, 3, true).translate(0, L / 2, 0), c0, c1);
    g.rotateX(0.08 + 0.1 * (k % 2));
    g.rotateY((k / n) * Math.PI * 2);
    bagian.push(g);
  }
  return gabung(bagian);
}

/** Kubis dan kembang kol: daun luar lebar biru-hijau yang terbuka dan krop di tengah. */
export function kepala(cKrop: string, cUjungKrop: string): THREE.BufferGeometry {
  const luar = roset({ n: 8, len: 0.34, wid: 0.27, lean: 1.2, cup: 0.6, curl: 0.15, c0: "#8fb58a", c1: "#3f6f4f", dalam: 0 });
  const tengah = roset({ n: 5, len: 0.2, wid: 0.2, lean: 0.75, cup: 0.7, curl: 0.05, c0: "#a6c48f", c1: "#5d8a5a", dalam: 0 });
  const krop = warnai(new THREE.IcosahedronGeometry(0.11, 2).scale(1, 0.8, 1).translate(0, 0.1, 0), cKrop, cUjungKrop);
  return gabung([luar, tengah, krop]);
}

/** Semak bertingkat: batang utama dan daun di beberapa ketinggian (cabai, tomat, terung, kentang). */
export function semak(o: {
  tinggi: number;
  tingkat: number;
  daunPer: number;
  len: number;
  wid: number;
  c0: string;
  c1: string;
  buah?: { warna: string; n: number; bentuk: "bulat" | "panjang"; ukuran: number };
  ajir?: boolean;
  biji: number;
}): THREE.BufferGeometry {
  const r = acak(o.biji);
  const bagian: THREE.BufferGeometry[] = [
    warnai(new THREE.CylinderGeometry(0.008, 0.014, o.tinggi, 5, 2, true).translate(0, o.tinggi / 2, 0), "#5f7a3a", "#7da04c"),
  ];
  if (o.ajir) {
    bagian.push(warnai(new THREE.CylinderGeometry(0.008, 0.01, o.tinggi * 1.25, 4).translate(0.05, (o.tinggi * 1.25) / 2, 0), "#8a6a45", "#a3825a"));
  }
  for (let t = 0; t < o.tingkat; t++) {
    const h = o.tinggi * (0.25 + (0.75 * t) / Math.max(1, o.tingkat - 1));
    for (let k = 0; k < o.daunPer; k++) {
      const g = daun({ len: o.len * (1 - t * 0.08), wid: o.wid, lean: 1.0 + r() * 0.35, cup: 0.35, curl: 0.25, c0: o.c0, c1: o.c1 });
      g.rotateY((k / o.daunPer) * Math.PI * 2 + t * 0.9 + r() * 0.4);
      g.translate(0, h, 0);
      bagian.push(g);
    }
  }
  if (o.buah) {
    for (let k = 0; k < o.buah.n; k++) {
      const a = r() * Math.PI * 2;
      const rr = 0.05 + r() * 0.08;
      const h = o.tinggi * (0.35 + r() * 0.5);
      const g =
        o.buah.bentuk === "bulat"
          ? new THREE.SphereGeometry(o.buah.ukuran, 7, 5)
          : new THREE.CylinderGeometry(o.buah.ukuran * 0.35, o.buah.ukuran * 0.15, o.buah.ukuran * 3, 5).rotateZ(0.2);
      bagian.push(warnai(g.translate(Math.cos(a) * rr, h, Math.sin(a) * rr), o.buah.warna));
    }
  }
  return gabung(bagian);
}

/** Tanaman menjalar rendah dengan buah di tanah (semangka, melon). */
export function jalar(warnaBuah: string | null): THREE.BufferGeometry {
  const bagian = [roset({ n: 8, len: 0.38, wid: 0.2, lean: 1.4, cup: 0.3, curl: 0.05, c0: "#7fa35a", c1: "#3d6b33", dalam: 2 })];
  if (warnaBuah) bagian.push(warnai(new THREE.SphereGeometry(0.11, 10, 8).scale(1.2, 0.9, 1).translate(0.22, 0.09, 0.05), warnaBuah, "#cfe0a0"));
  return gabung(bagian);
}

/** Jagung: batang tinggi dengan daun panjang melengkung. */
export function jagung(): THREE.BufferGeometry {
  const bagian: THREE.BufferGeometry[] = [
    warnai(new THREE.CylinderGeometry(0.012, 0.02, 1.8, 6, 3, true).translate(0, 0.9, 0), "#8ba35a", "#b9c77a"),
  ];
  for (let k = 0; k < 8; k++) {
    const g = daun({ len: 0.7, wid: 0.06, lean: 0.9, cup: 0.2, curl: 0.6, c0: "#6f9a45", c1: "#9bbd5e", seg: 5 });
    g.rotateY(k * 2.4);
    g.translate(0, 0.3 + k * 0.17, 0);
    bagian.push(g);
  }
  return gabung(bagian);
}

/** Profil gundukan bedengan, lebar 1 dan panjang 1 (diskalakan per bedengan), sumbu panjang = x. */
export function profilBedengan(tinggi: number): THREE.BufferGeometry {
  const s = new THREE.Shape();
  s.moveTo(-0.5, 0);
  s.lineTo(-0.45, tinggi * 0.65);
  s.quadraticCurveTo(0, tinggi * 1.05, 0.45, tinggi * 0.65);
  s.lineTo(0.5, 0);
  s.lineTo(-0.5, 0);
  return new THREE.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false, curveSegments: 6 })
    .rotateY(Math.PI / 2)
    .translate(-0.5, 0, 0);
}

/** Tajuk pohon: gugus bola yang diacak, diskalakan per pohon. */
export function tajuk(biji = 11): THREE.BufferGeometry {
  const r = acak(biji);
  const bagian: THREE.BufferGeometry[] = [];
  for (let k = 0; k < 7; k++) {
    const g = new THREE.IcosahedronGeometry(0.9 + r() * 0.5, 2);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) p.setXYZ(i, p.getX(i) * (1 + r() * 0.12), p.getY(i) * (1 + r() * 0.12), p.getZ(i) * (1 + r() * 0.12));
    g.translate((r() - 0.5) * 1.6, (r() - 0.2) * 1.1, (r() - 0.5) * 1.6);
    bagian.push(g);
  }
  const m = mergeGeometries(bagian.map((g) => (g.index ? g.toNonIndexed() : g)));
  m.computeVertexNormals();
  return m;
}
