# -*- coding: utf-8 -*-
"""Fatura klasorunu Shopify siparislerine toplu yukle (13.12.2026).

Dosya adi "#1104 - 13.12.2026 - AD SOYAD.pdf" bicimindeyse siparis numarasi addan okunur.
Her PDF rastgele adla (fatura-<hex>.pdf) Shopify Dosyalar'a yuklenir ve siparisin
"Fatura (PDF)" alanina (custom.fatura) baglanir. E-postayi bu arac ATMAZ: GitHub'daki
stok-siparis is akisi 5 dk icinde yeni faturayi gorup musteriye gonderir.

--gonderilmis: faturalar musteriye daha once elle/eski yolla yollandiysa ver; siparisler
state/fatura_gonderilen.json'a "gonderildi" yazilir, bot tekrar e-posta ATMAZ
(fatura yine siparis sayfasinda gorunur). Bu durumda state dosyasini commit+push et.

SINIR: uygulamanin read_orders kapsami yalniz SON 60 GUNUN siparislerini gorur; daha eski
siparis "bulunamadi" der (read_all_orders gerekir).

    python tools/fatura_yukle.py "D:/Masaustu/Shopify Faturalar 9- Eylül 2026"            # kuru
    python tools/fatura_yukle.py KLASOR --yukle [--gonderilmis] [--sadece 1051,1050]
"""
import argparse
import datetime as dt
import os
import re
import sys
import uuid

import requests

sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "src")]
from stok import shopify_admin as sa  # noqa: E402
from stok import fatura_gonder as fg  # noqa: E402

SIPARIS = """query($q:String!){ orders(first:1, query:$q){ nodes{ id name
  fatura: metafield(namespace:"custom", key:"fatura"){ value } } } }"""
STAGE = """mutation($i:[StagedUploadInput!]!){ stagedUploadsCreate(input:$i){
  stagedTargets{ url resourceUrl parameters{ name value } } userErrors{ field message } } }"""
DOSYA = """mutation($f:[FileCreateInput!]!){ fileCreate(files:$f){ files{ id } userErrors{ field message } } }"""


def yukle(yol):
    ad = "fatura-%s.pdf" % uuid.uuid4().hex
    veri = open(yol, "rb").read()
    t = sa.gql(STAGE, {"i": [{"filename": ad, "mimeType": "application/pdf", "resource": "FILE",
                              "httpMethod": "POST", "fileSize": str(len(veri))}]})["stagedUploadsCreate"]
    if t["userErrors"]:
        raise RuntimeError(t["userErrors"])
    h = t["stagedTargets"][0]
    r = requests.post(h["url"], data={p["name"]: p["value"] for p in h["parameters"]},
                      files={"file": (ad, veri, "application/pdf")}, timeout=120)
    r.raise_for_status()
    f = sa.gql(DOSYA, {"f": [{"originalSource": h["resourceUrl"], "contentType": "FILE", "filename": ad}]})["fileCreate"]
    if f["userErrors"]:
        raise RuntimeError(f["userErrors"])
    return f["files"][0]["id"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("klasor")
    ap.add_argument("--yukle", action="store_true")
    ap.add_argument("--gonderilmis", action="store_true")
    ap.add_argument("--sadece", default="")
    ap.add_argument("--uzerine", action="store_true", help="siparişte fatura varsa da yenisini koy")
    a = ap.parse_args()
    sadece = {x.strip().lstrip("#") for x in a.sadece.split(",") if x.strip()}
    durum = fg._durum_oku()
    yuklenen = 0
    for dosya in sorted(os.listdir(a.klasor)):
        m = re.match(r"#?(\d{4,})\b", dosya)
        if not dosya.lower().endswith(".pdf") or not m:
            continue
        no = m.group(1)
        if sadece and no not in sadece:
            continue
        o = (sa.gql(SIPARIS, {"q": "name:#%s" % no})["orders"]["nodes"] or [None])[0]
        if not o:
            print("YOK   #%s siparis bulunamadi (%s)" % (no, dosya))
            continue
        if o.get("fatura") and not a.uzerine:
            print("ATLA  %s zaten faturali" % o["name"])
            continue
        if not a.yukle:
            print("KURU  %s <- %s" % (o["name"], dosya))
            continue
        fid = yukle(os.path.join(a.klasor, dosya))
        r = sa.gql(fg.YAZ, {"m": [{"ownerId": o["id"], "namespace": "custom", "key": "fatura",
                                   "type": "file_reference", "value": fid}]})["metafieldsSet"]
        if r["userErrors"]:
            print("HATA  %s %s" % (o["name"], r["userErrors"]))
            continue
        if a.gonderilmis:
            durum["gonderilen"][o["name"]] = {"dosya": fid, "tarih": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                              "not": "onceden gonderilmis, yalniz yuklendi"}
        yuklenen += 1
        print("TAMAM %s <- %s" % (o["name"], dosya))
    if a.gonderilmis and yuklenen:
        fg._durum_yaz(durum)
        print("state/fatura_gonderilen.json guncellendi: commit+push edin")


if __name__ == "__main__":
    main()
