"use client";

// Renderer Markdown ringan & aman XSS (tanpa dangerouslySetInnerHTML) untuk balasan Copilot.
// Mendukung paragraf, daftar bullet (- / *), daftar bernomor (1.), **tebal**, *miring*, dan `kode`.

import type { ReactNode } from "react";
import css from "./chat.module.css";

function renderInline(teks: string): ReactNode[] {
  const pola = /(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`\n]+`)/g;
  const bagian = teks.split(pola);
  return bagian.map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**") && p.length > 4) {
      return <strong key={i}>{p.slice(2, -2)}</strong>;
    }
    if (p.startsWith("*") && p.endsWith("*") && p.length > 2) {
      return <em key={i}>{p.slice(1, -1)}</em>;
    }
    if (p.startsWith("`") && p.endsWith("`") && p.length > 2) {
      return (
        <code key={i} className={css.kode}>
          {p.slice(1, -1)}
        </code>
      );
    }
    return p;
  });
}

export function MarkdownTeks({ isi }: { isi: string }) {
  const baris = isi.replace(/\r\n/g, "\n").split("\n");
  const blok: ReactNode[] = [];
  let i = 0;

  while (i < baris.length) {
    const mentah = baris[i];
    const bersih = mentah.trim();

    if (!bersih) {
      i++;
      continue;
    }

    // Daftar bullet (- atau *)
    if (/^[-*]\s+/.test(bersih)) {
      const item: ReactNode[] = [];
      while (i < baris.length && /^[-*]\s+/.test(baris[i].trim())) {
        item.push(<li key={i}>{renderInline(baris[i].trim().replace(/^[-*]\s+/, ""))}</li>);
        i++;
      }
      blok.push(
        <ul key={`ul-${i}`} className={css.daftarMd}>
          {item}
        </ul>,
      );
      continue;
    }

    // Daftar bernomor (1. 2. ...)
    if (/^\d+\.\s+/.test(bersih)) {
      const item: ReactNode[] = [];
      while (i < baris.length && /^\d+\.\s+/.test(baris[i].trim())) {
        item.push(<li key={i}>{renderInline(baris[i].trim().replace(/^\d+\.\s+/, ""))}</li>);
        i++;
      }
      blok.push(
        <ol key={`ol-${i}`} className={css.daftarMd}>
          {item}
        </ol>,
      );
      continue;
    }

    // Heading ringan (# / ## / ###)
    const heading = bersih.match(/^#{1,3}\s+(.+)$/);
    if (heading) {
      blok.push(
        <p key={`h-${i}`} className={css.judulMd}>
          {renderInline(heading[1])}
        </p>,
      );
      i++;
      continue;
    }

    // Paragraf biasa (gabungkan baris berurutan non-list)
    const paragraf: string[] = [];
    while (
      i < baris.length &&
      baris[i].trim() !== "" &&
      !/^[-*]\s+/.test(baris[i].trim()) &&
      !/^\d+\.\s+/.test(baris[i].trim()) &&
      !/^#{1,3}\s+/.test(baris[i].trim())
    ) {
      paragraf.push(baris[i].trim());
      i++;
    }
    blok.push(
      <p key={`p-${i}`} className={css.paragrafMd}>
        {renderInline(paragraf.join(" "))}
      </p>,
    );
  }

  return <div className={css.md}>{blok}</div>;
}
