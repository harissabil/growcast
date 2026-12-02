// Format angka, tanggal, dan mata uang id-ID. Zona waktu Asia/Jakarta.

const ZONA = "Asia/Jakarta";

function angka(n: number, maks = 1): string {
  return new Intl.NumberFormat("id-ID", { maximumFractionDigits: maks }).format(n);
}

/** Rp24,5 juta. Angka negatif memakai tanda minus dan kata rugi. */
export function rupiah(n: number | null | undefined): string {
  if (n === null || n === undefined) return "tidak tersedia";
  const mutlak = Math.abs(n);
  let teks: string;
  if (mutlak >= 1e9) teks = `Rp${angka(mutlak / 1e9)} miliar`;
  else if (mutlak >= 1e6) teks = `Rp${angka(mutlak / 1e6)} juta`;
  else if (mutlak >= 1e3) teks = `Rp${angka(mutlak / 1e3)} ribu`;
  else teks = `Rp${angka(mutlak, 0)}`;
  return n < 0 ? `-${teks} (rugi)` : teks;
}

/** 4.865 m² */
export function luasM2(m2: number): string {
  return `${angka(m2, 0)} m²`;
}

/** 0,49 ha */
export function luasHa(m2: number): string {
  return `${angka(m2 / 10_000, 2)} ha`;
}

export function persen(porsi: number | null | undefined): string {
  if (porsi === null || porsi === undefined) return "tidak tersedia";
  return `${angka(porsi * 100, 0)}%`;
}

export function minggu(m: number | null | undefined): string {
  if (m === null || m === undefined) return "tidak tersedia";
  return `minggu ke-${m}`;
}

/** Tanggal untuk minggu ke-m dari tanggal mulai (ISO). */
export function tanggalMinggu(mulaiIso: string, m: number): string {
  const d = new Date(`${mulaiIso}T00:00:00+07:00`);
  d.setUTCDate(d.getUTCDate() + m * 7);
  return new Intl.DateTimeFormat("id-ID", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: ZONA,
  }).format(d);
}

export function desimal(n: number | null | undefined, maks = 2): string {
  if (n === null || n === undefined) return "tidak tersedia";
  return angka(n, maks);
}

/** Format nilai `Angka` dari backend menurut satuannya. */
export function nilaiSatuan(n: number | null | undefined, satuan: string): string {
  if (satuan === "Rp") return rupiah(n);
  if (satuan === "minggu") return minggu(n);
  if (satuan === "porsi") return persen(n);
  return desimal(n);
}

/** Selisih B terhadap A. Selisih bukan laba, jadi tidak memakai kata rugi. */
export function selisihSatuan(n: number | null | undefined, satuan: string): string {
  if (n === null || n === undefined) return "tidak tersedia";
  if (n === 0) return "tetap";
  const tanda = n > 0 ? "+" : "-";
  const m = Math.abs(n);
  if (satuan === "Rp") return `${tanda}${rupiah(m)}`;
  if (satuan === "minggu") return `${tanda}${angka(m, 0)} minggu`;
  if (satuan === "porsi") return `${tanda}${angka(m * 100, 0)} poin persen`;
  return `${tanda}${angka(m, 2)}`;
}

export const NAMA_ANGKA: Record<string, string> = {
  modal_awal: "Modal awal",
  panen_pertama: "Panen pertama",
  laba_p50: "Laba P50",
  laba_p10: "Laba P10",
  laba_p90: "Laba P90",
  laba_harapan: "Laba harapan",
  minggu_balik_modal: "Balik modal tanpa variasi",
  balik_modal_p50: "Balik modal P50",
  balik_modal_p10: "Balik modal P10",
  balik_modal_p90: "Balik modal P90",
  peluang_balik_modal: "Peluang balik modal dalam horizon",
  modal_tambahan: "Modal tambahan",
  rasio_rc: "Rasio R/C",
};

export const NAMA_MODEL: Record<string, string> = {
  kelola_sendiri: "Kelola sendiri",
  bagi_hasil: "Bagi hasil",
  sewa: "Sewa",
};
