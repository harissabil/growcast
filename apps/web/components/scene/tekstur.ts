// Tekstur prosedural dari canvas 2D (tanpa berkas gambar). Warna dunia nyata, bukan palet UI.

import * as THREE from "three";
import { acak } from "./acak";

const cache = new Map<string, THREE.CanvasTexture>();

function buat(
  kunci: string,
  ukuran: number,
  gambar: (g: CanvasRenderingContext2D, s: number, r: () => number) => void,
): THREE.CanvasTexture {
  const ada = cache.get(kunci);
  if (ada) return ada;
  const c = document.createElement("canvas");
  c.width = c.height = ukuran;
  const g = c.getContext("2d");
  if (g) gambar(g, ukuran, acak(ukuran + kunci.length * 97));
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  cache.set(kunci, t);
  return t;
}

function bintik(dasar: string, warna: string[], n: number, rMaks: number) {
  return (g: CanvasRenderingContext2D, s: number, r: () => number) => {
    g.fillStyle = dasar;
    g.fillRect(0, 0, s, s);
    for (let i = 0; i < n; i++) {
      g.globalAlpha = 0.12 + r() * 0.5;
      g.fillStyle = warna[i % warna.length];
      g.beginPath();
      g.arc(r() * s, r() * s, 0.4 + r() * rMaks, 0, 7);
      g.fill();
    }
    g.globalAlpha = 1;
  };
}

/** Tanah olah: coklat dengan butiran. Ulangi sekitar tiap 3 m. */
export function teksturTanah(): THREE.CanvasTexture {
  return buat(
    "tanah",
    512,
    bintik("#7b5b3d", ["#5d4128", "#93704c", "#a88a68", "#4a321f", "#6b4d33"], 12000, 2.4),
  );
}

/** Rumput di sekitar lahan. */
export function teksturRumput(): THREE.CanvasTexture {
  return buat("rumput", 512, (g, s, r) => {
    bintik("#6c8c43", ["#5a7a36", "#83a253", "#9cb366", "#4d6a2e", "#77964a"], 16000, 2.6)(g, s, r);
    g.globalAlpha = 0.25;
    for (let i = 0; i < 1400; i++) {
      g.strokeStyle = r() < 0.5 ? "#a9bd72" : "#465f2a";
      g.beginPath();
      const x = r() * s;
      const y = r() * s;
      g.moveTo(x, y);
      g.lineTo(x + r() * 3 - 1.5, y - 4 - r() * 6);
      g.stroke();
    }
    g.globalAlpha = 1;
  });
}

/** Mulsa plastik perak dengan kilap memanjang. */
export function teksturMulsa(): THREE.CanvasTexture {
  return buat("mulsa", 256, (g, s, r) => {
    g.fillStyle = "#8d918c";
    g.fillRect(0, 0, s, s);
    for (let i = 0; i < 260; i++) {
      g.globalAlpha = 0.06 + r() * 0.12;
      g.strokeStyle = r() < 0.5 ? "#ffffff" : "#7d817c";
      g.lineWidth = 1 + r() * 2;
      g.beginPath();
      const x = r() * s;
      const y = r() * s;
      g.moveTo(x, y);
      g.quadraticCurveTo(x + r() * 40 - 20, y + r() * 20 - 10, x + r() * 60 - 30, y + r() * 14 - 7);
      g.stroke();
    }
    g.globalAlpha = 1;
  });
}

/** Arsir netral untuk bedengan bermasalah di tampilan Data (warna dari token). */
export function teksturArsir(latar: string, garis: string): THREE.CanvasTexture {
  return buat(`arsir-${latar}-${garis}`, 64, (g, s) => {
    g.fillStyle = latar;
    g.fillRect(0, 0, s, s);
    g.strokeStyle = garis;
    g.lineWidth = 6;
    for (let k = -s; k < s * 2; k += 16) {
      g.beginPath();
      g.moveTo(k, 0);
      g.lineTo(k + s, s);
      g.stroke();
    }
  });
}
