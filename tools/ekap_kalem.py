"""EKAP dogrudan temin ilaninin KALEM LISTESINI degerlendirir (27.12.2026, kullanici talebi).

EKAP detay sayfasi dogrulama sorusu arkasinda -> kalemleri kullanici acar / kopyalar, bu arac degerlendirir:
  - bizde var mi (Shopify SKU + stok + site fiyati)
  - yoksa tedarikcilerde var mi: Motorobit, Robotistan, Direnc.net, Robolink, Robotus (canli fiyat + stok, en ucuz stoklu)
  - bulunamayanlar (Turnafor / Sivas Robotik elle bakilir: Turnafor sitesi giris istiyor)
  - tahmini teslim suresi ve teklif fiyati

Girdi: metin dosyasi (veya --metin), her satir bir kalem. Adet satirin icinde herhangi bir yerde
"10 adet", "10 Adet", "x10", sekmeyle ayrilmis sutun ya da satir basi sayi olabilir.

  python tools/ekap_kalem.py kalemler.txt [--ilan "26DT... Okul adi"] [--telegram]
"""
import argparse
import html
import json
import os
import re
import sys
import time
import unicodedata

import requests

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(KOK, "src"), os.path.join(KOK, "src", "stok"), os.path.join(KOK, "tools")]
if os.path.exists(os.path.join(KOK, ".env")):
    for _l in open(os.path.join(KOK, ".env"), encoding="utf8"):
        if "=" in _l and not _l.startswith("#"):
            _k, _v = _l.rstrip().split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"'))

H = {"User-Agent": "Mozilla/5.0 (atolye-ekap-kalem)"}
KAR_TEDARIK = 1.35          # tedarikten gelen kalemde teklif = alis (KDV dahil) x 1,35
TESLIM = {"bizde": (1, 2), "tedarik": (3, 5), "yok": None}   # is gunu: kuruma teslim
DOLGU = set("adet ad tane takim set paket li lu lü adet. ve ile icin için model marka tip tipi turu türü uyumlu "
            "veya muadili muadil esdeger eşdeğer orijinal en az ozellikli özellikli cm mm".split())


def norm(s):
    s = (s or "").replace("İ", "i").replace("I", "ı").lower()
    s = s.translate(str.maketrans("ığüşöç", "igusoc"))
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"hc[\s-]?sr[\s-]?04", "hcsr04", s)
    s = re.sub(r"hc[\s-]?sr[\s-]?501", "hcsr501", s)
    s = re.sub(r"hc[\s-]?0?6\b", "hc06", s)
    s = re.sub(r"l298\s?n", "l298n", s)
    s = re.sub(r"sg[\s-]?90", "sg90", s)
    s = re.sub(r"esp[\s-]?32", "esp32", s)
    s = re.sub(r"dht[\s-]?11", "dht11", s)
    s = re.sub(r"rc[\s-]?522", "rc522", s)
    s = re.sub(r"uno\s*r3", "uno", s)
    s = re.sub(r"(\d+)\s*(gb|mb|mhz|khz|ghz|v|w|mm|cm|ohm|k|uf|nf|pf|a|mah)\b", r"\1\2", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def jetonlar(s):
    return [t for t in norm(s).split() if t not in DOLGU and (len(t) > 1 or t.isdigit())]


def adet_ayir(satir):
    s = satir.strip()
    m = re.search(r"(\d+)\s*(adet|ad\.?|tane|takim|takım|set|paket|pk)\b", s, re.I) or re.search(r"\bx\s*(\d+)\b", s, re.I)
    if m:
        kalan = (s[:m.start()] + " " + s[m.end():]).strip(" -|\t;,")
        return int(m.group(1)), re.sub(r"^\d{1,3}[\t.)\s]+", "", kalan).strip()
    parcalar = [p.strip() for p in re.split(r"\t|\s{3,}|\|", s) if p.strip()]
    sayilar = [p for p in parcalar if re.fullmatch(r"\d{1,5}", p)]
    if len(parcalar) > 1 and sayilar:
        # sira no + ad + adet gibi tablolarda son saf sayi adettir
        return int(sayilar[-1]), " ".join(p for p in parcalar if not re.fullmatch(r"\d{1,5}", p))
    m = re.match(r"^\s*(\d{1,5})\s+(.+)$", s)
    if m:
        return int(m.group(1)), m.group(2)
    return 1, s


# ---------------- bizim katalog ----------------
def katalog():
    urunler = []
    try:
        import shopify_admin as sa
        imlec = None
        while True:
            d = sa.gql("""query($c:String){ productVariants(first:250, after:$c, query:"product_status:active"){
                pageInfo{hasNextPage endCursor} nodes{ sku price inventoryQuantity title product{ title } } } }""", {"c": imlec})
            pv = d["productVariants"]
            for v in pv["nodes"]:
                ad = v["product"]["title"] + ("" if v["title"] == "Default Title" else " " + v["title"])
                urunler.append({"sku": v["sku"], "ad": ad, "fiyat": float(v["price"]), "stok": v["inventoryQuantity"]})
            if not pv["pageInfo"]["hasNextPage"]:
                break
            imlec = pv["pageInfo"]["endCursor"]
    except Exception as e:  # yetki/anahtar yoksa acik vitrin (stok bilinmez)
        print("Shopify admin okunamadi (%s) -> products.json" % str(e)[:80], file=sys.stderr)
        for sayfa in range(1, 6):
            j = requests.get("https://atolyeelektronik.com/products.json", params={"limit": 250, "page": sayfa}, headers=H, timeout=40).json()
            if not j.get("products"):
                break
            for p in j["products"]:
                for v in p["variants"]:
                    urunler.append({"sku": v.get("sku"), "ad": p["title"], "fiyat": float(v["price"]), "stok": None})
    for u in urunler:
        u["j"] = set(jetonlar(u["ad"] + " " + (u["sku"] or "")))
    return urunler


def puan(kalem_j, aday_j):
    if not kalem_j:
        return 0
    ortak = [t for t in kalem_j if t in aday_j]
    modeller = [t for t in kalem_j if re.search(r"\d", t)]
    if modeller and not any(t in aday_j for t in modeller):
        return 0          # kalemde model kodu var (sg90, 830, 10k...) ama adayda yok -> eslesme sayma
    return len(ortak) / len(kalem_j)


def bizde_bul(kalem, urunler):
    kj = jetonlar(kalem)
    en = max(urunler, key=lambda u: puan(kj, u["j"]), default=None)
    if en and puan(kj, en["j"]) >= 0.5:
        # paket/set yerine tekli urunu tercih et: ayni puanda en kisa ad
        es = [u for u in urunler if puan(kj, u["j"]) == puan(kj, en["j"])]
        return min(es, key=lambda u: len(u["ad"]))
    return None


# ---------------- tedarikciler ----------------
# 27.12 kullanici: "butun saticilardan tedarik edebiliriz, sen bulursun, biz fiyat aliriz".
# Hepsi T-Soft altyapisi (arama sayfasinda PRODUCT_DATA). Turnafor (SPA/giris) ve Sivas Robotik (SSL) okunamiyor.
TEDARIKCILER = [
    ("Motorobit", "https://www.motorobit.com"),
    ("Robotistan", "https://www.robotistan.com"),
    ("Direnc.net", "https://www.direnc.net"),
    ("Robolink", "https://www.robolinkmarket.com"),
    ("Robotus", "https://www.robotus.net"),
]


# adayda olup kalemde olmayan bu kelimeler baska urun demek (SG90 -> "SG90 tutucu", osiloskop -> "osiloskop kiti")
AKSESUAR = set("tutucu tutucusu aparat aparati braket kilif kutu kutusu shield kablo kablosu kit kiti 360 yedek "
               "kapak kapagi stand standi soket montaj parcasi parca seti".split())


# kalemde yoksa farkli kart/model demek (Uno R3 -> "Uno Q", "Uno R4 WiFi")
VARYANT = set("q r4 wifi minima mega nano mini leonardo due micro pro 2gb 4gb".split())


def tsoft_ara(firma, kok, kalem):
    q = " ".join(jetonlar(kalem)[:5])
    if not q:
        return []
    try:
        t = requests.get(kok + "/arama", params={"q": q}, headers=H, timeout=40).text
    except Exception:
        return []
    kj = jetonlar(kalem)
    out = []
    for m in re.finditer(r"PRODUCT_DATA\.push\(JSON\.parse\('(.+?)'\)\);", t):
        try:
            ham = m.group(1).replace("\\\\", "\x00").replace('\\"', '"').replace("\\'", "'").replace("\x00", "\\")
            d = json.loads(ham)
            fiyat = float(d.get("total_sale_price") or 0)
        except Exception:
            continue
        if fiyat <= 0:
            continue
        aj = set(jetonlar(d["name"] + " " + (d.get("brand") or "")))
        p = puan(kj, aj)
        fazla = aj - set(kj)
        if "hediye" in d["name"].lower() or "hediyeli" in d["name"].lower():
            fazla -= {"kablo", "kablosu", "kutu", "kutusu"}
        if p < 0.5 or fazla & AKSESUAR or (set(norm(d["name"]).split()) - set(norm(kalem).split())) & VARYANT:
            continue
        try:
            adet = int(float(d.get("quantity") or 0))
        except Exception:
            adet = 0
        if d.get("available") is False:
            adet = 0
        u = str(d.get("url") or "").replace("\\/", "/")
        out.append({"firma": firma, "ad": html.unescape(d["name"]), "fiyat": fiyat, "stok": adet,
                    "puan": p, "fazla": len(aj - set(kj)), "url": u if u.startswith("http") else kok + "/" + u.lstrip("/")})
    return out


def tedarik(kalem, adet):
    """Tum tedarikcilerde arar. Doner: (secilen | None, en iyi stoksuz | None, stoklu aday sayisi)."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(len(TEDARIKCILER)) as ex:
        hepsi = [x for L in ex.map(lambda f: tsoft_ara(f[0], f[1], kalem), TEDARIKCILER) for x in L]
    if not hepsi:
        return None, None, 0
    eniyi = max(x["puan"] for x in hepsi)
    uygun = [x for x in hepsi if x["puan"] >= eniyi - 0.01]            # en iyi eslesenler arasinda
    yeter = [x for x in uygun if x["stok"] >= adet]
    sira = lambda x: (x["fazla"], x["fiyat"])                          # az fazlalik kelime, sonra ucuz
    if yeter:
        firmalar = {x["firma"] for x in yeter}
        return min(yeter, key=sira), None, len(firmalar)
    stoklu = [x for x in uygun if x["stok"] > 0]
    return None, min(stoklu or uygun, key=sira), 0


def motorobit(kalem):  # geriye uyum
    s, z, _ = tedarik(kalem, 1)
    return s or z


def degerlendir(satirlar):
    urunler = katalog()
    sonuc = []
    for s in satirlar:
        if not s.strip() or len(norm(s)) < 3:
            continue
        adet, ad = adet_ayir(s)
        b = bizde_bul(ad, urunler)
        if b and (b["stok"] is None or b["stok"] >= adet):
            sonuc.append({"kalem": ad, "adet": adet, "kaynak": "bizde", "urun": "%s (%s)" % (b["ad"], b["sku"]),
                          "stok": b["stok"], "birim": b["fiyat"], "maliyet": None})
            continue
        m, z, nfirma = tedarik(ad, adet)
        if m:
            nt = ["bizde %s adet var, eksik tedarikten" % b["stok"]] if b else []
            if nfirma > 1:
                nt.append("%d firmada stok var, en uygun eşleşen + ucuz olanı seçildi" % nfirma)
            sonuc.append({"kalem": ad, "adet": adet, "kaynak": "tedarik", "tedarikci": m["firma"], "urun": m["ad"],
                          "stok": m["stok"], "birim": round(m["fiyat"] * KAR_TEDARIK, 2), "maliyet": m["fiyat"],
                          "url": m["url"], "not": " · ".join(nt)})
        else:
            nt = []
            if b:
                nt.append("bizde yalnız %s adet" % b["stok"])
            if z:
                nt.append("%s'ta var ama stok %s (%s, %.2f TL)" % (z["firma"], z["stok"], z["ad"][:50], z["fiyat"]))
            nt.append("Turnafor / Sivas Robotik / diğer satıcılara elle sor")
            sonuc.append({"kalem": ad, "adet": adet, "kaynak": "yok", "not": " · ".join(nt)})
    return sonuc


def rapor(sonuc, ilan=""):
    say = {k: sum(1 for x in sonuc if x["kaynak"] == k) for k in ("bizde", "tedarik", "yok")}
    toplam = sum(x["birim"] * x["adet"] for x in sonuc if x.get("birim"))
    maliyet = sum(x["maliyet"] * x["adet"] for x in sonuc if x.get("maliyet"))
    gunler = [TESLIM[x["kaynak"]][1] for x in sonuc if TESLIM.get(x["kaynak"])]
    L = ["<b>EKAP kalem değerlendirmesi</b>" + (" — " + html.escape(ilan) if ilan else ""),
         "%d kalem: ✅ bizde %d · 🛒 tedarikten %d · ❌ bulunamadı %d" % (len(sonuc), say["bizde"], say["tedarik"], say["yok"]), ""]
    for x in sonuc:
        isaret = {"bizde": "✅", "tedarik": "🛒", "yok": "❌"}[x["kaynak"]]
        satir = "%s %d × %s" % (isaret, x["adet"], html.escape(x["kalem"][:70]))
        if x["kaynak"] == "bizde":
            satir += "\n   → %s · stok %s · %s TL" % (html.escape(x["urun"][:60]), x["stok"], f'{x["birim"]:.2f}')
        elif x["kaynak"] == "tedarik":
            satir += "\n   → %s: <a href=\"%s\">%s</a> · stok %s · alış %s TL → teklif %s TL" % (
                x["tedarikci"], html.escape(x["url"]), html.escape(x["urun"][:60]), x["stok"], f'{x["maliyet"]:.2f}', f'{x["birim"]:.2f}')
        if x.get("not"):
            satir += "\n   ⚠ " + html.escape(x["not"], quote=False)
        L.append(satir)
    L += ["", "Bulunan kalemler toplamı (KDV dahil): <b>%s TL</b>" % f"{toplam:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
          "Tedarik alış toplamı: %s TL" % f"{maliyet:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")]
    if gunler:
        L.append("Tahmini teslim: %d–%d iş günü (bizde olanlar 1–2, tedarikten gelenler 3–5)" % (
            min(TESLIM[k][0] for k in ("bizde", "tedarik") if say[k]), max(gunler)))
    if say["yok"]:
        L.append("❌ %d kalem bulunamadı → teklif vermeden önce Turnafor/Sivas/diğer satıcılara sor ya da muadille karşıla." % say["yok"])
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dosya", nargs="?")
    ap.add_argument("--metin", default="")
    ap.add_argument("--ilan", default="")
    ap.add_argument("--telegram", action="store_true")
    a = ap.parse_args()
    metin = a.metin or (open(a.dosya, encoding="utf8").read() if a.dosya else sys.stdin.read())
    sonuc = degerlendir(metin.splitlines())
    r = rapor(sonuc, a.ilan)
    sys.stdout.reconfigure(encoding="utf-8")
    print(re.sub(r"</?b>", "", r))
    json.dump(sonuc, open(os.path.join(KOK, "state", "ekap_kalem_son.json") if os.path.isdir(os.path.join(KOK, "state")) else "ekap_kalem_son.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    if a.telegram:
        import ekap_takip
        print(ekap_takip.telegram(r))


if __name__ == "__main__":
    main()
