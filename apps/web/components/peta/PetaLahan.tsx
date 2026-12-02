"use client";

// Peta hybrid, cari alamat, dan polygon batas lahan (FR-101 sampai FR-104).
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
  const poligon = useRef<google.maps.Polygon | null>(null);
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
        const { Map, Polygon } = (await google.maps.importLibrary("maps")) as google.maps.MapsLibrary;
        const { Geocoder } = (await google.maps.importLibrary(
          "geocoding",
        )) as google.maps.GeocodingLibrary;
        if (batal || !wadah.current) return;
        const m = new Map(wadah.current, {
          center: PUSAT_JABAR,
          zoom: 9,
          mapTypeId: "hybrid",
          tilt: 0,
          streetViewControl: false,
          fullscreenControl: false,
          clickableIcons: false,
          gestureHandling: "greedy",
        });
        const hijau = token("--green-700");
        const p = new Polygon({
          map: m,
          paths: [],
          editable: true,
          strokeColor: hijau,
          strokeWeight: 2,
          fillColor: hijau,
          fillOpacity: 0.2,
        });
        const kirim = () => {
          const path = p.getPath();
          const titik: LonLat[] = path.getArray().map((ll) => [ll.lng(), ll.lat()]);
          setJumlah(titik.length);
          ubahRef.current(titik);
        };
        const path = p.getPath();
        path.addListener("insert_at", kirim);
        path.addListener("set_at", kirim);
        path.addListener("remove_at", kirim);
        m.addListener("click", (e: google.maps.MapMouseEvent) => {
          if (e.latLng) path.push(e.latLng);
        });
        // Klik kanan atau tekan lama pada titik untuk menghapusnya.
        p.addListener("contextmenu", (e: google.maps.PolyMouseEvent) => {
          if (e.vertex !== undefined) path.removeAt(e.vertex);
        });
        peta.current = m;
        poligon.current = p;
        geocoder.current = new Geocoder();
        setSiap(true);
      })
      .catch((e: Error) => gagalRef.current(e.message));
    return () => {
      batal = true;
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

  const path = () => poligon.current?.getPath();

  return (
    <div className={css.peta}>
      <form className={css.cari} onSubmit={cari}>
        <div className={`field ${css.isian}`}>
          <label htmlFor="alamat">Cari desa atau alamat</label>
          <input id="alamat" value={alamat} onChange={(e) => setAlamat(e.target.value)} />
        </div>
        <button type="submit" className="tombol" disabled={!siap}>
          Cari
        </button>
        <button type="button" className="tombol" disabled={!siap} onClick={lokasiSaya}>
          Lokasi saya
        </button>
      </form>
      <div ref={wadah} className={css.kanvas} role="application" aria-label="Peta satelit untuk menandai batas lahan" />
      <div className="pilihan">
        <button type="button" className="tombol" disabled={jumlah === 0} onClick={() => path()?.pop()}>
          Batalkan titik terakhir
        </button>
        <button type="button" className="tombol" disabled={jumlah === 0} onClick={() => path()?.clear()}>
          Hapus semua titik
        </button>
      </div>
    </div>
  );
}
