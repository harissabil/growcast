"use client";

// Laci bawah layar utama: Jadwal (FR-804), Arus kas, Model pengelolaan (FR-803), Bandingkan (FR-802).
// Semua angka dari endpoint /skenario/{id}/rincian dan /skenario/bandingkan.

import { useEffect, useState } from "react";
import { api, type BarisBanding, type ModelPengelolaan, type Rincian, type SkenarioRingkas } from "@/lib/api";
import { minggu as fMinggu, NAMA_ANGKA, NAMA_MODEL, desimal, nilaiSatuan, rupiah, selisihSatuan } from "@/lib/format";
import { Gantt } from "./Gantt";
import { GrafikKas } from "./GrafikKas";
import css from "./laci.module.css";

type Tab = "jadwal" | "kas" | "model" | "banding";

const TAB: { id: Tab; label: string }[] = [
  { id: "jadwal", label: "Jadwal" },
  { id: "kas", label: "Arus kas" },
  { id: "model", label: "Model pengelolaan" },
  { id: "banding", label: "Bandingkan" },
];

async function muatRincian(skenarioId: string, mock: boolean): Promise<Rincian> {
  if (mock) return fetch("/mock/rincian.mock.json").then((r) => r.json() as Promise<Rincian>);
  return api.rincian(skenarioId);
}

/** Minggu balik modal yang kosong berarti modal belum kembali dalam horizon, bukan data hilang. */
function nilaiBanding(nama: string, n: number | null, satuan: string): string {
  if (n === null && (nama === "minggu_balik_modal" || nama.startsWith("balik_modal_"))) {
    return "belum dalam horizon";
  }
  return nilaiSatuan(n, satuan);
}

function kasAktif(r: Rincian): number[] {
  return r.model.find((m) => m.aktif)?.kumulatif ?? [];
}

export function LaciRincian({
  lahanId,
  skenarioId,
  minggu,
  onGantiSkenario,
}: {
  lahanId: string | null;
  skenarioId: string;
  minggu: number;
  onGantiSkenario: (id: string) => void;
}) {
  const [tab, setTab] = useState<Tab | null>("jadwal");
  const [rincian, setRincian] = useState<Rincian | null>(null);
  const [galat, setGalat] = useState<string | null>(null);

  useEffect(() => {
    let batal = false;
    muatRincian(skenarioId, lahanId === null).then(
      (r) => {
        if (batal) return;
        setGalat(null);
        setRincian(r);
      },
      (e: Error) => !batal && setGalat(e.message),
    );
    return () => {
      batal = true;
    };
  }, [skenarioId, lahanId]);

  return (
    <section className={css.laci} aria-label="Rincian skenario">
      <div className="pilihan" role="group" aria-label="Rincian">
        {TAB.map((t) => (
          <button
            key={t.id}
            type="button"
            className="tombol"
            aria-pressed={tab === t.id}
            onClick={() => setTab((lama) => (lama === t.id ? null : t.id))}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab && (
        <div className={css.isi}>
          {galat && (
            <p className={css.galat} role="alert">
              {galat}
            </p>
          )}
          {!galat && !rincian && <p>Memuat rincian</p>}
          {rincian && tab === "jadwal" && <Gantt rincian={rincian} minggu={minggu} />}
          {rincian && tab === "kas" && <ArusKas rincian={rincian} />}
          {rincian && tab === "model" && (
            <ModelPengelolaanTab rincian={rincian} skenarioId={skenarioId} bisaUbah={lahanId !== null} onGanti={onGantiSkenario} />
          )}
          {rincian && tab === "banding" && (
            <Bandingkan lahanId={lahanId} skenarioId={skenarioId} rincian={rincian} />
          )}
        </div>
      )}
    </section>
  );
}

function ArusKas({ rincian }: { rincian: Rincian }) {
  const m = rincian.model.find((x) => x.aktif);
  if (!m) return null;
  if (!m.tersedia) {
    return (
      <p>
        <b>Arus kas tidak tersedia</b> untuk {NAMA_MODEL[m.model].toLowerCase()}: {m.alasan_tidak_tersedia}.
      </p>
    );
  }
  return (
    <>
      <dl className={css.angkaBaris}>
        <div>
          <dt>Penerimaan</dt>
          <dd>{rupiah(m.total_masuk)}</dd>
        </div>
        <div>
          <dt>Biaya</dt>
          <dd>{rupiah(m.total_keluar)}</dd>
        </div>
        <div>
          <dt>Laba harapan</dt>
          <dd>{rupiah(m.laba)}</dd>
        </div>
        <div>
          <dt>Modal awal</dt>
          <dd>{rupiah(m.modal_awal)}</dd>
        </div>
      </dl>
      <GrafikKas
        judul={`Kas kumulatif ${NAMA_MODEL[m.model].toLowerCase()} per minggu`}
        garis={[{ label: NAMA_MODEL[m.model], nilai: m.kumulatif, aktif: true }]}
      />
    </>
  );
}

function ModelPengelolaanTab({
  rincian,
  skenarioId,
  bisaUbah,
  onGanti,
}: {
  rincian: Rincian;
  skenarioId: string;
  bisaUbah: boolean;
  onGanti: (id: string) => void;
}) {
  const [proses, setProses] = useState(false);
  const [galat, setGalat] = useState<string | null>(null);
  const baris: { label: string; isi: (m: Rincian["model"][number]) => string }[] = [
    { label: "Laba harapan", isi: (m) => rupiah(m.laba) },
    { label: "Modal awal", isi: (m) => rupiah(m.modal_awal) },
    {
      // Hasil dan harga nilai tengah. Angka utama di strip memakai P50 Monte Carlo.
      label: "Balik modal tanpa variasi",
      isi: (m) => {
        if (!m.tersedia) return "tidak tersedia";
        if (!m.modal_awal) return "tanpa modal";
        return m.minggu_balik_modal === null ? "belum dalam horizon" : fMinggu(m.minggu_balik_modal);
      },
    },
    { label: "Rasio R/C", isi: (m) => desimal(m.rasio_rc) },
    { label: "Penerimaan", isi: (m) => rupiah(m.total_masuk) },
    { label: "Biaya", isi: (m) => rupiah(m.total_keluar) },
  ];

  const pakai = async (model: ModelPengelolaan) => {
    setProses(true);
    setGalat(null);
    try {
      const r = await api.aksi(skenarioId, { tool: "ubah_parameter", model });
      onGanti(r.skenario.id);
    } catch (e) {
      setGalat((e as Error).message);
    } finally {
      setProses(false);
    }
  };

  return (
    <>
      {galat && (
        <p className={css.galat} role="alert">
          {galat}
        </p>
      )}
      <div className={css.gulirTabel}>
        <table className="tabel">
          <thead>
            <tr>
              <th scope="col">Angka untuk pemilik</th>
              {rincian.model.map((m) => (
                <th key={m.model} scope="col" className="angka">
                  {m.aktif ? <b>{NAMA_MODEL[m.model]} (aktif)</b> : NAMA_MODEL[m.model]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {baris.map((b) => (
              <tr key={b.label}>
                <th scope="row">{b.label}</th>
                {rincian.model.map((m) => (
                  <td key={m.model} className="angka">
                    {b.isi(m)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className={css.daftar}>
        {rincian.model.map((m) => (
          <li key={m.model}>
            <b>{NAMA_MODEL[m.model]}:</b> {m.tersedia ? m.rumus : `tidak tersedia, ${m.alasan_tidak_tersedia}`}.
          </li>
        ))}
      </ul>
      <GrafikKas
        judul="Kas kumulatif tiga model pengelolaan"
        garis={rincian.model.map((m) => ({ label: NAMA_MODEL[m.model], nilai: m.kumulatif, aktif: m.aktif }))}
      />
      {bisaUbah && (
        <div className="pilihan">
          {rincian.model
            .filter((m) => !m.aktif && m.tersedia)
            .map((m) => (
              <button key={m.model} type="button" className="tombol" disabled={proses} onClick={() => pakai(m.model)}>
                Pakai {NAMA_MODEL[m.model].toLowerCase()}
              </button>
            ))}
        </div>
      )}
    </>
  );
}

function Bandingkan({
  lahanId,
  skenarioId,
  rincian,
}: {
  lahanId: string | null;
  skenarioId: string;
  rincian: Rincian;
}) {
  const [daftar, setDaftar] = useState<SkenarioRingkas[]>([]);
  const [pembanding, setPembanding] = useState<string>("");
  const [baris, setBaris] = useState<BarisBanding[] | null>(null);
  const [rincianB, setRincianB] = useState<Rincian | null>(null);
  const [galat, setGalat] = useState<string | null>(null);

  useEffect(() => {
    if (!lahanId) return;
    api.daftarSkenario(lahanId).then(
      (d) => {
        const lain = d.filter((s) => s.id !== skenarioId);
        setDaftar(lain);
        const induk = d.find((s) => s.id === skenarioId)?.induk_id;
        setPembanding((lama) =>
          lain.some((s) => s.id === lama) ? lama : (lain.find((s) => s.id === induk)?.id ?? lain[0]?.id ?? ""),
        );
      },
      (e: Error) => setGalat(e.message),
    );
  }, [lahanId, skenarioId]);

  useEffect(() => {
    if (!pembanding) return;
    let batal = false;
    Promise.all([api.bandingkan(pembanding, skenarioId), api.rincian(pembanding)]).then(
      ([b, r]) => {
        if (batal) return;
        setGalat(null);
        setBaris(b);
        setRincianB(r);
      },
      (e: Error) => !batal && setGalat(e.message),
    );
    return () => {
      batal = true;
    };
  }, [pembanding, skenarioId]);

  if (!lahanId) return <p>Perbandingan tersedia untuk lahan yang ditandai di peta.</p>;
  if (daftar.length === 0) {
    return <p>Belum ada skenario lain. Ubah skenario lewat chat, lalu bandingkan di sini.</p>;
  }
  const namaB = daftar.find((s) => s.id === pembanding)?.nama ?? "Pembanding";
  return (
    <>
      {galat && (
        <p className={css.galat} role="alert">
          {galat}
        </p>
      )}
      <div className="field">
        <label htmlFor="pembanding">Bandingkan skenario aktif dengan</label>
        <select id="pembanding" value={pembanding} onChange={(e) => setPembanding(e.target.value)}>
          {daftar.map((s) => (
            <option key={s.id} value={s.id}>
              {s.nama}
            </option>
          ))}
        </select>
      </div>
      {baris && (
        <div className={css.gulirTabel}>
          <table className="tabel">
            <thead>
              <tr>
                <th scope="col">Angka</th>
                <th scope="col" className="angka">
                  {namaB}
                </th>
                <th scope="col" className="angka">
                  <b>Skenario aktif</b>
                </th>
                <th scope="col" className="angka">
                  Selisih
                </th>
              </tr>
            </thead>
            <tbody>
              {baris.map((b) => (
                <tr key={b.nama}>
                  <th scope="row">{NAMA_ANGKA[b.nama] ?? b.nama.replaceAll("_", " ")}</th>
                  <td className="angka">{nilaiBanding(b.nama, b.a, b.satuan)}</td>
                  <td className="angka">{nilaiBanding(b.nama, b.b, b.satuan)}</td>
                  <td className="angka">{selisihSatuan(b.selisih, b.satuan)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {rincianB && (
        <GrafikKas
          judul="Kas kumulatif skenario aktif dan pembanding"
          garis={[
            { label: namaB, nilai: kasAktif(rincianB), aktif: false },
            { label: "Skenario aktif", nilai: kasAktif(rincian), aktif: true },
          ]}
        />
      )}
    </>
  );
}
