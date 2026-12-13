# -*- coding: utf-8 -*-
"""Takim cantasi setlerinde hedef kar fiyatlarini kanallara yazar (TY/HB/N11/Idefix).
Pazarama ve PttAVM'de fiyat API'si yok -> panel Excel'i ayrica uretilir.

    python tools/canta_hedef_uygula.py --kanal ty            # kuru calisma
    python tools/canta_hedef_uygula.py --kanal ty --uygula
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
V = json.load(open(S / "canta_hedef_kar.json", encoding="utf-8"))


def ty_uygula(uygula):
    import trendyol_client as tc
    kat = {x.get("stockCode"): x for x in json.load(open(KOK / "state" / "trendyol_tam_katalog.json", encoding="utf-8"))}
    items = []
    for sk, u in V.items():
        p = u["kanal"]["ty"]["yeni"]
        x = kat.get(sk)
        if not x:
            print(f"  ! {sk} TY katalogunda yok"); continue
        items.append({"barcode": str(x["barcode"]), "quantity": int(x.get("quantity") or 0),
                      "salePrice": round(p, 2), "listPrice": round(p, 2)})
        print(f"  {sk:12s} {u['kanal']['ty']['simdi']:>9.2f} -> {p:>9.2f}  (barkod {x['barcode']})")
    if uygula and items:
        r = tc.update_price_and_inventory(items)
        print("   gonderim", json.dumps(r, ensure_ascii=False)[:200])
        bid = r.get("batchRequestId")
        if bid:
            time.sleep(10)
            print("   batch:", json.dumps(tc.get_batch_request_result(bid), ensure_ascii=False)[:400])


def hb_uygula(uygula):
    import hepsiburada_client as hb
    items = [{"merchantSku": sk, "price": round(u["kanal"]["hb"]["yeni"], 2)} for sk, u in V.items()]
    for sk, u in V.items():
        print(f"  {sk:12s} {u['kanal']['hb']['simdi']:>9.2f} -> {u['kanal']['hb']['yeni']:>9.2f}")
    if uygula:
        r = hb.update_price(items)
        print("   gonderim", json.dumps(r, ensure_ascii=False)[:250])
        uid = (r or {}).get("id") or (r or {}).get("Id")
        if uid:
            time.sleep(8)
            print("   durum:", json.dumps(hb.get_price_upload_status(uid), ensure_ascii=False)[:400])


def n11_uygula(uygula):
    import n11_client as n11
    d = n11.get("/ms/product-query", page=0, size=200).json().get("content") or []
    kod = {re.sub(r"-(N11|AE)$", "", str(x.get("stockCode") or "")): str(x.get("stockCode")) for x in d}
    skus = []
    for sk, u in V.items():
        p = u["kanal"]["n11"]["yeni"]
        if sk not in kod:
            print(f"  ! {sk} N11'de yok"); continue
        skus.append({"stockCode": kod[sk], "listPrice": round(p, 2), "salePrice": round(p, 2), "currencyType": "TL"})
        print(f"  {sk:12s} {u['kanal']['n11']['simdi']:>9.2f} -> {p:>9.2f}")
    if uygula and skus:
        r = n11.post("/ms/product/tasks/price-stock-update", {"payload": {"integrator": n11.ENTEGRATOR, "skus": skus}})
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
            if it.get("vendorStockCode") in V:
                havuz[it["vendorStockCode"]] = it
    items = []
    for sk, u in V.items():
        x = havuz.get(sk)
        if not x:
            print(f"  ! {sk} Idefix havuzunda yok"); continue
        p = u["kanal"]["idx"]["yeni"]
        items.append({"barcode": str(x["barcode"]), "price": round(p, 2), "comparePrice": round(p, 2),
                      "inventoryQuantity": int(x.get("inventoryQuantity") or 0),
                      "deliveryDuration": int(x.get("deliveryDuration") or 1),
                      "deliveryType": x.get("deliveryType") or "regular"})
        print(f"  {sk:12s} {u['kanal']['idx']['simdi']:>9.2f} -> {p:>9.2f}")
    if uygula and items:
        r = ix.post(f"/pim/catalog/{v}/inventory-upload", {"items": items})
        print("   gonderim", r.status_code, r.text[:160])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kanal", required=True, choices=["ty", "hb", "n11", "idx"])
    ap.add_argument("--uygula", action="store_true")
    a = ap.parse_args()
    {"ty": ty_uygula, "hb": hb_uygula, "n11": n11_uygula, "idx": idx_uygula}[a.kanal](a.uygula)
    if not a.uygula:
        print("--- KURU CALISMA --- gondermek icin --uygula")
    return 0


if __name__ == "__main__":
    sys.exit(main())
