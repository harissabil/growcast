import type { Angka } from "@/lib/api";
import { minggu, rupiah } from "@/lib/format";
import { labelBalikModal, nilai } from "@/lib/ringkasan";
import css from "./ringkasan.module.css";

export function StripRingkasan({
  ringkasan,
  kelasRisiko,
  horizon,
}: {
  ringkasan: Angka[];
  kelasRisiko: string;
  horizon: number;
}) {
  const panen = nilai(ringkasan, "panen_pertama");
  const balik = nilai(ringkasan, "balik_modal_p50");
  const item = [
    { label: "Modal awal", isi: rupiah(nilai(ringkasan, "modal_awal")) },
    { label: "Panen pertama", isi: minggu(panen) },
    {
      label: `Laba P50 (P10 ${rupiah(nilai(ringkasan, "laba_p10"))} sampai P90 ${rupiah(nilai(ringkasan, "laba_p90"))})`,
      isi: rupiah(nilai(ringkasan, "laba_p50")),
    },
    {
      label: labelBalikModal(ringkasan, horizon),
      isi: balik === null ? `belum dalam ${horizon} minggu` : minggu(balik),
    },
    { label: "Risiko", isi: kelasRisiko },
  ];
  return (
    <dl className={css.strip}>
      {item.map((x) => (
        <div key={x.label} className={css.item}>
          <dt className={css.label}>{x.label}</dt>
          <dd className={css.angka}>{x.isi}</dd>
        </div>
      ))}
    </dl>
  );
}
