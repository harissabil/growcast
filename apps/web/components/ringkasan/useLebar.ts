"use client";

import { useEffect, useRef, useState } from "react";

/** Lebar elemen dalam piksel, supaya grafik SVG digambar 1:1 dan ukuran huruf tetap sesuai token. */
export function useLebar<T extends HTMLElement>(awal = 640) {
  const ref = useRef<T>(null);
  const [lebar, setLebar] = useState(awal);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setLebar(Math.max(240, Math.floor(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, lebar] as const;
}
