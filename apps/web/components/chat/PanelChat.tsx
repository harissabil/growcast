"use client";

// Panel chat streaming SSE (FR-601, FR-603, FR-604, FR-608). Semua angka di balasan berasal dari mesin simulasi.

import { useEffect, useRef, useState } from "react";
import { api, type BalasanChat } from "@/lib/api";
import { MarkdownTeks } from "./MarkdownTeks";
import css from "./chat.module.css";

interface Pesan {
  peran: "user" | "asisten";
  isi: string;
}

const SARAN_AWAL = ["Modal saya 20 juta", "Minggu ini saya harus ngapain?", "Kenapa laba P50 segini?"];

export function PanelChat({
  lahanId,
  skenarioId,
  minggu,
  terpilih,
  onBalasan,
  onTutup,
}: {
  lahanId: string;
  skenarioId: string;
  minggu: number;
  terpilih: string[];
  onBalasan: (b: BalasanChat) => void;
  onTutup?: () => void;
}) {
  const [pesan, setPesan] = useState<Pesan[]>([]);
  const [saran, setSaran] = useState<string[]>(SARAN_AWAL);
  const [teks, setTeks] = useState("");
  const [proses, setProses] = useState(false);
  const [streamTeks, setStreamTeks] = useState("");
  const [galat, setGalat] = useState<string | null>(null);
  const riwayat = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.riwayatChat(lahanId).then(
      (r) => setPesan(r.map((m) => ({ peran: m.peran, isi: m.isi }))),
      () => setGalat("Riwayat chat belum bisa dimuat."),
    );
  }, [lahanId]);

  useEffect(() => {
    // Gulir kotak riwayat saja. scrollIntoView ikut menggulir seluruh halaman, sehingga di HP
    // halaman melompat ke bagian chat setiap kali dibuka atau ada pesan baru.
    const el = riwayat.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [pesan, streamTeks]);

  const kirim = async (isi: string) => {
    const t = isi.trim();
    if (!t || proses) return;
    setGalat(null);
    setProses(true);
    setStreamTeks("");
    setPesan((p) => [...p, { peran: "user", isi: t }]);
    setTeks("");
    try {
      const b = await api.chatStream(
        lahanId,
        { pesan: t, skenario_id: skenarioId, minggu, terpilih },
        (potongan) => setStreamTeks((prev) => prev + potongan),
        () => setStreamTeks(""),
      );
      setStreamTeks("");
      setPesan((p) => [...p, { peran: "asisten", isi: b.balasan }]);
      setSaran(b.saran);
      onBalasan(b);
    } catch (e) {
      setStreamTeks("");
      setGalat((e as Error).message);
    } finally {
      setProses(false);
    }
  };

  return (
    <section className={css.panel} aria-label="Chat">
      <div className={css.kepala}>
        <h2 className={css.judul}>Growcast Copilot</h2>
        {onTutup && (
          <button type="button" className="tombol" onClick={onTutup} aria-label="Tutup panel chat">
            Tutup ✕
          </button>
        )}
      </div>
      {galat && (
        <p className={css.galat} role="alert">
          {galat}
        </p>
      )}
      <div ref={riwayat} className={css.riwayat} aria-live="polite">
        {pesan.length === 0 && (
          <p className={css.asisten}>
            Tanyakan rencana tanam lahan ini, atau minta saya mengubah modal, komoditas, atau memasukkan
            kejadian seperti banjir.
          </p>
        )}
        {pesan.map((m, i) =>
          m.peran === "user" ? (
            <p key={i} className={css.user}>
              {m.isi}
            </p>
          ) : (
            <div key={i} className={css.asisten}>
              <MarkdownTeks isi={m.isi} />
            </div>
          ),
        )}
        {proses && (
          <div className={css.asisten}>
            {streamTeks ? <MarkdownTeks isi={streamTeks} /> : "Menghitung..."}
          </div>
        )}
      </div>
      <div className={css.saran} role="group" aria-label="Saran perintah">
        {saran.map((s) => (
          <button key={s} type="button" className="tombol" disabled={proses} onClick={() => kirim(s)}>
            {s}
          </button>
        ))}
      </div>
      <form
        className={css.form}
        onSubmit={(e) => {
          e.preventDefault();
          void kirim(teks);
        }}
      >
        <label htmlFor="pesan-chat" className={css.tersembunyi}>
          Pesan
        </label>
        <input
          id="pesan-chat"
          value={teks}
          maxLength={1000}
          onChange={(e) => setTeks(e.target.value)}
          placeholder="Tulis pesan..."
          autoComplete="off"
        />
        <button type="submit" className="tombol tombol-utama" disabled={proses || !teks.trim()} aria-label="Kirim">
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
            <path d="M3 20 21 12 3 4v6l12 2-12 2z" fill="currentColor" />
          </svg>
        </button>
      </form>
    </section>
  );
}
