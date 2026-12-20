"""YouTube Data API v3 ile video yukleme (Shorts dahil).

Dikey ve 3 dakikadan kisa videolar YouTube tarafindan otomatik olarak
Shorts sayilir; ayri bir ayar gerekmiyor.

Gerekli GitHub Secrets:
  YOUTUBE_CLIENT_ID
  YOUTUBE_CLIENT_SECRET
  YOUTUBE_REFRESH_TOKEN   (tools/youtube_auth.py ile bir kerelik uretilir)

Istege bagli post alanlari (post dosyasinin front matter kismi):
  youtube_privacy: public | unlisted | private   (varsayilan: public)
  youtube_title:   ozel baslik (varsayilan: metnin ilk satiri)
"""

from __future__ import annotations

import json
import os
import re

import requests

from . import config

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"

CLIENT_ID = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
CLIENT_SECRET = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
REFRESH_TOKEN = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()

DEFAULT_PRIVACY = os.environ.get("YOUTUBE_PRIVACY", "public").strip() or "public"


class YouTubeError(RuntimeError):
    pass


def get_access_token() -> str:
    if not (CLIENT_ID and CLIENT_SECRET and REFRESH_TOKEN):
        raise YouTubeError(
            "YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN tanimli degil."
        )
    r = requests.post(
        TOKEN_URL,
        data={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "refresh_token": REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
        timeout=60,
    )
    payload = r.json()
    if "access_token" not in payload:
        raise YouTubeError(f"Access token alinamadi: {payload}")
    return payload["access_token"]


def _split_caption(caption: str) -> tuple[str, str, list[str]]:
    """Metni baslik, aciklama ve etiketlere ayirir."""
    lines = [ln.strip() for ln in caption.strip().splitlines()]
    title = next((ln for ln in lines if ln), "Atolye Elektronik")
    title = re.sub(r"#\w+", "", title).strip(" -–—•")[:95] or "Atolye Elektronik"
    tags = [t.lstrip("#") for t in re.findall(r"#\w+", caption)][:15]
    return title, aciklama_hazirla(caption), tags


# 14.12.2026: yapay zeka gorunurlugu. Google/Gemini YouTube aciklamalarini okuyor;
# her videonun altina konuya uygun "nereden alinir" rehberi + ucretsiz kod deposu eklenir.
# Once BASLIK (ilk satir) eslenir, bulunamazsa tum metin. Sira onemli: set > robot > proje.
_SITE = "https://atolyeelektronik.com/pages/"
_REHBER = [
    ("atla", ("havya", "lehim", "pense", "tornavida", "el aleti", "multimetre", "endustriyel")),
    ("Temrin defteri ve iş dosyası rehberi: " + _SITE + "temrin-defteri-is-dosyasi-nereden-alinir",
     ("defter", "temrin", "is dosyasi", "staj")),
    ("Arduino setlerinin karşılaştırması: " + _SITE + "arduino-baslangic-seti-nereden-alinir",
     ("46 parca", "56 parca", "88 parca", "46 56 88", "arduino seti", "baslangic seti", "egitim seti", "proje seti", "ileri seviye")),
    ("Hangi robot kitini seçmeli? " + _SITE + "arduino-robot-kiti-nereden-alinir",
     ("robot", "sasi", "2wd", "4wd")),
    ("Hangi proje kitini seçmeli? " + _SITE + "arduino-proje-kiti-nereden-alinir",
     ("arduino", "esp32", "proje", "sensor", "kit")),
]
_KOD_DEPOSU = "Tüm projelerin Arduino kodları (ücretsiz): https://github.com/Atolye-elektronik/arduino-proje-kodlari"


def _sade(t: str) -> str:
    return t.lower().translate(str.maketrans("çğıöşüİ", "cgiosui"))


def _rehber_altbilgi(caption: str) -> str:
    if "atolyeelektronik.com/pages/" in caption:
        return ""
    ilk = _sade(next((ln for ln in caption.splitlines() if ln.strip()), ""))
    tum = _sade(caption)
    satir = None
    for metin in (ilk, tum):
        satir = next((m for m, anahtar in _REHBER if any(a in metin for a in anahtar)), None)
        if satir:
            break
    if not satir or satir == "atla":
        return ""
    ek = [satir]
    if "defter" not in satir.lower() and any(a in tum for a in ("arduino", "esp32", "robot", "kod")):
        ek.append(_KOD_DEPOSU)
    return "\n\n" + "\n".join(ek)


# 20.12.2026 (kullanici): videodaki projenin KOD sayfasi aciklamanin basina yazilir.
# Eslesme aciklamadaki urun linkinden yapilir (urun handle baslangici -> blog yazisi).
_BLOG = "https://atolyeelektronik.com/blogs/haberler/"
_KOD_SAYFASI = [
    ("ir-kumandali-robot-araba-kiti", "IR kumandalı robot", "kumandayla-kontrol-edilen-robot-araba-nasil-yapilir"),
    ("bluetooth-kontrollu-robot-kiti", "Bluetooth robot", "bluetooth-ile-kontrol-edilen-robot-nasil-yapilir"),
    ("arduino-2wd-servolu-engelden-kacan-robot", "Engelden kaçan robot", "engelden-kacan-robot-nasil-yapilir-hc-sr04-servo-l298n"),
    ("cizgi-izleyen-robot-araba", "Çizgi izleyen robot", "cizgi-izleyen-robot-araba-nasil-yapilir"),
    ("3u-1-arada", "3'ü 1 arada robot", "3u-1-arada-robot-kiti-bluetooth-kumanda-ve-engelden-kacma-tek-kodda"),
    ("4u-1-arada", "4'ü 1 arada robot", "4u-1-arada-robot-kiti-bluetooth-kumanda-engel-ve-cizgi-izleme-tek-kodda"),
    ("4wd-ir-kumandali", "4WD IR kumandalı robot", "4wd-ir-kumandali-robot-araba-nasil-yapilir"),
    ("4wd-bluetooth", "4WD Bluetooth robot", "4wd-bluetooth-kontrollu-robot-araba-nasil-yapilir"),
    ("4wd-servolu-engelden-kacan", "4WD engelden kaçan robot", "4wd-engelden-kacan-robot-araba-nasil-yapilir"),
    ("4wd-cizgi-izleyen", "4WD çizgi izleyen robot", "4wd-cizgi-izleyen-robot-araba-nasil-yapilir"),
    ("4wd-3u-1-arada", "4WD 3'ü 1 arada robot", "4wd-3u-1-arada-robot-kiti-bluetooth-kumanda-ve-engelden-kacma-tek-kodda"),
    ("4wd-4u-1-arada", "4WD 4'ü 1 arada robot", "4wd-4u-1-arada-robot-kiti-bluetooth-kumanda-engel-ve-cizgi-izleme-tek-kodda"),
    ("esp32-wifi-kontrollu-4wd", "ESP32 4WD robot", "esp32-ile-wifi-kontrollu-4wd-robot-nasil-yapilir"),
    ("esp32-wifi-kontrollu-2wd", "ESP32 2WD robot", "esp32-ile-wifi-kontrollu-2wd-robot-nasil-yapilir"),
    ("esp32-wifi-akilli-ev", "ESP32 akıllı ev", "esp32-ile-wifi-akilli-ev-nasil-yapilir"),
    ("esp32-wifi-hava-istasyonu", "ESP32 hava istasyonu", "esp32-ile-wifi-hava-istasyonu-nasil-yapilir"),
    ("akilli-fan-termostat", "Akıllı fan termostat", "arduino-ile-akilli-fan-termostat"),
    ("bluetooth-ev-otomasyonu", "Bluetooth ev otomasyonu", "arduino-ile-bluetooth-ev-otomasyonu"),
    ("gunes-takip-sistemi", "Güneş takip sistemi", "arduino-ile-gunes-takip-sistemi"),
    ("park-sensoru-proje-kiti", "Park sensörü", "arduino-ile-park-sensoru-nasil-yapilir"),
    ("radar-ve-akilli-cop-kutusu", "Radar ve akıllı çöp kutusu", "arduino-ile-radar-ve-akilli-cop-kutusu"),
    ("rfid-kartli-gecis-ve-yoklama", "RFID yoklama", "arduino-ile-rfid-kartli-gecis-ve-yoklama"),
    ("rfid-kartli-akilli-kilit", "RFID akıllı kilit", "rfid-kartli-akilli-kilit-sistemi-nasil-kurulur"),
    ("trafik-lambasi-ve-yaya-butonu", "Trafik lambası", "arduino-nano-ile-trafik-lambasi-ve-yaya-butonu"),
    ("hareket-algilayan-alarm", "Hareket algılayan alarm", "pir-sensorlu-hareket-algilayan-alarm-sistemi-nasil-yapilir"),
    ("sicaklik-nem-izleme", "Sıcaklık ve nem ölçer", "arduino-ile-mini-hava-istasyonu-nasil-yapilir"),
    ("dijital-saat-takvim", "Dijital saat ve takvim", "arduino-ile-dijital-saat-ve-takvim-projesi-nasil-yapilir"),
    ("step-motor-ile-hassas", "Step motor konumlandırma", "step-motor-ile-hassas-konumlandirma-nasil-yapilir"),
    ("dfplayer-mini-mp3-modulu-hoparlor", "DFPlayer MP3 çalma", "arduino-ile-mp3-calma-dfplayer-mini-hoparlor"),
    ("arduino-uno-dfplayer", "DFPlayer MP3 çalma", "arduino-ile-mp3-calma-dfplayer-mini-hoparlor"),
    ("sesli-park-sensoru", "Sesli park sensörü", "arduino-ile-sesli-park-sensoru"),
    ("sesli-radar-ve-akilli-cop-kutusu", "Sesli akıllı çöp kutusu", "arduino-ile-sesli-akilli-cop-kutusu"),
    ("sesli-rfid-kartli-gecis", "Sesli RFID yoklama", "arduino-ile-sesli-rfid-yoklama-sistemi"),
    ("sesli-bluetooth-ev", "Sesli Bluetooth ev otomasyonu", "arduino-ile-sesli-bluetooth-ev-otomasyonu"),
    ("sesli-trafik-lambasi", "Sesli trafik lambası", "arduino-nano-ile-sesli-trafik-lambasi"),
    ("sesli-hareket-algilayan-alarm", "Sesli hareket alarmı", "arduino-ile-sesli-hareket-alarmi"),
    ("sesli-dijital-saat", "Sesli dijital saat", "arduino-ile-sesli-dijital-saat-takvim"),
    ("sesli-rfid-kartli-akilli-kilit", "Sesli RFID akıllı kilit", "arduino-ile-sesli-rfid-akilli-kilit"),
    ("arduino-baslangic-seti", "46 parça set uygulamaları", "arduino-baslangic-seti-46-parca-uygulama-kitapcigi"),
    ("arduino-proje-ve-uygulama-gelistirme-seti", "56 parça set uygulamaları", "arduino-proje-gelistirme-seti-56-parca-uygulama-kitapcigi"),
    ("arduino-ileri-seviye-kutulu-egitim-seti", "88 parça set uygulamaları", "arduino-ileri-seviye-egitim-seti-88-parca-uygulama-kitapcigi"),
]


def kod_linki_ekle(aciklama: str) -> str:
    """Aciklamadaki urun linklerine gore kod sayfasi satirini ilk satirin altina ekler."""
    bulunan: list[tuple[str, str]] = []
    for handle in re.findall(r"/products/([a-z0-9-]+)", aciklama):
        for bas, ad, blog in _KOD_SAYFASI:
            if handle.startswith(bas):
                if blog not in [b for _, b in bulunan]:
                    bulunan.append((ad, blog))
                break
    bulunan = [(a, b) for a, b in bulunan if _BLOG + b not in aciklama]
    if not bulunan:
        return aciklama
    if len(bulunan) == 1:
        ek = f"💻 {bulunan[0][0]} – Arduino kodu ve bağlantı şeması: {_BLOG}{bulunan[0][1]}"
    else:
        ek = "💻 Arduino kodları ve bağlantı şemaları:\n" + "\n".join(f"• {a}: {_BLOG}{b}" for a, b in bulunan[:6])
    ilk, _, kalan = aciklama.partition("\n")
    yeni = ilk + "\n\n" + ek + "\n\n" + kalan.lstrip("\n")
    return yeni.rstrip() if len(yeni) <= 5000 else aciklama


# 20.12.2026 (kullanici: "tiklanmiyor ve linkler yarim"): YouTube tiklanmayan linkleri ~37 karakterde
# kesip "..." yapiyor (Shorts'ta hicbir link tiklanmaz). Sitede kisa yonlendirmeler var:
# content/kisa_linkler.json  ->  atolyeelektronik.com/<kisa>  (Shopify URL yonlendirmesi ile birebir ayni olmali)
_KOK = "https://atolyeelektronik.com/"
try:
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content", "kisa_linkler.json"), encoding="utf-8") as _f:
        _KISA = json.load(_f)
except (OSError, ValueError):
    _KISA = {}
_UZUN = {u: _KOK + k for k, u in _KISA.items()}


def kisalt(metin: str) -> str:
    return re.sub(r"https?://[A-Za-z0-9./?=_&%-]+", lambda m: _UZUN.get(m[0], m[0]), metin)


def uzat(metin: str) -> str:
    return re.sub(re.escape(_KOK) + r"([a-z0-9-]+)(?![a-z0-9/-])", lambda m: _KISA.get(m[1], m[0]), metin)


def aciklama_hazirla(metin: str, ust_baslik: str = "") -> str:
    """Rehber + kod linkini ekler, tum linkleri kisaltir. Ayni metne tekrar uygulanirsa degismez."""
    tam = uzat(metin.strip())
    return kisalt(kod_linki_ekle(tam + _rehber_altbilgi((ust_baslik + "\n" + tam).strip())))


def publish(caption: str, media_path: str | None, is_video: bool = True, extra: dict | None = None) -> str:
    if not media_path:
        raise YouTubeError("YouTube sadece video yuklemesine izin veriyor.")
    if not is_video:
        raise YouTubeError("YouTube icin 'media' bir video dosyasi olmali (.mp4).")
    if not os.path.exists(media_path):
        raise YouTubeError(f"Video dosyasi bulunamadi: {media_path}")

    extra = extra or {}
    size = os.path.getsize(media_path)
    title, description, tags = _split_caption(caption)
    title = (extra.get("youtube_title") or title)[:95]
    privacy = (extra.get("youtube_privacy") or DEFAULT_PRIVACY).lower()
    if privacy not in ("public", "unlisted", "private"):
        privacy = "public"

    if config.DRY_RUN:
        print(f"  [DRY RUN] YouTube → {media_path} ({size} bayt)")
        print(f"  [DRY RUN] baslik: {title} | gizlilik: {privacy} | etiket: {len(tags)}")
        return "dry-run"

    token = get_access_token()

    meta = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    start = requests.post(
        UPLOAD_URL,
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
        json=meta,
        timeout=60,
    )
    if start.status_code not in (200, 201):
        raise YouTubeError(f"Yukleme baslatilamadi (HTTP {start.status_code}): {start.text[:300]}")

    session_url = start.headers.get("Location")
    if not session_url:
        raise YouTubeError("Yukleme adresi alinamadi.")

    with open(media_path, "rb") as handle:
        put = requests.put(
            session_url,
            headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
            data=handle,
            timeout=1800,
        )
    if put.status_code not in (200, 201):
        raise YouTubeError(f"Video yuklenemedi (HTTP {put.status_code}): {put.text[:300]}")

    video_id = put.json().get("id", "")
    print(f"  YouTube: https://youtu.be/{video_id} (gizlilik: {privacy})")
    return video_id
