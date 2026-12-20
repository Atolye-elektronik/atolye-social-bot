# -*- coding: utf-8 -*-
"""Kanal stok adaptorleri. Her fonksiyon: stok_bas_<kanal>(hedef, kuru) -> ozet.

hedef: {shopify_sku: adet}. Kanal kodlari alias tablosuyla cozulur
(content/shopify_sku.json 'alias': kanal kodu -> shopify sku). Barkod gereken
kanallar (TY, Idefix, PttAVM) icin content/n11_urunler.json ve TY katalog
anlik goruntusu kullanilir.
"""
import json
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(KOK, "src"))
sys.path.insert(0, os.path.join(KOK, "src", "marketplaces"))


def _alias_ters():
    S = json.load(open(os.path.join(KOK, "content", "shopify_sku.json"), encoding="utf-8"))
    ters = {}
    for a, b in S.get("alias", {}).items():
        if b:
            ters.setdefault(b, []).append(a)
    return ters


def _kanal_kodlari(hedef):
    """{kanal_stok_kodu: adet} — Shopify SKU'sunu kanal kodlarina acar (alias tersi + kendisi).

    25.09.2026 DUZELTME: negatif hedef (oversell/kayip senkron nedeniyle) hicbir
    yerde 0'a sabitlenmiyordu; -1 gibi bir deger pazaryerine OLDUGU GIBI
    gonderiliyordu (AEACDMMR -1 -> HB yeni siparis almaya devam etti). Kanala
    cikan her deger artik en az 0.
    """
    ters = _alias_ters()
    out = {}
    for sku, adet in hedef.items():
        if adet is None:
            continue
        adet = max(0, adet)
        for kod in [sku] + ters.get(sku, []):
            out[kod] = adet
    return out


SNAPSHOT = os.path.join(KOK, "state", "ty_katalog_snapshot.json")


def barkod_duzeltme():
    """Trendyol'da stok kodu YANLIS urunu gosteren ilanlar: barkod -> gercek kod.

    13.09.2026: TYBW805DFS3U8DIC36 barkodlu "2 Pin Siyah Anahtar Switch Mini
    Buton" ilaninin merchantSku'su AEBZZR5V (buzzer) gorunuyor. Uc ayda 18 adet
    switch satildi ve her seferinde BUZZER stogu dustu. merchantSku sonradan
    degistirilemedigi icin duzeltmeyi barkod duzeyinde yapiyoruz.
    """
    try:
        d = json.load(open(os.path.join(KOK, "content", "barkod_duzeltme.json"), encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return {k: v for k, v in d.items() if not k.startswith("_")}


def ty_katalog_yenile():
    """Trendyol katalogunu canli ceker ve snapshot'i tazeler.

    13.09.2026: snapshot tek seferlik uretilmis ve bayatlamisti (119 kayit).
    Sonradan acilan urunlerin barkodu icinde olmadigi icin stok guncellemesi
    onlara HIC gitmiyordu - sessizce atlaniyorlardi. Artik her dagitimda
    tazeleniyor; ag/kimlik hatasinda eski dosyaya dusuluyor.
    """
    # 20.12.2026: eski /products ucu kapandi (426 Upgrade Required); snapshot'a dusunce
    # yeni 48 ilan stok almiyordu. V2 /products/approved icerik bazli, barkodlar "variants"ta.
    import trendyol_client as tc
    kayit, sayfa = [], 0
    while True:
        j = tc.get_approved_products(page=sayfa, size=100)
        for c in j.get("content") or []:
            for v in c.get("variants") or []:
                if v.get("stockCode"):
                    kayit.append({"stockCode": v["stockCode"], "barcode": v.get("barcode"),
                                  "quantity": (v.get("stock") or {}).get("quantity"), "title": c.get("title")})
        sayfa += 1
        if sayfa >= int(j.get("totalPages") or 1):
            break
    if not kayit:
        raise RuntimeError("TY katalogu bos dondu")
    json.dump(kayit, open(SNAPSHOT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return kayit


def _barkodlar():
    """kanal stok kodu -> {ty: TY barkodu, ean: 13 haneli}"""
    b = {}
    try:
        kayit = ty_katalog_yenile()
    except Exception as e:
        print("! TY katalogu tazelenemedi (%s), snapshot kullaniliyor" % str(e)[:90])
        try:
            kayit = json.load(open(SNAPSHOT, encoding="utf-8"))
        except FileNotFoundError:
            kayit = []
    # 13.09.2026 BUG: setdefault yalnizca ILK barkodu tutuyordu. Trendyol'da
    # 6 stok kodunun 2-3 AKTIF ilani var (mukerrer ilanlar); stok yalnizca bir
    # ilana gidiyor, digerleri aylardir eski sayida kaliyordu - kullanici
    # uygulamada AEVHM314'u 40 ve 30 olarak yan yana gordu. Artik TUM barkodlar.
    duz = barkod_duzeltme()
    # 19.09.2026: mukerrer ilanlar kapatildi (stok 0). Kapali barkodlara stok basilirsa
    # ilan yeniden acilir; bu yuzden content/ty_kapali_barkod.json'dakiler atlanir.
    try:
        kapali = set(k for k in json.load(open(os.path.join(KOK, "content", "ty_kapali_barkod.json"), encoding="utf-8")) if not k.startswith("_"))
    except FileNotFoundError:
        kapali = set()
    for u in kayit:
        sk = duz.get(u.get("barcode")) or u.get("stockCode")
        if not sk or not u.get("barcode") or u.get("barcode") in kapali:
            continue
        d = b.setdefault(sk, {})
        d.setdefault("ty", u["barcode"])              # geriye donuk uyum
        d.setdefault("ty_hepsi", [])
        if u["barcode"] not in d["ty_hepsi"]:
            d["ty_hepsi"].append(u["barcode"])
    for u in json.load(open(os.path.join(KOK, "content", "n11_urunler.json"), encoding="utf-8")):
        sk = u.get("tyStokKodu") or u["stokKodu"]
        b.setdefault(sk, {})["ean"] = str(u.get("barkod") or "")
    return b


# ---------------- Trendyol: barkod + quantity ----------------
def stok_bas_trendyol(hedef, kuru=True):
    import trendyol_client as tc
    bk = _barkodlar()
    items = [{"barcode": bar, "quantity": int(v)}
             for k, v in _kanal_kodlari_duzeltilmis(hedef, "trendyol").items()
             if k in bk
             for bar in (bk[k].get("ty_hepsi") or ([bk[k]["ty"]] if bk[k].get("ty") else []))]
    if kuru:
        return "kuru: %d barkod" % len(items)
    sonuc = []
    for i in range(0, len(items), 100):
        sonuc.append(tc.update_price_and_inventory(items[i:i + 100]))
    return sonuc


# ---------------- Hepsiburada: merchantSku + availableStock ----------------
def kanal_kod_duzeltme(kanal):
    """Kanaldaki ilan kodu -> gercek kod (content/kanal_kod_duzeltme.json). Stok basarken
    ilan koduna gercek kodun stogu gider (05.10: HB AEBZZR5V ilani aslinda 5'li paket)."""
    try:
        d = json.load(open(os.path.join(KOK, "content", "kanal_kod_duzeltme.json"), encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return d.get(kanal, {})


def _kanal_kodlari_duzeltilmis(hedef, kanal):
    """_kanal_kodlari + kanal_kod_duzeltme. 19.10.2026: once yalniz HB uyguluyordu; TY/Pazarama/
    N11/Idefix/PttAVM'deki 2WD sasi ilani (kod AE2WDEKRBT) tam kitin stogunu aliyordu.
    Eslemeler zincirlenmez: AE2WDEKRBT-LI -> AE2WDEKRBT, duzeltilmemis AE2WDEKRBT degerini alir."""
    kodlar = _kanal_kodlari(hedef)
    ilk = dict(kodlar)
    for ilan_kodu, gercek in kanal_kod_duzeltme(kanal).items():
        if gercek in ilk:
            kodlar[ilan_kodu] = ilk[gercek]
    # 20.12.2026: urun yalniz BAZI kanallarda kapali kalabilsin (orn. yeni fotografi henuz
    # onaylanmamis ilan). 'sifirla' hepsini birden kapatir; burasi kanal bazli 0 basar.
    ters = _alias_ters()
    for k in kanal_kapali(kanal):
        for kod in [k] + ters.get(k, []):
            if kod in kodlar:
                kodlar[kod] = 0
    return kodlar


def kanal_kapali(kanal):
    """content/kanal_kapali.json: {kanal: [Shopify kodu, ...]} - o kanala 0 basilir."""
    try:
        d = json.load(open(os.path.join(KOK, "content", "kanal_kapali.json"), encoding="utf-8"))
    except FileNotFoundError:
        return []
    return d.get(kanal, [])


def stok_bas_hepsiburada(hedef, kuru=True):
    import hepsiburada_client as hb
    kodlar = _kanal_kodlari_duzeltilmis(hedef, "hepsiburada")
    # Yanlis urune bagli HB ilanlari: merchantSku bizim kodla ayni ama ilan baska urun.
    # Her dagitimda 0 basilir (29.10: AEESP32TC = 30 pin ilan, bizdeki 38 pin; stok
    # 11.09'da elle 0'lanmisti, dagitim geri acti ve 30 pin siparis geldi).
    try:
        kapali = json.load(open(os.path.join(KOK, "content", "hb_kapali_sku.json"), encoding="utf-8"))
    except FileNotFoundError:
        kapali = {}
    for k in kapali:
        if not k.startswith("_"):
            kodlar[k] = 0
    items = [{"merchantSku": k, "availableStock": int(v)} for k, v in kodlar.items()]
    if kuru:
        return "kuru: %d sku" % len(items)
    return hb.update_stock(items)


# ---------------- N11: stockCode + quantity (max 1000) ----------------
def _n11_kodlari():
    """bizim stok kodu -> N11'deki GERCEK stockCode.

    13.09.2026 BUG: N11'de kodlarin sonunda -N11 / -AE eki var. Duz kodu
    gonderince N11 istegi 200 ile kabul ediyor ama HICBIR urunu guncellemiyordu;
    118 urun aylardir eski stokla duruyordu. Artik gercek kodla gonderiliyor.
    """
    import n11_client as n11
    d = n11.get("/ms/product-query", page=0, size=200).json().get("content") or []
    out = {}
    for x in d:
        tam = str(x.get("stockCode") or "")
        sade = tam
        for ek in ("-N11", "-AE"):
            if sade.endswith(ek):
                sade = sade[: -len(ek)]
        if sade:
            out[sade] = tam
    return out


def stok_bas_n11(hedef, kuru=True):
    import n11_client as n11
    kod = _n11_kodlari()
    istek = _kanal_kodlari_duzeltilmis(hedef, "n11")
    items = [{"stockCode": kod[k], "quantity": int(v)} for k, v in istek.items() if k in kod]
    if kuru:
        return "kuru: %d stok kodu (%d kod N11'de yok)" % (len(items), len(istek) - len(items))
    sonuc = []
    for i in range(0, len(items), 100):
        sonuc.append(n11.post("/ms/product/tasks/price-stock-update",
                              {"payload": {"integrator": n11.ENTEGRATOR, "skus": items[i:i + 100]}}).status_code)
    return "N11: %d urun, partiler %s" % (len(items), sonuc)


# ---------------- Idefix: barcode + inventoryQuantity ----------------
def stok_bas_idefix(hedef, kuru=True):
    from marketplaces import idefix_client as ix
    bk = _barkodlar()
    istek = _kanal_kodlari_duzeltilmis(hedef, "idefix")
    items = [{"barcode": bk[k]["ean"], "inventoryQuantity": int(v)} for k, v in istek.items()
             if k in bk and bk[k].get("ean")]
    # 31.10.2026: TY ilani kapali/arsivli kodlarin barkodu TY katalogundan gelmiyordu;
    # Idefix'te AETTS3P ve AEYNKSK160 'sifirla' listesindeyken 50 stokla satista kaldi
    # ve siparis geldi. Eksik kodlarin barkodu Idefix havuzundan (vendorStockCode) alinir.
    gonderilen = {i["barcode"] for i in items}
    try:
        v_id = os.environ["IDEFIX_SATICI_ID"]
        for pg in range(1, 10):
            pr = ix.get(f"/pim/pool/{v_id}/list", page=pg, limit=100).json().get("products") or []
            for x in pr:
                kod, bar = x.get("vendorStockCode") or "", x.get("barcode")
                if kod in istek and bar and bar not in gonderilen and not (kod in bk and bk[kod].get("ean")):
                    items.append({"barcode": bar, "inventoryQuantity": int(istek[kod])})
                    gonderilen.add(bar)
            if len(pr) < 100:
                break
    except Exception as e:  # havuz okunamazsa eski davranis
        print("! Idefix havuzu okunamadi (%s)" % str(e)[:90])
    if kuru:
        return "kuru: %d barkod" % len(items)
    return ix.post("/pim/catalog/%s/inventory-upload" % os.environ["IDEFIX_SATICI_ID"], {"items": items}).json()


# ---------------- PttAVM: barcode + stock (max 1000, ayni istek 5 dk'da bir) ----------------
def _pttavm_kapali():
    """Kullanicinin PttAVM'de elle kapattigi kodlar: bunlara stok HIC gonderilmez (0 kalir)."""
    d = json.load(open(os.path.join(KOK, "content", "pttavm_kapali.json"), encoding="utf-8"))
    return set(d["kapali"])


def stok_bas_pttavm(hedef, kuru=True):
    """20.12.2026 DUZELTME: uc "barcode" alaninda EAN degil SATICI STOK KODU, stok icin "stock" degil "quantity" istiyor. Eylul'den
    beri ikisi de yanlis gonderiliyordu; 200 donuyor ama islem sirada "Urun bulunamadi" ile iptal ediliyordu
    (bu yuzden "API uygulamiyor" sanilmisti). Sonuc tracking-result ucundan okunur.

    Degismeyen urun "herhangi bir degisiklik tespit edilemedi" ile iptal gorunur: normal.
    PttAVM'de ilani olmayan kodlar "bulunamadi" doner: normal.
    """
    import time
    from marketplaces import pttavm_client as pt
    kapali = _pttavm_kapali()
    items = [{"barcode": k, "quantity": int(v)}
             for k, v in sorted(_kanal_kodlari_duzeltilmis(hedef, "pttavm").items()) if k not in kapali]
    if kuru:
        return "kuru: %d kod (%d kapali atlandi)" % (len(items), len(kapali))
    say = {"guncellendi": 0, "ayni": 0, "ilan yok": 0, "bekliyor": 0}
    hata, takip = [], []
    for i in range(0, len(items), 100):
        r = pt.post("/products/stock-prices", {"items": items[i:i + 100]})
        r.raise_for_status()
        takip.append(r.json()["trackingId"])
    for t in takip:
        for _ in range(8):
            time.sleep(3)
            j = pt.get("/products/tracking-result/" + t).json()
            if j.get("status") == "COMPLETED":
                break
        for x in (j.get("productsSubTrackingResult") or {}).get("productBasedInfos") or []:
            neden = " ".join([x.get("message") or ""] + (x.get("failureReasons") or []))
            if x.get("status") == "COMPLETED":
                say["guncellendi"] += 1
            elif "bulunamad" in neden:
                say["ilan yok"] += 1
            elif "tespit edilemedi" in neden:
                say["ayni"] += 1
            elif x.get("status") in ("WAITING", "IN_PROGRESS"):
                say["bekliyor"] += 1
            else:
                hata.append("%s: %s" % (x.get("barcode"), neden[:90]))
    return "PttAVM: %s%s" % (say, (" | hata: " + "; ".join(hata[:5])) if hata else "")


# ---------------- Pazarama: POST /product/updateStock-v2 {items:[{code: BARKOD, stockCount}]} ----------------
def _pazarama_barkodlari():
    """stokKodu -> [Pazarama code, ...]. state/pazarama_katalog.json'dan; yoksa API'den ceker.

    13.09.2026 DUZELTME: eskiden stok kodu basina TEK code tutuluyordu. Pazarama'da
    3 stok kodunun 2 ilani var (AEBZZR5V, AERC522RFID, AEVHM314); ikincilere stok
    hic gitmiyordu. AEBZZR5V'nin ikinci ilani ("2 Pin Siyah Anahtar Switch") bu
    yuzden 0 stokla satisa kapanmis, duzenleme ekrani bile devre disi kalmisti.
    Ayrica content/barkod_duzeltme.json burada da uygulanir: o ilan aslinda
    switch, stogu AEDC125B'den gelmeli.
    """
    from marketplaces import pazarama_client as pc
    yol = os.path.join(KOK, "state", "pazarama_katalog.json")
    duz = barkod_duzeltme()
    try:
        d = json.load(open(yol, encoding="utf-8"))
        if d and all(isinstance(v, list) for v in d.values()):
            # 08.10.2026: onbellek bir kez kurulup hic tazelenmiyordu; sonradan acilan 30 ilan
            # (AEBB830P 100 gosteriyordu, gercek 7) stok almiyordu. Canli listeyle birlestir.
            try:
                for appr in ("true", "false"):
                    for p in range(1, 12):
                        l = (pc.get("/product/products", Approved=appr, Page=p, Size=100).json() or {}).get("data") or []
                        for x in l:
                            if x.get("stockCode") and x.get("code"):
                                liste = d.setdefault(duz.get(x["code"]) or x["stockCode"], [])
                                if x["code"] not in liste:
                                    liste.append(x["code"])
                        if len(l) < 100:
                            break
                json.dump(d, open(yol, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            except Exception as e:
                print("  Pazarama katalog tazelenemedi, onbellek kullaniliyor:", str(e)[:120])
            return d
    except FileNotFoundError:
        pass
    g = {}
    for y in ("/product/products/approved", "/product/products/unapproved"):
        for p in range(8):
            d = pc.get(y, Size=100, Page=p).json().get("data")
            l = (d or {}).get("sellerProducts") if isinstance(d, dict) else (d or [])
            l = l or []
            yeni = 0
            for x in l:
                if not x.get("stockCode") or not x.get("code"):
                    continue
                sk = duz.get(x["code"]) or x["stockCode"]
                liste = g.setdefault(sk, [])
                if x["code"] not in liste:
                    liste.append(x["code"]); yeni += 1
            if yeni == 0 or len(l) < 100:
                break
    json.dump(g, open(yol, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return g


def stok_bas_pazarama(hedef, kuru=True):
    from marketplaces import pazarama_client as pc
    bk = _pazarama_barkodlari()
    items = [{"code": c, "stockCount": int(v)}
             for k, v in _kanal_kodlari_duzeltilmis(hedef, "pazarama").items() if k in bk
             for c in bk[k]]
    if kuru:
        return "kuru: %d barkod" % len(items)
    r = pc.post("/product/updateStock-v2", {"items": items})
    return r.status_code, r.text[:300]


# ---------------- Amazon: AEMZN-<kod> + fulfillment_availability ----------------
def stok_bas_amazon(hedef, kuru=True):
    """Amazon SP-API listing patch ile stok yazar.

    13.09.2026 EKLENDI: siparis toplayicida amazon vardi ama stok BASILMIYORDU -
    Amazon'dan satis gelince parca stogu dususe girip diger kanallar guncelleniyor,
    Amazon ilaninin kendi stogu ise oldugu gibi kaliyordu.
    SKU kalibi: AEMZN-<bizim kod>. productType her ilandan okunur (urune gore degisiyor,
    sabit bir deger patch'i reddettiriyor).
    """
    import time
    from marketplaces import amazon_client as az
    try:
        teklif = json.load(open(os.path.join(KOK, "content", "amazon_teklif.json"), encoding="utf-8"))
    except FileNotFoundError:
        return "amazon_teklif.json yok"
    kodlar = _kanal_kodlari(hedef)
    hedefler = [(x["sku"], kodlar[x["sku"]]) for x in teklif if x.get("sku") in kodlar]
    if kuru:
        return "kuru: %d ilan" % len(hedefler)
    ok, hata = 0, []
    for kod, adet in hedefler:
        sku = "AEMZN-" + kod
        try:
            r = az.listing(sku)
            if r.status_code != 200:
                hata.append("%s okunamadi %s" % (kod, r.status_code)); continue
            pt = (r.json().get("summaries") or [{}])[0].get("productType")
            rr = az.stok_yaz(sku, int(adet), product_type=pt)
            j = rr.json() if hasattr(rr, "json") else {}
            err = [i for i in (j.get("issues") or []) if i.get("severity") == "ERROR"]
            if err:
                hata.append("%s %s" % (kod, str(err)[:70]))
            else:
                ok += 1
        except Exception as e:
            hata.append("%s %s" % (kod, str(e)[:70]))
        time.sleep(0.6)
    return "Amazon: %d ilan yazildi%s" % (ok, (" | hata: " + "; ".join(hata[:4])) if hata else "")
