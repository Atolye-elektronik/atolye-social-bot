"""14.12.2026 — Yayindaki YouTube videolarinin aciklamasina rehber + kod deposu altbilgisi ekler.

state/published.json'daki youtube id'lerini gezer; aciklamada rehber linki yoksa
src/youtube._rehber_altbilgi ile ayni altbilgiyi sona ekler. Baslik/etiket/kategori korunur.
Kullanim:  python tools/youtube_aciklama_guncelle.py [--uygula]   (varsayilan: sadece listeler)
"""
from __future__ import annotations

import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import youtube  # noqa: E402

API = "https://www.googleapis.com/youtube/v3/videos"


def main() -> None:
    uygula = "--uygula" in sys.argv
    pub = json.load(open("state/published.json", encoding="utf-8"))
    ids = [(k, v["youtube"]["id"]) for k, v in pub.items()
           if isinstance(v.get("youtube"), dict) and v["youtube"].get("id") not in (None, "", "dry-run")]
    print(f"{len(ids)} YouTube videosu bulundu")
    tok = youtube.get_access_token()
    h = {"Authorization": f"Bearer {tok}"}
    degisen = 0
    for i in range(0, len(ids), 50):
        parca = ids[i:i + 50]
        r = requests.get(API, params={"part": "snippet", "id": ",".join(v for _, v in parca)}, headers=h, timeout=60)
        r.raise_for_status()
        for it in r.json().get("items", []):
            sn = it["snippet"]
            ek = youtube._rehber_altbilgi(sn.get("title", "") + "\n" + sn.get("description", ""))
            if not ek:
                continue
            print(f"  + {it['id']}  {sn['title'][:60]}  -> {ek.strip().splitlines()[0][:60]}")
            if not uygula:
                continue
            govde = {"id": it["id"], "snippet": {
                "title": sn["title"], "description": (sn.get("description", "").rstrip() + ek)[:5000],
                "categoryId": sn.get("categoryId", "22"), "tags": sn.get("tags", []),
                "defaultLanguage": sn.get("defaultLanguage"),
            }}
            govde["snippet"] = {k: v for k, v in govde["snippet"].items() if v is not None}
            u = requests.put(API, params={"part": "snippet"}, headers={**h, "Content-Type": "application/json"}, json=govde, timeout=60)
            if u.ok:
                degisen += 1
            else:
                print(f"    ! {u.status_code} {u.text[:200]}")
    print(f"Guncellenen: {degisen}" if uygula else "Deneme kosusu (--uygula verilmedi)")


if __name__ == "__main__":
    main()
