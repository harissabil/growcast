// Memuat Google Maps JavaScript API sekali. Kunci frontend dibatasi HTTP referrer.
// Drawing Library sudah dihapus Google: polygon dibuat sendiri dari event klik.

let janji: Promise<void> | null = null;

export const KUNCI_MAPS = process.env.NEXT_PUBLIC_MAPS_KEY ?? "";

export function muatMaps(): Promise<void> {
  if (typeof window === "undefined") return Promise.reject(new Error("Maps hanya di browser."));
  if (typeof window.google?.maps?.importLibrary === "function") return Promise.resolve();
  if (janji) return janji;
  if (!KUNCI_MAPS) return Promise.reject(new Error("Kunci Google Maps belum diatur."));
  janji = new Promise<void>((resolve, reject) => {
    const nama = "__growcastMapsSiap";
    (window as unknown as Record<string, () => void>)[nama] = () => resolve();
    const s = document.createElement("script");
    const q = new URLSearchParams({
      key: KUNCI_MAPS,
      v: "weekly",
      loading: "async",
      language: "id",
      region: "ID",
      callback: nama,
    });
    s.src = `https://maps.googleapis.com/maps/api/js?${q.toString()}`;
    s.async = true;
    s.onerror = () => {
      janji = null;
      reject(new Error("Peta tidak bisa dimuat. Periksa koneksi internet."));
    };
    document.head.appendChild(s);
  });
  return janji;
}
