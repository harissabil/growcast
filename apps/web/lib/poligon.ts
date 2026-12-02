// Geometri polygon lahan di browser (FR-104, FR-105). Pesan sama dengan validasi backend.

export type LonLat = [number, number];

export const LUAS_MIN_M2 = 100;
export const LUAS_MAKS_M2 = 50_000;
// Elipsoid WGS84. Backend memakai proyeksi azimuthal equidistant di elipsoid yang sama;
// untuk lahan <= 5 ha proyeksi lokal ini sama dalam 0,1%.
const A = 6_378_137;
const E2 = 0.00669437999014;

/** Meter per derajat (bujur, lintang) pada lintang tertentu. */
function meterPerDerajat(latDeg: number): [number, number] {
  const phi = (latDeg * Math.PI) / 180;
  const s = Math.sin(phi);
  const w = Math.sqrt(1 - E2 * s * s);
  const n = A / w; // jari-jari kelengkungan vertikal utama
  const m = (A * (1 - E2)) / (w * w * w); // jari-jari kelengkungan meridian
  return [((Math.PI / 180) * n * Math.cos(phi)), (Math.PI / 180) * m];
}

/** Luas polygon (m²) lewat proyeksi lokal di lintang rata-rata, rumus shoelace. */
export function luasM2(titik: LonLat[]): number {
  const n = titik.length;
  if (n < 3) return 0;
  const lon0 = titik.reduce((s, p) => s + p[0], 0) / n;
  const lat0 = titik.reduce((s, p) => s + p[1], 0) / n;
  const [kx, ky] = meterPerDerajat(lat0);
  const xy = titik.map(([lon, lat]) => [(lon - lon0) * kx, (lat - lat0) * ky]);
  let total = 0;
  for (let i = 0; i < n; i++) {
    const [x1, y1] = xy[i];
    const [x2, y2] = xy[(i + 1) % n];
    total += x1 * y2 - x2 * y1;
  }
  return Math.abs(total / 2);
}

function arah(a: LonLat, b: LonLat, c: LonLat): number {
  return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
}

function berpotongan(p1: LonLat, p2: LonLat, p3: LonLat, p4: LonLat): boolean {
  const d1 = arah(p3, p4, p1);
  const d2 = arah(p3, p4, p2);
  const d3 = arah(p1, p2, p3);
  const d4 = arah(p1, p2, p4);
  return ((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0));
}

/** True bila ada dua sisi yang tidak bersebelahan saling memotong. */
export function salingMemotong(titik: LonLat[]): boolean {
  const n = titik.length;
  if (n < 4) return false;
  for (let i = 0; i < n; i++) {
    for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue; // sisi pertama dan terakhir bersebelahan
      if (berpotongan(titik[i], titik[(i + 1) % n], titik[j], titik[(j + 1) % n])) return true;
    }
  }
  return false;
}

/** Pesan kesalahan pertama, atau null bila valid. */
export function validasi(titik: LonLat[]): string | null {
  if (titik.length < 3) return "Batas lahan butuh minimal 3 titik.";
  if (salingMemotong(titik)) return "Garis batas lahan saling memotong.";
  const luas = luasM2(titik);
  if (luas < LUAS_MIN_M2) return "Luas lahan kurang dari 100 m².";
  if (luas > LUAS_MAKS_M2) return "Luas lahan lebih dari 5 ha.";
  return null;
}

/** Input koordinat manual (FR-107): satu titik per baris, "lat, lon" atau "lat lon". */
export function uraiKoordinat(teks: string): { titik: LonLat[]; salah: number[] } {
  const titik: LonLat[] = [];
  const salah: number[] = [];
  teks
    .split(/\r?\n/)
    .map((b) => b.trim())
    .forEach((baris, i) => {
      if (!baris) return;
      const m = baris.match(/^(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)$/);
      const lat = m ? Number(m[1]) : NaN;
      const lon = m ? Number(m[2]) : NaN;
      if (!m || Math.abs(lat) > 90 || Math.abs(lon) > 180) salah.push(i + 1);
      else titik.push([lon, lat]);
    });
  return { titik, salah };
}
