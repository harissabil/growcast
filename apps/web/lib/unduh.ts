// Ambil gambar kanvas 3D dan unduh berkas. Hanya berjalan di browser.

/** Gambar kanvas sebagai data URL JPEG, sisi terpanjang paling banyak `maks` piksel. */
export function gambarKanvas(kanvas: HTMLCanvasElement | null, maks = 1600): string | null {
  if (!kanvas || kanvas.width === 0 || kanvas.height === 0) return null;
  try {
    const skala = Math.min(1, maks / Math.max(kanvas.width, kanvas.height));
    const kecil = document.createElement("canvas");
    kecil.width = Math.round(kanvas.width * skala);
    kecil.height = Math.round(kanvas.height * skala);
    const ctx = kecil.getContext("2d");
    if (!ctx) return null;
    ctx.drawImage(kanvas, 0, 0, kecil.width, kecil.height);
    // Kanvas yang gagal dibaca (buffer sudah dibersihkan, tab tidak aktif) keluar seragam.
    if (gambarSeragam(ctx.getImageData(0, 0, kecil.width, kecil.height).data)) return null;
    return kecil.toDataURL("image/jpeg", 0.85);
  } catch {
    // Kanvas bisa gagal dibaca (konteks WebGL hilang). Laporan tetap dibuat tanpa gambar 3D.
    return null;
  }
}

/**
 * Benar bila gambar RGBA transparan semua atau hampir satu warna (selisih kanal < 4).
 * Diperiksa pada sampel sekitar 2.000 piksel supaya cepat.
 */
export function gambarSeragam(rgba: Uint8ClampedArray): boolean {
  const n = rgba.length / 4;
  if (n === 0) return true;
  const langkah = Math.max(1, Math.floor(n / 2000));
  let min = [255, 255, 255, 255];
  let maks = [0, 0, 0, 0];
  for (let i = 0; i < n; i += langkah) {
    const o = i * 4;
    min = min.map((v, k) => Math.min(v, rgba[o + k]));
    maks = maks.map((v, k) => Math.max(v, rgba[o + k]));
  }
  if (maks[3] === 0) return true;
  return maks.every((v, k) => v - min[k] < 4);
}

export function namaBerkas(nama: string): string {
  const slug = nama
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
  return `growcast-${slug || "lahan"}.pdf`;
}

export function unduhBlob(blob: Blob, nama: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = nama;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
