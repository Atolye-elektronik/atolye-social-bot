"""27.12.2026 — EKAP kalem değerlendirmesini Telegram'dan tetikleme.

Kullanıcı Telegram grubuna/bota yazar:
    /kalem 2026/123456 Antalya MTAL
    5 adet Arduino Uno R3
    10 adet SG90 servo
    ...
(İlk satırda /kalem'den sonrası ilan başlığı; alt satırlar kalemler. EKAP'taki kalem tablosunu kopyalayıp
yapıştırmak da olur: sıra no / ad / miktar sütunları ayrıştırılır.)
Bot ~10 dk içinde aynı mesaja cevap olarak: bizde / Motorobit / bulunamadı, teklif toplamı, teslim süresi.

Çalışma: GitHub Actions (ekap-telegram.yml) 10 dakikada bir getUpdates okur. Son okunan update_id
state/ekap_tg_offset.json'da tutulur. Yalnız TELEGRAM_CHAT_ID sohbetinden gelen komutlar işlenir.
Yerel deneme: python tools/ekap_telegram.py --metin "/kalem deneme\n5 adet arduino uno"   (Telegram'a göndermez)
"""
from __future__ import annotations

import json
import os
import re
import sys

import requests

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, "tools"))
import ekap_kalem  # noqa: E402

OFFSET = os.path.join(KOK, "state", "ekap_tg_offset.json")
YARDIM = ("<b>EKAP kalem değerlendirmesi</b>\n"
          "Şöyle yaz:\n<code>/kalem DT no + idare\n5 adet Arduino Uno R3\n10 adet SG90 servo</code>\n"
          "EKAP'taki kalem tablosunu kopyalayıp /kalem satırının altına yapıştırabilirsin. "
          "Cevap ~10 dk içinde bu mesaja gelir.")


def tg(yol, **veri):
    tok = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    r = requests.post(f"https://api.telegram.org/bot{tok}/{yol}", json=veri, timeout=40)
    return r.json()


def cevapla(cid, mid, metin):
    parcalar, buf = [], ""
    for satir in metin.split("\n"):
        if len(buf) + len(satir) > 3800:
            parcalar.append(buf)
            buf = ""
        buf += satir + "\n"
    parcalar.append(buf)
    for i, p in enumerate(parcalar):
        tg("sendMessage", chat_id=cid, text=p, parse_mode="HTML", disable_web_page_preview=True,
           **({"reply_to_message_id": mid, "allow_sending_without_reply": True} if i == 0 else {}))


def isle(metin):
    """'/kalem ...' metninden rapor üretir; kalem yoksa yardım döner."""
    satirlar = metin.strip().splitlines()
    ilk = re.sub(r"^/kalem(@\w+)?", "", satirlar[0], flags=re.I).strip()
    kalemler = [s for s in satirlar[1:] if s.strip()]
    if not kalemler:
        return YARDIM
    return ekap_kalem.rapor(ekap_kalem.degerlendir(kalemler), ilk)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--metin" in sys.argv:
        print(re.sub(r"</?(b|code)>", "", isle(sys.argv[sys.argv.index("--metin") + 1].replace("\\n", "\n").replace("\\t", "\t"))))
        return
    cid = os.environ["TELEGRAM_CHAT_ID"].strip()
    ofs = json.load(open(OFFSET)).get("offset", 0) if os.path.exists(OFFSET) else 0
    r = tg("getUpdates", offset=ofs, timeout=0, allowed_updates=["message"])
    if not r.get("ok"):
        print("getUpdates hata:", r)
        return
    yeni_ofs = ofs
    for u in r["result"]:
        yeni_ofs = max(yeni_ofs, u["update_id"] + 1)
        m = u.get("message") or {}
        txt = m.get("text") or ""
        if str(m.get("chat", {}).get("id")) != cid or not re.match(r"^/(kalem|ekap)(@\w+)?\b", txt, re.I):
            continue
        print("komut:", txt.splitlines()[0][:80], f"({len(txt.splitlines()) - 1} satır)")
        try:
            cevapla(cid, m["message_id"], isle(txt))
        except Exception as e:  # noqa: BLE001
            cevapla(cid, m["message_id"], f"⚠ Değerlendirme hata verdi: {e}")
    if yeni_ofs != ofs:
        os.makedirs(os.path.dirname(OFFSET), exist_ok=True)
        json.dump({"offset": yeni_ofs}, open(OFFSET, "w"))
    print("offset", ofs, "->", yeni_ofs)


if __name__ == "__main__":
    main()
