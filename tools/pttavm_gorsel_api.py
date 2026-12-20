"""PttAVM ilan gorsellerini API ile degistirir (POST /products/upsert, yalniz barcode + images).

Kullanim: python tools/pttavm_gorsel_api.py plan.json [--yaz] [STOKKODU ...]
plan.json: {"STOKKODU": ["https://...1.jpg", ...]}  (sira = ilandaki sira, ilk gorsel kapak; liste TAM listedir)
"barcode" alani saticinin STOK KODUdur. Bilinmeyen kod yeni urun actigi icin once GET ile varligi dogrulanir.
Ayni istek 5 dakika icinde tekrar gonderilemez.
"""
import json
import os
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(KOK, "src"), os.path.join(KOK, "src", "marketplaces")]
if os.path.exists(os.path.join(KOK, ".env")):
    for l in open(os.path.join(KOK, ".env"), encoding="utf8"):
        if "=" in l and not l.startswith("#"):
            k, v = l.rstrip().split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))
import pttavm_client as pt  # noqa: E402


def oku(kod):
    j = pt.get("/products", Barcode=kod).json() or {}
    g = [i if isinstance(i, str) else i.get("url") for i in j.get("resimListesi") or []]
    return j, g


def main():
    arg = [a for a in sys.argv[1:] if a != "--yaz"]
    yaz = "--yaz" in sys.argv
    plan = json.load(open(arg[0], encoding="utf8"))
    if arg[1:]:
        plan = {k: plan[k] for k in arg[1:]}
    items, once = [], {}
    for k, u in plan.items():
        j, g = oku(k)
        if not g or not j.get("urunAdi"):
            print("ATLANDI (PTT'de bulunamadi):", k)
            continue
        once[k] = (j, g)
        items.append({"barcode": k, "images": [{"url": x} for x in u]})
        print(k, len(g), "->", len(u), "gorsel | stok", j.get("miktar"))
    if not yaz or not items:
        print("kuru calisma" if not yaz else "gonderilecek ilan yok")
        return
    r = pt.post("/products/upsert", {"items": items})
    print(r.status_code, r.text[:400])
    tid = (r.json() or {}).get("trackingId")
    for _ in range(6):
        time.sleep(7)
        t = pt.get("/products/tracking-result/%s" % tid)
        print(t.status_code, t.text[:500])
        if "omplet" in t.text or "amamlan" in t.text:
            break
    for k, (j0, g0) in once.items():
        j, g = oku(k)
        fark = [a for a in j0 if a != "resimListesi" and j0.get(a) != j.get(a)]
        print(k, "gorsel", len(g0), "->", len(g), "| degisti" if g != g0 else "| HENUZ AYNI", "| diger farklar:", fark)


if __name__ == "__main__":
    main()
