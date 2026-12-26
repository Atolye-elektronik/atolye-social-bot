"""Hepsiburada ilan gorsellerini API ile degistirme talebi (POST /ticket-api/api/integrator/import).

Sema (developers.hepsiburada.com > Urun Guncelleme): multipart 'file' =
{"merchantId": ..., "items": [{"hbSku": "HBCV...", "image1": url, ... "image10": url}]}
Yalniz degisecek alanlar gonderilir. Gorsel degisirse URL de YENI olmali.
Plan: content/hb_gorsel_plan.json {"HBCV...": {"stokKodu": "...", "gorseller": ["repo/yolu.jpg" | "https://..."]}}

python tools/hb_gorsel_api.py gonder HBCV... [HBCV...:video = yalniz plandaki "video"]   |  durum TRACKINGID
"""
import json
import os
import sys
import time

import requests

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MPOP = "https://mpop.hepsiburada.com/ticket-api/api/integrator"
MID = os.environ["HEPSIBURADA_MERCHANT_ID"].strip()
AUTH = (MID, os.environ["HEPSIBURADA_SECRET_KEY"].strip())
H = {"User-Agent": os.environ["HEPSIBURADA_DEV_USERNAME"].strip(), "Accept": "application/json"}
REV = os.environ.get("GITHUB_SHA", "main")
RAW = "https://raw.githubusercontent.com/Atolye-elektronik/atolye-social-bot/%s/" % REV


def durum(tid):
    r = requests.get("%s/status/%s" % (MPOP, tid), headers=H, auth=AUTH, timeout=40)
    print("durum", r.status_code, r.text[:1500])
    return r


def gonder(skular):
    plan = json.load(open(os.path.join(KOK, "content", "hb_gorsel_plan.json"), encoding="utf8"))
    tids = []
    for n, s in enumerate(skular):
        if n:
            time.sleep(6)
        s, _, ne = s.partition(":")
        if ne == "video":
            g = [RAW + plan[s]["video"]]
        else:
            g = [u if u.startswith("http") else RAW + u for u in plan[s]["gorseller"]]
        assert 1 <= len(g) <= 10
        for u in g:
            k = requests.head(u, timeout=20)
            assert k.status_code == 200, (u, k.status_code)
        item = {"hbSku": s}
        item.update({"video": g[0]} if ne == "video" else {"image%d" % (i + 1): u for i, u in enumerate(g)})
        govde = json.dumps({"merchantId": MID, "items": [item]}, ensure_ascii=False).encode("utf8")
        r = requests.post(MPOP + "/import", headers=H, auth=AUTH, timeout=60,
                          files={"file": ("integrator-ticket-upload.json", govde, "application/json")})
        print(plan[s]["stokKodu"], s, len(g), "gorsel ->", r.status_code, r.text[:400])
        try:
            j = r.json()
            t = j.get("trackingId") or (j.get("data") or {}).get("trackingId")
            if t:
                tids.append(t)
        except Exception:
            pass
    time.sleep(15)
    for t in tids:
        durum(t)


def oku(skular):
    """merchantSku listesi: hbSku + Image1..10 + aciklamada 'tutucu' var mi (JSON satiri)."""
    istenen, sayfa = set(skular), 0
    while True:
        r = requests.get("https://mpop.hepsiburada.com/product/api/products/all-products-of-merchant/%s" % MID,
                         params={"page": sayfa, "size": 100}, headers=H, auth=AUTH, timeout=60)
        d = r.json(); L = d.get("data") if isinstance(d, dict) else d
        if not L:
            break
        for p in L:
            b = p.get("baseAttributes") or []
            a = {x.get("name"): x.get("value") for x in b} if isinstance(b, list) else dict(b)
            ms = a.get("merchantSku") or p.get("merchantSku")
            if ms in istenen:
                img = [a.get("Image%d" % i) for i in range(1, 11) if a.get("Image%d" % i)]
                print("HBOKU", json.dumps({"sku": ms, "hbSku": p.get("hbSku") or a.get("hbSku"), "img": img,
                                           "tutucu": "tutucu" in (a.get("UrunAciklamasi") or "").lower()}, ensure_ascii=False))
        sayfa += 1
        if sayfa > 20:
            break


if __name__ == "__main__":
    if sys.argv[1] == "oku":
        oku(sys.argv[2:])
    elif sys.argv[1] == "gonder":
        gonder(sys.argv[2:])
    else:
        durum(sys.argv[2])
