"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { PanelChat } from "@/components/chat/PanelChat";
import { LaciRincian } from "@/components/ringkasan/LaciRincian";
import { StripRingkasan } from "@/components/ringkasan/StripRingkasan";
import type { Lahan3DProps, PengambilGambar, Sudut, Tampilan } from "@/components/scene/Lahan3D";
import { type Angka, api, type BalasanChat, type SceneSpec } from "@/lib/api";
import { luasHa, luasM2, tanggalMinggu } from "@/lib/format";
import { daftarKomoditas, indeksPenanaman, keadaan } from "@/lib/scene";
import { namaBerkas, unduhBlob } from "@/lib/unduh";
import css from "./layar.module.css";

const Lahan3D = dynamic<Lahan3DProps>(() => import("@/components/scene/Lahan3D"), {
  ssr: false,
  loading: () => <p className={css.memuat}>Memuat simulasi 3D...</p>,
});

interface Data {
  lahanId: string | null;
  skenarioId: string;
  nama: string;
  spec: SceneSpec;
  ringkasan: Angka[];
  kelasRisiko: string;
  peringatan: string[];
}

const LANGKAH_PUTAR_MS = 600;

function perangkatLemah(): boolean {
  if (typeof window === "undefined") return false;
  return window.innerWidth < 600 || (navigator.hardwareConcurrency ?? 8) < 4;
}

async function muatContohOffline(): Promise<Data> {
  const [spec, r] = await Promise.all([
    fetch("/mock/scene.mock.json").then((x) => x.json() as Promise<SceneSpec>),
    fetch("/mock/ringkasan.mock.json").then(
      (x) => x.json() as Promise<{ ringkasan: Angka[]; kelas_risiko: string; peringatan: string[] }>,
    ),
  ]);
  return {
    lahanId: null,
    skenarioId: spec.skenario_id,
    nama: "Lahan contoh (offline)",
    spec,
    ringkasan: r.ringkasan,
    kelasRisiko: r.kelas_risiko,
    peringatan: r.peringatan,
  };
}

async function muatSkenario(lahanId: string, nama: string, sid: string): Promise<Data> {
  const [sk, spec] = await Promise.all([api.skenario(sid), api.scene(sid)]);
  return {
    lahanId,
    skenarioId: sid,
    nama,
    spec,
    ringkasan: sk.ringkasan,
    kelasRisiko: sk.kelas_risiko,
    peringatan: sk.peringatan,
  };
}

async function muat(id: string): Promise<Data> {
  if (id === "contoh") {
    try {
      const demo = await api.buatDemo();
      if (demo.skenario_aktif) {
        return await muatSkenario(demo.id, demo.nama, demo.skenario_aktif);
      }
    } catch {
      // Jatuh kembali ke mock statis bila backend offline.
    }
    return muatContohOffline();
  }
  const lahan = await api.lahan(id);
  const terakhir = async () => (await api.daftarSkenario(id)).at(-1)?.id ?? null;
  const sid = lahan.skenario_aktif ?? (await terakhir());
  if (!sid) throw new Error("Lahan ini belum punya skenario.");
  try {
    return await muatSkenario(id, lahan.nama, sid);
  } catch (e) {
    // Skenario aktif bisa sudah tidak ada; pakai skenario terakhir yang masih tersimpan.
    const cadangan = await terakhir();
    if (!cadangan || cadangan === sid) throw e;
    return muatSkenario(id, lahan.nama, cadangan);
  }
}

function Pilihan<T extends string>({
  opsi,
  nilai,
  onPilih,
  label,
}: {
  opsi: { id: T; label: string }[];
  nilai: T;
  onPilih: (v: T) => void;
  label: string;
}) {
  return (
    <div className="pilihan" role="group" aria-label={label}>
      {opsi.map((o) => (
        <button
          key={o.id}
          type="button"
          className="tombol"
          aria-pressed={nilai === o.id}
          onClick={() => onPilih(o.id)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function LayarUtama({ id }: { id: string }) {
  const [data, setData] = useState<Data | null>(null);
  const [galat, setGalat] = useState<string | null>(null);
  const [minggu, setMinggu] = useState(0);
  const [tampilan, setTampilan] = useState<Tampilan>(() => (perangkatLemah() ? "data" : "realistis"));
  const [sudut, setSudut] = useState<Sudut>("perspektif");
  const [terpilih, setTerpilih] = useState<string[]>([]);
  const [sorot, setSorot] = useState<string | null>(null);
  const [bukaRincian, setBukaRincian] = useState(false);
  const [chatTerbuka, setChatTerbuka] = useState(true);
  const [pdf, setPdf] = useState<"siap" | "proses">("siap");
  const [putar, setPutar] = useState(false);
  const [galatPdf, setGalatPdf] = useState<string | null>(null);
  const pengambil = useRef<PengambilGambar | null>(null);
  const simpanPengambil = useCallback((f: PengambilGambar | null) => {
    pengambil.current = f;
  }, []);

  useEffect(() => {
    muat(id).then(setData, (e: Error) => setGalat(e.message));
  }, [id]);

  const indeks = useMemo(() => (data ? indeksPenanaman(data.spec) : null), [data]);
  const horizon = data?.spec.horizon_minggu ?? 0;

  // Putar: maju satu minggu per langkah, tanpa animasi di antara minggu. Berhenti sendiri di
  // minggu terakhir; geser slider atau tombol minggu juga menghentikannya.
  const mingguRef = useRef(minggu);
  useEffect(() => {
    mingguRef.current = minggu;
  }, [minggu]);
  useEffect(() => {
    if (!putar) return;
    const t = window.setInterval(() => {
      if (mingguRef.current >= horizon) setPutar(false);
      else setMinggu(mingguRef.current + 1);
    }, LANGKAH_PUTAR_MS);
    return () => window.clearInterval(t);
  }, [putar, horizon]);

  const gantiMinggu = (m: number) => {
    setPutar(false);
    setMinggu(m);
  };
  const tombolPutar = () => {
    if (putar) {
      setPutar(false);
      return;
    }
    if (minggu >= horizon) setMinggu(0);
    setPutar(true);
  };

  const gantiSkenario = async (sid: string) => {
    if (!data?.lahanId || sid === data.skenarioId) return;
    try {
      setData(await muatSkenario(data.lahanId, data.nama, sid));
    } catch (e) {
      setGalat((e as Error).message);
    }
  };

  const unduhPdf = async () => {
    if (!data?.lahanId) return;
    setPdf("proses");
    setGalatPdf(null);
    try {
      const gambar = pengambil.current?.() ?? null;
      unduhBlob(await api.laporan(data.skenarioId, gambar), namaBerkas(data.nama));
    } catch (e) {
      setGalatPdf((e as Error).message);
    } finally {
      setPdf("siap");
    }
  };

  const terimaBalasan = async (b: BalasanChat) => {
    if (!data?.lahanId) return;
    if (b.sorot.length) setTerpilih(b.sorot);
    await gantiSkenario(b.skenario_id);
  };

  if (galat) {
    return (
      <div className={css.galatWrap}>
        <p className={css.galat}>{galat}</p>
        <Link href="/" className="tombol tombol-utama">
          ← Kembali ke Daftar Proyek
        </Link>
      </div>
    );
  }
  if (!data || !indeks) return <p className={css.memuat}>Menyiapkan simulasi 3D...</p>;

  const { spec } = data;
  const H = spec.horizon_minggu;

  const pilih = (kode: string, tambah: boolean) =>
    setTerpilih((lama) =>
      tambah ? (lama.includes(kode) ? lama.filter((k) => k !== kode) : [...lama, kode]) : [kode],
    );

  const detail = terpilih.map((kode) => {
    const b = spec.bedengan.find((x) => x.kode === kode);
    return { kode, luas: b ? (b.x1 - b.x0) * b.lebar : 0, k: keadaan(spec, indeks, kode, minggu) };
  });

  return (
    <div className={chatTerbuka ? css.layar : css.layarPenuh}>
      {/* KIRI: KANVAS 3D PENUH + FLOATING HUD */}
      <main className={css.viewport}>
        <div className={css.scene}>
          <Lahan3D
            spec={spec}
            minggu={minggu}
            tampilan={tampilan}
            sudut={sudut}
            terpilih={terpilih}
            sorotKomoditas={sorot}
            onPilih={pilih}
            onPengambil={simpanPengambil}
          />
        </div>

        {/* Floating Top-Left: Proyek + Kontrol 3D */}
        <div className={css.hudTopLeft}>
          <div className={css.hudChip}>
            <Link href="/" className={css.backLink} aria-label="Kembali ke proyek">
              ← Proyek
            </Link>
            <span className={css.sep} aria-hidden="true" />
            <strong className={css.namaLahan}>{data.nama}</strong>
            <span className={css.luasTag}>
              {luasM2(spec.lahan.luas_m2)} ({luasHa(spec.lahan.luas_m2)})
            </span>
          </div>

          <div className={css.hudControls}>
            <Pilihan
              label="Tampilan"
              nilai={tampilan}
              onPilih={setTampilan}
              opsi={[
                { id: "realistis", label: "3D Realistis" },
                { id: "data", label: "Mode Data" },
              ]}
            />
            <Pilihan
              label="Sudut pandang"
              nilai={sudut}
              onPilih={setSudut}
              opsi={[
                { id: "perspektif", label: "Perspektif" },
                { id: "dekat", label: "Dekat" },
                { id: "atas", label: "Atas" },
              ]}
            />
            {tampilan === "data" && (
              <select
                aria-label="Sorot komoditas"
                className={css.selectMini}
                value={sorot ?? ""}
                onChange={(e) => setSorot(e.target.value || null)}
              >
                <option value="">Sorot komoditas...</option>
                {daftarKomoditas(spec).map((k) => (
                  <option key={k} value={k}>
                    {k}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>

        {/* Floating Top-Right: Rincian & Unduh PDF */}
        <div className={css.hudTopRight}>
          {galatPdf && (
            <span className={css.galatTag} role="alert">
              {galatPdf}
            </span>
          )}
          {/* Satu wadah kaca seperti chip kiri; tombol sama lebar dan sama tinggi. */}
          <div className={css.hudAksi}>
            <button
              type="button"
              className="tombol"
              aria-pressed={bukaRincian}
              onClick={() => setBukaRincian((v) => !v)}
            >
              {bukaRincian ? "Tutup Rincian" : "Rincian & Grafik"}
            </button>
            {data.lahanId && (
              <button
                type="button"
                className="tombol tombol-utama"
                onClick={unduhPdf}
                disabled={pdf === "proses"}
              >
                {pdf === "proses" ? "Menyiapkan..." : "Unduh PDF"}
              </button>
            )}
            {!chatTerbuka && (
              <button type="button" className="tombol" onClick={() => setChatTerbuka(true)}>
                Buka Chat
              </button>
            )}
          </div>
        </div>

        {/* Floating Detail Bedengan saat diklik di 3D */}
        {detail.length > 0 && (
          <aside className={css.detail} aria-label="Detail bedengan">
            <div className={css.detailHead}>
              <h2 className={css.subjudul}>
                {detail.length === 1 ? `Bedengan ${detail[0].kode}` : `${detail.length} bedengan dipilih`}
              </h2>
              <button type="button" className="tombol" onClick={() => setTerpilih([])}>
                Tutup
              </button>
            </div>
            <table className="tabel">
              <thead>
                <tr>
                  <th>Kode</th>
                  <th>Komoditas</th>
                  <th>Status</th>
                  <th className="angka">Luas</th>
                </tr>
              </thead>
              <tbody>
                {detail.map((d) => (
                  <tr key={d.kode}>
                    <td>{d.kode}</td>
                    <td>{d.k.komoditas ?? "kosong"}</td>
                    <td>{d.k.rusak ? <b>rusak</b> : d.k.status.replaceAll("_", " ")}</td>
                    <td className="angka">{luasM2(d.luas)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </aside>
        )}

        {/* Floating Bottom Dock: KPI Ringkas + Timeline Scrubber */}
        <div className={css.hudBottom}>
          <StripRingkasan ringkasan={data.ringkasan} kelasRisiko={data.kelasRisiko} horizon={H} />

          <div className={css.timelineDock}>
            <label htmlFor="minggu" className={css.sliderLabel}>
              <strong>Minggu {minggu}</strong> / {H} · {tanggalMinggu(spec.tanggal_mulai, minggu)}
            </label>
            <div className={css.kontrolMinggu}>
              <button
                type="button"
                className={`tombol tombol-utama ${css.tombolPutar}`}
                onClick={tombolPutar}
                aria-pressed={putar}
                aria-label={putar ? "Jeda simulasi" : "Putar simulasi minggu demi minggu"}
              >
                {putar ? "❚❚ Jeda" : "▶ Putar"}
              </button>
              <button
                type="button"
                className="tombol"
                onClick={() => gantiMinggu(Math.max(0, minggu - 1))}
                disabled={minggu === 0}
                aria-label="Minggu sebelumnya"
              >
                ‹
              </button>
              <input
                id="minggu"
                type="range"
                min={0}
                max={H}
                step={1}
                value={minggu}
                onChange={(e) => gantiMinggu(Number(e.target.value))}
              />
              <button
                type="button"
                className="tombol"
                onClick={() => gantiMinggu(Math.min(H, minggu + 1))}
                disabled={minggu === H}
                aria-label="Minggu berikutnya"
              >
                ›
              </button>
            </div>
          </div>
        </div>

        {/* Slide-over Analytics Sheet (Gantt, Arus Kas, Model, Bandingkan) */}
        {bukaRincian && (
          <section className={css.rincianSheet} aria-label="Rincian simulasi">
            <div className={css.sheetHead}>
              <strong>Rincian Jadwal, Arus Kas &amp; Perbandingan</strong>
              <button type="button" className="tombol" onClick={() => setBukaRincian(false)}>
                Tutup
              </button>
            </div>
            <div className={css.sheetBody}>
              <LaciRincian
                lahanId={data.lahanId}
                skenarioId={data.skenarioId}
                minggu={minggu}
                onGantiSkenario={gantiSkenario}
              />
            </div>
          </section>
        )}
      </main>

      {/* KANAN: AI COPILOT CHAT PENUH (BISA COLLAPSE) */}
      {chatTerbuka && (
        <aside className={css.chat}>
          {data.lahanId ? (
            <PanelChat
              lahanId={data.lahanId}
              skenarioId={data.skenarioId}
              minggu={minggu}
              terpilih={terpilih}
              onBalasan={terimaBalasan}
              onTutup={() => setChatTerbuka(false)}
            />
          ) : (
            <div className={css.chatOffline}>
              <div className={css.detailHead}>
                <h2 className={css.subjudul}>Growcast Copilot</h2>
                <button type="button" className="tombol" onClick={() => setChatTerbuka(false)}>
                  Tutup ✕
                </button>
              </div>
              <p className="sekunder">Backend sedang offline. Jalankan server API untuk mengaktifkan AI Copilot.</p>
            </div>
          )}
        </aside>
      )}
    </div>
  );
}
