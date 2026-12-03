// Generator tanaman untuk tampilan Realistis: satu geometri per komoditas per fase tumbuh.
// Ukuran dalam meter. Warna lewat vertex color (warna dunia nyata, bukan palet UI).
// Anggaran segitiga dijaga kecil (umumnya < 900 per tanaman) karena scene bisa memuat
// puluhan ribu instance. Ini gambaran visual; angka agronomi tetap dari mesin simulasi.

import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { acak } from "./acak";

type V3 = [number, number, number];

// ------------------------------------------------------------------ dasar

/** Gradasi warna menurut tinggi (y). */
export function warnai(g: THREE.BufferGeometry, c0: string, c1 = c0): THREE.BufferGeometry {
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
  const w = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    tc.copy(a).lerp(b, hi > lo ? (p.getY(i) - lo) / (hi - lo) : 0);
    w.set([tc.r, tc.g, tc.b], i * 3);
  }
  g.setAttribute("color", new THREE.BufferAttribute(w, 3));
  return g;
}

/** Gabungkan bagian menjadi satu geometri tak berindeks dengan atribut seragam. */
export function gabung(bagian: THREE.BufferGeometry[]): THREE.BufferGeometry {
  const siap = bagian.map((g) => {
    const x = g.index ? g.toNonIndexed() : g;
    if (!x.attributes.uv) x.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(x.attributes.position.count * 2), 2));
    if (!x.attributes.color) warnai(x, "#4f8a3a");
    x.deleteAttribute("normal");
    return x;
  });
  const m = mergeGeometries(siap);
  m.computeVertexNormals();
  return m;
}

/** Tempatkan geometri: putar sumbu-x (condong), putar sumbu-y (arah), lalu geser. */
function taruh(g: THREE.BufferGeometry, pos: V3, arah = 0, condong = 0): THREE.BufferGeometry {
  if (condong) g.rotateX(condong);
  if (arah) g.rotateY(arah);
  return g.translate(pos[0], pos[1], pos[2]);
}

// ------------------------------------------------------------------ daun

export type ProfilDaun = "lanset" | "oval" | "bulat" | "hati" | "panah" | "pita" | "menjari";

export interface OpsiDaun {
  len: number;
  wid: number;
  /** Kemiringan dari tegak (rad). 0 tegak, pi/2 mendatar. */
  lean: number;
  /** Cekung melintang (lipatan tulang daun). */
  cup?: number;
  /** Lengkung ujung ke bawah. */
  curl?: number;
  /** Keriting tepi. */
  ruff?: number;
  /** Gerigi tepi (0 sampai 1). */
  gerigi?: number;
  profil?: ProfilDaun;
  /** Panjang tangkai sebagai fraksi panjang total. */
  tangkai?: number;
  seg?: number;
  c0: string;
  c1: string;
  /** Warna tangkai, bila beda. */
  ct?: string;
}

function lebar(profil: ProfilDaun, t: number): number {
  switch (profil) {
    case "oval":
      return Math.sin(Math.PI * t) ** 0.8;
    case "bulat":
      return Math.sin(Math.PI * Math.min(1, t * 0.95 + 0.03)) ** 0.5;
    case "hati":
      return t < 0.15 ? 0.75 + t * 1.6 : Math.cos((t - 0.15) * 1.7) ** 1.3;
    case "panah":
      return t < 0.12 ? 1.0 : 0.95 * (1 - t) ** 0.9;
    case "pita":
      return t < 0.85 ? 1 : (1 - t) / 0.15;
    case "menjari":
      return Math.sin(Math.PI * t) ** 0.6 * (0.75 + 0.25 * Math.cos(t * 18));
    default:
      return Math.sin(Math.PI * (0.06 + t * 0.9)) ** 0.75;
  }
}

/** Satu helai daun: bidang melengkung dengan profil lebar, tangkai, gerigi, dan gradasi warna. */
export function daun(o: OpsiDaun): THREE.BufferGeometry {
  const seg = o.seg ?? 5;
  const g = new THREE.PlaneGeometry(1, 1, 2, seg);
  const p = g.attributes.position;
  const warna = new Float32Array(p.count * 3);
  const c0 = new THREE.Color(o.c0);
  const c1 = new THREE.Color(o.c1);
  const ct = new THREE.Color(o.ct ?? o.c0);
  const tc = new THREE.Color();
  const tk = o.tangkai ?? 0;
  const prof = o.profil ?? "lanset";
  for (let i = 0; i < p.count; i++) {
    const u = p.getX(i) * 2; // -1, 0, 1
    const s = p.getY(i) + 0.5; // 0 pangkal, 1 ujung
    let w: number;
    if (s < tk) w = 0.06;
    else {
      const t = (s - tk) / (1 - tk);
      w = lebar(prof, t) * (1 + (o.gerigi ?? 0) * 0.12 * Math.sin(t * 40) * Math.abs(u));
    }
    const half = (o.wid / 2) * w;
    const x = u * half;
    const y = s * o.len;
    const z =
      -Math.abs(u) * half * (o.cup ?? 0.3) +
      (o.curl ?? 0.2) * s * s * o.len +
      (o.ruff ?? 0) * Math.sin(u * 9 + s * 23) * half * Math.abs(u);
    p.setXYZ(i, x, y, z);
    if (s < tk) tc.copy(ct);
    else tc.copy(c0).lerp(c1, Math.min(1, ((s - tk) / (1 - tk)) * 1.4));
    if (u === 0) tc.multiplyScalar(1.08); // tulang daun sedikit terang
    warna.set([tc.r, tc.g, tc.b], i * 3);
  }
  g.setAttribute("color", new THREE.BufferAttribute(warna, 3));
  g.rotateX(o.lean);
  return g;
}

/** Daun majemuk menyirip: tangkai dengan beberapa pasang anak daun (tomat, kentang, wortel). */
function daunMajemuk(o: {
  len: number;
  pasang: number;
  anak: Omit<OpsiDaun, "lean">;
  lean: number;
  ujung?: boolean;
  lengkung?: number;
  ct: string;
}): THREE.BufferGeometry {
  const bagian: THREE.BufferGeometry[] = [];
  const lengkung = o.lengkung ?? 0.25;
  // tangkai sebagai pita tipis
  bagian.push(
    daun({ len: o.len, wid: 0.012, lean: 0, cup: 0, curl: lengkung, profil: "pita", seg: 3, c0: o.ct, c1: o.ct }),
  );
  for (let k = 0; k < o.pasang; k++) {
    const s = 0.3 + (0.6 * k) / Math.max(1, o.pasang - 1);
    const y = s * o.len;
    const z = lengkung * s * s * o.len;
    const skala = 1 - 0.25 * Math.abs(s - 0.6);
    for (const sisi of [-1, 1]) {
      const g = daun({ ...o.anak, len: o.anak.len * skala, wid: o.anak.wid * skala, lean: 1.25 });
      g.rotateY(sisi * Math.PI * 0.5);
      g.rotateZ(sisi * 0.25);
      g.translate(0, y, z);
      bagian.push(g);
    }
  }
  if (o.ujung !== false) {
    const g = daun({ ...o.anak, lean: 0.35 + lengkung });
    g.translate(0, o.len * 0.95, lengkung * o.len * 0.9);
    bagian.push(g);
  }
  const m = gabung(bagian);
  m.rotateX(o.lean);
  return m;
}

/** Daun tiga (trifoliat): buncis, kacang panjang, kedelai. */
function daunTiga(len: number, c0: string, c1: string, lean: number): THREE.BufferGeometry {
  const a = { len, wid: len * 0.62, cup: 0.25, curl: 0.25, profil: "oval" as const, seg: 4, c0, c1 };
  const tengah = daun({ ...a, lean: 0.25 }).translate(0, len * 0.25, 0);
  const kiri = daun({ ...a, len: len * 0.85, lean: 1.0 });
  kiri.rotateY(-1.2);
  kiri.translate(0, len * 0.22, 0);
  const kanan = daun({ ...a, len: len * 0.85, lean: 1.0 });
  kanan.rotateY(1.2);
  kanan.translate(0, len * 0.22, 0);
  const tangkai = daun({ len: len * 0.3, wid: 0.008, lean: 0, cup: 0, curl: 0, profil: "pita", seg: 1, c0, c1: c0 });
  const m = gabung([tangkai, tengah, kiri, kanan]);
  m.rotateX(lean);
  return m;
}

// ------------------------------------------------------------------ batang, tabung, buah

/** Tabung meruncing mengikuti titik (batang, sulur, tangkai buah). */
export function tabung(titik: V3[], r0: number, r1: number, c0: string, c1 = c0, radial = 4): THREE.BufferGeometry {
  const kurva = new THREE.CatmullRomCurve3(titik.map((t) => new THREE.Vector3(...t)));
  const n = Math.max(2, titik.length * 2 - 1);
  const pos: number[] = [];
  const idx: number[] = [];
  const t = new THREE.Vector3();
  const nrm = new THREE.Vector3();
  const bin = new THREE.Vector3();
  const ref = new THREE.Vector3();
  for (let i = 0; i <= n; i++) {
    const s = i / n;
    const c = kurva.getPointAt(s);
    kurva.getTangentAt(s, t);
    ref.set(0, 1, 0);
    if (Math.abs(t.y) > 0.9) ref.set(1, 0, 0);
    nrm.crossVectors(t, ref).normalize();
    bin.crossVectors(t, nrm).normalize();
    const r = r0 + (r1 - r0) * s;
    for (let j = 0; j < radial; j++) {
      const a = (j / radial) * Math.PI * 2;
      pos.push(c.x + r * (Math.cos(a) * nrm.x + Math.sin(a) * bin.x), c.y + r * (Math.cos(a) * nrm.y + Math.sin(a) * bin.y), c.z + r * (Math.cos(a) * nrm.z + Math.sin(a) * bin.z));
    }
  }
  for (let i = 0; i < n; i++)
    for (let j = 0; j < radial; j++) {
      const a = i * radial + j;
      const b = i * radial + ((j + 1) % radial);
      idx.push(a, a + radial, b, b, a + radial, b + radial);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  // warna menurut posisi sepanjang tabung, bukan tinggi
  const a = new THREE.Color(c0);
  const b = new THREE.Color(c1);
  const w = new Float32Array((n + 1) * radial * 3);
  const tc = new THREE.Color();
  for (let i = 0; i <= n; i++) {
    tc.copy(a).lerp(b, i / n);
    for (let j = 0; j < radial; j++) w.set([tc.r, tc.g, tc.b], (i * radial + j) * 3);
  }
  g.setAttribute("color", new THREE.BufferAttribute(w, 3));
  return g;
}

/** Benda putar dari profil [jari-jari, tinggi] (buah, umbi, krop). */
function putar(profil: [number, number][], seg: number, c0: string, c1 = c0): THREE.BufferGeometry {
  const g = new THREE.LatheGeometry(
    profil.map(([r, y]) => new THREE.Vector2(r, y)),
    seg,
  );
  return warnai(g, c0, c1);
}

/** Buah memanjang yang menggantung dan sedikit melengkung (cabai, terung, mentimun, polong). */
function buahPanjang(len: number, r: number, warna: string, ujung: string, bengkok = 0.25, seg = 5): THREE.BufferGeometry {
  const titik: V3[] = [];
  for (let i = 0; i <= 4; i++) {
    const s = i / 4;
    titik.push([bengkok * len * s * s, -s * len, 0]);
  }
  const prof = (s: number) => r * Math.sin(Math.PI * Math.min(1, 0.12 + s * 0.95)) ** 0.6;
  const kurva = new THREE.CatmullRomCurve3(titik.map((t) => new THREE.Vector3(...t)));
  const n = len > 0.1 ? 5 : 3;
  const pos: number[] = [];
  const idx: number[] = [];
  for (let i = 0; i <= n; i++) {
    const s = i / n;
    const c = kurva.getPointAt(s);
    const rr = i === n ? 0.0005 : prof(s);
    for (let j = 0; j < seg; j++) {
      const a = (j / seg) * Math.PI * 2;
      pos.push(c.x + rr * Math.cos(a), c.y, c.z + rr * Math.sin(a));
    }
  }
  for (let i = 0; i < n; i++)
    for (let j = 0; j < seg; j++) {
      const a = i * seg + j;
      const b = i * seg + ((j + 1) % seg);
      idx.push(a, b, a + seg, b, b + seg, a + seg);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  // pangkal (kelopak) hijau, sisanya warna buah
  const cb = new THREE.Color(warna);
  const cu = new THREE.Color(ujung);
  const w = new Float32Array((n + 1) * seg * 3);
  const tc = new THREE.Color();
  for (let i = 0; i <= n; i++) {
    if (i === 0) tc.set("#4c6b2a");
    else tc.copy(cb).lerp(cu, i / n);
    for (let j = 0; j < seg; j++) w.set([tc.r, tc.g, tc.b], (i * seg + j) * 3);
  }
  g.setAttribute("color", new THREE.BufferAttribute(w, 3));
  return g;
}

function bola(r: number, warna: string, w2?: string, detail = 1): THREE.BufferGeometry {
  const g = detail === 0 ? new THREE.IcosahedronGeometry(r, 0) : new THREE.SphereGeometry(r, 6, 4);
  return warnai(g, w2 ?? warna, warna);
}

/** Ajir bambu tegak. */
function ajir(tinggi: number, x = 0.06, z = 0): THREE.BufferGeometry {
  return warnai(new THREE.CylinderGeometry(0.009, 0.011, tinggi, 4, 1, true).translate(x, tinggi / 2 - 0.05, z), "#8a6a45", "#b39468");
}

// ------------------------------------------------------------------ bibit

/** Bibit: batang pendek dengan dua kotiledon dan satu sampai dua daun sejati. */
export function bibit(o: { tinggi: number; daun: number; profil?: ProfilDaun; c: string; sejati?: number; biji?: number }): THREE.BufferGeometry {
  const r = acak(o.biji ?? 3);
  const bagian: THREE.BufferGeometry[] = [tabung([[0, 0, 0], [0, o.tinggi * 0.5, 0], [0, o.tinggi, 0]], 0.003, 0.002, "#9fb877", "#7da04c", 3)];
  for (const sisi of [0, Math.PI]) {
    bagian.push(taruh(daun({ len: o.daun * 0.7, wid: o.daun * 0.45, lean: 1.2, cup: 0.2, curl: 0.1, profil: "oval", seg: 2, c0: "#a5c46a", c1: "#7aa648" }), [0, o.tinggi, 0], sisi));
  }
  const sejati = o.sejati ?? 2;
  for (let k = 0; k < sejati; k++) {
    bagian.push(
      taruh(
        daun({ len: o.daun, wid: o.daun * 0.55, lean: 0.6 + r() * 0.3, cup: 0.3, curl: 0.15, profil: o.profil ?? "oval", seg: 3, c0: o.c, c1: o.c }),
        [0, o.tinggi * 1.05, 0],
        Math.PI / 2 + k * Math.PI + r() * 0.4,
      ),
    );
  }
  return gabung(bagian);
}

/** Tunas ramping (bawang, padi, jagung muda, jahe): beberapa helai tegak dari satu titik. */
function tunas(n: number, len: number, wid: number, c0: string, c1: string, sebar = 0.25, profil: ProfilDaun = "pita"): THREE.BufferGeometry {
  const bagian: THREE.BufferGeometry[] = [];
  for (let k = 0; k < n; k++) {
    bagian.push(taruh(daun({ len: len * (0.75 + 0.25 * ((k * 7) % 3) / 2), wid, lean: sebar * (0.6 + (k % 3) * 0.3), cup: 0.4, curl: 0.15, profil, seg: 3, c0, c1 }), [0, 0, 0], (k / n) * Math.PI * 2 + k * 0.7));
  }
  return gabung(bagian);
}

// ------------------------------------------------------------------ sayur daun

/** Roset sayur daun (pakcoy, sawi, selada) dengan tangkai bisa berwarna lain. */
export function roset(o: Omit<OpsiDaun, "lean"> & { n: number; lean: number; dalam?: number; biji?: number }): THREE.BufferGeometry {
  const r = acak(o.biji ?? 5);
  const bagian: THREE.BufferGeometry[] = [];
  for (let k = 0; k < o.n; k++) {
    const g = daun({ ...o, len: o.len * (0.85 + r() * 0.2), lean: o.lean + (r() - 0.5) * 0.25 });
    g.rotateY((k / o.n) * Math.PI * 2 + r() * 0.3);
    bagian.push(g);
  }
  const dalam = o.dalam ?? 3;
  for (let k = 0; k < dalam; k++) {
    const g = daun({ ...o, len: o.len * 0.65, wid: o.wid * 0.8, lean: o.lean * 0.4, curl: (o.curl ?? 0.2) * 0.3 });
    g.rotateY((k / dalam) * Math.PI * 2 + 0.6);
    bagian.push(g);
  }
  return gabung(bagian);
}

/** Batang tegak berdaun berseling (bayam, kangkung). */
function tegak(o: { tinggi: number; nDaun: number; len: number; wid: number; profil: ProfilDaun; c0: string; c1: string; batang: string; cabang?: number; biji: number }): THREE.BufferGeometry {
  const r = acak(o.biji);
  const bagian: THREE.BufferGeometry[] = [];
  const nBatang = o.cabang ?? 1;
  for (let b = 0; b < nBatang; b++) {
    const a = (b / nBatang) * Math.PI * 2 + r();
    const miring = nBatang > 1 ? 0.12 + r() * 0.15 : 0;
    const ujung: V3 = [Math.cos(a) * o.tinggi * miring, o.tinggi, Math.sin(a) * o.tinggi * miring];
    bagian.push(tabung([[0, 0, 0], [ujung[0] * 0.4, o.tinggi * 0.5, ujung[2] * 0.4], ujung], 0.005, 0.0025, o.batang, o.batang, 3));
    for (let k = 0; k < o.nDaun; k++) {
      const s = 0.25 + (0.75 * k) / Math.max(1, o.nDaun - 1);
      const skala = 1.05 - 0.45 * s;
      const g = daun({ len: o.len * skala, wid: o.wid * skala, lean: 1.0 - s * 0.45, cup: 0.3, curl: 0.25, profil: o.profil, tangkai: 0.25, seg: 4, c0: o.c0, c1: o.c1, ct: o.batang });
      g.rotateY(k * 2.4 + a);
      g.translate(ujung[0] * s, o.tinggi * s, ujung[2] * s);
      bagian.push(g);
    }
  }
  return gabung(bagian);
}

/** Kubis dan kembang kol: daun luar lebar yang membuka, krop atau bunga di tengah. */
function kepala(o: { fase: 1 | 2 | 3; krop: "kubis" | "kol" }): THREE.BufferGeometry {
  const kubis = o.krop === "kubis";
  const daunLuar = kubis ? { c0: "#9dbf9a", c1: "#4f7d62" } : { c0: "#97b88a", c1: "#4a7350" };
  const ukuran = o.fase === 1 ? 0.6 : 1;
  const bagian: THREE.BufferGeometry[] = [
    roset({
      n: o.fase === 1 ? 6 : 9,
      len: 0.3 * ukuran,
      wid: 0.3 * ukuran,
      lean: kubis ? 1.15 : 0.85,
      cup: 0.55,
      curl: 0.12,
      ruff: 0.06,
      profil: "bulat",
      tangkai: 0.18,
      seg: 5,
      dalam: 0,
      biji: 9,
      ...daunLuar,
      ct: "#c9dcc0",
    }),
  ];
  if (o.fase >= 2) {
    // daun pembungkus yang mulai menutup
    if (kubis || o.fase === 2)
      bagian.push(
        roset({ n: 5, len: 0.2, wid: 0.22, lean: 0.55, cup: 0.85, curl: -0.15, profil: "bulat", seg: 4, dalam: 0, biji: 4, c0: "#bcd6a8", c1: "#7fa86f" }),
      );
    if (kubis) {
      const r = o.fase === 3 ? 0.11 : 0.075;
      bagian.push(putar([[0.001, 0], [r * 0.7, r * 0.15], [r, r * 0.7], [r * 0.95, r * 1.2], [r * 0.55, r * 1.6], [0.001, r * 1.7]], 9, "#b7d39b", "#dfecc7").translate(0, 0.02, 0));
    } else if (o.fase === 3) {
      // massa bunga kembang kol: belahan bola bergelombang krem
      const g = new THREE.SphereGeometry(0.12, 10, 5, 0, Math.PI * 2, 0, Math.PI / 2);
      const p = g.attributes.position;
      for (let i = 0; i < p.count; i++) {
        const k = 1 + 0.08 * Math.sin(p.getX(i) * 90) * Math.sin(p.getZ(i) * 90);
        p.setXYZ(i, p.getX(i) * k, p.getY(i) * 0.75 * k, p.getZ(i) * k);
      }
      bagian.push(warnai(g.translate(0, 0.07, 0), "#e9dfbf", "#f6f0dc"));
    }
  }
  return gabung(bagian);
}

// ------------------------------------------------------------------ semak berbuah

interface OpsiSemak {
  tinggi: number;
  /** Tinggi percabangan pertama, fraksi tinggi. */
  cabangDi: number;
  cabang: number;
  daunPerCabang: number;
  daun: (s: number) => THREE.BufferGeometry;
  batang: string;
  ajir?: boolean;
  buah?: { n: number; buat: (k: number) => THREE.BufferGeometry; gantung: boolean };
  bunga?: { n: number; warna: string };
  biji: number;
}

/** Semak bercabang: batang utama, cabang menggarpu, daun sepanjang cabang, buah menggantung. */
function semak(o: OpsiSemak): THREE.BufferGeometry {
  const r = acak(o.biji);
  const bagian: THREE.BufferGeometry[] = [];
  const h0 = o.tinggi * o.cabangDi;
  bagian.push(tabung([[0, 0, 0], [0, h0 * 0.5, 0], [0, h0, 0]], 0.012 * o.tinggi + 0.004, 0.008 * o.tinggi + 0.003, o.batang, o.batang, 4));
  if (o.ajir) bagian.push(ajir(o.tinggi * 1.15));
  const ujung: { p: V3; a: number }[] = [];
  for (let c = 0; c < o.cabang; c++) {
    const a = (c / o.cabang) * Math.PI * 2 + r() * 0.5;
    const jari = o.tinggi * (0.18 + r() * 0.1);
    const p1: V3 = [Math.cos(a) * jari * 0.5, h0 + (o.tinggi - h0) * 0.45, Math.sin(a) * jari * 0.5];
    const p2: V3 = [Math.cos(a) * jari, o.tinggi * (0.9 + r() * 0.1), Math.sin(a) * jari];
    bagian.push(tabung([[0, h0, 0], p1, p2], 0.006 * o.tinggi + 0.003, 0.002, o.batang, "#7da04c", 3));
    ujung.push({ p: p2, a });
    for (let k = 0; k < o.daunPerCabang; k++) {
      const s = 0.2 + (0.8 * k) / Math.max(1, o.daunPerCabang - 1);
      const x = (s < 0.5 ? p1[0] * s * 2 : p1[0] + (p2[0] - p1[0]) * (s - 0.5) * 2);
      const y = h0 + (p2[1] - h0) * s;
      const z = (s < 0.5 ? p1[2] * s * 2 : p1[2] + (p2[2] - p1[2]) * (s - 0.5) * 2);
      const g = o.daun(s);
      g.rotateY(a + (k % 2 ? 1.3 : -1.3) + (r() - 0.5) * 0.6);
      g.translate(x, y, z);
      bagian.push(g);
    }
  }
  // daun pucuk di tengah
  for (let k = 0; k < 3; k++) bagian.push(taruh(o.daun(1), [0, o.tinggi * 0.95, 0], k * 2.1));
  if (o.bunga) {
    for (let k = 0; k < o.bunga.n; k++) {
      const u = ujung[k % ujung.length];
      bagian.push(bola(0.012, o.bunga.warna, "#f4f1e2", 0).translate(u.p[0] * (0.8 + r() * 0.2), u.p[1] + 0.01, u.p[2] * (0.8 + r() * 0.2)));
    }
  }
  if (o.buah) {
    for (let k = 0; k < o.buah.n; k++) {
      const u = ujung[k % ujung.length];
      const s = 0.35 + r() * 0.55;
      const x = u.p[0] * s + (r() - 0.5) * 0.04;
      const y = h0 + (u.p[1] - h0) * s * 0.9;
      const z = u.p[2] * s + (r() - 0.5) * 0.04;
      const g = o.buah.buat(k);
      g.rotateY(r() * Math.PI * 2);
      if (!o.buah.gantung) g.translate(0, 0.02, 0);
      bagian.push(g.translate(x, y, z));
    }
  }
  return gabung(bagian);
}

/** Tanaman merambat di ajir tinggi (mentimun, buncis, kacang panjang). */
function rambat(o: {
  tinggi: number;
  daun: () => THREE.BufferGeometry;
  nDaun: number;
  buah?: { n: number; buat: () => THREE.BufferGeometry };
  bunga?: string;
  biji: number;
}): THREE.BufferGeometry {
  const r = acak(o.biji);
  const bagian: THREE.BufferGeometry[] = [ajir(Math.max(o.tinggi * 1.1, 0.5), 0, 0)];
  // sulur membelit ajir
  const titik: V3[] = [];
  const putaran = o.tinggi / 0.35;
  for (let i = 0; i <= 10; i++) {
    const s = i / 10;
    const a = s * putaran * Math.PI * 2;
    titik.push([Math.cos(a) * 0.035, s * o.tinggi, Math.sin(a) * 0.035]);
  }
  bagian.push(tabung(titik, 0.004, 0.002, "#6f9a45", "#8ab35a", 3));
  for (let k = 0; k < o.nDaun; k++) {
    const s = 0.06 + (0.92 * k) / Math.max(1, o.nDaun - 1);
    const a = k * 2.4 + r() * 0.5;
    const jauh = 0.05 + r() * 0.07;
    const g = o.daun();
    g.rotateY(a);
    g.translate(Math.cos(a) * jauh, s * o.tinggi, Math.sin(a) * jauh);
    bagian.push(g);
  }
  if (o.bunga) {
    for (let k = 0; k < 3; k++) bagian.push(bola(0.012, o.bunga, o.bunga, 0).translate((r() - 0.5) * 0.12, o.tinggi * (0.5 + r() * 0.4), (r() - 0.5) * 0.12));
  }
  if (o.buah) {
    for (let k = 0; k < o.buah.n; k++) {
      const a = r() * Math.PI * 2;
      bagian.push(o.buah.buat().translate(Math.cos(a) * 0.1, o.tinggi * (0.25 + r() * 0.6), Math.sin(a) * 0.1));
    }
  }
  return gabung(bagian);
}

// ------------------------------------------------------------------ menjalar di tanah

/** Semangka dan melon: sulur menjalar di tanah dengan daun bercangap, buah di tanah. */
function jalar(o: { panjang: number; nSulur: number; daunLen: number; buah?: { r: number; c0: string; c1: string; lonjong: number; belang?: string; jala?: string }; bunga?: boolean; biji: number }): THREE.BufferGeometry {
  const r = acak(o.biji);
  const bagian: THREE.BufferGeometry[] = [];
  const cD = { c0: "#6f9a4a", c1: "#3f6b34" };
  for (let s = 0; s < o.nSulur; s++) {
    const a = (s / o.nSulur) * Math.PI * 2 + r() * 0.6;
    const titik: V3[] = [];
    for (let i = 0; i <= 4; i++) {
      const t = i / 4;
      const b = a + Math.sin(t * 3 + s) * 0.35;
      titik.push([Math.cos(b) * o.panjang * t, 0.02 + 0.02 * Math.sin(t * 5), Math.sin(b) * o.panjang * t]);
    }
    bagian.push(tabung(titik, 0.005, 0.003, "#7a9a4a", "#93b35e", 3));
    const nDaun = Math.max(2, Math.round(o.panjang / 0.12));
    for (let k = 1; k <= nDaun; k++) {
      const t = k / (nDaun + 0.5);
      const p = titik[Math.min(4, Math.round(t * 4))];
      const g = daun({ len: o.daunLen * (1.1 - t * 0.3), wid: o.daunLen * 0.9, lean: 0.55 + r() * 0.4, cup: 0.25, curl: 0.1, profil: "menjari", gerigi: 0.6, tangkai: 0.3, seg: 4, ...cD, ct: "#7a9a4a" });
      g.rotateY(r() * Math.PI * 2);
      bagian.push(g.translate(p[0], 0.01, p[2]));
    }
  }
  if (o.bunga) for (let k = 0; k < 3; k++) bagian.push(bola(0.012, "#f2d23a", "#f2d23a", 0).translate((r() - 0.5) * o.panjang, 0.06, (r() - 0.5) * o.panjang));
  if (o.buah) {
    const b = o.buah;
    const g = new THREE.SphereGeometry(b.r, 12, 8);
    g.scale(b.lonjong, 0.9, 1);
    const p = g.attributes.position;
    const w = new Float32Array(p.count * 3);
    const c0 = new THREE.Color(b.c0);
    const c1 = new THREE.Color(b.c1);
    const cb = new THREE.Color(b.belang ?? b.c0);
    const tc = new THREE.Color();
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i);
      const y = p.getY(i);
      const z = p.getZ(i);
      const sudut = Math.atan2(z, y);
      tc.copy(c0).lerp(c1, Math.max(0, -y / b.r)); // bagian bawah yang menyentuh tanah lebih pucat
      if (b.belang) tc.lerp(cb, Math.sin(sudut * 8) > 0.2 ? 0.75 : 0);
      if (b.jala) tc.lerp(new THREE.Color(b.jala), Math.abs(Math.sin(x * 140) * Math.sin(sudut * 9)) > 0.75 ? 0.6 : 0);
      w.set([tc.r, tc.g, tc.b], i * 3);
    }
    g.setAttribute("color", new THREE.BufferAttribute(w, 3));
    bagian.push(g.translate(o.panjang * 0.45, b.r * 0.8, 0.05));
  }
  return gabung(bagian);
}

// ------------------------------------------------------------------ rumput dan umbi

/** Rumpun padi: banyak anakan, malai merunduk menguning saat panen. */
function padi(fase: 1 | 2 | 3): THREE.BufferGeometry {
  const r = acak(21);
  const bagian: THREE.BufferGeometry[] = [];
  const tinggi = fase === 1 ? 0.45 : 0.85;
  const n = fase === 1 ? 7 : 12;
  const cDaun = fase === 3 ? { c0: "#a8a24a", c1: "#d6c46a" } : { c0: "#5f8f3a", c1: "#8fbf55" };
  for (let k = 0; k < n; k++) {
    const a = (k / n) * Math.PI * 2 + r() * 0.4;
    const miring = 0.08 + r() * 0.15;
    const h = tinggi * (0.85 + r() * 0.15);
    bagian.push(taruh(daun({ len: h, wid: 0.012, lean: miring, cup: 0.4, curl: 0.25, profil: "pita", seg: 3, ...cDaun }), [0, 0, 0], a));
    if (fase >= 2 && k % 2 === 0) {
      // malai: tangkai melengkung dengan butir di ujung
      const ujungY = h * 1.05;
      const titik: V3[] = [
        [0, 0, 0],
        [Math.cos(a) * h * miring * 0.6, ujungY * 0.7, Math.sin(a) * h * miring * 0.6],
        [Math.cos(a) * h * (miring + 0.05), ujungY, Math.sin(a) * h * (miring + 0.05)],
        [Math.cos(a) * h * (miring + 0.18), ujungY - (fase === 3 ? 0.14 : 0.04), Math.sin(a) * h * (miring + 0.18)],
      ];
      const warna = fase === 3 ? "#d9b84a" : "#9fbf5a";
      bagian.push(tabung(titik, 0.003, 0.006, "#8aa84f", warna, 3));
    }
  }
  return gabung(bagian);
}

/** Jagung: batang tinggi, daun panjang melengkung, tongkol berkelobot dan bunga jantan. */
function jagung(fase: 1 | 2 | 3): THREE.BufferGeometry {
  const tinggi = fase === 1 ? 0.6 : 1.9;
  const nDaun = fase === 1 ? 5 : 10;
  const kering = fase === 3;
  const cD = kering ? { c0: "#9a9a55", c1: "#c9b878" } : { c0: "#5f8f3a", c1: "#93bd5a" };
  const bagian: THREE.BufferGeometry[] = [tabung([[0, 0, 0], [0, tinggi * 0.5, 0], [0, tinggi, 0]], 0.016, 0.008, kering ? "#a59a5a" : "#7f9f4a", kering ? "#c4b373" : "#9bb860", 5)];
  for (let k = 0; k < nDaun; k++) {
    const s = (k + 0.6) / nDaun;
    const g = daun({ len: (fase === 1 ? 0.45 : 0.8) * (1 - Math.abs(s - 0.45) * 0.6), wid: 0.07, lean: 0.75 + s * 0.3, cup: 0.25, curl: 0.55, profil: "lanset", seg: 5, ...cD });
    g.rotateY(k * Math.PI + (k % 3) * 0.25);
    bagian.push(g.translate(0, tinggi * s * 0.92, 0));
  }
  if (fase >= 2) {
    // bunga jantan di pucuk
    for (let k = 0; k < 5; k++) {
      const a = (k / 5) * Math.PI * 2;
      bagian.push(tabung([[0, tinggi, 0], [Math.cos(a) * 0.06, tinggi + 0.12, Math.sin(a) * 0.06], [Math.cos(a) * 0.12, tinggi + 0.14, Math.sin(a) * 0.12]], 0.003, 0.002, "#c7b46a", kering ? "#b59a5a" : "#e0cf88", 3));
    }
    // tongkol berkelobot dengan rambut
    const tongkol = putar([[0.001, 0], [0.028, 0.03], [0.032, 0.12], [0.02, 0.2], [0.001, 0.23]], 6, kering ? "#c9b27a" : "#8fb35a", kering ? "#d9c58a" : "#b7d07a");
    tongkol.rotateZ(-0.45);
    bagian.push(tongkol.translate(0.03, tinggi * 0.5, 0));
    bagian.push(tabung([[0.12, tinggi * 0.5 + 0.2, 0], [0.16, tinggi * 0.5 + 0.24, 0.01]], 0.006, 0.003, "#b0743a", "#8a4a2a", 3));
  }
  return gabung(bagian);
}

/** Bawang: daun tabung atau pita dari pangkal, umbi tampak di permukaan. */
function bawang(o: { n: number; len: number; tebal: number; umbi?: { r: number; warna: string; n: number }; pangkal: string; c: string; pipih?: boolean; biji: number }): THREE.BufferGeometry {
  const r = acak(o.biji);
  const bagian: THREE.BufferGeometry[] = [];
  const nUmbi = o.umbi?.n ?? 1;
  for (let u = 0; u < nUmbi; u++) {
    const a0 = (u / nUmbi) * Math.PI * 2;
    const ox = nUmbi > 1 ? Math.cos(a0) * 0.03 : 0;
    const oz = nUmbi > 1 ? Math.sin(a0) * 0.03 : 0;
    if (o.umbi) bagian.push(putar([[0.001, 0], [o.umbi.r, o.umbi.r * 0.6], [o.umbi.r * 0.8, o.umbi.r * 1.3], [o.umbi.r * 0.25, o.umbi.r * 2]], 6, o.umbi.warna, "#e8d0c0").translate(ox, -o.umbi.r * 0.5, oz));
    const per = Math.max(2, Math.round(o.n / nUmbi));
    for (let k = 0; k < per; k++) {
      const a = (k / per) * Math.PI * 2 + r() * 0.5 + a0;
      const len = o.len * (0.75 + r() * 0.3);
      const miring = 0.12 + r() * 0.25;
      const lengkung = 0.15 + r() * 0.2;
      if (o.pipih) {
        bagian.push(taruh(daun({ len, wid: o.tebal * 4, lean: miring, cup: 0.5, curl: lengkung, profil: "pita", seg: 4, c0: o.pangkal, c1: o.c }), [ox, 0, oz], a));
      } else {
        const titik: V3[] = [
          [ox, 0, oz],
          [ox + Math.cos(a) * len * miring * 0.3, len * 0.45, oz + Math.sin(a) * len * miring * 0.3],
          [ox + Math.cos(a) * len * (miring + lengkung * 0.4), len * 0.85, oz + Math.sin(a) * len * (miring + lengkung * 0.4)],
          [ox + Math.cos(a) * len * (miring + lengkung), len * (0.95 - lengkung * 0.3), oz + Math.sin(a) * len * (miring + lengkung)],
        ];
        bagian.push(tabung(titik, o.tebal, o.tebal * 0.35, o.pangkal, o.c, o.tebal < 0.005 ? 3 : 4));
      }
    }
  }
  return gabung(bagian);
}

/** Wortel: daun menyirip halus dari bahu umbi jingga yang menyembul. */
function wortel(fase: 1 | 2 | 3): THREE.BufferGeometry {
  const r = acak(31);
  const n = fase === 1 ? 5 : 8;
  const len = fase === 1 ? 0.18 : 0.32;
  const bagian: THREE.BufferGeometry[] = [];
  for (let k = 0; k < n; k++) {
    const g = daunMajemuk({
      len: len * (0.8 + r() * 0.3),
      pasang: 4,
      lean: 0.25 + r() * 0.35,
      lengkung: 0.3,
      ct: "#6f9a45",
      anak: { len: len * 0.22, wid: len * 0.12, cup: 0.2, curl: 0.2, profil: "menjari", gerigi: 1, seg: 2, c0: "#4f8a3a", c1: "#3d7a30" },
    });
    g.rotateY((k / n) * Math.PI * 2 + r() * 0.4);
    bagian.push(g);
  }
  if (fase === 3) bagian.push(putar([[0.001, -0.05], [0.016, -0.02], [0.019, 0.015], [0.001, 0.02]], 7, "#c8641e", "#e07f2a"));
  return gabung(bagian);
}

/** Jahe: batang semu tegak dengan daun lanset tersusun dua baris. */
function jahe(fase: 1 | 2 | 3): THREE.BufferGeometry {
  const r = acak(41);
  const nBatang = fase === 1 ? 2 : fase === 2 ? 5 : 7;
  const tinggi = fase === 1 ? 0.35 : 0.75;
  const bagian: THREE.BufferGeometry[] = [];
  const cD = fase === 3 ? { c0: "#8aa04a", c1: "#c2b25a" } : { c0: "#4f8a3a", c1: "#6fa850" };
  for (let b = 0; b < nBatang; b++) {
    const a = (b / nBatang) * Math.PI * 2 + r();
    const ox = Math.cos(a) * 0.05;
    const oz = Math.sin(a) * 0.05;
    const h = tinggi * (0.75 + r() * 0.25);
    bagian.push(tabung([[ox, 0, oz], [ox, h * 0.5, oz], [ox * 1.4, h, oz * 1.4]], 0.006, 0.003, "#7a9a4a", "#5f8a3a", 3));
    const nDaun = fase === 1 ? 4 : 7;
    for (let k = 0; k < nDaun; k++) {
      const s = 0.3 + (0.7 * k) / nDaun;
      const g = daun({ len: 0.16, wid: 0.035, lean: 1.0, cup: 0.3, curl: 0.25, profil: "lanset", seg: 3, ...cD });
      g.rotateY(a + (k % 2 ? Math.PI / 2 : -Math.PI / 2));
      bagian.push(g.translate(ox, h * s, oz));
    }
  }
  return gabung(bagian);
}

// ------------------------------------------------------------------ katalog per komoditas

/** Fase tumbuh: 0 bibit, 1 muda, 2 dewasa (berbunga), 3 panen. */
export type Fase = 0 | 1 | 2 | 3;
export const NAMA_FASE = ["Bibit", "Muda", "Dewasa", "Panen"] as const;
/** Batas pertumbuhan (0 sampai 1) awal fase 1, 2, dan 3. */
export const AMBANG_FASE = [0.2, 0.5, 0.85] as const;

/** Fase dan skala dalam fase dari pertumbuhan 0 sampai 1. */
export function faseDari(pertumbuhan: number): { fase: Fase; skala: number } {
  const p = Math.min(1, Math.max(0, pertumbuhan));
  const batas = [0, ...AMBANG_FASE, 1.0001];
  let f = 0;
  while (f < 3 && p >= batas[f + 1]) f++;
  const lokal = (p - batas[f]) / (batas[f + 1] - batas[f]);
  return { fase: f as Fase, skala: 0.75 + 0.25 * Math.min(1, lokal) };
}

type Pembuat = () => THREE.BufferGeometry;
export type EmpatFase = [Pembuat, Pembuat, Pembuat, Pembuat];

const daunCabai = (len: number, wid: number) => (s: number) =>
  daun({ len: len * (1.1 - s * 0.3), wid, lean: 1.05, cup: 0.35, curl: 0.25, profil: "lanset", tangkai: 0.15, seg: 4, c0: "#4f8a35", c1: "#2f6b2a", ct: "#6f9a45" });
const daunTomat = (len: number) => (s: number) =>
  daunMajemuk({ len: len * (1.1 - s * 0.3), pasang: 2, lean: 0.9, lengkung: 0.3, ct: "#6f9a45", anak: { len: len * 0.34, wid: len * 0.2, cup: 0.25, curl: 0.15, profil: "oval", gerigi: 0.8, seg: 3, c0: "#5f9440", c1: "#3c7430" } });
const daunTerung = (s: number) =>
  daun({ len: 0.2 * (1.1 - s * 0.3), wid: 0.13, lean: 1.1, cup: 0.3, curl: 0.25, ruff: 0.08, profil: "oval", tangkai: 0.2, seg: 4, c0: "#7f9e6a", c1: "#4f6f45", ct: "#5a4a5f" });
const daunKentang = (s: number) =>
  daunMajemuk({ len: 0.17 * (1.1 - s * 0.3), pasang: 2, lean: 0.95, lengkung: 0.2, ct: "#6f9a45", anak: { len: 0.06, wid: 0.04, cup: 0.3, curl: 0.1, profil: "oval", seg: 2, c0: "#6aa04a", c1: "#457f38" } });
const daunKedelai = (kuning: boolean) => () => daunTiga(0.07, kuning ? "#b5a84a" : "#6f9a45", kuning ? "#d2b45a" : "#3f7a35", 1.0);

function cabai(o: { len: number; r: number; tinggi: number; nBuah: number; biji: number; daunLen: number; daunWid: number }): EmpatFase {
  const d = daunCabai(o.daunLen, o.daunWid);
  const dasar = { cabangDi: 0.35, cabang: 3, daun: d, batang: "#5f7a3a", ajir: true, biji: o.biji };
  return [
    () => bibit({ tinggi: 0.06, daun: 0.035, profil: "lanset", c: "#4f8a35" }),
    () => semak({ ...dasar, tinggi: o.tinggi * 0.5, cabang: 2, daunPerCabang: 3 }),
    () => semak({ ...dasar, tinggi: o.tinggi, daunPerCabang: 5, bunga: { n: 5, warna: "#f4f1e2" }, buah: { n: Math.round(o.nBuah / 2), buat: () => buahPanjang(o.len, o.r, "#4f8a2a", "#3f7a22"), gantung: true } }),
    () =>
      semak({
        ...dasar,
        tinggi: o.tinggi,
        daunPerCabang: 5,
        buah: { n: o.nBuah, buat: (k) => buahPanjang(o.len * (0.85 + (k % 3) * 0.1), o.r, k % 4 === 0 ? "#e2602a" : "#c62a1d", "#a51c14"), gantung: true },
      }),
  ];
}

const BUAT: Record<string, EmpatFase> = {
  pakcoy: [
    () => bibit({ tinggi: 0.02, daun: 0.03, profil: "bulat", c: "#3f7a35" }),
    () => roset({ n: 5, len: 0.12, wid: 0.075, lean: 0.4, cup: 0.55, curl: 0.18, profil: "bulat", tangkai: 0.4, seg: 4, dalam: 2, c0: "#4f9a45", c1: "#2f7a30", ct: "#eef3e2" }),
    () => roset({ n: 7, len: 0.22, wid: 0.12, lean: 0.34, cup: 0.6, curl: 0.22, profil: "bulat", tangkai: 0.4, seg: 5, dalam: 3, c0: "#4f9a45", c1: "#2f7a30", ct: "#f4f7ea" }),
    () => roset({ n: 8, len: 0.26, wid: 0.14, lean: 0.32, cup: 0.6, curl: 0.22, profil: "bulat", tangkai: 0.4, seg: 5, dalam: 3, c0: "#4f9a45", c1: "#2f7a30", ct: "#f4f7ea" }),
  ],
  sawi: [
    () => bibit({ tinggi: 0.02, daun: 0.03, c: "#5d9c2e" }),
    () => roset({ n: 5, len: 0.15, wid: 0.07, lean: 0.45, cup: 0.3, curl: 0.15, profil: "oval", tangkai: 0.3, ruff: 0.05, seg: 5, dalam: 2, c0: "#a5cf5a", c1: "#6fae3a", ct: "#dcecb8" }),
    () => roset({ n: 7, len: 0.28, wid: 0.12, lean: 0.38, cup: 0.3, curl: 0.18, profil: "oval", tangkai: 0.3, ruff: 0.06, seg: 5, dalam: 3, c0: "#a5cf5a", c1: "#5fa035", ct: "#dcecb8" }),
    () => roset({ n: 8, len: 0.32, wid: 0.13, lean: 0.35, cup: 0.3, curl: 0.2, profil: "oval", tangkai: 0.3, ruff: 0.06, seg: 5, dalam: 3, c0: "#a5cf5a", c1: "#5fa035", ct: "#dcecb8" }),
  ],
  selada_keriting: [
    () => bibit({ tinggi: 0.015, daun: 0.025, c: "#9bca44" }),
    () => roset({ n: 6, len: 0.09, wid: 0.09, lean: 0.9, cup: 0.25, curl: 0.3, ruff: 0.18, profil: "bulat", seg: 5, dalam: 3, c0: "#e6f2c0", c1: "#9bca44" }),
    () => roset({ n: 10, len: 0.15, wid: 0.15, lean: 1.0, cup: 0.2, curl: 0.35, ruff: 0.22, profil: "bulat", seg: 6, dalam: 5, c0: "#ecf5c8", c1: "#8fc23a" }),
    () => roset({ n: 11, len: 0.17, wid: 0.17, lean: 1.05, cup: 0.2, curl: 0.35, ruff: 0.22, profil: "bulat", seg: 6, dalam: 5, c0: "#ecf5c8", c1: "#8fc23a" }),
  ],
  bayam: [
    () => bibit({ tinggi: 0.025, daun: 0.025, c: "#3c7a2c" }),
    () => tegak({ tinggi: 0.12, nDaun: 4, len: 0.07, wid: 0.05, profil: "oval", c0: "#5f9a3a", c1: "#3c7a2c", batang: "#a0b870", biji: 2 }),
    () => tegak({ tinggi: 0.28, nDaun: 7, len: 0.11, wid: 0.075, profil: "oval", c0: "#5f9a3a", c1: "#2f6b2a", batang: "#b0b870", cabang: 2, biji: 3 }),
    () => tegak({ tinggi: 0.32, nDaun: 8, len: 0.12, wid: 0.08, profil: "oval", c0: "#5f9a3a", c1: "#2f6b2a", batang: "#b0b870", cabang: 2, biji: 3 }),
  ],
  kangkung: [
    () => bibit({ tinggi: 0.03, daun: 0.03, profil: "panah", c: "#4a8a35" }),
    () => tegak({ tinggi: 0.14, nDaun: 4, len: 0.08, wid: 0.035, profil: "panah", c0: "#6fa850", c1: "#3f7f30", batang: "#c9d9a0", cabang: 2, biji: 4 }),
    () => tegak({ tinggi: 0.3, nDaun: 6, len: 0.12, wid: 0.045, profil: "panah", c0: "#6fa850", c1: "#3f7f30", batang: "#c9d9a0", cabang: 3, biji: 5 }),
    () => tegak({ tinggi: 0.34, nDaun: 7, len: 0.13, wid: 0.05, profil: "panah", c0: "#6fa850", c1: "#3f7f30", batang: "#c9d9a0", cabang: 3, biji: 5 }),
  ],
  bawang_daun: [
    () => bawang({ n: 2, len: 0.08, tebal: 0.003, pangkal: "#e6ecd8", c: "#5d9a50", biji: 1 }),
    () => bawang({ n: 4, len: 0.28, tebal: 0.008, pangkal: "#eef2e2", c: "#5aa050", biji: 2 }),
    () => bawang({ n: 7, len: 0.5, tebal: 0.011, pangkal: "#f1f4ea", c: "#4f9a48", biji: 3 }),
    () => bawang({ n: 8, len: 0.58, tebal: 0.012, pangkal: "#f1f4ea", c: "#4f9a48", biji: 3 }),
  ],
  bawang_merah: [
    () => bawang({ n: 3, len: 0.07, tebal: 0.002, umbi: { r: 0.012, warna: "#b0605a", n: 1 }, pangkal: "#c98a8a", c: "#6a9a4f", biji: 4 }),
    () => bawang({ n: 8, len: 0.22, tebal: 0.003, umbi: { r: 0.012, warna: "#b0605a", n: 2 }, pangkal: "#c98a8a", c: "#5f9a4a", biji: 5 }),
    () => bawang({ n: 12, len: 0.36, tebal: 0.0035, umbi: { r: 0.016, warna: "#b0605a", n: 3 }, pangkal: "#c98a8a", c: "#5f9a4a", biji: 6 }),
    () => bawang({ n: 12, len: 0.3, tebal: 0.0035, umbi: { r: 0.022, warna: "#a8504a", n: 3 }, pangkal: "#c9a07a", c: "#b5ad5a", biji: 6 }),
  ],
  bawang_putih: [
    () => bawang({ n: 2, len: 0.08, tebal: 0.003, pipih: true, pangkal: "#e8eadc", c: "#6a9a4f", biji: 7 }),
    () => bawang({ n: 4, len: 0.25, tebal: 0.004, pipih: true, pangkal: "#e8eadc", c: "#5f9a4a", biji: 8 }),
    () => bawang({ n: 7, len: 0.42, tebal: 0.005, pipih: true, umbi: { r: 0.015, warna: "#e6e2d2", n: 1 }, pangkal: "#e8eadc", c: "#5a8f48", biji: 9 }),
    () => bawang({ n: 7, len: 0.36, tebal: 0.005, pipih: true, umbi: { r: 0.024, warna: "#efe9da", n: 1 }, pangkal: "#d9d2b0", c: "#b5a85a", biji: 9 }),
  ],
  kubis: [() => bibit({ tinggi: 0.02, daun: 0.035, profil: "bulat", c: "#7fa38a" }), () => kepala({ fase: 1, krop: "kubis" }), () => kepala({ fase: 2, krop: "kubis" }), () => kepala({ fase: 3, krop: "kubis" })],
  kembang_kol: [() => bibit({ tinggi: 0.02, daun: 0.035, profil: "oval", c: "#7f9f7a" }), () => kepala({ fase: 1, krop: "kol" }), () => kepala({ fase: 2, krop: "kol" }), () => kepala({ fase: 3, krop: "kol" })],
  cabai_merah_keriting: cabai({ len: 0.11, r: 0.007, tinggi: 0.75, nBuah: 16, biji: 3, daunLen: 0.1, daunWid: 0.04 }),
  cabai_rawit: cabai({ len: 0.035, r: 0.005, tinggi: 0.65, nBuah: 18, biji: 4, daunLen: 0.065, daunWid: 0.026 }),
  tomat: [
    () => bibit({ tinggi: 0.06, daun: 0.04, profil: "oval", c: "#4f8a35" }),
    () => semak({ tinggi: 0.4, cabangDi: 0.3, cabang: 2, daunPerCabang: 2, daun: daunTomat(0.16), batang: "#6f8f45", ajir: true, biji: 5 }),
    () =>
      semak({ tinggi: 0.95, cabangDi: 0.3, cabang: 3, daunPerCabang: 2, daun: daunTomat(0.24), batang: "#6f8f45", ajir: true, biji: 5, bunga: { n: 4, warna: "#f2d23a" }, buah: { n: 6, buat: () => bola(0.026, "#6f9a3a", "#8fb24a"), gantung: true } }),
    () =>
      semak({
        tinggi: 0.95,
        cabangDi: 0.3,
        cabang: 3,
        daunPerCabang: 2,
        daun: daunTomat(0.24),
        batang: "#6f8f45",
        ajir: true,
        biji: 5,
        buah: { n: 8, buat: (k) => bola(0.03, k % 3 === 0 ? "#e0802a" : "#d8381f", k % 3 === 0 ? "#c9a03a" : "#b5281a").scale(1, 0.85, 1), gantung: true },
      }),
  ],
  terung: [
    () => bibit({ tinggi: 0.05, daun: 0.045, profil: "oval", c: "#5f7f45" }),
    () => semak({ tinggi: 0.35, cabangDi: 0.35, cabang: 2, daunPerCabang: 2, daun: daunTerung, batang: "#5a4a5f", biji: 6 }),
    () => semak({ tinggi: 0.8, cabangDi: 0.35, cabang: 3, daunPerCabang: 3, daun: daunTerung, batang: "#5a4a5f", biji: 6, bunga: { n: 4, warna: "#9a7ac0" } }),
    () =>
      semak({ tinggi: 0.8, cabangDi: 0.35, cabang: 3, daunPerCabang: 3, daun: daunTerung, batang: "#5a4a5f", biji: 6, buah: { n: 5, buat: () => buahPanjang(0.17, 0.026, "#4a2350", "#5e2c66", 0.3, 7), gantung: true } }),
  ],
  mentimun: [
    () => bibit({ tinggi: 0.05, daun: 0.045, profil: "hati", c: "#5f9440" }),
    () => rambat({ tinggi: 0.5, nDaun: 6, daun: () => daun({ len: 0.15, wid: 0.17, lean: 1.25, cup: 0.3, curl: 0.15, profil: "menjari", gerigi: 0.5, tangkai: 0.3, seg: 4, c0: "#6f9a4a", c1: "#3f7a34", ct: "#7a9a4a" }), biji: 7 }),
    () => rambat({ tinggi: 1.5, nDaun: 15, daun: () => daun({ len: 0.2, wid: 0.23, lean: 1.25, cup: 0.3, curl: 0.15, profil: "menjari", gerigi: 0.5, tangkai: 0.3, seg: 4, c0: "#6f9a4a", c1: "#3f7a34", ct: "#7a9a4a" }), bunga: "#f2d23a", biji: 7 }),
    () =>
      rambat({
        tinggi: 1.5,
        nDaun: 9,
        daun: () => daun({ len: 0.2, wid: 0.23, lean: 1.25, cup: 0.3, curl: 0.15, profil: "menjari", gerigi: 0.5, tangkai: 0.3, seg: 4, c0: "#6f9a4a", c1: "#3f7a34", ct: "#7a9a4a" }),
        buah: { n: 4, buat: () => buahPanjang(0.18, 0.022, "#4f7a2a", "#8faa4a", 0.1, 6) },
        biji: 7,
      }),
  ],
  buncis: [
    () => bibit({ tinggi: 0.06, daun: 0.045, profil: "hati", c: "#5f9440", sejati: 2 }),
    () => rambat({ tinggi: 0.5, nDaun: 6, daun: () => daunTiga(0.1, "#7fa850", "#3f7a35", 1.15), biji: 8 }),
    () => rambat({ tinggi: 1.6, nDaun: 15, daun: () => daunTiga(0.13, "#7fa850", "#3f7a35", 1.15), bunga: "#f0eee0", biji: 8 }),
    () => rambat({ tinggi: 1.6, nDaun: 15, daun: () => daunTiga(0.13, "#7fa850", "#3f7a35", 1.15), buah: { n: 10, buat: () => buahPanjang(0.13, 0.005, "#5f9a3a", "#4f8a2a", 0.15, 4) }, biji: 8 }),
  ],
  kacang_panjang: [
    () => bibit({ tinggi: 0.06, daun: 0.045, profil: "lanset", c: "#5f9440", sejati: 2 }),
    () => rambat({ tinggi: 0.55, nDaun: 6, daun: () => daunTiga(0.1, "#7fa850", "#3f7a35", 1.15), biji: 9 }),
    () => rambat({ tinggi: 1.8, nDaun: 15, daun: () => daunTiga(0.13, "#7fa850", "#3f7a35", 1.15), bunga: "#b9a0d8", biji: 9 }),
    () => rambat({ tinggi: 1.8, nDaun: 15, daun: () => daunTiga(0.13, "#7fa850", "#3f7a35", 1.15), buah: { n: 8, buat: () => buahPanjang(0.4, 0.004, "#6fa040", "#5f9a3a", 0.35, 4) }, biji: 9 }),
  ],
  kentang: [
    () => bibit({ tinggi: 0.04, daun: 0.04, profil: "oval", c: "#4f7f3a", sejati: 3 }),
    () => semak({ tinggi: 0.25, cabangDi: 0.15, cabang: 3, daunPerCabang: 2, daun: daunKentang, batang: "#5f7a3a", biji: 10 }),
    () => semak({ tinggi: 0.45, cabangDi: 0.15, cabang: 3, daunPerCabang: 3, daun: daunKentang, batang: "#5f7a3a", biji: 10, bunga: { n: 6, warna: "#d8c8ec" } }),
    () => semak({ tinggi: 0.42, cabangDi: 0.15, cabang: 3, daunPerCabang: 3, daun: (s) => recolor(daunKentang(s), "#9a9a4a", "#c2b060"), batang: "#8a8a4a", biji: 10 }),
  ],
  wortel: [() => bibit({ tinggi: 0.02, daun: 0.02, profil: "pita", c: "#4f8a3a" }), () => wortel(1), () => wortel(2), () => wortel(3)],
  jahe: [() => tunas(3, 0.12, 0.02, "#7a9a4a", "#4f8a3a", 0.3, "lanset"), () => jahe(1), () => jahe(2), () => jahe(3)],
  padi_sawah: [() => tunas(4, 0.15, 0.008, "#8fbf55", "#6f9f45", 0.35), () => padi(1), () => padi(2), () => padi(3)],
  jagung: [() => tunas(3, 0.15, 0.025, "#7fa84a", "#5f8f3a", 0.5, "lanset"), () => jagung(1), () => jagung(2), () => jagung(3)],
  kedelai: [
    () => bibit({ tinggi: 0.05, daun: 0.03, profil: "oval", c: "#5f9440" }),
    () => semak({ tinggi: 0.25, cabangDi: 0.3, cabang: 3, daunPerCabang: 2, daun: daunKedelai(false), batang: "#6f8a45", biji: 12 }),
    () => semak({ tinggi: 0.55, cabangDi: 0.25, cabang: 3, daunPerCabang: 3, daun: daunKedelai(false), batang: "#6f8a45", biji: 12, bunga: { n: 6, warna: "#c9a8e0" } }),
    () => semak({ tinggi: 0.55, cabangDi: 0.25, cabang: 3, daunPerCabang: 3, daun: daunKedelai(true), batang: "#a08a4a", biji: 12, buah: { n: 9, buat: () => buahPanjang(0.04, 0.006, "#9a8a4a", "#b59a5a", 0.1, 4), gantung: false } }),
  ],
  semangka: [
    () => bibit({ tinggi: 0.03, daun: 0.04, profil: "menjari", c: "#4f7f3a" }),
    () => jalar({ panjang: 0.3, nSulur: 3, daunLen: 0.08, biji: 13 }),
    () => jalar({ panjang: 0.7, nSulur: 4, daunLen: 0.11, bunga: true, biji: 13 }),
    () => jalar({ panjang: 0.7, nSulur: 4, daunLen: 0.11, buah: { r: 0.13, c0: "#2f5d2a", c1: "#cfd89a", lonjong: 1.35, belang: "#5f8f45" }, biji: 13 }),
  ],
  melon: [
    () => bibit({ tinggi: 0.03, daun: 0.04, profil: "menjari", c: "#5f8a40" }),
    () => jalar({ panjang: 0.28, nSulur: 3, daunLen: 0.08, biji: 14 }),
    () => jalar({ panjang: 0.6, nSulur: 4, daunLen: 0.1, bunga: true, biji: 14 }),
    () => jalar({ panjang: 0.6, nSulur: 4, daunLen: 0.1, buah: { r: 0.09, c0: "#c9c38a", c1: "#e2dcab", lonjong: 1.05, jala: "#efe8c8" }, biji: 14 }),
  ],
};

/** Ganti warna geometri dengan gradasi baru menurut tinggi (daun menguning saat panen). */
function recolor(g: THREE.BufferGeometry, c0: string, c1: string): THREE.BufferGeometry {
  return warnai(g, c0, c1);
}

/** Pembuat geometri empat fase untuk satu komoditas. */
export function empatFase(komoditas: string): EmpatFase {
  return BUAT[komoditas] ?? BUAT.pakcoy;
}

export const KOMODITAS_TANAMAN = Object.keys(BUAT);
