"use client";

// Lingkungan tampilan Realistis: langit fisik, cahaya lingkungan, matahari dengan bayangan,
// kabut, dan rumput yang mengikuti kontur. Tidak ada objek hiasan yang tidak berasal dari data
// (pepohonan dan ladang sekitar sengaja tidak digambar). Statis, render on-demand.

import { Environment, Sky } from "@react-three/drei";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import type { SceneSpec } from "@/lib/api";
import { tinggiDi } from "@/lib/terrain";
import { teksturRumput } from "./tekstur";

/** Arah matahari pagi menjelang siang (elevasi 27 derajat dari langit, azimut 215). */
export const ARAH_MATAHARI = new THREE.Vector3().setFromSphericalCoords(
  1,
  THREE.MathUtils.degToRad(90 - 27),
  THREE.MathUtils.degToRad(215),
);

function Langit() {
  return (
    <Sky
      distance={4500}
      sunPosition={ARAH_MATAHARI.toArray()}
      turbidity={6}
      rayleigh={1.5}
      mieCoefficient={0.004}
      mieDirectionalG={0.82}
    />
  );
}

const LUAS_RUMPUT = 5; // kelipatan jangkauan lahan; tepinya tertutup kabut

/** Rumput sekitar lahan: grid yang tingginya ikut heightmap (di luar heightmap ditahan di tepi). */
function Rumput({ spec, jangkauan }: { spec: SceneSpec; jangkauan: number }) {
  const geometri = useMemo(() => {
    const R = jangkauan * LUAS_RUMPUT;
    const langkah = Math.max(spec.terrain.grid_m || 5, (2 * R) / 180);
    const n = Math.ceil((2 * R) / langkah) + 1;
    const pos = new Float32Array(n * n * 3);
    const uv = new Float32Array(n * n * 2);
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        const x = -R + c * langkah;
        const y = R - r * langkah;
        const i = r * n + c;
        pos.set([x, tinggiDi(spec.terrain, x, y) - 0.06, -y], i * 3);
        uv.set([x / 8, y / 8], i * 2);
      }
    }
    const idx: number[] = [];
    for (let r = 0; r < n - 1; r++) {
      for (let c = 0; c < n - 1; c++) {
        const a = r * n + c;
        idx.push(a, a + n, a + 1, a + 1, a + n, a + n + 1);
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
    g.setIndex(idx);
    g.computeVertexNormals();
    return g;
  }, [spec.terrain, jangkauan]);
  const tekstur = useMemo(() => teksturRumput(), []);
  // Bidang jauh di bawah titik terendah tepi grid. Dulu memakai tinggi tepi timur: di lereng
  // curam bidang itu berada di atas sebagian lahan dan menutupinya dari atas.
  const tepi = useMemo(() => {
    const R = jangkauan * LUAS_RUMPUT;
    const sampel = [-R, -R / 2, 0, R / 2, R].flatMap((a) => [
      tinggiDi(spec.terrain, a, R),
      tinggiDi(spec.terrain, a, -R),
      tinggiDi(spec.terrain, R, a),
      tinggiDi(spec.terrain, -R, a),
    ]);
    return Math.min(0, ...sampel);
  }, [spec.terrain, jangkauan]);
  return (
    <>
      <mesh geometry={geometri} receiveShadow>
        <meshStandardMaterial map={tekstur} roughness={1} polygonOffset polygonOffsetFactor={2} polygonOffsetUnits={2} />
      </mesh>
      {/* Bidang jauh supaya cakrawala tidak berlubang; tertutup kabut. */}
      <mesh position={[0, tepi - 0.3, 0]} rotation-x={-Math.PI / 2}>
        <circleGeometry args={[jangkauan * 60, 48]} />
        <meshStandardMaterial color="#6c8c43" roughness={1} />
      </mesh>
    </>
  );
}

export function Lingkungan({ spec, jangkauan }: { spec: SceneSpec; jangkauan: number }) {
  const matahari = useRef<THREE.DirectionalLight>(null);
  const R = jangkauan;
  const posMatahari = ARAH_MATAHARI.clone().multiplyScalar(R * 3.5);
  useLayoutEffect(() => {
    const l = matahari.current;
    if (!l) return;
    l.target.position.set(0, 0, 0);
    l.target.updateMatrixWorld();
  }, []);
  return (
    <>
      <Langit />
      <Environment frames={1} resolution={128} environmentIntensity={0.75}>
        <Langit />
      </Environment>
      <fog attach="fog" args={["#cdd8dc", R * 3, R * 11]} />
      <directionalLight
        ref={matahari}
        position={posMatahari.toArray()}
        color="#ffe0b5"
        intensity={3.1}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-bias={-0.0004}
        shadow-normalBias={0.03}
        shadow-camera-left={-R * 1.3}
        shadow-camera-right={R * 1.3}
        shadow-camera-top={R * 1.3}
        shadow-camera-bottom={-R * 1.3}
        shadow-camera-near={R * 0.5}
        shadow-camera-far={R * 7}
      />
      <hemisphereLight args={["#e3eeff", "#5b4a30", 0.55]} />
      <Rumput spec={spec} jangkauan={R} />
    </>
  );
}
