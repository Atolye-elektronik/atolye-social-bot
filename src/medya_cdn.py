"""Buyuk videolar git deposuna girmeden Shopify Files'tan (CDN) gelir.

27.12.2026: 24-27 Aralik videolari yeniden render edildi; hepsini depoya koymak
.git'i ~6 GB'a cikaracakti. `content/medya_cdn.json` = {"posts/media/...mp4": "https://cdn.shopify.com/..."}.
Post dosyalarindaki `media:` yolu degismez: Meta'ya CDN adresi verilir
(config.media_url), dosya isteyen platformlar (YouTube, TikTok, Pinterest) icin
yayin aninda ayni yola indirilir. Haritada olmayan medya eskisi gibi calisir.
"""

from __future__ import annotations

import json
import os
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
HARITA = ROOT / "content" / "medya_cdn.json"


def _duz(yol) -> str:
    return str(yol).replace("\\", "/").lstrip("/")


def harita() -> dict[str, str]:
    try:
        return json.loads(HARITA.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def adres(yol) -> str | None:
    return harita().get(_duz(yol))


def hazirla(yol) -> pathlib.Path:
    """Haritadaki medyayi yerel yola indirir. Depoda ayni adla ESKI surum durabilir:
    yerel dosya yalniz boyu CDN'dekiyle ayniysa kullanilir. Basarisizsa hata verir."""
    yerel = pathlib.Path(_duz(yol))
    url = adres(yol)
    if not url:
        return yerel
    yerel.parent.mkdir(parents=True, exist_ok=True)
    gecici = yerel.with_suffix(".indir")
    istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(istek, timeout=300) as cevap:
        beklenen = int(cevap.headers.get("Content-Length") or 0)
        if beklenen and yerel.exists() and yerel.stat().st_size == beklenen:
            return yerel
        with open(gecici, "wb") as cikti:
            while parca := cevap.read(1 << 20):
                cikti.write(parca)
    boy = gecici.stat().st_size
    if boy < 50_000 or (beklenen and boy != beklenen):
        gecici.unlink(missing_ok=True)
        raise RuntimeError(f"Medya eksik indi: {url} ({boy}/{beklenen} bayt)")
    os.replace(gecici, yerel)
    print(f"  ⬇️  {yerel} CDN'den indirildi ({boy / 1e6:.1f} MB)")
    return yerel
