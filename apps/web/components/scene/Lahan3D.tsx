"use client";

// Scene 3D lahan (FR-701 sampai FR-707).
// Realistis: langit fisik, tanah bertekstur mengikuti kontur, bedengan bermulsa perak,
// tanaman per helai daun lewat InstancedMesh, pepohonan dan ladang sekitar.
// Data: bedengan netral, komoditas disorot green-500, terpilih green-700, bermasalah diarsir.
// Render on-demand: scene hanya berubah karena minggu, kamera, pilihan, atau skenario.

import { OrbitControls } from "@react-three/drei";
import { Canvas, type ThreeEvent, useThree } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import type { BedenganScene, SceneSpec } from "@/lib/api";
import { slotTanaman } from "@/lib/penempatan";
import { type KeadaanBedengan, indeksPenanaman, keadaan, keThree } from "@/lib/scene";
import { adaTerrain, dasar, permukaanLahan, tinggiDi } from "@/lib/terrain";
import { gambarKanvas } from "@/lib/unduh";
import { acak } from "./acak";
import { bentukTanaman } from "./bentuk";
import { profilBedengan, tajuk } from "./geometri";
import { Lingkungan } from "./Lingkungan";
import { faseDari } from "./tanaman";
import { teksturArsir, teksturMulsa, teksturTanah } from "./tekstur";
import { DUNIA, token } from "./warna";

/** Mengambil gambar scene saat ini sebagai data URL JPEG, atau null bila gagal. */
export type PengambilGambar = () => string | null;

export type Tampilan = "realistis" | "data";
export type Sudut = "perspektif" | "dekat" | "atas";

export interface Lahan3DProps {
  spec: SceneSpec;
  minggu: number;
  tampilan: Tampilan;
  sudut: Sudut;
  terpilih: string[];
  sorotKomoditas: string | null;
  onPilih: (kode: string, tambah: boolean) => void;
  /** Menerima fungsi pengambil gambar untuk laporan PDF (FR-901), null saat scene dilepas. */
  onPengambil?: (f: PengambilGambar | null) => void;
}

const TINGGI_GUNDUKAN = 0.22; // Realistis
const TINGGI_BALOK = 0.25; // Data
const TINGGI_TANAMAN_DATA = 0.6;
// Batas tanaman Realistis dihitung dari anggaran segitiga, bukan jumlah tetap: aset berdaun
// banyak (buncis, tomat, cabai sampai 1.300 segitiga) mendapat jumlah tanaman lebih sedikit.
const ANGGARAN_SEGITIGA = 16_000_000;
const MIN_TANAMAN = 10_000;
const MAKS_TANAMAN = 40_000;
const ANGGARAN_BAYANGAN = 3_000_000; // di atas ini tanaman tidak menebar bayangan

interface PosisiBedengan {
  x: number;
  z: number;
  h: number; // tinggi titik tengah
  rot: number; // putaran terhadap barat-timur
  pitch: number; // kemiringan sepanjang bedengan, mengikuti kontur
  panjang: number;
  ha: number; // tinggi ujung x0
  hb: number; // tinggi ujung x1
}

function posisiBedengan(b: BedenganScene, t: SceneSpec["terrain"], nol: number): PosisiBedengan {
  const sud = (b.sudut_deg * Math.PI) / 180;
  const keLokal = (xr: number): [number, number] => [xr * Math.cos(sud) - b.y * Math.sin(sud), xr * Math.sin(sud) + b.y * Math.cos(sud)];
  const [x, y] = keLokal((b.x0 + b.x1) / 2);
  const [xa, ya] = keLokal(b.x0);
  const [xb, yb] = keLokal(b.x1);
  const ha = tinggiDi(t, xa, ya, nol);
  const hb = tinggiDi(t, xb, yb, nol);
  const [tx, tz] = keThree(x, y);
  return { x: tx, z: tz, h: (ha + hb) / 2, rot: sud, pitch: Math.atan2(hb - ha, b.x1 - b.x0), panjang: b.x1 - b.x0, ha, hb };
}

/** Rotasi bedengan: putar di sumbu tegak lalu miring sepanjang sumbu panjangnya. */
function rotasiBedengan(pos: PosisiBedengan, q: THREE.Quaternion): THREE.Quaternion {
  return q.setFromEuler(new THREE.Euler(0, pos.rot, pos.pitch, "YZX"));
}

/** Tinggi permukaan gundukan pada posisi melintang u (-0,5 sampai 0,5), sesuai profilBedengan. */
function tinggiGundukan(u: number): number {
  const a = Math.min(1, Math.abs(u) / 0.45);
  return TINGGI_GUNDUKAN * (0.65 + 0.2 * (1 - a * a));
}

function bermasalah(k: KeadaanBedengan): boolean {
  return k.status !== "aktif" || k.rusak;
}

// ------------------------------------------------------------------ tanah dan batas

function Tanah({ spec, tampilan }: { spec: SceneSpec; tampilan: Tampilan }) {
  const geometri = useMemo(() => {
    let g: THREE.BufferGeometry;
    if (adaTerrain(spec.terrain)) {
      g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(permukaanLahan(spec.terrain, spec.lahan.batas_lokal), 3));
    } else {
      const s = new THREE.Shape();
      spec.lahan.batas_lokal.forEach(([x, y], i) => (i === 0 ? s.moveTo(x, y) : s.lineTo(x, y)));
      s.closePath();
      g = new THREE.ShapeGeometry(s).rotateX(-Math.PI / 2);
    }
    // UV dari koordinat dunia: tekstur tanah berulang tiap 3 m tanpa peregangan.
    const p = g.attributes.position;
    const uv = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i++) uv.set([p.getX(i) / 3, p.getZ(i) / 3], i * 2);
    g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
    g.computeVertexNormals();
    return g;
  }, [spec]);
  const tekstur = useMemo(() => (tampilan === "realistis" ? teksturTanah() : null), [tampilan]);
  const warnaTutupan = useMemo(() => {
    const t = spec.tutupan_awal?.toLowerCase();
    if (t === "rumput" || t === "alang-alang" || t === "semak" || t === "kebun") return "#b9c7a4";
    if (t === "bekas sawah") return "#a89d8b";
    return "#ffffff";
  }, [spec.tutupan_awal]);
  return (
    <mesh geometry={geometri} receiveShadow>
      {tekstur ? (
        <meshStandardMaterial
          map={tekstur}
          bumpMap={tekstur}
          bumpScale={1.5}
          color={warnaTutupan}
          roughness={0.97}
          side={THREE.DoubleSide}
        />
      ) : (
        <meshStandardMaterial color={token("--neutral-100")} side={THREE.DoubleSide} />
      )}
    </mesh>
  );
}

/** Garis batas yang menempel kontur, ditambah patok berbendera di tiap titik (Realistis). */
function Batas({ spec, tampilan }: { spec: SceneSpec; tampilan: Tampilan }) {
  const realistis = tampilan === "realistis";
  const { garis, sudut } = useMemo(() => {
    const t = spec.terrain;
    const titik: THREE.Vector3[] = [];
    const b = spec.lahan.batas_lokal;
    for (let i = 0; i < b.length; i++) {
      const [x1, y1] = b[i];
      const [x2, y2] = b[(i + 1) % b.length];
      const n = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / 2));
      for (let k = 0; k < n; k++) {
        const x = x1 + ((x2 - x1) * k) / n;
        const y = y1 + ((y2 - y1) * k) / n;
        titik.push(new THREE.Vector3(x, tinggiDi(t, x, y) + 0.08, -y));
      }
    }
    const g = new THREE.BufferGeometry().setFromPoints(titik);
    const sud = b.map(([x, y]) => new THREE.Vector3(x, tinggiDi(t, x, y), -y));
    return { garis: g, sudut: sud };
  }, [spec]);
  const warna = realistis ? DUNIA.pitaBatas : token("--neutral-900");
  return (
    <>
      <lineLoop geometry={garis}>
        <lineBasicMaterial color={warna} />
      </lineLoop>
      {realistis &&
        sudut.map((p, i) => (
          <group key={i} position={p}>
            <mesh position={[0, 0.7, 0]} castShadow>
              <cylinderGeometry args={[0.05, 0.06, 1.4, 6]} />
              <meshStandardMaterial color={DUNIA.patok} roughness={0.9} />
            </mesh>
            <mesh position={[0.18, 1.25, 0]} castShadow>
              <planeGeometry args={[0.35, 0.22]} />
              <meshStandardMaterial color={DUNIA.pitaBatas} side={THREE.DoubleSide} />
            </mesh>
          </group>
        ))}
    </>
  );
}

// ------------------------------------------------------------------ bedengan

interface DataBedengan {
  posisi: PosisiBedengan[];
  keadaan: KeadaanBedengan[];
}

function useDataBedengan(spec: SceneSpec, minggu: number): DataBedengan {
  const indeks = useMemo(() => indeksPenanaman(spec), [spec]);
  const posisi = useMemo(() => {
    const nol = dasar(spec.terrain);
    return spec.bedengan.map((b) => posisiBedengan(b, spec.terrain, nol));
  }, [spec]);
  const kd = useMemo(() => spec.bedengan.map((b) => keadaan(spec, indeks, b.kode, minggu)), [spec, indeks, minggu]);
  return { posisi, keadaan: kd };
}

const NOL = new THREE.Matrix4().makeScale(0, 0, 0);

/**
 * Bedengan. Realistis: gundukan bermulsa perak (template bedengan_mulsa) atau tanah olah (lainnya).
 * Data: balok netral, bermasalah diarsir. Satu bedengan tampil di tepat satu mesh, mesh lain
 * memakai skala nol untuk indeks yang sama, jadi instanceId selalu sama dengan indeks bedengan.
 */
function Bedengan({
  spec,
  data,
  tampilan,
  terpilih,
  sorotKomoditas,
  onKlik,
}: {
  spec: SceneSpec;
  data: DataBedengan;
  tampilan: Tampilan;
  terpilih: string[];
  sorotKomoditas: string | null;
  onKlik: (e: ThreeEvent<MouseEvent>, bed: number) => void;
}) {
  const realistis = tampilan === "realistis";
  const refA = useRef<THREE.InstancedMesh>(null); // mulsa / balok normal
  const refB = useRef<THREE.InstancedMesh>(null); // tanah olah / balok diarsir
  const invalidate = useThree((s) => s.invalidate);
  const n = spec.bedengan.length;
  const gundukan = useMemo(() => profilBedengan(TINGGI_GUNDUKAN), []);
  const balok = useMemo(() => new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0), []);
  const jitter = useMemo(() => {
    const r = acak(n + 3);
    return Array.from({ length: n }, () => 0.9 + r() * 0.1);
  }, [n]);
  const mat = useMemo(() => {
    if (realistis) {
      const mulsa = teksturMulsa();
      const tanah = teksturTanah();
      return {
        a: new THREE.MeshStandardMaterial({ map: mulsa, bumpMap: mulsa, bumpScale: 0.6, roughness: 0.5, metalness: 0.12, color: 0xb4b8b3 }),
        b: new THREE.MeshStandardMaterial({ map: tanah, bumpMap: tanah, bumpScale: 1.2, roughness: 0.95 }),
      };
    }
    return {
      a: new THREE.MeshLambertMaterial(),
      b: new THREE.MeshLambertMaterial({ map: teksturArsir(token("--neutral-100"), token("--neutral-500")) }),
    };
  }, [realistis]);

  useLayoutEffect(() => {
    const a = refA.current;
    const b = refB.current;
    if (!a || !b) return;
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const s = new THREE.Vector3();
    const p = new THREE.Vector3();
    const c = new THREE.Color();
    const pilih = new Set(terpilih);
    const w = {
      netral: token("--neutral-500"),
      sorot: token("--green-500"),
      pilih: token("--green-700"),
    };
    spec.bedengan.forEach((bd, i) => {
      const pos = data.posisi[i];
      const k = data.keadaan[i];
      rotasiBedengan(pos, q);
      p.set(pos.x, pos.h, pos.z);
      s.set(pos.panjang, realistis ? 1 : TINGGI_BALOK, bd.lebar);
      m.compose(p, q, s);
      const keB = realistis ? bd.template !== "bedengan_mulsa" : bermasalah(k) && !pilih.has(bd.kode);
      a.setMatrixAt(i, keB ? NOL : m);
      b.setMatrixAt(i, keB ? m : NOL);
      if (realistis) {
        if (pilih.has(bd.kode)) c.set(w.pilih);
        else if (k.status === "dikeluarkan" || k.status === "tidak_bisa_dipakai") c.setScalar(0.55);
        else c.setScalar(jitter[i]);
      } else if (pilih.has(bd.kode)) c.set(w.pilih);
      else if (sorotKomoditas && k.komoditas === sorotKomoditas) c.set(w.sorot);
      else c.set(w.netral);
      a.setColorAt(i, c);
      b.setColorAt(i, realistis ? c : c.set("#ffffff"));
    });
    for (const x of [a, b]) {
      x.instanceMatrix.needsUpdate = true;
      if (x.instanceColor) x.instanceColor.needsUpdate = true;
      x.computeBoundingSphere();
    }
    invalidate();
  }, [spec, data, realistis, terpilih, sorotKomoditas, jitter, invalidate]);

  const klik = (e: ThreeEvent<MouseEvent>) => {
    if (e.instanceId !== undefined) onKlik(e, e.instanceId);
  };
  const geo = realistis ? gundukan : balok;
  return (
    <>
      <instancedMesh key={`a${tampilan}${n}`} ref={refA} args={[geo, mat.a, n]} receiveShadow castShadow={!realistis} onClick={klik} />
      <instancedMesh key={`b${tampilan}${n}`} ref={refB} args={[geo, mat.b, n]} receiveShadow onClick={klik} />
    </>
  );
}

// ------------------------------------------------------------------ tanaman

// Geometri empat fase per komoditas dibuat sekali per sesi (tidak dibuat ulang saat skenario berganti).
const GEO_FASE = new Map<string, THREE.BufferGeometry[]>();
function geometriFase(komoditas: string): THREE.BufferGeometry[] {
  let g = GEO_FASE.get(komoditas);
  if (!g) {
    g = bentukTanaman(komoditas).fase.map((buat) => buat());
    GEO_FASE.set(komoditas, g);
  }
  return g;
}
const segitigaMaks = (komoditas: string) =>
  Math.max(...geometriFase(komoditas).map((g) => (g.index ? g.index.count : g.attributes.position.count) / 3));

/**
 * Tanaman per helai daun, satu InstancedMesh per komoditas dan fase (bibit, muda, dewasa, panen).
 * Tanaman tidak menerima klik: raycast ke puluhan ribu instance berdaun terlalu berat di setiap
 * gerakan pointer. Klik di atas tanaman jatuh ke bedengan di bawahnya.
 */
function TanamanRealistis({ spec, data }: { spec: SceneSpec; data: DataBedengan }) {
  const { slot, bayangan } = useMemo(() => {
    const indeksBed = new Map(spec.bedengan.map((b, i) => [b.kode, i]));
    const unik = new Set<string>();
    const pasangan: [number, string][] = [];
    for (const p of spec.penanaman) {
      const i = indeksBed.get(p.kode);
      const kunci = `${i}|${p.komoditas}`;
      if (i === undefined || unik.has(kunci)) continue;
      unik.add(kunci);
      pasangan.push([i, p.komoditas]);
    }
    const segitiga = Math.max(1, ...[...new Set(pasangan.map(([, k]) => k))].map(segitigaMaks));
    const maks = Math.min(MAKS_TANAMAN, Math.max(MIN_TANAMAN, Math.round(ANGGARAN_SEGITIGA / segitiga)));
    const s = slotTanaman(spec.bedengan, pasangan, bentukTanaman, maks);
    const total = [...s.values()].reduce((a, x) => a + x.bed.length, 0);
    return { slot: s, bayangan: total * segitiga <= ANGGARAN_BAYANGAN };
  }, [spec]);
  return (
    <>
      {[...slot.entries()].map(([kom, s]) => (
        <KelompokTanaman key={`${spec.skenario_id}-${kom}`} komoditas={kom} slot={s} data={data} bayangan={bayangan} />
      ))}
    </>
  );
}

const BAHAN_DAUN = new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: 0.55 });

function KelompokTanaman({
  komoditas,
  slot,
  data,
  bayangan,
}: {
  komoditas: string;
  slot: ReturnType<typeof slotTanaman> extends Map<string, infer S> ? S : never;
  data: DataBedengan;
  bayangan: boolean;
}) {
  const geo = geometriFase(komoditas);
  const ref0 = useRef<THREE.InstancedMesh>(null);
  const ref1 = useRef<THREE.InstancedMesh>(null);
  const ref2 = useRef<THREE.InstancedMesh>(null);
  const ref3 = useRef<THREE.InstancedMesh>(null);
  const invalidate = useThree((s) => s.invalidate);
  const n = slot.bed.length;
  const variasi = useMemo(() => {
    const r = acak(n + komoditas.length * 31);
    return Float32Array.from({ length: n }, () => 0.86 + r() * 0.22);
  }, [n, komoditas]);

  useLayoutEffect(() => {
    const mesh = [ref0.current, ref1.current, ref2.current, ref3.current];
    if (mesh.some((x) => !x)) return;
    const fasePer = mesh as THREE.InstancedMesh[];
    // Instance dipadatkan per fase: hanya tanaman di fase itu yang ditulis dan `count` dipotong,
    // sehingga GPU tidak memproses verteks tanaman yang tersembunyi di tiga mesh fase lainnya.
    const isi = [0, 0, 0, 0];
    const m = new THREE.Matrix4();
    const c = new THREE.Color();
    const rusak = new THREE.Color(DUNIA.daunRusak);
    const skalaV = new THREE.Vector3();
    for (let i = 0; i < n; i++) {
      const bed = slot.bed[i];
      const k = data.keadaan[bed];
      if (k.komoditas !== komoditas || k.pertumbuhan === null) continue;
      // Geometri dipilih per fase tumbuh; di dalam fase tanaman membesar dari 0,75 ke ukuran penuh.
      const { fase, skala } = faseDari(k.pertumbuhan);
      const g = skala * (k.rusak ? 0.7 : 1) * (0.9 + (variasi[i] - 0.86) * 0.45);
      const [x, z] = keThree(slot.xy[i * 2], slot.xy[i * 2 + 1]);
      m.makeRotationY(slot.putar[i]);
      m.scale(skalaV.set(g, g, g));
      // Duduk di permukaan gundukan: tinggi ujung bedengan diinterpolasi, ditambah profil melintang.
      const pos = data.posisi[bed];
      const y = pos.ha + (pos.hb - pos.ha) * slot.sepanjang[i] + tinggiGundukan(slot.melintang[i]);
      m.setPosition(x, y - 0.01, z);
      if (k.rusak) c.copy(rusak).multiplyScalar(variasi[i]);
      else c.setScalar(variasi[i]);
      const tujuan = fasePer[fase];
      tujuan.setMatrixAt(isi[fase], m);
      tujuan.setColorAt(isi[fase], c);
      isi[fase]++;
    }
    for (const [f, x] of fasePer.entries()) {
      x.count = isi[f];
      x.visible = isi[f] > 0;
      x.instanceMatrix.needsUpdate = true;
      if (x.instanceColor) x.instanceColor.needsUpdate = true;
      x.computeBoundingSphere();
    }
    invalidate();
  }, [slot, data, komoditas, n, variasi, invalidate]);

  return (
    <>
      <instancedMesh ref={ref0} args={[geo[0], BAHAN_DAUN, n]} castShadow={bayangan} frustumCulled={false} />
      <instancedMesh ref={ref1} args={[geo[1], BAHAN_DAUN, n]} castShadow={bayangan} frustumCulled={false} />
      <instancedMesh ref={ref2} args={[geo[2], BAHAN_DAUN, n]} castShadow={bayangan} frustumCulled={false} />
      <instancedMesh ref={ref3} args={[geo[3], BAHAN_DAUN, n]} castShadow={bayangan} frustumCulled={false} />
    </>
  );
}

/** Tampilan Data: satu balok tajuk per bedengan, ringan untuk perangkat lemah. */
function TanamanData({
  spec,
  data,
  sorotKomoditas,
  onKlik,
}: {
  spec: SceneSpec;
  data: DataBedengan;
  sorotKomoditas: string | null;
  onKlik: (e: ThreeEvent<MouseEvent>, bed: number) => void;
}) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const invalidate = useThree((s) => s.invalidate);
  const n = spec.bedengan.length;
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const s = new THREE.Vector3();
    const p = new THREE.Vector3();
    const c = new THREE.Color();
    const w = { netral: token("--neutral-500"), pilih: token("--green-700") };
    spec.bedengan.forEach((b, i) => {
      const pos = data.posisi[i];
      const k = data.keadaan[i];
      if (k.pertumbuhan === null) {
        mesh.setMatrixAt(i, NOL);
      } else {
        const tinggi = TINGGI_TANAMAN_DATA * k.pertumbuhan;
        rotasiBedengan(pos, q);
        p.set(pos.x, pos.h + TINGGI_BALOK + tinggi / 2, pos.z);
        s.set(pos.panjang * 0.95, tinggi, b.lebar * 0.8 * k.pertumbuhan);
        mesh.setMatrixAt(i, m.compose(p, q, s));
      }
      mesh.setColorAt(i, c.set(k.komoditas && k.komoditas === sorotKomoditas ? w.pilih : w.netral));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingSphere();
    invalidate();
  }, [spec, data, sorotKomoditas, invalidate]);
  return (
    <instancedMesh
      ref={ref}
      args={[undefined, undefined, n]}
      onClick={(e) => e.instanceId !== undefined && onKlik(e, e.instanceId)}
    >
      <boxGeometry />
      <meshLambertMaterial />
    </instancedMesh>
  );
}

// ------------------------------------------------------------------ objek dan zona

function Objek({ spec, tampilan }: { spec: SceneSpec; tampilan: Tampilan }) {
  const data = tampilan === "data";
  const geoTajuk = useMemo(() => tajuk(5), []);
  return (
    <>
      {spec.objek.map((o, i) => {
        const [x, z] = keThree(o.pos[0], o.pos[1]);
        const jenis = o.jenis.toLowerCase();
        const h = o.tinggi_m ?? (jenis === "batu" ? 1.4 : jenis === "sumur" ? 0.9 : jenis === "bangunan" ? 3.5 : 6);
        const y = tinggiDi(spec.terrain, o.pos[0], o.pos[1]);

        if (jenis === "bangunan") {
          const w = h * 1.45;
          const d = h * 1.15;
          const tinggiDinding = h * 0.68;
          const tinggiAtap = h * 0.42;
          return (
            <group key={`o${i}`} position={[x, y, z]}>
              <mesh position={[0, tinggiDinding / 2, 0]} castShadow receiveShadow>
                <boxGeometry args={[w, tinggiDinding, d]} />
                <meshStandardMaterial color={data ? token("--neutral-500") : DUNIA.dinding} roughness={0.9} />
              </mesh>
              <mesh position={[0, tinggiDinding + tinggiAtap / 2, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
                <coneGeometry args={[Math.hypot(w, d) * 0.56, tinggiAtap, 4]} />
                <meshStandardMaterial color={data ? token("--neutral-900") : DUNIA.atap} roughness={0.82} />
              </mesh>
            </group>
          );
        }

        if (jenis === "batu") {
          return (
            <group key={`o${i}`} position={[x, y, z]}>
              <mesh position={[0, h * 0.42, 0]} rotation={[0.2, 0.5, 0.1]} scale={[1.15, 0.78, 0.95]} castShadow receiveShadow>
                <dodecahedronGeometry args={[h * 0.58, 0]} />
                <meshStandardMaterial color={data ? token("--neutral-500") : DUNIA.batu} roughness={0.96} />
              </mesh>
              <mesh position={[h * 0.52, h * 0.24, h * 0.3]} rotation={[0.4, 1.1, 0.2]} scale={[0.9, 0.65, 0.85]} castShadow>
                <dodecahedronGeometry args={[h * 0.36, 0]} />
                <meshStandardMaterial color={data ? token("--neutral-500") : DUNIA.batu} roughness={0.96} />
              </mesh>
            </group>
          );
        }

        if (jenis === "sumur") {
          return (
            <group key={`o${i}`} position={[x, y, z]}>
              <mesh position={[0, h * 0.5, 0]} castShadow receiveShadow>
                <cylinderGeometry args={[0.95, 1.02, h, 20]} />
                <meshStandardMaterial color={data ? token("--neutral-500") : DUNIA.sumur} roughness={0.92} />
              </mesh>
              <mesh position={[0, h + 0.01, 0]} rotation-x={-Math.PI / 2}>
                <circleGeometry args={[0.72, 20]} />
                <meshStandardMaterial color={data ? token("--neutral-100") : DUNIA.air} roughness={0.08} metalness={0.2} />
              </mesh>
            </group>
          );
        }

        return (
          <group key={`o${i}`} position={[x, y, z]}>
            <mesh position={[0, h * 0.3, 0]} castShadow>
              <cylinderGeometry args={[h * 0.04, h * 0.06, h * 0.6, 8]} />
              <meshStandardMaterial color={data ? token("--neutral-500") : DUNIA.batang} roughness={0.95} />
            </mesh>
            {data ? (
              <mesh position={[0, h * 0.75, 0]}>
                <sphereGeometry args={[h * 0.3, 12, 10]} />
                <meshLambertMaterial color={token("--neutral-500")} />
              </mesh>
            ) : (
              <mesh geometry={geoTajuk} position={[0, h * 0.78, 0]} scale={h * 0.28} castShadow>
                <meshStandardMaterial color={DUNIA.tajuk} roughness={0.85} />
              </mesh>
            )}
          </group>
        );
      })}
      {spec.zona.map((zn, i) => {
        if (!zn.pusat || !zn.r) return null;
        const [x, z] = keThree(zn.pusat[0], zn.pusat[1]);
        const y = tinggiDi(spec.terrain, zn.pusat[0], zn.pusat[1]);
        if (data) {
          return (
            <mesh key={`z${i}`} position={[x, y + 0.05, z]} rotation-x={-Math.PI / 2}>
              <circleGeometry args={[zn.r, 32]} />
              <meshLambertMaterial color={token("--neutral-100")} />
            </mesh>
          );
        }
        return (
          <group key={`z${i}`} position={[x, y, z]}>
            <mesh position={[0, 0.03, 0]} rotation-x={-Math.PI / 2}>
              <circleGeometry args={[zn.r + 1.2, 48]} />
              <meshStandardMaterial color={DUNIA.lumpur} roughness={0.6} />
            </mesh>
            <mesh position={[0, 0.05, 0]} rotation-x={-Math.PI / 2} receiveShadow>
              <circleGeometry args={[zn.r, 48]} />
              <meshStandardMaterial color={DUNIA.air} roughness={0.06} metalness={0.2} />
            </mesh>
          </group>
        );
      })}
    </>
  );
}

// ------------------------------------------------------------------ kamera dan tangkapan

function Kamera({ sudut, jangkauan, spec }: { sudut: Sudut; jangkauan: number; spec: SceneSpec }) {
  const camera = useThree((s) => s.camera);
  const ukuran = useThree((s) => s.size);
  const controls = useThree((s) => s.controls) as unknown as { target: THREE.Vector3; update: () => void } | null;
  const invalidate = useThree((s) => s.invalidate);
  useLayoutEffect(() => {
    // Pindah langsung tanpa transisi kamera. Layar tegak (HP) mundur lebih jauh.
    const R = jangkauan;
    const aspek = ukuran.width / Math.max(1, ukuran.height);
    const f = aspek < 1 ? 2.1 : aspek < 1.3 ? 1.5 : 1.18;
    const h0 = tinggiDi(spec.terrain, 0, 0);
    const target = new THREE.Vector3(0, h0, 0.18 * R);
    if (sudut === "atas") {
      camera.position.set(0, h0 + 2.6 * R * f, 0.18 * R + 0.01);
    } else if (sudut === "dekat") {
      // Setinggi mata orang berdiri di tepi lahan, melihat ke arah bedengan.
      const [x, y] = [-0.13 * R, 0.22 * R];
      camera.position.set(x, tinggiDi(spec.terrain, x, y) + 3.2, -y);
      target.set(0.04 * R, tinggiDi(spec.terrain, 0.04 * R, 0.53 * R) + 0.2, -0.53 * R);
    } else {
      camera.position.set(0.72 * R * f, h0 + 0.62 * R * f, 1.02 * R * f);
    }
    camera.lookAt(target);
    controls?.target.copy(target);
    controls?.update();
    invalidate();
  }, [sudut, jangkauan, spec.terrain, camera, controls, invalidate, ukuran.width, ukuran.height]);
  return null;
}

/**
 * Render satu frame lalu baca kanvas di tugas JavaScript yang sama. Tidak bergantung pada
 * preserveDrawingBuffer (sering kosong di Safari iOS dan memakan memori GPU di HP).
 */
function Pengambil({ onPengambil }: { onPengambil: (f: PengambilGambar | null) => void }) {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera);
  useLayoutEffect(() => {
    onPengambil(() => {
      if (gl.getContext().isContextLost()) return null;
      gl.render(scene, camera);
      return gambarKanvas(gl.domElement);
    });
    return () => onPengambil(null);
  }, [gl, scene, camera, onPengambil]);
  return null;
}

function Isi(props: Lahan3DProps & { jangkauan: number }) {
  const { spec, tampilan, sudut, minggu, terpilih, sorotKomoditas, onPilih, jangkauan } = props;
  const realistis = tampilan === "realistis";
  const data = useDataBedengan(spec, minggu);
  const klik = (e: ThreeEvent<MouseEvent>, bed: number) => {
    e.stopPropagation();
    onPilih(spec.bedengan[bed].kode, e.nativeEvent.shiftKey);
  };
  return (
    <>
      {realistis ? (
        <Lingkungan spec={spec} jangkauan={jangkauan} />
      ) : (
        <>
          <color attach="background" args={[token("--canvas")]} />
          <ambientLight intensity={1.2} />
          <directionalLight position={[0, 10, 5]} intensity={0.8} />
        </>
      )}
      <Tanah spec={spec} tampilan={tampilan} />
      <Batas spec={spec} tampilan={tampilan} />
      <Bedengan
        spec={spec}
        data={data}
        tampilan={tampilan}
        terpilih={terpilih}
        sorotKomoditas={sorotKomoditas}
        onKlik={klik}
      />
      {realistis ? (
        <TanamanRealistis spec={spec} data={data} />
      ) : (
        <TanamanData spec={spec} data={data} sorotKomoditas={sorotKomoditas} onKlik={klik} />
      )}
      <Objek spec={spec} tampilan={tampilan} />
      <OrbitControls
        makeDefault
        enableDamping={false}
        enableRotate={sudut !== "atas"}
        maxPolarAngle={Math.PI / 2.12}
        minDistance={2}
        maxDistance={jangkauan * 8}
      />
      <Kamera sudut={sudut} jangkauan={jangkauan} spec={spec} />
      {props.onPengambil && <Pengambil onPengambil={props.onPengambil} />}
    </>
  );
}

export default function Lahan3D(props: Lahan3DProps) {
  const { spec, tampilan } = props;
  const jangkauan = useMemo(() => {
    const xs = spec.lahan.batas_lokal.flatMap(([x, y]) => [Math.abs(x), Math.abs(y)]);
    return Math.max(10, ...xs);
  }, [spec]);
  const realistis = tampilan === "realistis";
  return (
    <Canvas
      key={tampilan}
      frameloop="demand"
      resize={{ scroll: false, debounce: 0 }}
      shadows={realistis ? "soft" : false}
      dpr={[1, 1.5]}
      camera={{ fov: 40, near: 0.3, far: 6000 }}
      onCreated={({ gl }) => {
        gl.toneMappingExposure = 0.9;
      }}
      aria-label="Simulasi 3D lahan"
    >
      <Isi {...props} jangkauan={jangkauan} />
    </Canvas>
  );
}
