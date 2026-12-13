# -*- coding: utf-8 -*-
"""Havale/EFT siparislerine otomatik %2 indirim (13.12.2026 kullanici karari).

Shopify kuponlari/otomatik indirimleri secilen odeme yontemini goremedigi icin
indirim siparis SONRASI uygulanir: odeme yontemi "Money Order" (sitede "Para
Havalesi") olan ve odemesi bekleyen her siparisin TUM urun satirlarina %2
indirim eklenir (orderEdit), musteriye guncel tutar e-postasi gider
(notifyCustomer) ve Telegram'a tek satir bilgi duser. Kargo satirina dokunulmaz.

Ayni siparise iki kez uygulanmaz: siparisin indirimlerinde ACIKLAMA basligi
varsa atlanir; ek guvence olarak islenen siparisler state/havale_indirim.json'a
yazilir.

Gerekli kapsam: write_order_edits (+ read_orders). Kullanim:
    python -m stok.havale_indirim --kuru     # sadece listeler
    python -m stok.havale_indirim --uygula
"""
import argparse
import datetime as dt
import json
import os

from stok import shopify_admin as sa
from stok.bildirim import telegram

KOK = sa.KOK
DURUM = os.path.join(KOK, "state", "havale_indirim.json")
ORAN = 2.0
ACIKLAMA = "Havale/EFT %2"
GUN = 7  # bu kadar gunden eski bekleyen siparislere dokunma (12 saat iptal kurali var)

SORGU = """query($q:String!){ orders(first:50, query:$q, sortKey:CREATED_AT, reverse:true){ nodes{
  id name createdAt cancelledAt paymentGatewayNames displayFinancialStatus displayFulfillmentStatus
  totalPriceSet{ shopMoney{ amount } }
  discountApplications(first:20){ nodes{ ... on ManualDiscountApplication{ title description } } }
} } }"""

BASLA = """mutation($id:ID!){ orderEditBegin(id:$id){
  calculatedOrder{ id lineItems(first:100){ nodes{ id quantity title } } }
  userErrors{ field message } } }"""

INDIR = """mutation($id:ID!,$li:ID!,$d:OrderEditAppliedDiscountInput!){
  orderEditAddLineItemDiscount(id:$id, lineItemId:$li, discount:$d){ userErrors{ field message } } }"""

ONAYLA = """mutation($id:ID!,$not:String){ orderEditCommit(id:$id, notifyCustomer:true, staffNote:$not){
  order{ name totalPriceSet{ shopMoney{ amount } } } userErrors{ field message } } }"""


def durum_oku():
    try:
        return json.load(open(DURUM, encoding="utf-8"))
    except (OSError, ValueError):
        return {"islenen": {}}


def durum_yaz(d):
    with open(DURUM, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def havale_mi(o):
    g = [x.lower() for x in (o.get("paymentGatewayNames") or [])]
    return any("money order" in x or "havale" in x for x in g) and not any("paytr" in x for x in g)


def zaten_indirimli(o):
    for n in (o.get("discountApplications") or {}).get("nodes") or []:
        if ACIKLAMA.lower() in ((n.get("title") or "") + " " + (n.get("description") or "")).lower():
            return True
    return False


def adaylar():
    bas = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=GUN)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = "financial_status:pending created_at:>=%s" % bas
    out = []
    for o in sa.gql(SORGU, {"q": q})["orders"]["nodes"]:
        if o.get("cancelledAt") or o.get("displayFinancialStatus") != "PENDING":
            continue
        if havale_mi(o) and not zaten_indirimli(o):
            out.append(o)
    return out


def uygula(o):
    """Siparise %2 ekler. Donus: (yeni_toplam, hata_metni)."""
    b = sa.gql(BASLA, {"id": o["id"]})["orderEditBegin"]
    if b["userErrors"]:
        return None, "; ".join(e["message"] for e in b["userErrors"])
    co = b["calculatedOrder"]
    satirlar = [li for li in co["lineItems"]["nodes"] if (li.get("quantity") or 0) > 0]
    if not satirlar:
        return None, "indirim uygulanacak urun satiri yok"
    for li in satirlar:
        r = sa.gql(INDIR, {"id": co["id"], "li": li["id"],
                           "d": {"percentValue": ORAN, "description": ACIKLAMA}})["orderEditAddLineItemDiscount"]
        if r["userErrors"]:
            # Onaylanmayan duzenleme oturumu kendiliginden duser; siparis degismez.
            return None, "%s: %s" % (li["title"], "; ".join(e["message"] for e in r["userErrors"]))
    c = sa.gql(ONAYLA, {"id": co["id"], "not": "Havale/EFT %2 indirimi otomatik uygulandi"})["orderEditCommit"]
    if c["userErrors"]:
        return None, "; ".join(e["message"] for e in c["userErrors"])
    return float(c["order"]["totalPriceSet"]["shopMoney"]["amount"]), None


def yetki_var():
    d = sa.gql("{ currentAppInstallation{ accessScopes{ handle } } }")
    return "write_order_edits" in {s["handle"] for s in d["currentAppInstallation"]["accessScopes"]}


def tl(x):
    return ("{:,.2f}".format(x)).replace(",", "X").replace(".", ",").replace("X", ".") + " TL"


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--kuru", action="store_true")
    g.add_argument("--uygula", action="store_true")
    a = ap.parse_args()

    d = durum_oku()
    liste = [o for o in adaylar() if o["name"] not in d["islenen"]]
    if not liste:
        print("havale indirimi: bekleyen yeni havale siparisi yok")
        return
    yetkili = yetki_var() if a.uygula else True
    for o in liste:
        eski = float(o["totalPriceSet"]["shopMoney"]["amount"])
        if not a.uygula:
            print("[kuru] %s %s -> %%2 indirim uygulanacak" % (o["name"], tl(eski)))
            continue
        if not yetkili:
            # Sessiz kalmasin: uygulama izni yoksa siparis basina BIR kez haber ver.
            yeni, hata = None, "uygulamada write_order_edits izni yok"
        else:
            yeni, hata = uygula(o)
        if hata:
            print("HATA %s: %s" % (o["name"], hata))
            telegram("⚠️ %s havale siparişine %%2 indirim UYGULANAMADI: %s — Shopify'dan elle düzenleyin." % (o["name"], hata))
            d["islenen"][o["name"]] = {"durum": "hata", "hata": hata, "zaman": dt.datetime.now(dt.timezone.utc).isoformat()}
        else:
            print("%s: %s -> %s" % (o["name"], tl(eski), tl(yeni)))
            telegram("💸 %s havale siparişi: %%2 indirim uygulandı, %s → %s. Müşteriye güncel tutar e-postası gitti."
                     % (o["name"], tl(eski), tl(yeni)))
            d["islenen"][o["name"]] = {"durum": "ok", "eski": eski, "yeni": yeni,
                                       "zaman": dt.datetime.now(dt.timezone.utc).isoformat()}
        durum_yaz(d)


if __name__ == "__main__":
    main()
