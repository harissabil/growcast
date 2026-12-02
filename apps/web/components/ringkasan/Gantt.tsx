"use client";

// Jadwal tanam per komoditas (FR-804). Satu baris per komoditas, gelombang 1 di paruh atas,
// gelombang 2 di paruh bawah. Tumbuh green-500, panen green-700, olah ulang green-100,
// kerusakan memakai arsir netral.

import type { Rincian } from "@/lib/api";
import { luasM2 } from "@/lib/format";
import css from "./laci.module.css";
import { useLebar } from "./useLebar";

const BARIS = 40;
const ATAS = 8;
const SUMBU = 28;

export function Gantt({ rincian, minggu }: { rincian: Rincian; minggu: number }) {
  const [ref, lebar] = useLebar<HTMLDivElement>();
  const H = rincian.horizon_minggu;
  const kolomNama = Math.min(140, Math.floor(lebar * 0.3));
  const kiri = kolomNama + 8;
  const kanan = lebar - 8;
  const x = (w: number) => kiri + (Math.min(w, H + 1) / (H + 1)) * (kanan - kiri);
  const tinggi = ATAS + rincian.gantt.length * BARIS + SUMBU;

  if (rincian.gantt.length === 0) return <p>Belum ada penanaman di skenario ini.</p>;

  return (
    <div ref={ref} className={css.grafik}>
      <p className={css.legenda}>
        <span className={`${css.contoh} ${css.tumbuh}`} aria-hidden="true" /> tumbuh
        <span className={`${css.contoh} ${css.panen}`} aria-hidden="true" /> panen
        <span className={`${css.contoh} ${css.olah}`} aria-hidden="true" /> olah ulang
        <span className={`${css.contoh} ${css.contohRusak}`} aria-hidden="true" /> rusak
      </p>
      <svg width={lebar} height={tinggi} role="img" aria-label="Jadwal tanam per komoditas">
        <defs>
          <pattern id="arsir-gantt" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="6" height="6" className={css.olah} />
            <line x1="0" y1="0" x2="0" y2="6" className={css.arsir} />
          </pattern>
        </defs>
        {rincian.gantt.map((r, i) => {
          const y0 = ATAS + i * BARIS;
          return (
            <g key={r.komoditas}>
              <text x={0} y={y0 + BARIS / 2 + 5} className={css.teks}>
                {r.nama}
              </text>
              {r.balok.map((b) => {
                const y = y0 + 4 + (b.gelombang === 2 ? 16 : 0);
                const segmen = [
                  { dari: b.tanam, sampai: b.panen, kelas: css.tumbuh },
                  { dari: b.panen, sampai: b.panen_akhir + 1, kelas: css.panen },
                  { dari: b.panen_akhir + 1, sampai: b.selesai + 1, kelas: css.olah },
                ].filter((s) => s.sampai > s.dari && s.dari <= H);
                return (
                  <g key={`${b.tanam}-${b.gelombang}-${b.siklus}`}>
                    <title>
                      {`${r.nama}, gelombang ${b.gelombang}: tanam minggu ${b.tanam}, panen minggu ${b.panen}` +
                        (b.panen_akhir > b.panen ? ` sampai ${b.panen_akhir}` : "") +
                        `, ${b.jumlah_bedengan} bedengan, ${luasM2(b.luas_m2)}` +
                        (b.rusak_pct > 0 ? `, rusak ${Math.round(b.rusak_pct)}%` : "")}
                    </title>
                    {segmen.map((s) => (
                      <rect
                        key={s.kelas}
                        x={x(s.dari)}
                        y={y}
                        width={Math.max(1, x(s.sampai) - x(s.dari) - 1)}
                        height={12}
                        className={b.rusak_pct > 0 ? css.rusak : s.kelas}
                      />
                    ))}
                  </g>
                );
              })}
            </g>
          );
        })}
        <line x1={x(minggu)} x2={x(minggu)} y1={ATAS} y2={tinggi - SUMBU} className={css.penanda} />
        <text x={kiri} y={tinggi - 8} className={css.teksSekunder}>
          Minggu 0
        </text>
        <text x={kanan} y={tinggi - 8} textAnchor="end" className={css.teksSekunder}>
          Minggu {H}
        </text>
      </svg>
      <table className={css.tersembunyi}>
        <caption>Jadwal tanam</caption>
        <thead>
          <tr>
            <th>Komoditas</th>
            <th>Gelombang</th>
            <th>Tanam</th>
            <th>Panen</th>
            <th>Bedengan</th>
          </tr>
        </thead>
        <tbody>
          {rincian.gantt.flatMap((r) =>
            r.balok.map((b) => (
              <tr key={`${r.komoditas}-${b.tanam}-${b.gelombang}-${b.siklus}`}>
                <td>{r.nama}</td>
                <td>{b.gelombang}</td>
                <td>minggu {b.tanam}</td>
                <td>minggu {b.panen}</td>
                <td>{b.jumlah_bedengan}</td>
              </tr>
            )),
          )}
        </tbody>
      </table>
    </div>
  );
}
