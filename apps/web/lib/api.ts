// Klien API bertipe. Tipe mengikuti skema Pydantic di services/api/app/models.
// TODO F-01: bangkitkan otomatis dari /openapi.json saat kontrak dibekukan (4 Des).

export type Titik = [number, number];
export type StatusBedengan = "aktif" | "bera" | "tidak_bisa_dipakai" | "dikeluarkan";
export type Template = "bedengan" | "bedengan_mulsa" | "guludan" | "baris" | "petak_sawah";

export interface Angka {
  nama: string;
  nilai: number | null;
  satuan: string;
  rumus: string;
  sumber: string[];
  asumsi: boolean;
}

export interface BedenganScene {
  kode: string;
  template: Template;
  x0: number;
  x1: number;
  y: number;
  lebar: number;
  sudut_deg: number;
  dikunci: boolean;
}

export interface PenanamanScene {
  kode: string;
  komoditas: string;
  tanam: number;
  panen: number;
  panen_akhir: number;
  selesai: number;
  rusak_pct: number;
}

export interface SceneSpec {
  skenario_id: string;
  lahan: { batas: Titik[]; batas_lokal: Titik[]; luas_m2: number; asal: Titik };
  terrain: { grid_m: number; x0: number; y0: number; lebar: number; tinggi: number; elevasi: number[] };
  tutupan_awal: string | null;
  tekstur_tanah: string | null;
  objek: { jenis: string; pos: Titik; tinggi_m: number | null }[];
  zona: { jenis: string; pusat: Titik | null; r: number | null; batas: Titik[] | null }[];
  bedengan: BedenganScene[];
  penanaman: PenanamanScene[];
  status: { kode: string; status: StatusBedengan; dari: number; sampai: number }[];
  horizon_minggu: number;
  tanggal_mulai: string;
}

export interface SkenarioRingkas {
  id: string;
  lahan_id: string;
  induk_id: string | null;
  nama: string;
  ringkasan: Angka[];
  kelas_risiko: string;
  peringatan: string[];
  durasi_detik: number;
}

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function sesiAnonim(): string | null {
  if (typeof window === "undefined") return null;
  try {
    let id = window.localStorage.getItem("growcast_session_id");
    if (!id) {
      id = `anon_${Math.random().toString(36).slice(2, 14)}`;
      window.localStorage.setItem("growcast_session_id", id);
    }
    return id;
  } catch {
    return null;
  }
}

async function minta<T>(path: string, init?: RequestInit): Promise<T> {
  const sid = sesiAnonim();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (sid) headers["X-Session-Id"] = sid;
  const r = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { ...headers, ...(init?.headers as Record<string, string> | undefined) },
  });
  if (!r.ok) {
    const isi = (await r.json().catch(() => null)) as { detail?: unknown } | null;
    throw new Error(typeof isi?.detail === "string" ? isi.detail : `Permintaan gagal (${r.status}).`);
  }
  return (await r.json()) as T;
}

export type Prioritas = "laba_total" | "cepat_balik_modal" | "risiko_rendah";
export type ModelPengelolaan = "kelola_sendiri" | "bagi_hasil" | "sewa";

export interface Parameter {
  modal?: number | null;
  prioritas?: Prioritas;
  model?: ModelPengelolaan;
  porsi_pemilik?: number;
  harga_sewa_ha_tahun?: number | null;
}

export interface Lahan {
  id: string;
  nama: string;
  luas_m2: number;
  luas_ha: number;
  asal: Titik;
  batas_lokal: Titik[];
  skenario_aktif: string | null;
}

export interface BalasanChat {
  balasan: string;
  skenario_id: string;
  sorot: string[];
  saran: string[];
  konfirmasi: boolean;
  model: string;
  tool: string[];
}

export interface PesanChat {
  peran: "user" | "asisten";
  isi: string;
  tool: string[];
  skenario_id: string | null;
  dibuat: string;
}

export interface LingkunganRingkas {
  tinggi_rata_m: number;
  lereng_rata_pct: number;
  lereng_maks_pct: number;
  arah_lereng_deg: number | null;
  suhu_bulanan_c: number[];
  hujan_bulanan_mm: number[];
  hujan_tahunan_mm: number;
  sumber: string[];
  belum_tersedia: string[];
}

export interface RingkasModel {
  model: ModelPengelolaan;
  aktif: boolean;
  tersedia: boolean;
  alasan_tidak_tersedia: string | null;
  total_masuk: number | null;
  total_keluar: number | null;
  laba: number | null;
  modal_awal: number | null;
  minggu_balik_modal: number | null;
  rasio_rc: number | null;
  kumulatif: number[];
  rumus: string;
}

export interface BalokGantt {
  tanam: number;
  panen: number;
  panen_akhir: number;
  selesai: number;
  gelombang: number;
  siklus: number;
  jumlah_bedengan: number;
  luas_m2: number;
  rusak_pct: number;
}

export interface Rincian {
  skenario_id: string;
  horizon_minggu: number;
  tanggal_mulai: string;
  model_aktif: ModelPengelolaan;
  model: RingkasModel[];
  gantt: { komoditas: string; nama: string; balok: BalokGantt[] }[];
}

export interface BarisBanding {
  nama: string;
  satuan: string;
  a: number | null;
  b: number | null;
  selisih: number | null;
}

export interface ObjekFoto {
  jenis: string;
  jumlah: number;
  arah_relatif: string;
  jarak_m: number;
}

export interface HasilVision {
  tutupan: string;
  tinggi_vegetasi_cm: number;
  objek: ObjekFoto[];
  genangan: boolean;
  kemiringan: string;
  warna_tanah: string;
  keyakinan: number;
}

export interface TemuanFoto {
  id: string;
  foto_id: string;
  lahan_id: string;
  jenis: string;
  x: number;
  y: number;
  r: number;
  keyakinan: number;
  dikonfirmasi: boolean;
  atribut: Record<string, unknown>;
}

export interface FotoLahan {
  id: string;
  lahan_id: string;
  nama_berkas: string;
  mime_type: string;
  url: string;
  label: string;
  lat: number | null;
  lon: number | null;
  arah: number | null;
  diambil: string | null;
  di_dalam_lahan: boolean | null;
  jarak_lahan_m: number | null;
  hasil_vision: HasilVision | null;
  sumber_analisis: string | null;
  temuan: TemuanFoto[];
}

/** Laporan PDF (FR-901). `gambar3d`: data URL PNG atau JPEG dari kanvas 3D. */
async function laporan(skenarioId: string, gambar3d: string | null): Promise<Blob> {
  const r = await fetch(`${BASE}/skenario/${skenarioId}/ekspor.pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ gambar_3d: gambar3d }),
  });
  if (!r.ok) {
    const isi = (await r.json().catch(() => null)) as { detail?: unknown } | null;
    throw new Error(typeof isi?.detail === "string" ? isi.detail : `Laporan gagal dibuat (${r.status}).`);
  }
  return r.blob();
}

/** Streaming SSE chat: panggil onDelta untuk tiap potongan teks, lalu kembalikan BalasanChat final. */
async function chatStream(
  lahanId: string,
  body: { pesan: string; skenario_id: string; minggu: number; terpilih: string[] },
  onDelta: (teks: string) => void,
  onReset?: () => void,
): Promise<BalasanChat> {
  const sid = sesiAnonim();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (sid) headers["X-Session-Id"] = sid;
  const r = await fetch(`${BASE}/lahan/${lahanId}/chat/stream`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  });
  if (!r.ok || !r.body) {
    const isi = (await r.json().catch(() => null)) as { detail?: unknown } | null;
    throw new Error(typeof isi?.detail === "string" ? isi.detail : `Permintaan gagal (${r.status}).`);
  }
  const reader = r.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let hasil: BalasanChat | null = null;
  let eventAktif = "message";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const baris = buf.split("\n");
    buf = baris.pop() ?? "";
    for (const line of baris) {
      const s = line.trim();
      if (!s) {
        eventAktif = "message";
        continue;
      }
      if (s.startsWith("event:")) {
        eventAktif = s.slice(6).trim();
      } else if (s.startsWith("data:")) {
        const payload = s.slice(5).trim();
        if (!payload) continue;
        if (eventAktif === "delta") {
          const parsed = JSON.parse(payload) as { teks?: string };
          if (parsed.teks) onDelta(parsed.teks);
        } else if (eventAktif === "reset") {
          // Teks sebelum pemanggilan tool bukan jawaban akhir: hapus dari tampilan.
          onReset?.();
        } else if (eventAktif === "done") {
          hasil = JSON.parse(payload) as BalasanChat;
        }
      }
    }
  }
  if (!hasil) throw new Error("Aliran balasan AI terputus sebelum selesai.");
  return hasil;
}

const kirim = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  buatLahan: (nama: string, batas: Titik[]) => minta<Lahan>("/lahan", kirim({ nama, batas })),
  lahan: (id: string) => minta<Lahan>(`/lahan/${id}`),
  pengayaan: (id: string) => minta<LingkunganRingkas>(`/lahan/${id}/lingkungan`, kirim({})),
  buatSkenario: (lahanId: string, parameter: Parameter) =>
    minta<SkenarioRingkas>(`/lahan/${lahanId}/skenario`, kirim({ parameter })),
  daftarSkenario: (lahanId: string) => minta<SkenarioRingkas[]>(`/lahan/${lahanId}/skenario`),
  skenario: (id: string) => minta<SkenarioRingkas>(`/skenario/${id}`),
  scene: (id: string) => minta<SceneSpec>(`/skenario/${id}/scene`),
  chat: (lahanId: string, body: { pesan: string; skenario_id: string; minggu: number; terpilih: string[] }) =>
    minta<BalasanChat>(`/lahan/${lahanId}/chat`, kirim(body)),
  chatStream,
  riwayatChat: (lahanId: string) => minta<PesanChat[]>(`/lahan/${lahanId}/chat`),
  laporan,
  rincian: (id: string) => minta<Rincian>(`/skenario/${id}/rincian`),
  bandingkan: (a: string, b: string) =>
    minta<BarisBanding[]>(`/skenario/bandingkan?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`),
  aksi: (id: string, body: Record<string, unknown>) =>
    minta<{ skenario: SkenarioRingkas }>(`/skenario/${id}/aksi`, kirim(body)),
  daftarLahan: () => minta<Lahan[]>("/lahan"),
  hapusLahan: (id: string) =>
    minta<{ dihapus: boolean; foto: number }>(`/lahan/${id}`, { method: "DELETE" }),
  buatDemo: () => minta<Lahan>("/lahan/demo", kirim({})),
  unggahFoto: (
    lahanId: string,
    body: {
      data_url: string;
      nama_berkas: string;
      label: string;
      lat: number | null;
      lon: number | null;
      arah: number | null;
      diambil: string | null;
    },
  ) => minta<FotoLahan>(`/lahan/${lahanId}/foto`, kirim(body)),
  daftarFoto: (lahanId: string) => minta<FotoLahan[]>(`/lahan/${lahanId}/foto`),
  analisisFoto: (fotoId: string) => minta<FotoLahan>(`/foto/${fotoId}/analisis`, kirim({})),
  ubahTemuan: (
    temuanId: string,
    body: { dikonfirmasi?: boolean; x?: number; y?: number; r?: number; hapus?: boolean },
  ) =>
    minta<TemuanFoto | { dihapus: boolean }>(`/temuan/${temuanId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
};
