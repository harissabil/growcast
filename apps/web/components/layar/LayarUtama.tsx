"use client";

import dynamic from "next/dynamic";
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
  loading: () => <p className={css.memuat}>Memuat simulasi 3D</p>,
});

interface Data {
  lahanId: string | null; // null untuk lahan contoh (mock offline)
  skenarioId: string;
  nama: string;
  spec: SceneSpec;
  ringkasan: Angka[];
  kelasRisiko: string;
  peringatan: string[];
}

function perangkatLemah(): boolean {
  if (typeof window === "undefined") return false;
  return window.innerWidth < 600 || (navigator.hardwareConcurrency ?? 8) < 4;
}

async function muatContoh(): Promise<Data> {
  const [spec, r] = await Promise.all([
    fetch("/mock/scene.mock.json").then((x) => x.json() as Promise<SceneSpec>),
    fetch("/mock/ringkasan.mock.json").then(
      (x) => x.json() as Promise<{ ringkasan: Angka[]; kelas_risiko: string; peringatan: string[] }>,
    ),
  ]);
  return {
    lahanId: null,
    skenarioId: spec.skenario_id,
    nama: "Lahan contoh",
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
  if (id === "contoh") return muatContoh();
  const lahan = await api.lahan(id);
  let sid = lahan.skenario_aktif;
  if (!sid) sid = (await api.daftarSkenario(id)).at(-1)?.id ?? null;
  if (!sid) throw new Error("Lahan ini belum punya skenario.");
  return muatSkenario(id, lahan.nama, sid);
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
  const [pdf, setPdf] = useState<"siap" | "proses">("siap");
  const [galatPdf, setGalatPdf] = useState<string | null>(null);
  const pengambil = useRef<PengambilGambar | null>(null);
  const simpanPengambil = useCallback((f: PengambilGambar | null) => {
    pengambil.current = f;
  }, []);

  useEffect(() => {
    muat(id).then(setData, (e: Error) => setGalat(e.message));
  }, [id]);

  const indeks = useMemo(() => (data ? indeksPenanaman(data.spec) : null), [data]);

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
      // Gagal mengambil gambar 3D tidak menggagalkan laporan: PDF dibuat tanpa bagian Gambar 3D.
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
    // Bedengan yang disebut chatbot disorot di 3D (FR-604).
    if (b.sorot.length) setTerpilih(b.sorot);
    await gantiSkenario(b.skenario_id);
  };

  if (galat) return <p className={css.galat}>{galat}</p>;
  if (!data || !indeks) return <p className={css.memuat}>Memuat lahan</p>;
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
    <div className={css.layar}>
      <header className={css.bilah}>
        <h1 className={css.judul}>{data.nama}</h1>
        <span className="sekunder">
          {luasM2(spec.lahan.luas_m2)}, {luasHa(spec.lahan.luas_m2)}
        </span>
        {data.lahanId && (
          <div className={css.aksiBilah}>
            {galatPdf && (
              <p className={css.galatBilah} role="alert">
                {galatPdf}
              </p>
            )}
            <button type="button" className="tombol tombol-utama tombol-ikon" onClick={unduhPdf} disabled={pdf === "proses"}>
              <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
                <path d="M11 3h2v9.6l3.3-3.3 1.4 1.4L12 16.4l-5.7-5.7 1.4-1.4 3.3 3.3zM4 18h16v2H4z" fill="currentColor" />
              </svg>
              {pdf === "proses" ? "Menyiapkan PDF" : "Unduh PDF"}
            </button>
          </div>
        )}
      </header>

      <main className={css.kiri}>
        {data.peringatan.length > 0 && (
          <p className={css.peringatan}>
            <b>Perhatian:</b> {data.peringatan.join(". ")}.
          </p>
        )}
        <StripRingkasan ringkasan={data.ringkasan} kelasRisiko={data.kelasRisiko} horizon={H} />

        <div className={css.sceneBungkus}>
          <div className={css.kontrolScene}>
            <Pilihan
              label="Tampilan"
              nilai={tampilan}
              onPilih={setTampilan}
              opsi={[
                { id: "realistis", label: "Realistis" },
                { id: "data", label: "Data" },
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
              <div className="field">
                <label htmlFor="sorot">Sorot komoditas</label>
                <select id="sorot" value={sorot ?? ""} onChange={(e) => setSorot(e.target.value || null)}>
                  <option value="">Tidak ada</option>
                  {daftarKomoditas(spec).map((k) => (
                    <option key={k} value={k}>
                      {k}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>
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
          {detail.length > 0 && (
            <aside className={css.detail} aria-label="Detail bedengan">
              <h2 className={css.subjudul}>
                {detail.length === 1 ? `Bedengan ${detail[0].kode}` : `${detail.length} bedengan`}
              </h2>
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
              <button type="button" className="tombol" onClick={() => setTerpilih([])}>
                Tutup
              </button>
            </aside>
          )}
        </div>

        <div className={css.waktu}>
          <button
            type="button"
            className="tombol"
            onClick={() => setMinggu((m) => Math.max(0, m - 1))}
            disabled={minggu === 0}
          >
            Minggu sebelumnya
          </button>
          <div className={`field ${css.slider}`}>
            <label htmlFor="minggu">
              Minggu {minggu} dari {H}, {tanggalMinggu(spec.tanggal_mulai, minggu)}
            </label>
            <input
              id="minggu"
              type="range"
              min={0}
              max={H}
              step={1}
              value={minggu}
              onChange={(e) => setMinggu(Number(e.target.value))}
            />
          </div>
          <button
            type="button"
            className="tombol"
            onClick={() => setMinggu((m) => Math.min(H, m + 1))}
            disabled={minggu === H}
          >
            Minggu berikutnya
          </button>
        </div>

        <LaciRincian
          lahanId={data.lahanId}
          skenarioId={data.skenarioId}
          minggu={minggu}
          onGantiSkenario={gantiSkenario}
        />
      </main>

      <aside className={css.chat}>
        {data.lahanId ? (
          <PanelChat
            lahanId={data.lahanId}
            skenarioId={data.skenarioId}
            minggu={minggu}
            terpilih={terpilih}
            onBalasan={terimaBalasan}
          />
        ) : (
          <>
            <h2 className={css.subjudul}>Chat</h2>
            <p>Chat tersedia untuk lahan yang ditandai di peta.</p>
          </>
        )}
      </aside>
    </div>
  );
}
