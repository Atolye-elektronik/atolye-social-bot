# -*- coding: utf-8 -*-
"""Telegram bildirimleri: 14:00 TR'de kargoya verilmeyen siparisler, 23:55
TR'de gunun toplam cirosu. 27.09.2026'dan beri Telegram'a giden TEK mesajlar bunlar
(siparis basina bildirim ve haftalik karne kapatildi).

25.09.2026 YENIDEN YAZILDI (kullanici talebi): eski 09:00/18:00 "hepsi bir
arada" ozeti (satis+kargo+kritik stok) kaldirildi; artik yalnizca bu iki rapor
var, baska bir sey eklenmiyor. Ayrica saat hatasi duzeltildi: GitHub Actions
runner'i UTC calisiyor, datetime.now() kullanilinca mesajdaki saat gercek TR
saatinden 3 saat geri gorunuyordu. Artik stok.bildirim.simdi_tr() (sabit
UTC+3 - Turkiye DST uygulamiyor) kullaniliyor.

    python tools/telegram_ozet.py --kargo    # 14:00 TR: kargoya verilmemis siparisler
    python tools/telegram_ozet.py --ciro     # 23:55 TR: gunun toplam cirosu
    python tools/telegram_ozet.py --kargo --kuru   # ekrana basar, Telegram'a GONDERMEZ
"""
import io
import os
import sys
from datetime import datetime, timedelta

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [KOK, os.path.join(KOK, "src"), os.path.join(KOK, "src", "marketplaces")]

for _p in (os.path.join(KOK, ".env"),):          # yerelde calistirinca anahtarlari yukle
    if os.path.exists(_p):
        for _l in io.open(_p, encoding="utf-8"):
            _l = _l.strip()
            if _l and not _l.startswith("#") and "=" in _l:
                _k, _v = _l.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

from stok import bildirim, siparis  # noqa: E402

# Bu kelimeler durumda geciyorsa is bitmis demektir; gerisi "kargoya verilmedi".
KAPALI = ("ship", "deliver", "teslim", "fulfil", "cancel", "iptal", "iade", "return", "unsupplied", "refund",
          "tamamlan", "gonderil", "kargoya_ver")  # son ucu PttAVM siparisDurumu
ACIK_ZORLA = ("unfulfilled", "unshipped", "unpacked", "partially_fulfilled", "partially fulfilled",
              "shipment_picking", "picking", "hazirlan", "hazırlan")  # Idefix "shipment_picking" icinde "ship" geciyor
DURUM_AD = {"picking": "etiket basildi, kargo almadi", "created": "yeni, hazirlanmadi",
            "invoiced": "faturalandi, kargo almadi", "unfulfilled": "kargolanmadi",
            "partially_fulfilled": "kismen kargolandi", "get_packages": "paketlendi, kargo almadi",
            "get_new_order_items": "yeni, hazirlanmadi", "get_unpacked_packages": "paketlenmedi",
            "open": "yeni, hazirlanmadi", "processing": "hazirlaniyor", "readytoship": "kargoya hazir",
            "shipment_picking": "hazirlaniyor, kargo almadi",
            "shipment_ready": "kargoya hazir, kargo almadi", "shipment_created": "yeni, hazirlanmadi",
            "shipment_invoiced": "faturalandi, kargo almadi",
            "kargo_yapilmasi_bekleniyor": "hazirlaniyor, kargo almadi"}
KANAL_AD = {"shopify": "Site", "trendyol": "Trendyol", "hepsiburada": "Hepsiburada", "n11": "N11",
            "pazarama": "Pazarama", "idefix": "Idefix", "amazon": "Amazon", "pttavm": "PttAVM"}


IDX_KAPALI = ("shipped", "cargo", "transit", "deliver", "cancel", "return", "refund")


def acik_mi(o):
    d = siparis._kucuk(o.get("durum"))
    # "unfulfilled" icinde "fulfil" gectigi icin once bunlara bakiyoruz (aksi halde
    # Shopify'in kargolanmamis siparisi "kapali" sayiliyordu).
    if any(a in d for a in ACIK_ZORLA):
        return True
    # 29.11.2026: Idefix durumlari "shipment_*" (shipment_ready, shipment_created ...): "ship" kelimesi
    # gectigi icin hepsi kapali sayiliyordu (kargoya hazir siparis rapora girmedi). Yalniz gercekten
    # kargolanan/teslim/iptal/iade olanlar kapali.
    if d.startswith("shipment_"):
        return not any(k in d for k in IDX_KAPALI)
    return not any(k in d for k in KAPALI)


def ptt_bildirildi_mi(o, bugun):
    """29.12.2026 kullanici istegi: "Kargoya bildir" denen PttAVM siparisi listeden hemen dusmesin,
    ertesi gun sonuna kadar "PTT'ye verildi mi?" diye kalsin. bugun: TR tarihi (date)."""
    b = str(o.get("bildirildi") or "")[:10]
    return bool(b) and (bugun - datetime.strptime(b, "%Y-%m-%d").date()).days <= 1


def kalem_metni(o):
    kl = o.get("kalemler") or []
    s = ", ".join("%s x%s" % (k.get("kod") or k.get("barkod") or "?", k.get("adet") or 1) for k in kl)
    return s or str(o.get("durum") or "")


def siparisleri_topla():
    """{kanal: [siparis]} + okunamayan kanallar."""
    out, hata = {}, []
    for k, fn in siparis.TOPLAYICI.items():
        try:
            out[k] = fn() or []
        except Exception as e:
            hata.append("%s: %s" % (KANAL_AD.get(k, k), str(e)[:50]))
    return out, hata


def gunun_satisi(hepsi, gun_str):
    """gun_str: 'YYYY-MM-DD' (TR takvim gunu). Adet, toplam TL, kanal kirilimi (iptaller haric)."""
    adet, tutar, kanal = 0, 0.0, {}
    for k, L in hepsi.items():
        for o in L:
            t = siparis._zaman(o.get("tarih"))
            if not t or t.strftime("%Y-%m-%d") != gun_str:
                continue
            if siparis._iptal_mi(o.get("durum")):
                continue
            adet += 1
            kanal[k] = kanal.get(k, 0) + 1
            try:
                tutar += float(o.get("tutar") or 0)
            except (TypeError, ValueError):
                pass
    return adet, tutar, kanal


FEN_AD = {"AEDCM3V-1": "DC motor", "AEPRV-1": "pervane", "AEDUY-1": "duy"}


def fen_gecis_uyarisi():
    """01.11.2026 kullanici istegi: eski tip fen parcalari (yassi motor, kirmizi
    pervane, renkli duy) bitince haber ver. Toplam stok esigin (200 = yeni tip
    alim) altina inince eski parca bitti demektir; o gun gorsel+metin gecisi
    yapilir (content/fen_yeni_gecis.json). Gecis yapilinca dosyaya
    "gecildi": true yazilir ve uyari susar."""
    import json
    try:
        plan = json.load(open(os.path.join(KOK, "content", "fen_yeni_gecis.json"), encoding="utf-8"))
        if plan.get("gecildi"):
            return ""
        from stok import shopify_admin
        stok = shopify_admin.stoklari_oku()
    except Exception as e:  # noqa: BLE001
        return "❗ Fen parça kontrolü okunamadı: %s" % str(e)[:60]
    biten = ["%s %d" % (FEN_AD.get(k, k), stok.get(k, 0))
             for k, esik in plan.get("esik", {}).items() if stok.get(k, esik + 1) <= esik]
    if not biten:
        return ""
    return ("🔁 <b>Fen setlerinde eski parça bitti</b> (%s). Görsel ve metinleri yeni parçalara "
            "geçirme zamanı." % ", ".join(biten))


def metin_kargo():
    """14:00 TR: su an kargoya verilmemis TUM siparisler (kanal kirilimi + liste)."""
    an = bildirim.simdi_tr()
    hepsi, hata = siparisleri_topla()
    sat = ["🚚 <b>Kargoya verilmemiş siparişler</b> — %s" % an.strftime("%d.%m %H:%M"), ""]

    acik = {k: [o for o in L if acik_mi(o) or ptt_bildirildi_mi(o, an.date())] for k, L in hepsi.items()}
    toplam = sum(len(v) for v in acik.values())
    sat.append("<b>Toplam: %d sipariş</b>" % toplam)
    for k, liste in acik.items():
        if not liste:
            continue
        sat.append("\n<b>%s (%d)</b>" % (KANAL_AD.get(k, k), len(liste)))
        for o in sorted(liste, key=lambda x: str(x.get("tarih")))[:20]:
            t = siparis._zaman(o.get("tarih"))
            d = siparis._kucuk(o.get("durum"))
            aciklama = DURUM_AD.get(d, o.get("durum") or "")
            if not acik_mi(o):
                aciklama = "bildirildi, PTT'ye verildi mi?"
            sat.append("• %s %s — %s <i>(%s)</i>" % (t.strftime("%d.%m") if t else "", o.get("no"),
                                                     kalem_metni(o)[:70], aciklama))
        if len(liste) > 20:
            sat.append("• ... +%d sipariş daha" % (len(liste) - 20))

    # 03.10.2026: PttAVM artik siparis.TOPLAYICI'da (API /orders/search); Gmail tabanli pttavm_acik() eksik kaliyordu.

    if hata:
        sat += ["", "❗ Okunamadı: " + " | ".join(hata)]
    return "\n".join(sat)


def metin_ciro(gun=None):
    """23:55 TR: gunun tum siparisleri, toplam ciro olarak.

    14.10.2026: GitHub zamanlayicisi bu isi saatlerce geciktiriyor (02:16 UTC = 05:16 TR'de
    kostu). Eski 5 dakikalik pay yuzunden gece yarisindan sonra kosan is YENI gunu raporluyordu;
    biten gunun siparisleri Telegram'a hic gitmiyordu. Artik ogleden once kosarsa onceki gun
    raporlanir; --gun YYYY-MM-DD ile istenen gun elle gonderilebilir."""
    if gun is None:
        an = bildirim.simdi_tr()
        gun = an.date() if an.hour >= 12 else (an - timedelta(days=1)).date()
    hepsi, hata = siparisleri_topla()
    adet, tutar, kanal = gunun_satisi(hepsi, gun.strftime("%Y-%m-%d"))
    sat = ["💰 <b>Günün cirosu</b> — %s" % gun.strftime("%d.%m.%Y"), "",
           "<b>%d sipariş · %.0f TL</b>" % (adet, tutar)]
    if kanal:
        sat.append(", ".join("%s %d" % (KANAL_AD.get(k, k), n) for k, n in sorted(kanal.items(), key=lambda x: -x[1])))
    if hata:
        sat += ["", "❗ Okunamadı: " + " | ".join(hata)]
    return "\n".join(sat)


def main():
    a = sys.argv[1:]
    if "--ciro" in a:
        gun = None
        if "--gun" in a and len(a) > a.index("--gun") + 1 and a[a.index("--gun") + 1]:
            gun = datetime.strptime(a[a.index("--gun") + 1], "%Y-%m-%d").date()
        metin = metin_ciro(gun)
    else:
        metin = metin_kargo()  # varsayilan / --kargo
    try:
        print(metin)
    except UnicodeEncodeError:
        print(metin.encode("ascii", "replace").decode())
    if "--kuru" not in a:
        print(bildirim.telegram(metin))


if __name__ == "__main__":
    main()
