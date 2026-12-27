"""22.12.2026 — EKAP dogrudan temin takibi: okul/kurum alimlarindan bize uygun YENI ilanlari Telegram'a atar.

Kaynak: ekap.kik.gov.tr herkese acik DT arama JSON'u (yalniz pilot idareler; okul alimlarinin cogu buraya dusmez).
Sunucu eski TLS istiyor (SECLEVEL=0 + legacy renegotiation) ve tek istek 10-60 sn surebiliyor -> sirali, zaman asimli.
Yalniz son teklif tarihi gecmemis + daha once bildirilmemis + is adi bize uyan ilanlar gider. Bos sonucta mesaj YOK.
Sonuclar ilan tarihine gore yeniden eskiye gelir; sayfada acik ilan kalmayinca sonraki sayfaya gecilmez.
Durum: state/ekap_gorulen.json (DT no -> ilk gorulme).
Kullanim: python tools/ekap_takip.py [--kuru] [--hepsi] [--kelime arduino]  (--hepsi: daha once gonderilmis acik ilanlari da yeniden gonderir)
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request

URL = "https://ekap.kik.gov.tr/EKAP/Ortak/YeniIhaleAramaData.ashx"
DURUM = "state/ekap_gorulen.json"
# 23.12 kullanici: "icerigi bizim sattigimiz / fiyat alip satabilecegimiz malzemeler olsun".
# Detay sayfasi (kalem listesi) EKAP'ta dogrulama sorusu arkasinda -> otomatik okunmaz. Arama ucu ilan
# ACIKLAMASINDA da aradigi icin kelimeler bizim urun adlarimiz; bir ilanda kac farkli urunumuz geciyorsa o kadar ust sirada.
KELIMELER = [
    "arduino", "raspberry", "esp32", "mikrodenetleyici", "breadboard", "jumper", "multimetre", "havya",
    "lehim istasyonu", "servo motor", "step motor", "robotik", "robot kiti", "robot araba", "kodlama seti",
    "deney seti", "sensör seti", "ultrasonik", "röle modülü", "deneyap kart", "temrinlik", "elektronik devre",
    "proje kiti", "eğitim seti",
]
# eslesme agirligi: dogrudan sattigimiz urunler 2, genis kategori 1
AGIRLIK = {"temrinlik": 1, "elektronik devre": 1, "eğitim seti": 1, "proje kiti": 1}
# is adinda bunlardan biri gecmeli (bize uyan)
UYGUN = re.compile(
    r"ARDU|ROBOT|DENEY SET|E[ĞG][İI]T[İI]M SET|KODLAMA|TEMR[İI]N|ELEKTR[İI]K.?ELEKTRON[İI]K|"
    r"ELEKTRON[İI]K MALZEME|ELEKTRON[İI]K DEVRE|DEVRE ELEMAN|LEH[İI]M|(?<![A-ZÇĞİIÖŞÜa-zçğıiöşü])STEM(?![A-ZÇĞİIÖŞÜa-zçğıiöşü])|TASARIM BECER|"
    r"M[İI]KRODENETLEY|3D YAZICI|3 ?BOYUTLU YAZICI|SENS[ÖO]R SET|B[İI]L[İI]M FUAR|TEKNOFEST|DENEYAP|"
    r"RASPBERRY|ESP32|MULT[İI]METRE|HAVYA|BREADBOARD", re.I)
# bize uymayan gurultu
DISLA = re.compile(
    r"ROBOT COUPE|MUTFAK|BLENDER|ROBOT T[İI]P[İI]|AMEL[İI]YAT|ENDOSKOP|CERRAH|T[İI]BB[İI]|MED[İI]KAL|"
    r"G[ÜU]VENL[İI]K S[İI]STEM|KAMERA S[İI]STEM|KL[İI]MA|ASANS[ÖO]R|ARA[ÇC]|OTOMOB[İI]L|ABS SENS|"
    r"YAKIT|DOĞALGAZ|DOGALGAZ|HAST|YANGIN|UPS|PANO|TRAFO|KARTLI GE[ÇC][İI]Ş|KAPI KONTROL|AMF[İI]|ANONS|SES S[İI]STEM|LED EKRAN|AYDINLATMA|ARMAT[ÜU]R|KABLO ALIMI|ENERJ[İI] NAK[İI]L|DOK[ÜU]MAN", re.I)
EGITIM = re.compile(
    r"OKUL|L[İI]SES[İI]|MESLEK|M[İI]LL[İI] E[ĞG][İI]T[İI]M|HALK E[ĞG][İI]T[İI]M|B[İI]L[İI]M VE SANAT|"
    r"[ÜU]N[İI]VERS[İI]TE|FAK[ÜU]LTE|Y[ÜU]KSEKOKUL|MESEM|DENEYAP|GEN[ÇC]L[İI]K", re.I)
IL = ("Adana Adıyaman Afyonkarahisar Ağrı Amasya Ankara Antalya Artvin Aydın Balıkesir Bilecik Bingöl Bitlis "
      "Bolu Burdur Bursa Çanakkale Çankırı Çorum Denizli Diyarbakır Edirne Elazığ Erzincan Erzurum Eskişehir "
      "Gaziantep Giresun Gümüşhane Hakkari Hatay Isparta Mersin İstanbul İzmir Kars Kastamonu Kayseri Kırklareli "
      "Kırşehir Kocaeli Konya Kütahya Malatya Manisa Kahramanmaraş Mardin Muğla Muş Nevşehir Niğde Ordu Rize "
      "Sakarya Samsun Siirt Sinop Sivas Tekirdağ Tokat Trabzon Tunceli Şanlıurfa Uşak Van Yozgat Zonguldak Aksaray "
      "Bayburt Karaman Kırıkkale Batman Şırnak Bartın Ardahan Iğdır Yalova Karabük Kilis Osmaniye Düzce").split()


def _ctx():
    c = ssl.create_default_context()
    c.set_ciphers("DEFAULT:@SECLEVEL=0")
    c.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
    return c


def ara(kelime: str, sayfa: int = 1, deneme: int = 2) -> list[dict]:
    q = dict(ES="", ihaleidListesi="", arananIfade=kelime, dtAciklama=1, dtAdi=1, dtBilgiSecim=1,
             metot="dtAra", okasListesi="", orderBy=10, pageIndex=sayfa)
    rq = urllib.request.Request(URL + "?" + urllib.parse.urlencode(q), headers={
        "User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://ekap.kik.gov.tr/EKAP/YeniIhaleArama.aspx"})
    for i in range(deneme):
        try:
            b = urllib.request.urlopen(rq, context=_ctx(), timeout=120).read().decode("utf-8", "replace")
            return json.loads(b).get("yeniDogrudanTeminAramaResultList") or []
        except Exception as e:  # yavas/kararsiz sunucu
            print(f"  ! {kelime} s{sayfa} deneme {i + 1}: {repr(e)[:120]}")
            time.sleep(10)
    return []


def tarih(s: str):
    m = re.search(r"(\d\d)\.(\d\d)\.(\d{4})(?:\s+(\d\d):(\d\d))?", s or "")
    if not m:
        return None
    return dt.datetime(int(m[3]), int(m[2]), int(m[1]), int(m[4] or 23), int(m[5] or 59))


def il_adi(kod) -> str:
    try:
        return IL[int(kod) - 1]
    except Exception:
        return "?"


def telegram(metin: str) -> str:
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not tok or not cid:
        return "telegram: token/chat yok"
    import requests
    r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      json={"chat_id": cid, "text": metin[:4000], "parse_mode": "HTML",
                            "disable_web_page_preview": True}, timeout=30)
    return f"telegram: {r.status_code}"


def main() -> None:
    kuru = "--kuru" in sys.argv
    kelimeler = KELIMELER
    if "--kelime" in sys.argv:
        kelimeler = [sys.argv[sys.argv.index("--kelime") + 1]]
    simdi = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=3)
    gorulen = json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) else {}
    bulunan: dict[str, dict] = {}
    for k in kelimeler:
        for s in (1, 2):
            L = ara(k, s)
            yeni_sayfa = 0
            for r in L:
                son = tarih(r.get("E7"))
                if son and son >= simdi:
                    yeni_sayfa += 1
                    if not DISLA.search(r.get("E2", "") + " " + r.get("E3", "")):
                        bulunan.setdefault(r["E1"], {**r, "kw": []})["kw"].append(k)
            print(f"{k} s{s}: {len(L)} kayit, {yeni_sayfa} acik")
            if len(L) < 100 or yeni_sayfa == 0:
                break
            time.sleep(3)
        time.sleep(3)
    for r in bulunan.values():
        r["kw"] = sorted(set(r["kw"]))
        dogrudan = any(k not in AGIRLIK for k in r["kw"])
        ee_baslik = bool(re.search(r"ELEKTR|ARDU|ROBOT|KODLAMA|DENEY|DEVRE|SENS[ÖO]R", r.get("E2", ""), re.I))
        r["puan"] = sum(AGIRLIK.get(k, 2) for k in r["kw"]) if (dogrudan or ee_baslik) else 0
    # yalniz genis kategoriyle (temrinlik/egitim seti) eslesip basligi elektronikle ilgisiz olanlar elenir
    yeni = [r for d, r in bulunan.items() if "--hepsi" in sys.argv or (d not in gorulen and r["puan"] >= 1)]
    # once egitim kurumlari, sonra Antalya, sonra son tarihe gore
    yeni.sort(key=lambda r: (-r["puan"], 0 if EGITIM.search(r["E3"]) else 1,
                             0 if str(r.get("E12")) == "7" else 1, tarih(r["E7"]) or simdi))
    print(f"acik uygun {len(bulunan)}, yeni {len(yeni)}")
    if yeni:
        satir = [f"🏫 <b>EKAP: {len(yeni)} yeni uygun doğrudan temin</b>"]
        for r in yeni[:15]:
            satir.append(
                f"\n<b>{html.escape(r['E2'][:110])}</b>\n{html.escape(r['E3'][:110])} ({il_adi(r.get('E12'))})\n"
                f"İçerikte: {', '.join(r['kw'])}\nSon teklif: {r['E7']} · {r['E1']}")
        if len(yeni) > 15:
            satir.append(f"\n… +{len(yeni) - 15} ilan daha")
        satir.append("\nKalem listesi: EKAP'ta DT no ile ara (ekap.kik.gov.tr/EKAP/YeniIhaleArama.aspx), doğrulama sorusunu cevapla, "
                     "kalem tablosunu kopyala → buraya <code>/kalem DT no</code> yazıp altına yapıştır. "
                     "Bizde/Motorobit/teklif/teslim değerlendirmesi ~10 dk içinde cevap gelir.")
        msg = "\n".join(satir)
        print(msg)
        if not kuru:
            print(telegram(msg))
    for r in yeni:
        gorulen[r["E1"]] = simdi.strftime("%Y-%m-%d %H:%M")
    # 120 gunden eskileri at
    sinir = (simdi - dt.timedelta(days=120)).strftime("%Y-%m-%d")
    gorulen = {d: t for d, t in gorulen.items() if t >= sinir}
    if not kuru:
        os.makedirs("state", exist_ok=True)
        json.dump(gorulen, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
