"use client";

// Peta hybrid, cari alamat, marker bernomor yang bisa digeser, dan polygon batas lahan (FR-101 sampai FR-104).
// Citra Google hanya untuk tampilan: tidak pernah dikirim ke model mana pun.

import { useEffect, useRef, useState } from "react";
import { token } from "@/components/scene/warna";
import { muatMaps } from "@/lib/maps";
import type { LonLat } from "@/lib/poligon";
import css from "./peta.module.css";

const PUSAT_JABAR = { lat: -6.92, lng: 107.6 };

export function PetaLahan({
  onUbah,
  onGagal,
}: {
  onUbah: (titik: LonLat[]) => void;
  onGagal: (pesan: string) => void;
}) {
  const wadah = useRef<HTMLDivElement>(null);
  const peta = useRef<google.maps.Map | null>(null);
  const pathRef = useRef<google.maps.MVCArray<google.maps.LatLng> | null>(null);
  const markersRef = useRef<google.maps.Marker[]>([]);
  const geocoder = useRef<google.maps.Geocoder | null>(null);
  const [siap, setSiap] = useState(false);
  const [alamat, setAlamat] = useState("");
  const [jumlah, setJumlah] = useState(0);
  const ubahRef = useRef(onUbah);
  const gagalRef = useRef(onGagal);
  useEffect(() => {
    ubahRef.current = onUbah;
    gagalRef.current = onGagal;
  });

  useEffect(() => {
    let batal = false;
    muatMaps()
      .then(async () => {
        const { Map, Polygon, Polyline } = (await google.maps.importLibrary(
          "maps",
        )) as google.maps.MapsLibrary;
        const { Geocoder } = (await google.maps.importLibrary(
          "geocoding",
        )) as google.maps.GeocodingLibrary;
        if (batal || !wadah.current) return;

        const m = new Map(wadah.current, {
          center: PUSAT_JABAR,
          zoom: 11,
          mapTypeId: "hybrid",
          tilt: 0,
          streetViewControl: false,
          fullscreenControl: false,
          mapTypeControl: false,
          clickableIcons: false,
          gestureHandling: "greedy",
        });

        const hijau = token("--green-500") || "#4ADE80";
        const hijauTua = token("--green-700") || "#1EA861";
        const path = new google.maps.MVCArray<google.maps.LatLng>();

        // Garis bantu agar titik 1 -> 2 langsung terlihat sebelum poligon tertutup.
        const garis = new Polyline({
          map: m,
          path,
          strokeColor: hijau,
          strokeWeight: 3,
          strokeOpacity: 0.95,
          clickable: false,
        });

        const poligon = new Polygon({
          map: m,
          editable: false,
          strokeColor: hijau,
          strokeWeight: 2.5,
          fillColor: hijauTua,
          fillOpacity: 0.28,
          clickable: false,
        });
        poligon.setPath(path);

        const sinkronMarker = () => {
          for (const mk of markersRef.current) mk.setMap(null);
          markersRef.current = [];
          const arr = path.getArray();
          arr.forEach((latLng, idx) => {
            const mk = new google.maps.Marker({
              map: m,
              position: latLng,
              draggable: true,
              label: {
                text: String(idx + 1),
                color: "#071A10",
                fontWeight: "700",
                fontSize: "12px",
              },
              icon: {
                path: google.maps.SymbolPath.CIRCLE,
                scale: 11,
                fillColor: hijau,
                fillOpacity: 1,
                strokeColor: "#FFFFFF",
                strokeWeight: 2.5,
              },
              title: `Titik ${idx + 1} (seret untuk geser, klik kanan untuk hapus)`,
            });
            mk.addListener("drag", (e: google.maps.MapMouseEvent) => {
              if (e.latLng) path.setAt(idx, e.latLng);
            });
            mk.addListener("rightclick", () => {
              path.removeAt(idx);
            });
            markersRef.current.push(mk);
          });
        };

        const kirim = () => {
          const titik: LonLat[] = path.getArray().map((ll) => [ll.lng(), ll.lat()]);
          setJumlah(titik.length);
          ubahRef.current(titik);
        };

        const saatBerubah = () => {
          sinkronMarker();
          kirim();
        };

        path.addListener("insert_at", saatBerubah);
        path.addListener("remove_at", saatBerubah);
        path.addListener("set_at", kirim);

        m.addListener("click", (e: google.maps.MapMouseEvent) => {
          if (e.latLng) path.push(e.latLng);
        });

        // Simpan referensi agar tidak di-GC
        void garis;
        void poligon;

        peta.current = m;
        pathRef.current = path;
        geocoder.current = new Geocoder();
        setSiap(true);
      })
      .catch((e: Error) => gagalRef.current(e.message));
    return () => {
      batal = true;
      for (const mk of markersRef.current) mk.setMap(null);
      markersRef.current = [];
    };
  }, []);

  const cari = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!geocoder.current || !peta.current || !alamat.trim()) return;
    try {
      const { results } = await geocoder.current.geocode({
        address: alamat,
        region: "id",
        componentRestrictions: { country: "ID" },
      });
      const g = results[0]?.geometry;
      if (!g) return gagalRef.current("Alamat tidak ditemukan.");
      if (g.viewport) peta.current.fitBounds(g.viewport);
      else peta.current.setCenter(g.location);
      if ((peta.current.getZoom() ?? 0) < 17) peta.current.setZoom(17);
    } catch {
      gagalRef.current("Alamat tidak ditemukan.");
    }
  };

  const lokasiSaya = () => {
    if (!navigator.geolocation) return gagalRef.current("Perangkat tidak memberi lokasi.");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        peta.current?.setCenter({ lat: pos.coords.latitude, lng: pos.coords.longitude });
        peta.current?.setZoom(18);
      },
      () => gagalRef.current("Izin lokasi ditolak."),
      { enableHighAccuracy: true, timeout: 10_000 },
    );
  };

  const batalkanTitik = () => {
    const path = pathRef.current;
    if (path && path.getLength() > 0) path.pop();
  };

  const hapusSemua = () => {
    pathRef.current?.clear();
  };

  return (
    <div className={css.peta}>
      <div ref={wadah} className={css.kanvas} aria-label="Peta satelit batas lahan" />

      <div className={css.hudCari}>
        <form className={css.cariForm} onSubmit={cari}>
          <input
            aria-label="Cari desa atau alamat di Jawa Barat"
            value={alamat}
            onChange={(e) => setAlamat(e.target.value)}
            placeholder="Cari desa, kecamatan, atau alamat..."
            disabled={!siap}
          />
          <button type="submit" className="tombol tombol-utama" disabled={!siap || !alamat.trim()}>
            Cari
          </button>
        </form>
        <button type="button" className="tombol" onClick={lokasiSaya} disabled={!siap}>
          Lokasi saya
        </button>
        {jumlah > 0 && (
          <>
            <button type="button" className="tombol" onClick={batalkanTitik}>
              Batalkan titik
            </button>
            <button type="button" className="tombol" onClick={hapusSemua}>
              Hapus semua
            </button>
          </>
        )}
      </div>

      <div className={css.petunjuk}>
        Klik di peta untuk menambah sudut lahan · Seret marker untuk geser · Klik kanan marker untuk hapus
      </div>
    </div>
  );
}
