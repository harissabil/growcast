"""Bangkitkan fixtures/demo/{scene,ringkasan,rincian}.mock.json untuk mock frontend (F-06).

Memakai komoditas SINTETIS dari tests/fixtures. Bukan data demo final.
Jalankan: cd services/api && uv run python -m scripts.buat_mock_scene
"""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
os.environ["GROWCAST_KOMODITAS_CSV"] = str(FIX / "komoditas_uji.csv")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

c = TestClient(app)
gj = json.loads((FIX / "lahan_contoh.geojson").read_text(encoding="utf-8"))
batas = gj["features"][0]["geometry"]["coordinates"][0]
lahan = c.post("/lahan", json={"nama": "Lahan contoh (mock)", "batas": batas}).json()
lingkungan = {
    "suhu_bulanan_c": [22.0] * 12,
    "hujan_bulanan_mm": [200.0] * 12,
    "tinggi_m": 900.0,
    "ph": 6.0,
    "lereng_pct": 3.0,
    "arah_lereng_deg": 180.0,
    "drainase": 0.8,
}
sk = c.post(
    f"/lahan/{lahan['id']}/skenario",
    json={
        "parameter": {"modal": 150_000_000, "harga_sewa_ha_tahun": 10_000_000},
        "lingkungan": lingkungan,
        "zona": [{"jenis": "genangan", "pusat": [-10, -15], "r": 5}],
    },
).json()
scene = c.get(f"/skenario/{sk['id']}/scene").json()
scene["objek"] = [{"jenis": "pohon", "pos": [20, 18], "tinggi_m": 9}]
hasil = {k: sk[k] for k in ("ringkasan", "kelas_risiko", "peringatan")}
rincian = c.get(f"/skenario/{sk['id']}/rincian").json()
out = ROOT / "fixtures" / "demo"
out.mkdir(parents=True, exist_ok=True)
pub = ROOT / "apps" / "web" / "public" / "mock"
pub.mkdir(parents=True, exist_ok=True)
(out / "scene.mock.json").write_text(json.dumps(scene, ensure_ascii=False), encoding="utf-8")
(out / "ringkasan.mock.json").write_text(
    json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8"
)
(out / "rincian.mock.json").write_text(json.dumps(rincian, ensure_ascii=False), encoding="utf-8")
for nama in ("scene.mock.json", "ringkasan.mock.json", "rincian.mock.json"):
    (pub / nama).write_bytes((out / nama).read_bytes())
print(len(scene["bedengan"]), "bedengan,", len(scene["penanaman"]), "penanaman")
