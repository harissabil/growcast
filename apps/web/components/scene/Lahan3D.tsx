"use client";

import { OrbitControls, Sky } from "@react-three/drei";
import { Canvas, type ThreeEvent, useThree } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import type { BedenganScene, SceneSpec } from "@/lib/api";
import { indeksPenanaman, keadaan, keThree } from "@/lib/scene";
import { adaTerrain, dasar, segitigaPermukaan, tinggiDi } from "@/lib/terrain";
import { gambarKanvas } from "@/lib/unduh";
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

const TINGGI_BEDENGAN = 0.25;
const TINGGI_TANAMAN_MAKS = 0.6;

function posisiBedengan(
  b: BedenganScene,
  t: SceneSpec["terrain"],
  nol: number,
): { x: number; z: number; h: number; rot: number; panjang: number } {
  const cx = (b.x0 + b.x1) / 2;
  const sud = (b.sudut_deg * Math.PI) / 180;
  const x = cx * Math.cos(sud) - b.y * Math.sin(sud);
  const y = cx * Math.sin(sud) + b.y * Math.cos(sud);
  const [tx, tz] = keThree(x, y);
  return { x: tx, z: tz, h: tinggiDi(t, x, y, nol), rot: sud, panjang: b.x1 - b.x0 };
}

function Tanah({ spec, tampilan }: { spec: SceneSpec; tampilan: Tampilan }) {
  const geometri = useMemo(() => {
    if (adaTerrain(spec.terrain)) {
      const g = new THREE.BufferGeometry();
      g.setAttribute(
        "position",
        new THREE.BufferAttribute(segitigaPermukaan(spec.terrain, spec.lahan.batas_lokal), 3),
      );
      g.computeVertexNormals();
      return g;
    }
    const s = new THREE.Shape();
    spec.lahan.batas_lokal.forEach(([x, y], i) => (i === 0 ? s.moveTo(x, y) : s.lineTo(x, y)));
    s.closePath();
    return new THREE.ShapeGeometry(s).rotateX(-Math.PI / 2);
  }, [spec]);
  const warna = tampilan === "data" ? token("--neutral-100") : DUNIA.tanah;
  return (
    <mesh geometry={geometri} receiveShadow>
      <meshStandardMaterial color={warna} side={THREE.DoubleSide} />
    </mesh>
  );
}

function Bedengan({ spec, minggu, tampilan, terpilih, sorotKomoditas, onPilih }: Lahan3DProps) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const refTanaman = useRef<THREE.InstancedMesh>(null);
  const indeks = useMemo(() => indeksPenanaman(spec), [spec]);
  const posisi = useMemo(() => {
    const nol = dasar(spec.terrain);
    return spec.bedengan.map((b) => posisiBedengan(b, spec.terrain, nol));
  }, [spec]);
  const invalidate = useThree((s) => s.invalidate);
  const n = spec.bedengan.length;

  useLayoutEffect(() => {
    const mesh = ref.current;
    const tanaman = refTanaman.current;
    if (!mesh || !tanaman) return;
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const s = new THREE.Vector3();
    const p = new THREE.Vector3();
    const c = new THREE.Color();
    const pilih = new Set(terpilih);
    const data = tampilan === "data";
    const w = {
      netral: token("--neutral-500"),
      sorot: token("--green-500"),
      pilih: token("--green-700"),
      kosong: token("--neutral-100"),
    };
    spec.bedengan.forEach((b, i) => {
      const pos = posisi[i];
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), pos.rot);
      p.set(pos.x, pos.h + TINGGI_BEDENGAN / 2, pos.z);
      s.set(pos.panjang, TINGGI_BEDENGAN, b.lebar);
      mesh.setMatrixAt(i, m.compose(p, q, s));
      const k = keadaan(spec, indeks, b.kode, minggu);
      if (pilih.has(b.kode)) c.set(w.pilih);
      else if (data) {
        if (sorotKomoditas && k.komoditas === sorotKomoditas) c.set(w.sorot);
        else if (k.status !== "aktif" || k.rusak) c.set(w.kosong);
        else c.set(w.netral);
      } else c.set(b.template === "bedengan_mulsa" ? DUNIA.mulsa : DUNIA.tanahBedengan);
      mesh.setColorAt(i, c);

      const tinggi = k.pertumbuhan === null ? 0.0001 : TINGGI_TANAMAN_MAKS * k.pertumbuhan;
      const lebarTanaman = k.pertumbuhan === null ? 0.0001 : b.lebar * 0.8 * k.pertumbuhan;
      p.set(pos.x, pos.h + TINGGI_BEDENGAN + tinggi / 2, pos.z);
      s.set(pos.panjang * 0.95, tinggi, lebarTanaman);
      tanaman.setMatrixAt(i, m.compose(p, q, s));
      if (data) c.set(k.komoditas && k.komoditas === sorotKomoditas ? w.pilih : w.netral);
      else c.set(k.rusak ? DUNIA.daunRusak : DUNIA.daun);
      tanaman.setColorAt(i, c);
    });
    mesh.instanceMatrix.needsUpdate = true;
    tanaman.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    if (tanaman.instanceColor) tanaman.instanceColor.needsUpdate = true;
    invalidate();
  }, [spec, indeks, posisi, minggu, tampilan, terpilih, sorotKomoditas, invalidate]);

  const klik = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (e.instanceId === undefined) return;
    onPilih(spec.bedengan[e.instanceId].kode, e.nativeEvent.shiftKey);
  };

  return (
    <>
      <instancedMesh ref={ref} args={[undefined, undefined, n]} castShadow receiveShadow onClick={klik}>
        <boxGeometry />
        <meshStandardMaterial />
      </instancedMesh>
      <instancedMesh ref={refTanaman} args={[undefined, undefined, n]} castShadow onClick={klik}>
        <boxGeometry />
        <meshStandardMaterial />
      </instancedMesh>
    </>
  );
}

function Objek({ spec, tampilan }: { spec: SceneSpec; tampilan: Tampilan }) {
  const data = tampilan === "data";
  return (
    <>
      {spec.objek.map((o, i) => {
        const [x, z] = keThree(o.pos[0], o.pos[1]);
        const h = o.tinggi_m ?? 5;
        const dasarY = tinggiDi(spec.terrain, o.pos[0], o.pos[1]);
        return (
          <group key={i} position={[x, dasarY, z]}>
            <mesh position={[0, h * 0.3, 0]} castShadow>
              <cylinderGeometry args={[0.25, 0.35, h * 0.6]} />
              <meshStandardMaterial color={data ? token("--neutral-500") : DUNIA.batang} />
            </mesh>
            <mesh position={[0, h * 0.75, 0]} castShadow>
              <sphereGeometry args={[h * 0.3, 12, 10]} />
              <meshStandardMaterial color={data ? token("--neutral-500") : DUNIA.daun} />
            </mesh>
          </group>
        );
      })}
      {spec.zona.map((zn, i) => {
        if (!zn.pusat || !zn.r) return null;
        const [x, z] = keThree(zn.pusat[0], zn.pusat[1]);
        return (
          <mesh
            key={`z${i}`}
            position={[x, tinggiDi(spec.terrain, zn.pusat[0], zn.pusat[1]) + 0.05, z]}
            rotation-x={-Math.PI / 2}
          >
            <circleGeometry args={[zn.r, 32]} />
            <meshStandardMaterial color={data ? token("--neutral-100") : DUNIA.air} />
          </mesh>
        );
      })}
    </>
  );
}

function Kamera({ sudut, jangkauan }: { sudut: Sudut; jangkauan: number }) {
  const camera = useThree((s) => s.camera);
  const controls = useThree((s) => s.controls) as unknown as { target: THREE.Vector3; update: () => void } | null;
  const invalidate = useThree((s) => s.invalidate);
  useLayoutEffect(() => {
    // Pindah langsung tanpa transisi kamera.
    const r = jangkauan;
    if (sudut === "atas") camera.position.set(0, r * 1.6, 0.001);
    else if (sudut === "dekat") camera.position.set(r * 0.25, r * 0.2, r * 0.35);
    else camera.position.set(r * 0.8, r * 0.7, r * 0.9);
    camera.lookAt(0, 0, 0);
    controls?.target.set(0, 0, 0);
    controls?.update();
    invalidate();
  }, [sudut, jangkauan, camera, controls, invalidate]);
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

export default function Lahan3D(props: Lahan3DProps) {
  const { spec, tampilan, sudut } = props;
  const jangkauan = useMemo(() => {
    const xs = spec.lahan.batas_lokal.flatMap(([x, y]) => [Math.abs(x), Math.abs(y)]);
    return Math.max(10, ...xs);
  }, [spec]);
  const realistis = tampilan === "realistis";
  return (
    <Canvas
      frameloop="demand"
      resize={{ scroll: false, debounce: 0 }}
      shadows={realistis}
      camera={{ fov: 45, near: 0.1, far: jangkauan * 20 }}
      aria-label="Simulasi 3D lahan"
    >
      {realistis ? (
        <>
          <Sky sunPosition={[jangkauan, jangkauan * 1.5, jangkauan * 0.5]} />
          <ambientLight intensity={0.5} />
          <directionalLight
            position={[jangkauan, jangkauan * 1.5, jangkauan * 0.5]}
            intensity={1.6}
            castShadow
            shadow-mapSize={[2048, 2048]}
            shadow-camera-left={-jangkauan}
            shadow-camera-right={jangkauan}
            shadow-camera-top={jangkauan}
            shadow-camera-bottom={-jangkauan}
          />
        </>
      ) : (
        <>
          <color attach="background" args={[token("--canvas")]} />
          <ambientLight intensity={1.2} />
          <directionalLight position={[0, 10, 5]} intensity={0.8} />
        </>
      )}
      <Tanah spec={spec} tampilan={tampilan} />
      <Bedengan {...props} />
      <Objek spec={spec} tampilan={tampilan} />
      <OrbitControls makeDefault enableDamping={false} enableRotate={sudut !== "atas"} />
      <Kamera sudut={sudut} jangkauan={jangkauan} />
      {props.onPengambil && <Pengambil onPengambil={props.onPengambil} />}
    </Canvas>
  );
}
