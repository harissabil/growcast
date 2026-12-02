"use client";

// Layar pertama: tandai batas lahan, isi preferensi, lalu buat simulasi.
// Tanpa kunci Maps, input koordinat manual (FR-107) dipakai sebagai cadangan.

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, type ModelPengelolaan, type Prioritas } from "@/lib/api";
import { luasHa, luasM2 } from "@/lib/format";
import { KUNCI_MAPS } from "@/lib/maps";
import { type LonLat, luasM2 as hitungLuas, uraiKoordinat, validasi } from "@/lib/poligon";
import { PetaLahan } from "./PetaLahan";
import css from "./input.module.css";

type Mode = "peta" | "koordinat";

function Pilihan<T extends string>(props: {
  label: string;
  nilai: T;
  opsi: { id: T; label: string }[];
  onPilih: (v: T) => void;
}) {
  return (
    <div className="field">
      <span className={css.label} id={`label-${props.label}`}>
        {props.label}
      </span>
      <div className="pilihan" role="group" aria-labelledby={`label-${props.label}`}>
        {props.opsi.map((o) => (
          <button
            key={o.id}
            type="button"
            className="tombol"
            aria-pressed={props.nilai === o.id}
            onClick={() => props.onPilih(o.id)}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function angkaRupiah(teks: string): number | null {
  const bersih = teks.replace(/[^\d]/g, "");
  return bersih ? Number(bersih) : null;
}

export function InputLahan() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>(KUNCI_MAPS ? "peta" : "koordinat");
  const [titik, setTitik] = useState<LonLat[]>([]);
  const [teksKoordinat, setTeksKoordinat] = useState("");
  const [nama, setNama] = useState("");
  const [modal, setModal] = useState("");
  const [prioritas, setPrioritas] = useState<Prioritas>("laba_total");
  const [model, setModel] = useState<ModelPengelolaan>("kelola_sendiri");
  const [porsi, setPorsi] = useState("50");
  const [sewa, setSewa] = useState("");
  const [galat, setGalat] = useState<string | null>(null);
  const [proses, setProses] = useState<string | null>(null);

  const ubahKoordinat = (teks: string) => {
    setTeksKoordinat(teks);
    const { titik: t, salah } = uraiKoordinat(teks);
    setTitik(t);
    setGalat(salah.length ? `Baris ${salah.join(", ")} bukan koordinat "lintang, bujur".` : null);
  };

  const luas = titik.length >= 3 ? hitungLuas(titik) : 0;

  const kirim = async (e: React.FormEvent) => {
    e.preventDefault();
    const salah = validasi(titik) ?? (nama.trim() ? null : "Nama lahan belum diisi.");
    if (salah) return setGalat(salah);
    if (model === "sewa" && angkaRupiah(sewa) === null) {
      return setGalat("Harga sewa per ha per tahun belum diisi.");
    }
    setGalat(null);
    try {
      setProses("Menyimpan batas lahan");
      const lahan = await api.buatLahan(nama.trim(), titik);
      setProses("Mengambil data elevasi dan iklim");
      await api.pengayaan(lahan.id);
      setProses("Menghitung simulasi");
      await api.buatSkenario(lahan.id, {
        modal: angkaRupiah(modal),
        prioritas,
        model,
        porsi_pemilik: Math.min(100, Math.max(0, Number(porsi) || 0)) / 100,
        harga_sewa_ha_tahun: angkaRupiah(sewa),
      });
      router.push(`/lahan/${lahan.id}`);
    } catch (err) {
      setGalat((err as Error).message);
      setProses(null);
    }
  };

  return (
    <div className={css.layar}>
      <section className={css.peta} aria-label="Batas lahan">
        {mode === "peta" ? (
          <PetaLahan onUbah={setTitik} onGagal={setGalat} />
        ) : (
          <div className={`field ${css.koordinat}`}>
            <label htmlFor="koordinat">Koordinat sudut lahan, satu titik per baris: lintang, bujur</label>
            <textarea
              id="koordinat"
              rows={10}
              value={teksKoordinat}
              onChange={(e) => ubahKoordinat(e.target.value)}
            />
          </div>
        )}
      </section>

      <form className={css.panel} onSubmit={kirim} noValidate>
        <h1 className={css.judul}>Tandai lahan Anda</h1>
        {galat && (
          <p className={css.galat} role="alert">
            {galat}
          </p>
        )}

        <Pilihan<Mode>
          label="Cara menandai"
          nilai={mode}
          onPilih={(m) => {
            setMode(m);
            setTitik([]);
          }}
          opsi={[
            ...(KUNCI_MAPS ? [{ id: "peta" as const, label: "Klik di peta" }] : []),
            { id: "koordinat", label: "Ketik koordinat" },
          ]}
        />

        <dl className={css.luas}>
          <div>
            <dt>Titik</dt>
            <dd>{titik.length}</dd>
          </div>
          <div>
            <dt>Luas</dt>
            <dd>{luas > 0 ? `${luasM2(luas)}, ${luasHa(luas)}` : "belum ada"}</dd>
          </div>
        </dl>

        <div className="field">
          <label htmlFor="nama">Nama lahan</label>
          <input id="nama" value={nama} onChange={(e) => setNama(e.target.value)} maxLength={80} />
        </div>
        <div className="field">
          <label htmlFor="modal">Modal yang tersedia (Rp)</label>
          <input id="modal" inputMode="numeric" value={modal} onChange={(e) => setModal(e.target.value)} />
        </div>
        <Pilihan<Prioritas>
          label="Prioritas"
          nilai={prioritas}
          onPilih={setPrioritas}
          opsi={[
            { id: "laba_total", label: "Laba total" },
            { id: "cepat_balik_modal", label: "Cepat balik modal" },
            { id: "risiko_rendah", label: "Risiko rendah" },
          ]}
        />
        <Pilihan<ModelPengelolaan>
          label="Model pengelolaan"
          nilai={model}
          onPilih={setModel}
          opsi={[
            { id: "kelola_sendiri", label: "Kelola sendiri" },
            { id: "bagi_hasil", label: "Bagi hasil" },
            { id: "sewa", label: "Sewakan" },
          ]}
        />
        {model === "bagi_hasil" && (
          <div className="field">
            <label htmlFor="porsi">Porsi pemilik dari hasil bersih (%)</label>
            <input id="porsi" inputMode="numeric" value={porsi} onChange={(e) => setPorsi(e.target.value)} />
          </div>
        )}
        <div className="field">
          <label htmlFor="sewa">Harga sewa per ha per tahun (Rp)</label>
          <input id="sewa" inputMode="numeric" value={sewa} onChange={(e) => setSewa(e.target.value)} />
        </div>

        <button type="submit" className="tombol tombol-utama" disabled={proses !== null}>
          {proses ?? "Buat simulasi"}
        </button>
      </form>
    </div>
  );
}
