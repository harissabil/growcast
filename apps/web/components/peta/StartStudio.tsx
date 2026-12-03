"use client";

// Halaman awal bergaya VS Code Welcome + Wizard 3 langkah bergaya Felt / Mapbox Studio / Linear.

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type Lahan, type ModelPengelolaan, type Prioritas } from "@/lib/api";
import { luasHa, luasM2 } from "@/lib/format";
import { KUNCI_MAPS } from "@/lib/maps";
import { type LonLat, luasM2 as hitungLuas, validasi } from "@/lib/poligon";
import { FotoLahan } from "./FotoLahan";
import { PetaLahan } from "./PetaLahan";
import css from "./start.module.css";

type Layar = "welcome" | "langkah1" | "langkah2" | "langkah3";
type ModePeta = "peta" | "koordinat";

interface BarisKoordinat {
  lat: string;
  lon: string;
}

const BARIS_AWAL: BarisKoordinat[] = [
  { lat: "", lon: "" },
  { lat: "", lon: "" },
  { lat: "", lon: "" },
];

const CONTOH_BARIS: BarisKoordinat[] = [
  { lat: "-6.76000", lon: "107.00000" },
  { lat: "-6.76004", lon: "107.00072" },
  { lat: "-6.76066", lon: "107.00068" },
  { lat: "-6.76078", lon: "107.00030" },
  { lat: "-6.76060", lon: "106.99996" },
];

const OPSI_PRIORITAS: { id: Prioritas; label: string; desc: string }[] = [
  { id: "laba_total", label: "Laba total", desc: "Maksimalkan keuntungan bersih selama 52 minggu." },
  { id: "cepat_balik_modal", label: "Cepat balik modal", desc: "Prioritaskan siklus panen cepat & arus kas awal." },
  { id: "risiko_rendah", label: "Risiko rendah", desc: "Diversifikasi ketat, tahan fluktuasi harga." },
];

const OPSI_MODEL: { id: ModelPengelolaan; label: string; desc: string }[] = [
  { id: "kelola_sendiri", label: "Kelola sendiri", desc: "Tanggung seluruh biaya & terima 100% hasil." },
  { id: "bagi_hasil", label: "Bagi hasil", desc: "Pemilik tanggung saprodi, bagi hasil bersih." },
  { id: "sewa", label: "Sewakan", desc: "Pendapatan sewa tetap per hektar per tahun." },
];

function angkaRupiah(teks: string): number | null {
  const bersih = teks.replace(/[^\d]/g, "");
  return bersih ? Number(bersih) : null;
}

export function StartStudio() {
  const router = useRouter();
  const [layar, setLayar] = useState<Layar>("welcome");
  const [proyek, setProyek] = useState<Lahan[]>([]);
  const [memuatProyek, setMemuatProyek] = useState(true);
  const [membukaDemo, setMembukaDemo] = useState(false);

  // State Wizard
  const [modePeta, setModePeta] = useState<ModePeta>(KUNCI_MAPS ? "peta" : "koordinat");
  const [titik, setTitik] = useState<LonLat[]>([]);
  const [barisKoord, setBarisKoord] = useState<BarisKoordinat[]>(BARIS_AWAL);
  const [nama, setNama] = useState("");
  const [lahanSiap, setLahanSiap] = useState<Lahan | null>(null);
  const [modal, setModal] = useState("50000000");
  const [prioritas, setPrioritas] = useState<Prioritas>("laba_total");
  const [model, setModel] = useState<ModelPengelolaan>("kelola_sendiri");
  const [porsi, setPorsi] = useState("50");
  const [sewa, setSewa] = useState("15000000");
  const [proses, setProses] = useState<string | null>(null);
  const [galat, setGalat] = useState<string | null>(null);

  useEffect(() => {
    api
      .daftarLahan()
      .then((list) => setProyek(list.filter((l) => Boolean(l.skenario_aktif))))
      .catch(() => setProyek([]))
      .finally(() => setMemuatProyek(false));
  }, []);

  const hapusProyek = async (l: Lahan) => {
    if (!window.confirm(`Hapus proyek "${l.nama}" beserta semua skenario dan fotonya? Tindakan ini tidak bisa dibatalkan.`)) {
      return;
    }
    setGalat(null);
    try {
      await api.hapusLahan(l.id);
      setProyek((prev) => prev.filter((x) => x.id !== l.id));
    } catch (e) {
      setGalat((e as Error).message);
    }
  };

  const bukaDemo = async () => {
    setMembukaDemo(true);
    setGalat(null);
    try {
      const demo = await api.buatDemo();
      router.push(`/lahan/${demo.id}`);
    } catch (e) {
      setGalat((e as Error).message);
      setMembukaDemo(false);
    }
  };

  const sinkronBaris = (daftar: BarisKoordinat[]) => {
    setBarisKoord(daftar);
    const valid: LonLat[] = [];
    const salah: number[] = [];
    daftar.forEach((b, idx) => {
      const latStr = b.lat.trim();
      const lonStr = b.lon.trim();
      if (!latStr && !lonStr) return;
      const lat = Number(latStr.replace(",", "."));
      const lon = Number(lonStr.replace(",", "."));
      if (
        Number.isFinite(lat) &&
        Number.isFinite(lon) &&
        lat >= -90 &&
        lat <= 90 &&
        lon >= -180 &&
        lon <= 180
      ) {
        valid.push([lon, lat]);
      } else {
        salah.push(idx + 1);
      }
    });
    setTitik(valid);
    setGalat(salah.length ? `Titik ${salah.join(", ")} belum memiliki lintang/bujur yang valid.` : null);
  };

  const ubahBaris = (idx: number, field: "lat" | "lon", val: string) => {
    const baru = barisKoord.map((b, i) => (i === idx ? { ...b, [field]: val } : b));
    sinkronBaris(baru);
  };

  const tambahBaris = () => {
    sinkronBaris([...barisKoord, { lat: "", lon: "" }]);
  };

  const hapusBaris = (idx: number) => {
    if (barisKoord.length <= 3) return;
    sinkronBaris(barisKoord.filter((_, i) => i !== idx));
  };

  const isiContoh = () => {
    setModePeta("koordinat");
    sinkronBaris(CONTOH_BARIS);
    if (!nama.trim()) setNama("Lahan Cianjur");
  };

  const simpanLangkah1 = async () => {
    const salah = validasi(titik) ?? (nama.trim() ? null : "Nama lahan belum diisi.");
    if (salah) return setGalat(salah);
    setGalat(null);
    try {
      setProses("Menyimpan batas lahan...");
      const lh = await api.buatLahan(nama.trim(), titik);
      setProses("Mengambil elevasi, iklim, dan tanah...");
      try {
        await api.pengayaan(lh.id);
      } catch {
        // Tetap lanjut bila API luar lambat.
      }
      setLahanSiap(lh);
      setProses(null);
      setLayar("langkah2");
    } catch (e) {
      setGalat((e as Error).message);
      setProses(null);
    }
  };

  const buatSimulasi = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lahanSiap) return;
    if (model === "sewa" && angkaRupiah(sewa) === null) {
      return setGalat("Harga sewa per ha per tahun belum diisi.");
    }
    setGalat(null);
    try {
      setProses("Menjalankan simulasi 3D & Monte Carlo...");
      await api.buatSkenario(lahanSiap.id, {
        modal: angkaRupiah(modal),
        prioritas,
        model,
        porsi_pemilik: Math.min(100, Math.max(0, Number(porsi) || 0)) / 100,
        harga_sewa_ha_tahun: angkaRupiah(sewa),
      });
      router.push(`/lahan/${lahanSiap.id}`);
    } catch (err) {
      setGalat((err as Error).message);
      setProses(null);
    }
  };

  // ------------------------------------------------------------------ WELCOME (CENTERED ANTI-SLOP)
  if (layar === "welcome") {
    return (
      <div className={css.welcome}>
        <header className={css.topBar}>
          <div className={css.brand}>
            <Image src="/logo.svg" alt="Growcast" width={26} height={26} className={css.logoImg} />
            <strong>Growcast</strong>
          </div>
        </header>

        <main className={css.heroWrap}>
          <div className={css.heroHeader}>
            <h1 className={css.heroTitle}>Mulai proyek simulasi lahan</h1>
            <p className={css.heroSub}>
              Tandai batas di peta satelit, tambahkan foto lapangan, lalu uji skenario tanam 3D bersama asisten AI.
            </p>
          </div>

          {galat && (
            <p className={css.galat} role="alert">
              {galat}
            </p>
          )}

          <div className={css.columns}>
            <section className={css.colStart}>
              <h2 className={css.sectionTitle}>Mulai</h2>
              <button
                type="button"
                className={css.startCardPrimary}
                onClick={() => {
                  setGalat(null);
                  setLayar("langkah1");
                }}
              >
                <div className={css.cardTop}>
                  <strong>Proyek Lahan Baru</strong>
                  <span className={css.cardArrowPrimary}>→</span>
                </div>
                <span className={css.cardDesc}>
                  Wizard 3 langkah: tandai peta atau koordinat, foto lapangan, dan atur modal.
                </span>
              </button>

              <button
                type="button"
                className={css.startCard}
                onClick={() => void bukaDemo()}
                disabled={membukaDemo}
              >
                <div className={css.cardTop}>
                  <strong>{membukaDemo ? "Menyiapkan demo..." : "Buka Kebun Demo Cianjur (0,61 ha)"}</strong>
                  <span className={css.cardArrow}>→</span>
                </div>
                <span className={css.cardDesc}>
                  Contoh lahan siap pakai lengkap dengan simulasi 3D, chat interaktif, dan laporan PDF.
                </span>
              </button>
            </section>

            <section className={css.colRecent}>
              <div className={css.recentHead}>
                <h2 className={css.sectionTitle}>Proyek Tersimpan</h2>
                {proyek.length > 0 && <span className={css.recentCount}>{proyek.length}</span>}
              </div>

              {memuatProyek ? (
                <div className={css.emptyBox}>
                  <p className={css.emptySub}>Memuat daftar proyek...</p>
                </div>
              ) : proyek.length === 0 ? (
                <div className={css.emptyBox}>
                  <p className={css.emptyTitle}>Belum ada proyek tersimpan</p>
                  <p className={css.emptySub}>
                    Proyek yang Anda buat akan muncul di sini supaya bisa dilanjutkan kapan saja.
                  </p>
                </div>
              ) : (
                <ul className={css.projectList}>
                  {proyek.map((l) => (
                    <li key={l.id} className={css.projectRow}>
                      <button
                        type="button"
                        className={css.projectItem}
                        onClick={() => router.push(`/lahan/${l.id}`)}
                      >
                        <span className={css.rowName}>{l.nama}</span>
                        <span className={css.projectMeta}>
                          {luasM2(l.luas_m2)} · {luasHa(l.luas_m2)}
                        </span>
                      </button>
                      <button
                        type="button"
                        className={css.projectDelete}
                        aria-label={`Hapus proyek ${l.nama}`}
                        onClick={() => void hapusProyek(l)}
                      >
                        Hapus
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </main>
      </div>
    );
  }

  const luas = titik.length >= 3 ? hitungLuas(titik) : 0;

  // Floating glass stepper pill (Felt / Linear style)
  const floatingStepper = (aktif: 1 | 2 | 3) => (
    <header className={css.floatingNav}>
      <button
        type="button"
        className={css.navBack}
        onClick={() => {
          setGalat(null);
          if (aktif === 1) setLayar("welcome");
          else if (aktif === 2) setLayar("langkah1");
          else setLayar("langkah2");
        }}
      >
        ← Kembali
      </button>
      <span className={css.navSep} aria-hidden="true" />
      <ol className={css.stepper}>
        <li className={aktif === 1 ? css.stepActive : aktif > 1 ? css.stepDone : css.step}>
          <span>1</span> Batas Lahan
        </li>
        <li className={aktif === 2 ? css.stepActive : aktif > 2 ? css.stepDone : css.step}>
          <span>2</span> Foto &amp; AI
        </li>
        <li className={aktif === 3 ? css.stepActive : css.step}>
          <span>3</span> Preferensi
        </li>
      </ol>
    </header>
  );

  // ------------------------------------------------------------------ STEP 1 (FULL-BLEED MAP + FLOATING INSPECTOR)
  if (layar === "langkah1") {
    return (
      <div className={css.step1Canvas}>
        {floatingStepper(1)}

        <section className={css.fullMap} aria-label="Peta batas lahan">
          {modePeta === "peta" ? (
            <PetaLahan onUbah={setTitik} onGagal={setGalat} />
          ) : (
            <div className={css.coordCenter}>
              <div className={css.coordCard}>
                <div className={css.coordHead}>
                  <div>
                    <h2 className={css.paneTitle}>Input koordinat per titik</h2>
                    <p className={css.inspectorSub}>Minimal 3 titik sudut lahan dalam format derajat desimal.</p>
                  </div>
                  <button type="button" className="tombol" onClick={tambahBaris}>
                    + Tambah Titik
                  </button>
                </div>

                <div className={css.coordTable}>
                  <div className={css.coordColHead}>
                    <span>Titik</span>
                    <span>Lintang (Lat)</span>
                    <span>Bujur (Lon)</span>
                    <span />
                  </div>
                  {barisKoord.map((b, i) => (
                    <div key={i} className={css.coordRow}>
                      <span className={css.rowBadge}>{i + 1}</span>
                      <input
                        aria-label={`Lintang titik ${i + 1}`}
                        inputMode="decimal"
                        value={b.lat}
                        onChange={(e) => ubahBaris(i, "lat", e.target.value)}
                        placeholder="-6.76000"
                      />
                      <input
                        aria-label={`Bujur titik ${i + 1}`}
                        inputMode="decimal"
                        value={b.lon}
                        onChange={(e) => ubahBaris(i, "lon", e.target.value)}
                        placeholder="107.00000"
                      />
                      <button
                        type="button"
                        className={css.rowDel}
                        disabled={barisKoord.length <= 3}
                        onClick={() => hapusBaris(i)}
                        aria-label={`Hapus titik ${i + 1}`}
                      >
                        ✕
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>

        <aside className={css.floatingInspector}>
          <div className={css.inspectorBody}>
            <div>
              <h1 className={css.paneTitle}>Batas lahan</h1>
              <p className={css.inspectorSub}>Klik sudut lahan di peta satelit atau tempel koordinat.</p>
            </div>

            {galat && (
              <p className={css.galat} role="alert">
                {galat}
              </p>
            )}

            <div className="field">
              <label htmlFor="nama">Nama proyek</label>
              <input
                id="nama"
                value={nama}
                onChange={(e) => setNama(e.target.value)}
                placeholder="Contoh: Kebun Lembang Utara"
                maxLength={80}
              />
            </div>

            <div className="field">
              <span className={css.fieldLabel}>Metode</span>
              <div className="pilihan" role="group" aria-label="Metode penandaan">
                {KUNCI_MAPS && (
                  <button
                    type="button"
                    className="tombol"
                    aria-pressed={modePeta === "peta"}
                    onClick={() => {
                      setModePeta("peta");
                      setTitik([]);
                    }}
                  >
                    Peta Satelit
                  </button>
                )}
                <button
                  type="button"
                  className="tombol"
                  aria-pressed={modePeta === "koordinat"}
                  onClick={() => setModePeta("koordinat")}
                >
                  Koordinat
                </button>
              </div>
            </div>

            <div className={css.metricBox}>
              <div>
                <span className={css.metricLabel}>Luas terhitung</span>
                <strong className={css.metricVal}>{luas > 0 ? luasM2(luas) : "0 m²"}</strong>
                <span className={css.metricSub}>{luas > 0 ? luasHa(luas) : "Minimal 3 titik"}</span>
              </div>
              <span className={css.vertexPill}>{titik.length} titik</span>
            </div>

            <button type="button" className="tombol" onClick={isiContoh}>
              Isi contoh Cianjur (0,61 ha)
            </button>
          </div>

          <button
            type="button"
            className="tombol tombol-utama"
            disabled={proses !== null}
            onClick={() => void simpanLangkah1()}
          >
            {proses ?? "Lanjut ke Foto & AI →"}
          </button>
        </aside>
      </div>
    );
  }

  // ------------------------------------------------------------------ STEP 2
  if (layar === "langkah2" && lahanSiap) {
    return (
      <div className={css.wizardPage}>
        {floatingStepper(2)}
        <div className={css.step2Inner}>
          <FotoLahan lahan={lahanSiap} onSelesai={() => setLayar("langkah3")} />
        </div>
      </div>
    );
  }

  // ------------------------------------------------------------------ STEP 3
  return (
    <div className={css.wizardPage}>
      {floatingStepper(3)}
      <main className={css.step3Wrap}>
        <form className={css.step3Card} onSubmit={buatSimulasi} noValidate>
          <div className={css.step3Head}>
            <h1 className={css.heroTitle}>Preferensi simulasi</h1>
            <p className={css.heroSub}>
              Sesuaikan modal, tujuan optimasi, dan model pengelolaan untuk <strong>{lahanSiap?.nama}</strong>.
            </p>
          </div>

          {galat && (
            <p className={css.galat} role="alert">
              {galat}
            </p>
          )}

          <div className="field">
            <label htmlFor="modal">Modal awal tersedia (Rp)</label>
            <input id="modal" inputMode="numeric" value={modal} onChange={(e) => setModal(e.target.value)} />
            <div className={css.presetRow}>
              {[
                { label: "Rp20 juta", val: "20000000" },
                { label: "Rp50 juta", val: "50000000" },
                { label: "Rp100 juta", val: "100000000" },
              ].map((p) => (
                <button
                  key={p.val}
                  type="button"
                  className={modal === p.val ? css.presetActive : css.presetBtn}
                  onClick={() => setModal(p.val)}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          <div className="field">
            <span className={css.fieldLabel}>Prioritas optimasi</span>
            <div className={css.choiceGrid}>
              {OPSI_PRIORITAS.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  className={prioritas === o.id ? css.choiceActive : css.choiceCard}
                  onClick={() => setPrioritas(o.id)}
                >
                  <strong>{o.label}</strong>
                  <span>{o.desc}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="field">
            <span className={css.fieldLabel}>Model pengelolaan</span>
            <div className={css.choiceGrid}>
              {OPSI_MODEL.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  className={model === o.id ? css.choiceActive : css.choiceCard}
                  onClick={() => setModel(o.id)}
                >
                  <strong>{o.label}</strong>
                  <span>{o.desc}</span>
                </button>
              ))}
            </div>
          </div>

          {model === "bagi_hasil" && (
            <div className="field">
              <label htmlFor="porsi">Porsi pemilik lahan (%)</label>
              <input id="porsi" inputMode="numeric" value={porsi} onChange={(e) => setPorsi(e.target.value)} />
            </div>
          )}

          {model === "sewa" && (
            <div className="field">
              <label htmlFor="sewa">Harga sewa per ha per tahun (Rp)</label>
              <input id="sewa" inputMode="numeric" value={sewa} onChange={(e) => setSewa(e.target.value)} />
            </div>
          )}

          <button type="submit" className="tombol tombol-utama" disabled={proses !== null}>
            {proses ?? "Buat Simulasi 3D →"}
          </button>
        </form>
      </main>
    </div>
  );
}
