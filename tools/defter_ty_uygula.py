# -*- coding: utf-8 -*-
"""Defter sinif paketlerinin fiyatini TY kar seviyesine cekip N11 ve Idefix'e yazar.
Pazarama ve PttAVM'de fiyat API'si yok -> panel Excel'i ayrica uretilir.

    python tools/defter_ty_uygula.py --kanal n11            # kuru calisma
    python tools/defter_ty_uygula.py --kanal n11 --uygula
"""
from __future__ import annotations
import argparse, json, os, pathlib, re, sys, time

KOK = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK)); sys.path.insert(0, str(KOK / "src")); sys.path.insert(0, str(KOK / "src" / "marketplaces"))


def _env():
    for yol in (KOK / ".env", pathlib.Path("C:/Users/serdar/Desktop/atolyesocialbotmasaustu/.env")):
        if yol.exists():
            for l in open(yol, encoding="utf-8"):
                m = re.match(r"([A-Z0-9_]+)=(.*)", l.strip())
                if m:
                    os.environ.setdefault(m.group(1), m.group(2).strip().strip('"').strip("'"))


_env()
S = pathlib.Path("C:/Users/serdar/AppData/Local/Temp/claude/C--Users-serdar-Desktop-atolyesocialbotmasaustu/a4d0556e-5012-4f53-831e-17e87b486275/scratchpad/buybox")
VERI = json.load(open(S / "defter_ty_seviye.json", encoding="utf-8"))


def n11_uygula(uygula):
    import n11_client as n11
    d = n11.get("/ms/product-query", page=0, size=200).json().get("content") or []
    kod = {}
    for x in d:
        t = str(x.get("stockCode") or "")
        b = re.sub(r"-(N11|AE)$", "", t)
        kod[b] = t
    skus = []
    for sk, u in VERI.items():
        p = u["kanal"]["n11"]["yeni"]
        if sk not in kod:
            print(f"  ! {sk} N11'de yok"); continue
        skus.append({"stockCode": kod[sk], "listPrice": round(p, 2), "salePrice": round(p, 2), "currencyType": "TL"})
        print(f"  {sk:16s} {u['kanal']['n11']['simdi']:>7} -> {p:>8.2f}")
    if uygula and skus:
        r = n11.post("/ms/product/tasks/price-stock-update",
                     {"payload": {"integrator": n11.ENTEGRATOR, "skus": skus}})
        print("   gonderim", r.status_code, r.text[:200])


def idx_uygula(uygula):
    import idefix_client as ix
    v = os.environ["IDEFIX_SATICI_ID"]
    havuz = {}
    for pg in range(1, 16):
        pr = ix.get(f"/pim/pool/{v}/list", page=pg, limit=100).json().get("products") or []
        if not pr:
            break
        for it in pr:
            if it.get("vendorStockCode") in VERI:
                havuz[it["vendorStockCode"]] = it
    items = []
    for sk, u in VERI.items():
        x = havuz.get(sk)
        if not x or not x.get("barcode"):
            print(f"  ! {sk} Idefix havuzunda yok"); continue
        p = u["kanal"]["idx"]["yeni"]
        items.append({"barcode": str(x["barcode"]), "price": round(p, 2), "comparePrice": round(p, 2),
                      "inventoryQuantity": int(x.get("inventoryQuantity") or 0),
                      "deliveryDuration": int(x.get("deliveryDuration") or 1),
                      "deliveryType": x.get("deliveryType") or "regular"})
        print(f"  {sk:16s} {u['kanal']['idx']['simdi']:>7} -> {p:>8.2f}")
    if uygula and items:
        r = ix.post(f"/pim/catalog/{v}/inventory-upload", {"items": items})
        print("   gonderim", r.status_code, r.text[:200])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kanal", required=True, choices=["n11", "idx"])
    ap.add_argument("--uygula", action="store_true")
    a = ap.parse_args()
    {"n11": n11_uygula, "idx": idx_uygula}[a.kanal](a.uygula)
    if not a.uygula:
        print("--- KURU CALISMA --- gondermek icin --uygula")
    return 0


if __name__ == "__main__":
    sys.exit(main())
