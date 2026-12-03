// Geometri scene Realistis di luar tanaman: profil bedengan dan tajuk pohon.
// Tanaman per komoditas dan fase ada di tanaman.ts.

import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { acak } from "./acak";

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
