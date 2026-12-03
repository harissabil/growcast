"use client";

// Langkah foto lahan (FR-201 sampai FR-206): panduan, kamera/galeri, EXIF, Vision AI, konfirmasi zona.

import { useRef, useState } from "react";
import { api, type FotoLahan as FotoData, type Lahan, type TemuanFoto } from "@/lib/api";
import { bacaExifFile } from "@/lib/exif";
import css from "./foto.module.css";

const PANDUAN = [
  { id: "utara", label: "Sisi utara" },
  { id: "timur", label: "Sisi timur" },
  { id: "selatan", label: "Sisi selatan" },
  { id: "barat", label: "Sisi barat" },
  { id: "tanah", label: "Permukaan tanah" },
  { id: "vegetasi", label: "Vegetasi" },
  { id: "air", label: "Sumber air" },
];

function bacaDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Gagal membaca berkas foto."));
    reader.readAsDataURL(file);
  });
}

export function FotoLahan({
  lahan,
  onSelesai,
}: {
  lahan: Lahan;
  onSelesai: () => void;
}) {
  const [foto, setFoto] = useState<FotoData[]>([]);
  const [labelAktif, setLabelAktif] = useState(PANDUAN[0].label);
  const [proses, setProses] = useState<string | null>(null);
  const [galat, setGalat] = useState<string | null>(null);
  const [seretId, setSeretId] = useState<string | null>(null);
  const kameraRef = useRef<HTMLInputElement | null>(null);
  const galeriRef = useRef<HTMLInputElement | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const semuaTemuan: TemuanFoto[] = foto.flatMap((f) => f.temuan);
  const belumKonfirmasi = semuaTemuan.filter((t) => !t.dikonfirmasi);
  const adaKonfirmasi = semuaTemuan.some((t) => t.dikonfirmasi);

  const konfirmasiSemua = async () => {
    if (belumKonfirmasi.length === 0) return;
    setGalat(null);
    setProses("Menerapkan semua temuan foto ke lahan...");
    try {
      const hasil = await Promise.all(
        belumKonfirmasi.map((t) => api.ubahTemuan(t.id, { dikonfirmasi: true })),
      );
      const peta = new Map<string, TemuanFoto>();
      for (const r of hasil) {
        if (!("dihapus" in r)) peta.set(r.id, r);
      }
      setFoto((prev) =>
        prev.map((f) => ({
          ...f,
          temuan: f.temuan.map((x) => peta.get(x.id) ?? x),
        })),
      );
    } catch (err) {
      setGalat((err as Error).message);
      throw err;
    } finally {
      setProses(null);
    }
  };

  const lanjut = async () => {
    if (semuaTemuan.length > 0 && !adaKonfirmasi) {
      try {
        await konfirmasiSemua();
      } catch {
        return;
      }
    }
    onSelesai();
  };

  const tanganiBerkas = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setGalat(null);
    for (const file of Array.from(files)) {
      try {
        setProses(`Membaca EXIF dan mengunggah ${file.name}`);
        const [exif, dataUrl] = await Promise.all([bacaExifFile(file), bacaDataUrl(file)]);
        const terunggah = await api.unggahFoto(lahan.id, {
          data_url: dataUrl,
          nama_berkas: file.name,
          label: labelAktif,
          lat: exif.lat,
          lon: exif.lon,
          arah: exif.arah,
          diambil: exif.diambil,
        });
        setProses(`Menganalisis ${file.name} dengan Vision AI`);
        const teranalisis = await api.analisisFoto(terunggah.id);
        setFoto((prev) => [...prev, teranalisis]);
      } catch (err) {
        setGalat((err as Error).message);
      }
    }
    setProses(null);
  };

  const ubahTemuan = async (
    t: TemuanFoto,
    patch: { dikonfirmasi?: boolean; x?: number; y?: number; r?: number; hapus?: boolean },
  ) => {
    try {
      const res = await api.ubahTemuan(t.id, patch);
      setFoto((prev) =>
        prev.map((f) => ({
          ...f,
          temuan:
            "dihapus" in res
              ? f.temuan.filter((x) => x.id !== t.id)
              : f.temuan.map((x) => (x.id === t.id ? res : x)),
        })),
      );
    } catch (err) {
      setGalat((err as Error).message);
    }
  };

  // Hitung kotak pembatas poligon lokal untuk peta konfirmasi temuan 2D.
  const xs = lahan.batas_lokal.map((p) => p[0]);
  const ys = lahan.batas_lokal.map((p) => p[1]);
  const minX = Math.min(...xs, -15) - 6;
  const maxX = Math.max(...xs, 15) + 6;
  const minY = Math.min(...ys, -15) - 6;
  const maxY = Math.max(...ys, 15) + 6;
  const lebar = Math.max(10, maxX - minX);
  const tinggi = Math.max(10, maxY - minY);

  const keSvgX = (x: number) => ((x - minX) / lebar) * 320;
  const keSvgY = (y: number) => ((maxY - y) / tinggi) * 240;

  const gerakPointer = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!seretId || !svgRef.current) return;
    const rect = svgRef.current.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * 320;
    const py = ((e.clientY - rect.top) / rect.height) * 240;
    const x = Math.round((minX + (px / 320) * lebar) * 10) / 10;
    const y = Math.round((maxY - (py / 240) * tinggi) * 10) / 10;
    setFoto((prev) =>
      prev.map((f) => ({
        ...f,
        temuan: f.temuan.map((t) => (t.id === seretId ? { ...t, x, y } : t)),
      })),
    );
  };

  const lepasPointer = async () => {
    if (!seretId) return;
    const target = semuaTemuan.find((t) => t.id === seretId);
    setSeretId(null);
    if (target) {
      await ubahTemuan(target, { x: target.x, y: target.y, dikonfirmasi: true });
    }
  };

  return (
    <div className={css.wadah}>
      <div className={css.kepala}>
        <h2 className={css.judul}>Foto lahan dan temuan AI (opsional)</h2>
        <button type="button" className="tombol utama" onClick={() => void lanjut()} disabled={proses !== null}>
          {adaKonfirmasi
            ? "Lanjut ke simulasi 3D"
            : semuaTemuan.length > 0
              ? "Terapkan temuan & lanjut ke 3D"
              : "Lewati ke simulasi 3D"}
        </button>
      </div>

      {galat && (
        <p className={css.galat} role="alert">
          {galat}
        </p>
      )}
      {proses && <p className={css.status}>{proses}</p>}

      <div className={css.grid}>
        <section className={css.kolom}>
          <div className={css.panduan}>
            <span className={css.label}>Panduan sudut foto</span>
            <div className={css.daftarPanduan}>
              {PANDUAN.map((p) => {
                const sudah = foto.some((f) => f.label === p.label);
                return (
                  <button
                    key={p.id}
                    type="button"
                    className="tombol"
                    aria-pressed={labelAktif === p.label}
                    onClick={() => setLabelAktif(p.label)}
                  >
                    {sudah ? `${p.label} (ada)` : p.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className={css.aksiUnggah}>
            <input
              ref={kameraRef}
              type="file"
              accept="image/*"
              capture="environment"
              className={css.tersembunyi}
              onChange={(e) => void tanganiBerkas(e.target.files)}
            />
            <input
              ref={galeriRef}
              type="file"
              accept="image/*"
              multiple
              className={css.tersembunyi}
              onChange={(e) => void tanganiBerkas(e.target.files)}
            />
            <button
              type="button"
              className="tombol utama"
              disabled={proses !== null}
              onClick={() => kameraRef.current?.click()}
            >
              Ambil dari kamera
            </button>
            <button
              type="button"
              className="tombol"
              disabled={proses !== null}
              onClick={() => galeriRef.current?.click()}
            >
              Unggah dari galeri
            </button>
          </div>

          {foto.length > 0 && (
            <ul className={css.daftarFoto}>
              {foto.map((f) => (
                <li key={f.id} className={css.itemFoto}>
                  <div className={css.infoFoto}>
                    <strong>{f.label || f.nama_berkas}</strong>
                    {f.hasil_vision && (
                      <span>
                        Tutupan: {f.hasil_vision.tutupan}, kemiringan {f.hasil_vision.kemiringan} (keyakinan{" "}
                        {Math.round(f.hasil_vision.keyakinan * 100)}%)
                      </span>
                    )}
                    {f.di_dalam_lahan === false && (
                      <strong>Lokasi GPS foto berada {f.jarak_lahan_m} m di luar batas lahan</strong>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className={css.kolom}>
          <span className={css.label}>Konfirmasi temuan di peta lahan (geser titik bila meleset)</span>
          <svg
            ref={svgRef}
            viewBox="0 0 320 240"
            className={css.kanvasPeta}
            onPointerMove={gerakPointer}
            onPointerUp={() => void lepasPointer()}
            onPointerLeave={() => void lepasPointer()}
          >
            <polygon
              points={lahan.batas_lokal.map((p) => `${keSvgX(p[0])},${keSvgY(p[1])}`).join(" ")}
              className={css.poligon}
            />
            {semuaTemuan.map((t) => (
              <g
                key={t.id}
                transform={`translate(${keSvgX(t.x)}, ${keSvgY(t.y)})`}
                onPointerDown={() => setSeretId(t.id)}
                className={css.titikTemuan}
              >
                <circle
                  r={Math.max(8, (t.r / lebar) * 320)}
                  className={t.dikonfirmasi ? css.lingkaranAktif : css.lingkaranCalon}
                />
                <text y={4} textAnchor="middle" className={css.teksTitik}>
                  {t.jenis.slice(0, 3)}
                </text>
              </g>
            ))}
          </svg>

          {semuaTemuan.length > 0 && (
            <>
              {belumKonfirmasi.length > 0 && (
                <button
                  type="button"
                  className="tombol"
                  disabled={proses !== null}
                  onClick={() => void konfirmasiSemua()}
                >
                  Konfirmasi semua ({belumKonfirmasi.length})
                </button>
              )}
              <ul className={css.daftarTemuan}>
              {semuaTemuan.map((t) => (
                <li key={t.id} className={css.barisTemuan}>
                  <div>
                    <strong>{t.jenis}</strong> ({t.x} m, {t.y} m, radius {t.r} m)
                  </div>
                  <div className={css.tombolTemuan}>
                    <button
                      type="button"
                      className={t.dikonfirmasi ? "tombol utama" : "tombol"}
                      onClick={() => void ubahTemuan(t, { dikonfirmasi: !t.dikonfirmasi })}
                    >
                      {t.dikonfirmasi ? "Dikonfirmasi" : "Konfirmasi"}
                    </button>
                    <button
                      type="button"
                      className="tombol"
                      onClick={() => void ubahTemuan(t, { hapus: true })}
                    >
                      Hapus
                    </button>
                  </div>
                </li>
              ))}
              </ul>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
