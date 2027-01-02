# -*- coding: utf-8 -*-
"""Kanallardan yeni siparisleri toplar, receteyle parca stogundan duser, kanallara dagitir.

Akis:  kanal siparisleri -> (gorulmemis olanlar) -> kalem {kod, adet} -> Recete.parcalar
       -> Shopify parca stogu (stok_dus) -> merkez.hedef_stoklar -> merkez.dagit
Durum: state/siparis_gorulen.json  {kanal: {siparisNo: tarih}}  (ayni siparis iki kez dusulmez)
Kayit: state/siparis_gunlugu.jsonl (her dusum bir satir)

Kullanim (kokten, PYTHONPATH="src;src/marketplaces"):
    python -m stok.siparis --kuru            # ne dusulecegini goster, hicbir sey yazma
    python -m stok.siparis --uygula          # Shopify'dan dus + kanallara dagit
    python -m stok.siparis --kanal trendyol --kuru
    python -m stok.siparis --tohum           # mevcut siparisleri 'gorulmus' isaretle (ilk kurulum)
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(KOK, "src"))
sys.path.insert(0, os.path.join(KOK, "src", "marketplaces"))
GORULEN = os.path.join(KOK, "state", "siparis_gorulen.json")
GUNLUK = os.path.join(KOK, "state", "siparis_gunlugu.jsonl")
PTT_BILDIRIM = os.path.join(KOK, "state", "ptt_bildirilen.json")
IADE = os.path.join(KOK, "state", "siparis_iade.json")   # stogu GERI verilen siparisler
def _barkod_alias():
    """barkod -> gercek stok kodu. Siparis satirindaki merchantSku'yu EZER.

    Iki kaynak birlesir:
      - shopify_sku.json "barkod_alias": TY'nin bazi urunlere yanlis stockCode
        vermesi (orn. Mini Duy 2920000600056 -> AEDUYAMP-1)
      - content/barkod_duzeltme.json: ILANIN stok kodu bambaska bir urunu
        gosteriyor (13.09.2026: TYBW805DFS3U8DIC36 "2 Pin Siyah Anahtar Switch"
        ilaninin kodu AEBZZR5V/buzzer cikiyordu; uc ayda 18 switch satildi,
        her seferinde buzzer stogu dustu).
    """
    d = {}
    try:
        d.update(json.load(open(os.path.join(KOK, "content", "shopify_sku.json"), encoding="utf-8")).get("barkod_alias", {}))
    except FileNotFoundError:
        pass
    try:
        ek = json.load(open(os.path.join(KOK, "content", "barkod_duzeltme.json"), encoding="utf-8"))
        d.update({k: v for k, v in ek.items() if not k.startswith("_")})
    except FileNotFoundError:
        pass
    return d


BARKOD_ALIAS = _barkod_alias()


def _kanal_kod():
    """kanal -> {ilandaki kod: gercek kod}. 05.10.2026: HB'deki ortak '5 Adet Buzzer' ilani
    AEBZZR5V (tekli) koduyla bagli; satista 1 yerine 5 dusmeli (content/kanal_kod_duzeltme.json)."""
    try:
        d = json.load(open(os.path.join(KOK, "content", "kanal_kod_duzeltme.json"), encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return {k: v for k, v in d.items() if not k.startswith("_")}


KANAL_KOD = _kanal_kod()
IPTAL ={"cancelled", "canceled", "iptal", "returned", "unsupplied", "undelivered", "iade"}


def _kucuk(s):
    """13.12.2026: Turkce buyuk 'İ' Python lower() ile 'i' + birlesik nokta (U+0307) oluyor; Pazarama
    'İptal Edildi' durumu 'iptal' ile eslesmiyor, iptal siparis Telegram'da 'kargoya verilmedi' kaliyordu."""
    return str(s or "").replace("İ", "i").lower().replace("\u0307", "")


def _iptal_mi(durum):
    """15.09.2026: HB kalem durumu "CancelledByCustomer" gibi bilesik geliyor; tam eslesme kaciriyordu."""
    s = _kucuk(durum)
    return s in IPTAL or "cancel" in s


def _ilk(d, *anahtarlar, vars=None):
    for a in anahtarlar:
        if isinstance(d, dict) and d.get(a) not in (None, ""):
            return d[a]
    return vars


def _kalemler(o):
    """Bir siparis nesnesinden [{kod, barkod, adet}] cikarir (kanal bagimsiz, anahtar adaylariyla)."""
    for lk in ("lines", "items", "lineItems", "orderItems", "orderLines", "products"):
        L = o.get(lk) if isinstance(o, dict) else None
        if isinstance(L, list) and L:
            out = []
            for x in L:
                if not isinstance(x, dict):
                    continue
                durum = _kucuk(_ilk(x, "orderLineItemStatusName", "status", "lineStatus", vars=""))
                if _iptal_mi(durum):
                    continue
                # 06.10.2026: Pazarama kalemde kodu ic nesnede veriyor (product.stockCode / product.code);
                # ust seviyede bulunamazsa oraya bak (624556031 "kod cozulemedi" diye dusulmemisti).
                urun = x.get("product") if isinstance(x.get("product"), dict) else {}
                out.append({
                    "kod": _ilk(x, "merchantSku", "merchantSKU", "stockCode", "sellerStockCode", "vendorStockCode", "productCode", "code", "sku")
                           or _ilk(urun, "stockCode", "sellerStockCode", "sku"),
                    "barkod": _ilk(x, "barcode", "Barcode", "ean", "gtin") or _ilk(urun, "barcode", "code", "ean"),
                    "adet": int(_ilk(x, "quantity", "Quantity", "amount", "count", vars=1) or 1),
                })
            return out
    return []


# ---------------- kanal toplayicilar: her biri [{no, tarih, durum, kalemler}] ----------------
def topla_trendyol(gun=14):
    import trendyol_client as tc
    out = []
    son = int(time.time() * 1000)
    bas = son - gun * 86400000
    for p in range(10):
        r = tc.get_orders(start_date_ms=bas, end_date_ms=son, page=p, size=100)
        d = r if isinstance(r, dict) else r.json()
        L = d.get("content") or []
        for o in L:
            out.append({"no": str(o["orderNumber"]), "tarih": o.get("orderDate"),
                        "durum": o.get("status"), "kalemler": _kalemler(o),
                        "tutar": o.get("totalPrice") or o.get("grossAmount"),
                        "musteri": ("%s %s" % (o.get("customerFirstName", ""), o.get("customerLastName", ""))).strip(),
                        "kargo_son": o.get("agreedDeliveryDate") or o.get("estimatedDeliveryEndDate")})
        if len(L) < 100:
            break
    return out


def topla_hepsiburada():
    import hepsiburada_client as hb
    out = []
    for fn in (hb.get_new_order_items, hb.get_unpacked_packages, hb.get_packages):
        try:
            r = fn(offset=0, limit=100)
        except Exception as e:  # kimlik yoksa vb.
            print("  HB", fn.__name__, "hata:", str(e)[:120])
            continue
        # HB /orders ucu kalem bazli doner (her item bir siparis satiri, merchantSKU + quantity);
        # /packages uclari paket doner (items listesi icinde). Siparis no'ya gore grupla.
        grup = {}
        L = r if isinstance(r, list) else (r.get("items") or [])
        for o in L:
            # 14.09.2026 DUZELTME: anahtar HER ZAMAN HB siparis numarasi. Eskiden /packages
            # nesnesinde ust seviyede orderNumber olmadigi icin paket id'si (GUID) anahtar
            # oluyordu; paket kargolaninca /shipped ucundan siparis numarasiyla yeniden
            # "yeni" sayilip IKINCI kez dusuluyordu, paket bozulup yeniden yapilinca UCUNCU
            # kez (4449938925 VHM-314 x5 uc kez dusuldu). Siparis no kalemlerin icinde.
            its = o.get("items") if isinstance(o.get("items"), list) else []
            ilk = its[0] if its and isinstance(its[0], dict) else {}
            no = str(_ilk(o, "orderNumber", "OrderNumber") or ilk.get("orderNumber") or "")
            paket = str(_ilk(o, "id", "Id", vars="") or "")
            if no in ("None", ""):
                continue  # /packages/unpacked yalniz paket no + barkod verir, siparis degil
            g = grup.setdefault(no, {"no": no, "paket": paket, "tarih": _ilk(o, "orderDate", "OrderDate", "createdDate"),
                                     "durum": _ilk(o, "status", "Status", vars=fn.__name__), "kalemler": [],
                                     "tutar": ((o.get("totalPrice") or {}).get("amount") if isinstance(o.get("totalPrice"), dict) else o.get("totalPrice")),
                                     "musteri": _ilk(o, "customerName", "CustomerName", vars=""),
                                     "kargo_son": _ilk(o, "dueDate", "DueDate")})
            kl = _kalemler(o)
            if not kl and _ilk(o, "merchantSKU", "merchantSku"):
                kl = _kalemler({"lines": [o]})
            g["kalemler"].extend(kl)
        out.extend(grup.values())
    # Kargolanmis paketler (HB ayni gun kargolayinca siparis /orders'tan dusuyor): siparis detayindan kalemler
    try:
        r = hb.get_shipped_packages(offset=0, limit=100)
        gorulen = {o["no"] for o in out}
        esik = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
        for pk in (r.get("items") or []):
            no = str(pk.get("OrderNumber") or "")
            if not no or no in gorulen or str(pk.get("ShippedDate") or "")[:10] < esik:
                continue
            try:
                d = hb.get_order_detail(no)
            except Exception as e:
                print("  HB detay", no, str(e)[:80]); continue
            kl = [{"kod": it.get("merchantSKU") or it.get("merchantSku"), "barkod": it.get("productBarcode"),
                   "adet": int(it.get("quantity") or 1)} for it in (d.get("items") or []) if not _iptal_mi(it.get("status"))]
            tutar = sum(float(((it.get("totalPrice") or {}).get("amount") or 0)) for it in (d.get("items") or []))
            out.append({"no": no, "tarih": d.get("orderDate"), "durum": "Shipped", "kalemler": kl, "tutar": tutar,
                        "musteri": (d.get("customer") or {}).get("name", ""), "kargo_son": str(pk.get("ShippedDate") or "")[:16]})
            gorulen.add(no)
    except Exception as e:
        print("  HB shipped hata:", str(e)[:120])
    # 15.09.2026: HB iptal edilen siparisi hicbir liste ucunda iptal durumuyla gostermiyor, siparis
    # acik/paket/kargo listelerinden sessizce dusuyor; stok hic geri verilmiyordu (4679093299 VHM-314 x3
    # ve 4441939902 x1 dusuldu, musteri iptal etti). Dusulmus ama artik listelerde olmayan son 3 gunun
    # siparislerine detaydan bak; tum kalemleri iptalse iptal olarak dondur, yeni_siparisler geri versin.
    try:
        listede = {o["no"] for o in out}
        g_hb = gorulen_oku().get("hepsiburada", {})
        i_hb = iade_oku().get("hepsiburada", {})
        esik = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%S")
        for no, t in g_hb.items():
            if not no.isdigit() or no in listede or no in i_hb or str(t) < esik:
                continue
            try:
                its = hb.get_order_detail(no).get("items") or []
            except Exception as e:
                print("  HB iptal kontrol", no, str(e)[:80]); continue
            if its and all(_iptal_mi(it.get("status")) for it in its):
                out.append({"no": no, "tarih": t, "durum": its[0].get("status"), "kalemler": []})
    except Exception as e:
        print("  HB iptal kontrol hata:", str(e)[:120])
    return out


def topla_n11():
    import n11_client as n11
    out = []
    # 30.09.2026: Cancelled/UnSupplied/Returned de cekiliyor; yoksa N11 iptalleri hic
    # gorulmuyor ve dusulen stok geri verilmiyordu (257713962427 bos canta iptali).
    for st in ("Created", "Picking", "Shipped", "Cancelled", "UnSupplied", "Returned"):
        r = n11.get("/rest/delivery/v1/shipmentPackages", status=st, page=0, size=100)
        if r.status_code != 200:
            print("  N11", st, r.status_code)
            continue
        for o in (r.json().get("content") or []):
            out.append({"no": str(_ilk(o, "orderNumber", "id", "packageId")), "tarih": _ilk(o, "orderDate", "createdDate"),
                        "durum": st, "kalemler": _kalemler(o)})
    return out


def topla_pazarama(gun=14):
    from marketplaces import pazarama_client as pz
    out = []
    b = (datetime.now() - timedelta(days=gun)).strftime("%Y-%m-%d")
    s = datetime.now().strftime("%Y-%m-%d")
    r = pz.post("/order/getOrdersForApi", {"startDate": b, "endDate": s})
    if r.status_code != 200:
        print("  PZ", r.status_code, r.text[:120])
        return out
    for o in (r.json().get("data") or []):
        out.append({"no": str(_ilk(o, "orderNumber", "orderId", "id")), "tarih": _ilk(o, "orderDate", "createdDate"),
                    "durum": _pazarama_durum(o), "kalemler": _kalemler(o),
                    "tutar": _ilk(o, "orderAmount")})
    return out


def _pazarama_durum(o):
    """07.10.2026: Pazarama ust 'orderStatus' kargolandiktan sonra da 3 (alindi) kaliyor; gercek durum
    kalemlerde (orderItemStatusName: 'Siparisiniz Kargoya Verildi' vb.). Telegram 624556031'i kargolanmis
    oldugu halde 'verilmedi' gosteriyordu; iptal de bu yuzden hic algilanmiyordu."""
    adlar = [_kucuk(it.get("orderItemStatusName")) for it in (o.get("items") or [])]
    if not adlar:
        return _ilk(o, "orderStatus", "status")
    if all("iptal" in a for a in adlar):
        return "iptal"
    if all("iade" in a for a in adlar):
        return "iade"
    if all(("kargo" in a and "ver" in a) or "teslim" in a for a in adlar):
        return "teslim" if all("teslim" in a for a in adlar) else "shipped"
    if any("hazırlan" in a or "hazirlan" in a for a in adlar):
        return "hazirlaniyor"
    return "created"


def topla_idefix():
    from marketplaces import idefix_client as ix
    out = []
    r = ix.get("/oms/%s/list" % os.environ["IDEFIX_SATICI_ID"])
    if r.status_code != 200:
        print("  IDX", r.status_code, r.text[:120])
        return out
    for o in (r.json().get("items") or []):
        out.append({"no": str(_ilk(o, "orderNumber", "orderId", "id", "shipmentId")), "tarih": _ilk(o, "orderDate", "createdAt"),
                    "durum": _ilk(o, "status", "orderStatus"), "kalemler": _kalemler(o)})
    return out


def topla_shopify(gun=14):
    """Web (Shopify) siparisleri — Admin GraphQL, SHOPIFY_ADMIN_TOKEN gerekir (read_orders).
    Shopify satilan SKU'nun stogunu kendisi duser; burada amac SET satisini PARCALARA acmak.
    Bu yuzden satis_dus'ta set SKU'sunun kendi dusumu degil, parca dusumu esas alinir."""
    from stok import shopify_admin as sa
    out = []
    q = """query($q:String,$after:String){ orders(first:50, query:$q, after:$after, sortKey:CREATED_AT, reverse:true){
      pageInfo{hasNextPage endCursor}
      nodes{ name createdAt cancelledAt displayFulfillmentStatus totalPriceSet{ shopMoney{ amount } }
             lineItems(first:30){ nodes{ sku quantity variant{ barcode } } } } } }"""
    bas = (datetime.now() - timedelta(days=gun)).strftime("%Y-%m-%d")
    after = None
    while True:
        d = sa.gql(q, {"q": "created_at:>=%s" % bas, "after": after})["orders"]
        for o in d["nodes"]:
            if o.get("cancelledAt"):
                continue
            kl = [{"kod": li["sku"], "barkod": (li.get("variant") or {}).get("barcode"), "adet": int(li["quantity"])}
                  for li in o["lineItems"]["nodes"] if li.get("sku")]
            out.append({"no": o["name"], "tarih": o["createdAt"], "durum": o.get("displayFulfillmentStatus"), "kalemler": kl,
                        "tutar": ((o.get("totalPriceSet") or {}).get("shopMoney") or {}).get("amount")})
        if not d["pageInfo"]["hasNextPage"]:
            break
        after = d["pageInfo"]["endCursor"]
    return out


def topla_amazon(gun=14):
    """Amazon SP-API Orders v0. Alici bilgisi (PII) gelmez; kalemler orderItems ile."""
    from marketplaces import amazon_client as az
    out = []
    bas = (datetime.now(timezone.utc) - timedelta(days=gun)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for o in az.orders(bas):
        no = o["AmazonOrderId"]
        durum = o.get("OrderStatus")
        kl = []
        if durum not in ("Canceled", "Pending"):
            # Ilan SKU'lari "AEMZN-<bizim kod>" (kanallar.stok_bas_amazon); onek atilmazsa
            # siparis "bilinmeyen kod" olur ve stok dusmez (24.09 step motor siparisi boyle kacti).
            kl = [{"kod": it["SellerSKU"].removeprefix("AEMZN-"), "barkod": None, "adet": int(it.get("QuantityOrdered") or 0)}
                  for it in az.order_items(no) if it.get("SellerSKU") and int(it.get("QuantityOrdered") or 0) > 0]
        out.append({"no": no, "tarih": o.get("PurchaseDate"), "durum": durum, "kalemler": kl,
                    "tutar": (o.get("OrderTotal") or {}).get("Amount"), "musteri": "",
                    "kargo_son": o.get("LatestShipDate")})
    return out


def ptt_bildirim_zamani(nolar, dosya=None, simdi=None, yaz=None):
    """PttAVM'de "Kargoya bildir" denince siparis "gonderilmis" oluyor ama API bunun SAATINI vermiyor.
    Ilk kez gorulen an (TR) state/ptt_bildirilen.json'a yazilir; Telegram kargo listesi siparisi
    ertesi gun sonuna kadar gosterir (kullanici istegi 29.12.2026). Yalniz GitHub'da dosyaya yazar."""
    dosya = dosya or PTT_BILDIRIM
    simdi = simdi or (datetime.now(timezone.utc) + timedelta(hours=3))
    yaz = bool(os.environ.get("GITHUB_ACTIONS")) if yaz is None else yaz
    try:
        with open(dosya, encoding="utf-8") as f:
            eski = json.load(f)
    except (FileNotFoundError, ValueError):
        eski = {}
    yeni = {n: eski.get(n) or simdi.strftime("%Y-%m-%dT%H:%M") for n in nolar}
    if yaz and yeni != eski:
        with open(dosya, "w", encoding="utf-8") as f:
            json.dump(yeni, f, ensure_ascii=False, indent=1)
    return yeni


def topla_pttavm(gun=14):
    """PttAVM: GET /orders/search — startDate, endDate, isActiveOrders UCU DE sart (biri eksikse
    bos govdeli 400). true = acik/gonderilmemis, false = gonderilmis/kapanmis; ikisi birlestirilir.
    03.10.2026: Gmail bildirimi eksik kalabiliyor (DT830D siparisinde mail hic gelmedi), tek
    guvenilir kaynak bu uc. Stok kodu kalemdeki urunBarkod (bizim satici stok kodumuz)."""
    from marketplaces import pttavm_client as pt
    bas = (datetime.now(timezone.utc) + timedelta(hours=3) - timedelta(days=gun)).strftime("%Y-%m-%dT00:00:00")
    son = (datetime.now(timezone.utc) + timedelta(hours=3, days=1)).strftime("%Y-%m-%dT00:00:00")
    tum = {}
    for aktif in ("true", "false"):
        r = pt.get("/orders/search", startDate=bas, endDate=son, isActiveOrders=aktif)
        if r.status_code != 200:
            raise RuntimeError("PTT /orders/search %s: %s" % (r.status_code, r.text[:120]))
        for o in r.json() or []:
            tum[o["siparisNo"]] = o
    out = []
    for no, o in tum.items():
        U = o.get("siparisUrunler") or []
        durumlar = [_kucuk(u.get("siparisDurumu")) for u in U]
        if any("odeme" in d for d in durumlar):
            continue                                   # odemesi beklenen: sonraki turda gelir
        iptal = bool(durumlar) and all("iptal" in d or "iade" in d or _iptal_mi(d) for d in durumlar)
        kl = [{"kod": u.get("urunBarkod") or u.get("variantBarkod"), "barkod": None, "adet": int(u.get("toplamIslemAdedi") or 1)}
              for u in U if not ("iptal" in _kucuk(u.get("siparisDurumu")) or "iade" in _kucuk(u.get("siparisDurumu")))]
        out.append({"no": no, "tarih": o.get("islemTarihi"), "durum": "iptal" if iptal else ",".join(sorted(set(durumlar))),
                    "kalemler": kl, "tutar": round(sum(float(u.get("kdvDahilToplamTutar") or 0) for u in U), 2),
                    "musteri": ""})
    bildirilen = [o for o in out if "gonderil" in o["durum"]]
    zaman = ptt_bildirim_zamani([o["no"] for o in bildirilen])
    for o in bildirilen:
        o["bildirildi"] = zaman[o["no"]]
    return out


TOPLAYICI = {"shopify": topla_shopify, "trendyol": topla_trendyol, "hepsiburada": topla_hepsiburada, "n11": topla_n11,
             "pazarama": topla_pazarama, "idefix": topla_idefix, "amazon": topla_amazon, "pttavm": topla_pttavm}


# ---------------- durum ----------------
def gorulen_oku():
    try:
        return json.load(open(GORULEN, encoding="utf-8"))
    except FileNotFoundError:
        return {}


def gorulen_yaz(g):
    json.dump(g, open(GORULEN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def gunluk(kayit):
    with open(GUNLUK, "a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")


def barkod_haritasi():
    """barkod -> kanal stok kodu (kod gelmeyen kalemler icin)."""
    h = {}
    # Stok kodu yanlis urunu gosteren ilanlar en yuksek oncelikli (13.09.2026)
    try:
        _d = json.load(open(os.path.join(KOK, "content", "barkod_duzeltme.json"), encoding="utf-8"))
        h.update({k: v for k, v in _d.items() if not k.startswith("_")})
    except FileNotFoundError:
        pass
    try:
        for u in json.load(open(os.path.join(KOK, "content", "n11_urunler.json"), encoding="utf-8")):
            if u.get("barkod"):
                h[str(u["barkod"])] = u.get("tyStokKodu") or u["stokKodu"]
    except FileNotFoundError:
        pass
    try:
        for u in json.load(open(os.path.join(KOK, "state", "ty_katalog_snapshot.json"), encoding="utf-8")):
            if u.get("barcode") and u.get("stockCode"):
                h.setdefault(str(u["barcode"]), u["stockCode"])
    except FileNotFoundError:
        pass
    return h


def iade_oku():
    try:
        return json.load(open(IADE, encoding="utf-8"))
    except FileNotFoundError:
        return {}


def iade_yaz(d):
    json.dump(d, open(IADE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def dusulen_kalemler(kanal, no):
    """Bu siparis icin daha once ne dusuldugunu gunlukten okur: {parca: adet}."""
    out = {}
    try:
        for l in open(GUNLUK, encoding="utf-8"):
            l = l.strip()
            if not l:
                continue
            k = json.loads(l)
            if k.get("kanal") == kanal and str(k.get("no")) == str(no) and not k.get("kuru"):
                for p, n in (k.get("dusum") or {}).items():
                    out[p] = out.get(p, 0) + n
    except FileNotFoundError:
        pass
    return out


def dusulen_kalemler_kismi(kanal, no, kismi):
    """Kismi iade: yalniz iade edilen kodlarin dusumunu, iade adedi / satilan adet oraninda geri verir."""
    out = {}
    try:
        for l in open(GUNLUK, encoding="utf-8"):
            l = l.strip()
            if not l:
                continue
            k = json.loads(l)
            if (k.get("kanal") != kanal or str(k.get("no")) != str(no) or k.get("kuru")
                    or not k.get("dusum") or k.get("kod") not in kismi):
                continue
            oran = min(1.0, kismi[k["kod"]] / float(k.get("adet") or 1))
            for p, n in k["dusum"].items():
                out[p] = out.get(p, 0) + int(round(n * oran))
    except FileNotFoundError:
        pass
    return {p: n for p, n in out.items() if n}


def yeni_siparisler(kanallar):
    """Yeni siparisleri ve IPTAL/IADE olanlari birlikte dondurur.

    13.09.2026: iptal edilen siparisler eskiden sadece ATLANIYORDU. Siparis once
    dusulup SONRA iptal edilirse stok geri gelmiyordu (TY 11593168096 / UT12D
    boyle oldu). Artik daha once dusulmus ve simdi iptal/iade gorunen siparisler
    ayrica dondurulur, stok geri eklenir.
    """
    g = gorulen_oku()
    iade = iade_oku()
    yeni, iptaller = [], []
    for k in kanallar:
        try:
            L = TOPLAYICI[k]()
        except Exception as e:
            print("  %s toplama hatasi: %s" % (k, str(e)[:160]))
            continue
        gk = g.setdefault(k, {})
        ik = iade.setdefault(k, {})
        n_yeni = n_ipt = 0
        for o in L:
            iptal_mi = _iptal_mi(o.get("durum"))
            if iptal_mi:
                if o["no"] in gk and o["no"] not in ik:
                    o["kanal"] = k
                    iptaller.append(o)
                    n_ipt += 1
                continue
            # Eski kayitlar paket id'siyle tutulmus olabilir: ikisinden biri goruldu ise atla.
            if o["no"] in gk or (o.get("paket") and o["paket"] in gk):
                continue
            o["kanal"] = k
            yeni.append(o)
            n_yeni += 1
        if k == "trendyol":
            # 28.10.2026: teslimattan sonra gelen iadeler siparis listesinde (son 14 gun)
            # gorunmuyordu; 3 kabul edilmis iade stoga hic donmemisti. Talep (claims)
            # kayitlarindan "Accepted" olanlar da iade sayilir, yalniz iade edilen adet kadar.
            try:
                for t in ty_iade_talepleri():
                    if t["no"] in gk and t["no"] not in ik:
                        t["kanal"] = k
                        iptaller.append(t)
                        n_ipt += 1
            except Exception as e:
                print("  trendyol iade talepleri okunamadi: %s" % str(e)[:160])
        print("  %-12s %3d siparis, %d yeni, %d iptal/iade" % (k, len(L), n_yeni, n_ipt))
    return yeni, g, iptaller, iade


def ty_iade_talepleri(gun=45):
    """Trendyol iade talepleri: kabul edilmis (Accepted) kalemler -> [{no, durum, kismi:{kod: adet}}]."""
    import requests
    import trendyol_client as tc
    from stok.recete import Recete
    R = Recete()
    son = int(time.time() * 1000)
    out = {}
    for p in range(20):
        r = requests.get("%s/order/sellers/%s/claims" % (tc.BASE_URL, tc.SUPPLIER_ID), headers=tc._auth_header(),
                         params={"startDate": son - gun * 86400000, "endDate": son, "page": p, "size": 50}, timeout=60)
        r.raise_for_status()
        C = r.json().get("content") or []
        for c in C:
            no = str(c.get("orderNumber"))
            for ci in c.get("items") or []:
                ol = ci.get("orderLine") or {}
                n = sum(1 for it in ci.get("claimItems") or []
                        if (it.get("claimItemStatus") or {}).get("name") == "Accepted")
                if not n:
                    continue
                kod = BARKOD_ALIAS.get(str(ol.get("barcode"))) or ol.get("merchantSku")
                kod = R.kanonik(KANAL_KOD.get("trendyol", {}).get(kod, kod))
                t = out.setdefault(no, {"no": no, "durum": "iade talebi (Accepted)", "kismi": {}})
                t["kismi"][kod] = t["kismi"].get(kod, 0) + n
        if len(C) < 50:
            break
    return list(out.values())


def _zaman(t):
    """Tarih alanini datetime'a cevirir (ms epoch / ISO / 'YYYY-MM-DD HH:MM'); TR yerel saat.

    25.09.2026 DUZELTME: ms epoch (Trendyol orderDate) UTC bir andir; fromtimestamp()
    calistigi makinenin SISTEM saat dilimini kullanir. Yerelde (TR) dogru sonuc
    verdigi icin fark edilmiyordu ama GitHub Actions runner'i UTC oldugundan
    uretimde Trendyol siparis saatleri hep 3 saat geri hesaplaniyordu (gece
    00:00-02:59 TR sipariri bir onceki takvim gunune duserdi). Artik sistem saat
    diliminden bagimsiz, sabit UTC+3 (Turkiye DST uygulamiyor) ile hesaplaniyor.
    """
    if isinstance(t, (int, float)):
        return datetime.utcfromtimestamp(t / 1000) + timedelta(hours=3)
    s = str(t or "")[:16].replace("T", " ")
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M")
    except ValueError:
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            return None


def liste(kanallar, dosya, sadece_bugun=False):
    """Stoktan bagimsiz siparis listesi: tum kanallar, son 14 gun (veya sadece bugun), Excel."""
    import openpyxl
    from openpyxl.styles import Font
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Siparisler"
    ws.append(["Kanal", "Siparis no", "Tarih", "Durum", "Musteri", "Tutar", "Kargo son", "Urunler"])
    for c in ws[1]: c.font = Font(bold=True)
    say = {}
    for k in kanallar:
        try:
            L = TOPLAYICI[k]()
        except Exception as e:
            print("  %s hata: %s" % (k, str(e)[:120])); continue
        if sadece_bugun:
            # Kesit: dun 14:00 < siparis <= bugun 14:00 (kullanici 07.09). 14:00'ten sonra calisirsa
            # bugun 14:00 -> yarin 14:00 degil, yine "son 14:00"e kadar olan pencere alinir.
            simdi = datetime.now()
            son = simdi.replace(hour=14, minute=0, second=0, microsecond=0)
            if simdi < son:
                son -= timedelta(days=1)
            bas = son - timedelta(days=1)
            L = [o for o in L if (_zaman(o.get("tarih")) or bas) > bas and (_zaman(o.get("tarih")) or son) <= son]
            print("kesit: %s -> %s" % (bas.strftime("%d.%m %H:%M"), son.strftime("%d.%m %H:%M")))
        say[k] = len(L)
        for o in L:
            t = o.get("tarih")
            if isinstance(t, (int, float)):
                t = datetime.fromtimestamp(t / 1000).strftime("%Y-%m-%d %H:%M")
            ks = o.get("kargo_son")
            if isinstance(ks, (int, float)):
                ks = datetime.fromtimestamp(ks / 1000).strftime("%Y-%m-%d")
            urun = ", ".join("%s x%d" % (kl.get("kod") or kl.get("barkod"), kl["adet"]) for kl in o["kalemler"])
            ws.append([k, o["no"], str(t or "")[:16], o.get("durum"), o.get("musteri", ""), o.get("tutar"), str(ks or "")[:10], urun])
    ws.freeze_panes = "A2"
    for col, w in zip("ABCDEFGH", [12, 18, 17, 14, 22, 10, 12, 70]):
        ws.column_dimensions[col].width = w
    wb.save(dosya)
    print("kanal basina siparis:", say, "->", dosya)
    for r in ws.iter_rows(min_row=2, values_only=True):
        print("  %-11s %-14s %-16s %-10s %8s  %s" % (r[0], str(r[1])[:14], r[2], str(r[3])[:10], r[5] if r[5] is not None else "", r[7][:60]))
    return say


def _dagit_sonrasi(merkez, R, kanallar_ad=None):
    """Stok degistikten sonra kanallara yeniden dagit (iade yolunda da gerekli)."""
    if os.environ.get("STOK_DAGIT") != "1":
        print("(STOK_DAGIT=1 degil: kanallara yazilmadi)")
        return
    parca = merkez.parca_stoklari()
    hedef = merkez.hedef_stoklar(R, parca)
    # 20.12.2026: pttavm eklendi (stok kodu ile calisiyor, bkz. kanallar.stok_bas_pttavm).
    kn = os.environ.get("STOK_KANALLAR", "trendyol,hepsiburada,n11,pazarama,idefix,amazon,pttavm").split(",")
    print(merkez.dagit(hedef, kn, kuru=False, recete=R, parca=parca))


def main():
    a = sys.argv[1:]
    if "--liste" in a:
        kanallar = [a[a.index("--kanal") + 1]] if "--kanal" in a else list(TOPLAYICI)
        bugun = "--bugun" in a
        varsayilan = "SIPARIS-BUGUN.xlsx" if bugun else "SIPARISLER.xlsx"
        dosya = a[a.index("--liste") + 1] if len(a) > a.index("--liste") + 1 and a[a.index("--liste") + 1].endswith(".xlsx") else os.path.join(os.path.expanduser("~"), "Desktop", varsayilan)
        liste(kanallar, dosya, sadece_bugun=bugun); return
    kuru = "--uygula" not in a
    kanallar = [a[a.index("--kanal") + 1]] if "--kanal" in a else list(TOPLAYICI)
    from stok.recete import Recete
    from stok import merkez
    R = Recete()
    bh = barkod_haritasi()

    if "--tohum" in a:
        g = gorulen_oku()
        for k in kanallar:
            try:
                for o in TOPLAYICI[k]():
                    g.setdefault(k, {})[o["no"]] = str(o.get("tarih"))
            except Exception as e:
                print("  %s: %s" % (k, str(e)[:120]))
        gorulen_yaz(g)
        print("tohumlandi:", {k: len(v) for k, v in g.items()})
        return

    print("siparisler toplaniyor (%s)..." % ("KURU" if kuru else "UYGULA"))
    yeni, g, iptaller, iade = yeni_siparisler(kanallar)

    # --- IPTAL/IADE: daha once dusulmus siparis iptal olduysa stogu GERI ver ---
    geri = {}
    iade_degisti = False
    for o in iptaller:
        d = (dusulen_kalemler_kismi(o["kanal"], o["no"], o["kismi"]) if o.get("kismi")
             else dusulen_kalemler(o["kanal"], o["no"]))
        if not d:
            print("  ~ %s %s iptal ama dusum kaydi yok, atlandi" % (o["kanal"], o["no"]))
            iade.setdefault(o["kanal"], {})[o["no"]] = "dusum yok"
            iade_degisti = True
            continue
        for pk, n in d.items():
            geri[pk] = geri.get(pk, 0) + n
        print("  IADE %-12s %-14s (%s) -> %s" % (o["kanal"], o["no"], o.get("durum"),
                                                ", ".join("%s+%d" % (a, b) for a, b in d.items())))
        iade.setdefault(o["kanal"], {})[o["no"]] = datetime.now().isoformat(timespec="minutes")
        iade_degisti = True
        gunluk({"an": datetime.now().isoformat(timespec="minutes"), "kanal": o["kanal"], "no": o["no"],
                "iade": d, "durum": o.get("durum"), "kuru": kuru})
    if geri and not kuru:
        try:
            from stok import shopify_admin
            print("Shopify iade:", shopify_admin.stok_yaz(
                {k: (shopify_admin.stoklari_oku().get(k, 0) + v) for k, v in geri.items()}, sebep="restock"))
        except Exception as e:
            print("! iade yazilamadi:", str(e)[:140])
    elif geri:
        print("(kuru: %d parca geri verilmedi)" % len(geri))
    if iade_degisti and not kuru:
        iade_yaz(iade)

    if not yeni:
        print("yeni siparis yok")
        # 25.09.2026 DUZELTME: yeni siparis yoksa dagitim hic calismiyordu; elle
        # Shopify duzeltmesi yapip (--tohum disinda) bu scripti calistirmak
        # kanallara HICBIR SEY yazmiyordu (2WD sasi 14e duzeltildi ama HB/TY 20
        # gostermeye devam etti, cunku bu script "yeni yok" deyip dagit'i hic
        # cagirmadi). STOK_ZORLA_DAGIT=1 ile, yeni siparis olmasa da zorla dagit.
        if not kuru and (geri or os.environ.get("STOK_ZORLA_DAGIT") == "1"):
            _dagit_sonrasi(merkez, R, kanallar)
        return

    parca = merkez.parca_stoklari()
    toplam_dusum, etkilenen = {}, set()
    for o in yeni:
        for kl in o["kalemler"]:
            # Barkod alias once: TY bazi urunlere yanlis stockCode veriyor (orn. Mini Duy 2920000600056 -> "AEDUYAMP-1")
            kod = BARKOD_ALIAS.get(str(kl.get("barkod"))) or kl["kod"] or bh.get(str(kl["barkod"]))
            kod = KANAL_KOD.get(o["kanal"], {}).get(kod, kod)
            if not kod:
                print("  ! %s %s: kod cozulemedi %s" % (o["kanal"], o["no"], kl))
                continue
            sh = R.kanonik(kod)
            if sh not in parca and sh not in R.setler:
                print("  ! %s %s: '%s' Shopify'da/recetede yok (alias ekle: content/shopify_sku.json)" % (o["kanal"], o["no"], kod))
                gunluk({"an": datetime.now().isoformat(timespec="minutes"), "kanal": o["kanal"], "no": o["no"],
                        "kod": kod, "adet": kl["adet"], "hata": "bilinmeyen kod", "kuru": kuru})
                continue
            if o["kanal"] == "shopify" and sh not in R.setler:
                # Web'de satilan tekil parcanin stogunu Shopify zaten dusuyor; cift dusum yapma.
                print("  %-12s %-14s %-14s x%d -> Shopify kendi dustu (parca)" % (o["kanal"], o["no"], sh, kl["adet"]))
                continue
            ihtiyac, etk = R.satis_dus(sh, kl["adet"], parca)
            for p, n in ihtiyac.items():
                toplam_dusum[p] = toplam_dusum.get(p, 0) + n
            etkilenen.update(etk)
            print("  %-12s %-14s %-14s x%d -> %s" % (o["kanal"], o["no"], sh, kl["adet"],
                                                   ", ".join("%s-%d" % (p, n) for p, n in ihtiyac.items())))
            gunluk({"an": datetime.now().isoformat(timespec="minutes"), "kanal": o["kanal"], "no": o["no"],
                    "kod": sh, "adet": kl["adet"], "dusum": ihtiyac, "kuru": kuru})
        g.setdefault(o["kanal"], {})[o["no"]] = str(o.get("tarih"))

    print("\nparca dusumu:", toplam_dusum)
    print("etkilenen set:", sorted(etkilenen))
    hedef = merkez.hedef_stoklar(R, parca)
    kritik = {k: parca.get(k) for k in toplam_dusum if (parca.get(k) or 0) <= merkez.KRITIK_ESIK}
    try:
        from stok import bildirim
        bildirim.siparis_bildir(yeni, toplam_dusum, kritik, kuru=kuru)
    except Exception as e:
        print("bildirim hatasi:", str(e)[:120])
    if kuru:
        print("(kuru: Shopify'a ve kanallara yazilmadi, gorulen listesi guncellenmedi)")
        return
    try:
        from stok import shopify_admin
        print("Shopify dusum:", shopify_admin.stok_dus(toplam_dusum, sebep="shrinkage"))
    except Exception as e:
        print("Shopify yazilamadi:", str(e)[:160])
    # GUVENLIK: kanallara stok dagitimi ancak parca sayimi Shopify'a girildikten sonra (STOK_DAGIT=1).
    # Aksi halde sayilmamis (0 gorunen) parcalar tum setleri kanallarda 0'a cekerdi.
    if os.environ.get("STOK_DAGIT") == "1":
        # 13.09.2026: amazon eklendi (adaptoru yeni yazildi, calisiyor).
        # 20.12.2026: pttavm eklendi (stok kodu ile calisiyor, bkz. kanallar.stok_bas_pttavm).
        kanallar = os.environ.get(
            "STOK_KANALLAR", "trendyol,hepsiburada,n11,pazarama,idefix,amazon,pttavm").split(",")
        print(merkez.dagit(hedef, kanallar, kuru=False, recete=R, parca=parca))
    else:
        print("(STOK_DAGIT=1 degil: kanallara stok yazilmadi, yalniz Shopify dusumu yapildi)")
    gorulen_yaz(g)


if __name__ == "__main__":
    main()
