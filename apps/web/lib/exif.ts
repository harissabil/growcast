// Pembaca EXIF JPEG ringan di browser (FR-203): GPS (lat, lon), arah kamera (GPSImgDirection), waktu.

export interface MetadataExif {
  lat: number | null;
  lon: number | null;
  arah: number | null;
  diambil: string | null;
}

const KOSONG: MetadataExif = { lat: null, lon: null, arah: null, diambil: null };

function bacaString(view: DataView, offset: number, panjang: number): string {
  let hasil = "";
  for (let i = 0; i < panjang && offset + i < view.byteLength; i++) {
    const c = view.getUint8(offset + i);
    if (c === 0) break;
    hasil += String.fromCharCode(c);
  }
  return hasil.trim();
}

function bacaRasional(view: DataView, offset: number, little: boolean): number {
  if (offset + 8 > view.byteLength) return 0;
  const num = view.getUint32(offset, little);
  const den = view.getUint32(offset + 4, little);
  return den === 0 ? 0 : num / den;
}

function dmsKeDesimal(view: DataView, offset: number, little: boolean, ref: string): number {
  const deg = bacaRasional(view, offset, little);
  const min = bacaRasional(view, offset + 8, little);
  const sec = bacaRasional(view, offset + 16, little);
  let val = deg + min / 60 + sec / 3600;
  if (ref === "S" || ref === "W") val = -val;
  return Math.round(val * 1_000_000) / 1_000_000;
}

export function bacaExifDariBuffer(buffer: ArrayBuffer): MetadataExif {
  const view = new DataView(buffer);
  if (view.byteLength < 12 || view.getUint16(0, false) !== 0xffd8) {
    return KOSONG;
  }

  let offset = 2;
  while (offset + 4 < view.byteLength) {
    const marker = view.getUint16(offset, false);
    offset += 2;
    if (marker === 0xffe1) {
      // APP1 (EXIF)
      const panjang = view.getUint16(offset, false);
      if (offset + 8 > view.byteLength) return KOSONG;
      if (bacaString(view, offset + 2, 4) !== "Exif") {
        offset += panjang;
        continue;
      }
      const tiffStart = offset + 8;
      if (tiffStart + 8 > view.byteLength) return KOSONG;
      const little = view.getUint16(tiffStart, false) === 0x4949;
      if (view.getUint16(tiffStart + 2, little) !== 0x002a) return KOSONG;

      const ifd0Offset = tiffStart + view.getUint32(tiffStart + 4, little);
      if (ifd0Offset + 2 > view.byteLength) return KOSONG;

      let exifIfdPtr: number | null = null;
      let gpsIfdPtr: number | null = null;
      let diambil: string | null = null;

      const ifd0Count = view.getUint16(ifd0Offset, little);
      for (let i = 0; i < ifd0Count; i++) {
        const entry = ifd0Offset + 2 + i * 12;
        if (entry + 12 > view.byteLength) break;
        const tag = view.getUint16(entry, little);
        const count = view.getUint32(entry + 4, little);
        const valOffset = view.getUint32(entry + 8, little);
        if (tag === 0x8769) exifIfdPtr = tiffStart + valOffset;
        else if (tag === 0x8825) gpsIfdPtr = tiffStart + valOffset;
        else if (tag === 0x0132 && count > 4) {
          diambil = bacaString(view, tiffStart + valOffset, count);
        }
      }

      if (exifIfdPtr && exifIfdPtr + 2 <= view.byteLength) {
        const count = view.getUint16(exifIfdPtr, little);
        for (let i = 0; i < count; i++) {
          const entry = exifIfdPtr + 2 + i * 12;
          if (entry + 12 > view.byteLength) break;
          const tag = view.getUint16(entry, little);
          const len = view.getUint32(entry + 4, little);
          const valOffset = view.getUint32(entry + 8, little);
          if (tag === 0x9003 && len > 4) {
            diambil = bacaString(view, tiffStart + valOffset, len);
          }
        }
      }

      let lat: number | null = null;
      let lon: number | null = null;
      let arah: number | null = null;

      if (gpsIfdPtr && gpsIfdPtr + 2 <= view.byteLength) {
        const count = view.getUint16(gpsIfdPtr, little);
        let latRef = "N";
        let lonRef = "E";
        let latPtr: number | null = null;
        let lonPtr: number | null = null;
        for (let i = 0; i < count; i++) {
          const entry = gpsIfdPtr + 2 + i * 12;
          if (entry + 12 > view.byteLength) break;
          const tag = view.getUint16(entry, little);
          const valOffset = view.getUint32(entry + 8, little);
          if (tag === 0x0001) latRef = bacaString(view, entry + 8, 2);
          else if (tag === 0x0002) latPtr = tiffStart + valOffset;
          else if (tag === 0x0003) lonRef = bacaString(view, entry + 8, 2);
          else if (tag === 0x0004) lonPtr = tiffStart + valOffset;
          else if (tag === 0x0011) {
            const deg = bacaRasional(view, tiffStart + valOffset, little);
            if (deg >= 0 && deg <= 360) arah = Math.round(deg * 10) / 10;
          }
        }
        if (latPtr !== null) lat = dmsKeDesimal(view, latPtr, little, latRef);
        if (lonPtr !== null) lon = dmsKeDesimal(view, lonPtr, little, lonRef);
      }

      return { lat, lon, arah, diambil };
    }
    if ((marker & 0xff00) !== 0xff00) break;
    if (offset + 2 > view.byteLength) break;
    offset += view.getUint16(offset, false);
  }
  return KOSONG;
}

export async function bacaExifFile(file: File): Promise<MetadataExif> {
  try {
    const slice = file.slice(0, 128 * 1024);
    const buf = await slice.arrayBuffer();
    return bacaExifDariBuffer(buf);
  } catch {
    return KOSONG;
  }
}
