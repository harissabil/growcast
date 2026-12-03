// Warna untuk scene 3D.
// Tampilan Data memakai token UI yang dibaca dari CSS (tokens.css tetap satu-satunya sumber).
// Tampilan Realistis memakai warna dunia nyata, yang menurut PRD bukan bagian palet UI.

export type NamaToken =
  | "--neutral-900"
  | "--neutral-500"
  | "--neutral-100"
  | "--green-700"
  | "--green-500"
  | "--green-100"
  | "--canvas";

export function token(nama: NamaToken): string {
  if (typeof window === "undefined") return "";
  return getComputedStyle(document.documentElement).getPropertyValue(nama).trim();
}

export const DUNIA = {
  tanah: "#7a5a3a",
  tanahBedengan: "#6b4a2e",
  mulsa: "#c9cdd1",
  rumput: "#7f9a52",
  daun: "#4f8a3a",
  daunRusak: "#a08a50",
  batang: "#5b4632",
  air: "#4d6a72",
  lumpur: "#4a3522",
  tajuk: "#355f2c",
  patok: "#8a6a45",
  pitaBatas: "#f2b705", // pita kuning di patok batas lahan
  dinding: "#c8b99e",
  atap: "#8d3f2b",
  batu: "#777976",
  sumur: "#8c8982",
} as const;
