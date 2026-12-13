# -*- coding: utf-8 -*-
"""Site siparislerinin faturasini musteriye otomatik e-postala (13.12.2026 kullanici karari).

Akis:
  1) Shopify admin > Siparis sayfasi > "Fatura (PDF)" alanina (custom.fatura, file_reference)
     e-Arsiv PDF'i yuklenir. Toplu yukleme de ayni alani doldurur.
  2) Bu betik (stok-siparis.yml, 5 dk'da bir) yeni yuklenen faturayi bulur:
     - dosya adini tahmin edilemez yapar (fatura-<rastgele>.pdf): CDN linki siparis no / ad ile
       tahmin edilip baskasinin faturasi indirilemesin (KVKK),
     - linki custom.fatura_url'e yazar -> musteri hesabindaki/siparis durum sayfasindaki
       "Faturayi indir" dugmesi (Stok merkezi uygulamasinin eklentisi) bu linki kullanir,
     - PDF ekli e-postayi info@ adresinden musteriye yollar (+ IMAP "Gonderilmis" kopyasi),
     - Telegram'a tek satir yazar.
  Ayni dosya iki kez gonderilmez (state/fatura_gonderilen.json, dosya kimligine gore).
  Duzeltilmis fatura yuklenirse (yeni dosya) "guncellenmis fatura" olarak tekrar gider.

Kapsamlar: read_orders, read_files, write_files, write_orders.
Env: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD (yoksa gondermez, Telegram'a bir kez uyarir).

    python -m stok.fatura_gonder --kuru                 # yalniz listeler
    python -m stok.fatura_gonder --gonder
    python -m stok.fatura_gonder --ornek "#1104" --alici info@atolyeelektronik.com   # ornek mail
"""
import argparse
import datetime as dt
import html
import imaplib
import json
import os
import smtplib
import time
import uuid
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

import requests

from stok import shopify_admin as sa
from stok.bildirim import telegram

DURUM = os.path.join(sa.KOK, "state", "fatura_gonderilen.json")
GUN = 60  # son bu kadar gunde guncellenen siparislere bak
GONDEREN_AD = "Atölye Elektronik"
WHATSAPP = "0546 825 32 10"

SORGU = """query($q:String!, $after:String){ orders(first:50, query:$q, after:$after, sortKey:UPDATED_AT, reverse:true){
  pageInfo{ hasNextPage endCursor }
  nodes{ id name email statusPageUrl
    billingAddress{ firstName }
    shippingAddress{ firstName }
    fatura: metafield(namespace:"custom", key:"fatura"){ value
      reference{ ... on GenericFile{ id url mimeType fileStatus } } }
    faturaUrl: metafield(namespace:"custom", key:"fatura_url"){ value }
  } } }"""

DOSYA = """query($id:ID!){ node(id:$id){ ... on GenericFile{ id url fileStatus } } }"""

ADLANDIR = """mutation($f:[FileUpdateInput!]!){ fileUpdate(files:$f){
  files{ id ... on GenericFile{ url fileStatus } } userErrors{ field message code } } }"""

YAZ = """mutation($m:[MetafieldsSetInput!]!){ metafieldsSet(metafields:$m){ userErrors{ field message } } }"""


def _durum_oku():
    try:
        return json.load(open(DURUM, encoding="utf-8"))
    except (OSError, ValueError):
        return {"gonderilen": {}, "uyarilan": {}}


def _durum_yaz(d):
    os.makedirs(os.path.dirname(DURUM), exist_ok=True)
    json.dump(d, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def adaylar():
    bas = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=GUN)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out, after = [], None
    for _ in range(6):  # en fazla 300 siparis
        d = sa.gql(SORGU, {"q": "updated_at:>=%s" % bas, "after": after})["orders"]
        for o in d["nodes"]:
            ref = ((o.get("fatura") or {}).get("reference")) or {}
            if ref.get("id"):
                out.append(o)
        if not d["pageInfo"]["hasNextPage"]:
            break
        after = d["pageInfo"]["endCursor"]
    return out


def _dosya_hazirla(o):
    """Dosyayi rastgele adla yeniden adlandir, hazir olunca (url, pdf_bayt) don."""
    ref = o["fatura"]["reference"]
    fid = ref["id"]
    url = ref.get("url") or ""
    if "/fatura-" not in url:  # henuz adlandirilmamis
        r = sa.gql(ADLANDIR, {"f": [{"id": fid, "filename": "fatura-%s.pdf" % uuid.uuid4().hex}]})["fileUpdate"]
        if r["userErrors"]:
            raise RuntimeError("dosya adlandirilamadi: %s" % r["userErrors"])
    for _ in range(20):  # isleme bitene kadar bekle (genelde birkac saniye)
        n = sa.gql(DOSYA, {"id": fid})["node"] or {}
        url = n.get("url") or ""
        if n.get("fileStatus") == "READY" and "/fatura-" in url:
            break
        time.sleep(3)
    else:
        raise RuntimeError("dosya hazir olmadi (durum %s)" % n.get("fileStatus"))
    pdf = requests.get(url, timeout=60)
    pdf.raise_for_status()
    if not pdf.content.startswith(b"%PDF"):
        raise RuntimeError("yuklenen dosya PDF degil")
    return url, pdf.content


def _url_yaz(o, url):
    r = sa.gql(YAZ, {"m": [{"ownerId": o["id"], "namespace": "custom", "key": "fatura_url",
                            "type": "url", "value": url}]})["metafieldsSet"]
    if r["userErrors"]:
        raise RuntimeError("fatura_url yazilamadi: %s" % r["userErrors"])


def mesaj_kur(o, pdf, alici, gonderen, guncel=False):
    no = o["name"].lstrip("#")
    ad = ((o.get("billingAddress") or {}).get("firstName") or (o.get("shippingAddress") or {}).get("firstName") or "").strip()
    selam = "Merhaba %s," % ad if ad else "Merhaba,"
    durum_url = o.get("statusPageUrl") or "https://atolyeelektronik.com/account"
    bas = "güncellenmiş faturası" if guncel else "e-Arşiv faturası"
    m = EmailMessage()
    m["Subject"] = "%s — Sipariş #%s | Atölye Elektronik" % ("Faturanız güncellendi" if guncel else "Faturanız hazır", no)
    m["From"] = formataddr((GONDEREN_AD, gonderen))
    m["To"] = alici
    m["Reply-To"] = gonderen
    m["Message-ID"] = make_msgid(domain=gonderen.split("@")[-1])
    m["Date"] = formatdate(localtime=True)
    duz = (
        "%s\n\n#%s numaralı siparişinizin %s ektedir.\n\n"
        "Faturanıza dilediğiniz zaman sipariş sayfanızdan da ulaşabilirsiniz:\n%s\n"
        "(Üye olmadan sipariş verdiyseniz, siparişte kullandığınız e-posta adresine gelen tek kullanımlık kodla giriş yapabilirsiniz.)\n\n"
        "Sorunuz olursa bu e-postayı yanıtlayabilir ya da WhatsApp'tan yazabilirsiniz: %s\n\n"
        "İyi çalışmalar dileriz,\nAtölye Elektronik\natolyeelektronik.com\n" % (selam, no, bas, durum_url, WHATSAPP))
    m.set_content(duz)
    e = html.escape
    m.add_alternative(
        '<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.55;color:#1d2433;max-width:560px">'
        "<p>%s</p><p><strong>#%s</strong> numaralı siparişinizin %s ektedir.</p>"
        '<p>Faturanıza dilediğiniz zaman sipariş sayfanızdan da ulaşabilirsiniz:</p>'
        '<p><a href="%s" style="display:inline-block;background:#0b5cad;color:#fff;text-decoration:none;'
        'padding:10px 18px;border-radius:6px;font-weight:bold">Siparişimi ve faturamı görüntüle</a></p>'
        '<p style="font-size:13px;color:#5a6475">Üye olmadan sipariş verdiyseniz, siparişte kullandığınız e-posta '
        "adresine gelen tek kullanımlık kodla giriş yapabilirsiniz.</p>"
        "<p>Sorunuz olursa bu e-postayı yanıtlayabilir ya da WhatsApp'tan yazabilirsiniz: <strong>%s</strong></p>"
        "<p>İyi çalışmalar dileriz,<br>Atölye Elektronik<br>"
        '<a href="https://atolyeelektronik.com" style="color:#0b5cad">atolyeelektronik.com</a></p></div>'
        % (e(selam), e(no), e(bas), e(durum_url), e(WHATSAPP)), subtype="html")
    m.add_attachment(pdf, maintype="application", subtype="pdf", filename="Fatura-%s.pdf" % no)
    return m


class Posta:
    def __init__(self):
        self.host = os.environ.get("SMTP_HOST", "").strip()
        self.port = int(os.environ.get("SMTP_PORT", "465") or 465)
        self.user = os.environ.get("SMTP_USER", "").strip()
        self.parola = os.environ.get("SMTP_PASSWORD", "")
        self.smtp = self.imap = None

    def hazir(self):
        return bool(self.host and self.user and self.parola)

    def gonder(self, m):
        if self.smtp is None:
            self.smtp = smtplib.SMTP_SSL(self.host, self.port, timeout=60) if self.port == 465 \
                else smtplib.SMTP(self.host, self.port, timeout=60)
            if self.port != 465:
                self.smtp.starttls()
            self.smtp.login(self.user, self.parola)
            try:
                self.imap = imaplib.IMAP4_SSL(self.host, 993)
                self.imap.login(self.user, self.parola)
            except Exception as h:  # kopya dusmese de gonderim gecerli
                print("uyari: IMAP acilamadi (%s)" % h)
                self.imap = None
        self.smtp.send_message(m)
        if self.imap is not None:
            try:
                self.imap.append("INBOX.Sent", r"\Seen", imaplib.Time2Internaldate(time.time()), m.as_bytes())
            except Exception:
                pass

    def kapat(self):
        try:
            if self.smtp is not None:
                self.smtp.quit()
        except Exception:
            pass
        try:
            if self.imap is not None:
                self.imap.logout()
        except Exception:
            pass


def _uyar_bir_kez(durum, anahtar, metin):
    if anahtar in durum["uyarilan"]:
        return
    durum["uyarilan"][anahtar] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    print(telegram(metin))


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--kuru", action="store_true")
    g.add_argument("--gonder", action="store_true")
    g.add_argument("--ornek", metavar="SIPARIS")
    ap.add_argument("--alici")
    a = ap.parse_args()

    durum = _durum_oku()
    posta = Posta()

    if a.ornek:
        if not a.alici:
            ap.error("--ornek icin --alici gerekli")
        o = next((x for x in adaylar() if x["name"] == a.ornek), None)
        if o is None:
            raise SystemExit("%s icin yuklu fatura yok" % a.ornek)
        url, pdf = _dosya_hazirla(o)
        posta.gonder(mesaj_kur(o, pdf, a.alici, posta.user))
        posta.kapat()
        print("ornek gonderildi ->", a.alici, url)
        return

    liste = adaylar()
    # E-postasi onceden gitmis (toplu yuklemede --gonderilmis) ama linki yazilmamis siparisler:
    # mail ATMADAN yalniz custom.fatura_url'i doldur ki siparis sayfasinda "Faturayi indir" gorunsun.
    for o in liste:
        k = durum["gonderilen"].get(o["name"], {})
        if k.get("dosya") == o["fatura"]["reference"]["id"] and not (o.get("faturaUrl") or {}).get("value") and not a.kuru:
            try:
                _url_yaz(o, _dosya_hazirla(o)[0])
                print("fatura: link yazildi (mail yok) ->", o["name"])
            except Exception as h:
                print("fatura: link yazilamadi", o["name"], h)
    yeni = [o for o in liste if durum["gonderilen"].get(o["name"], {}).get("dosya") != o["fatura"]["reference"]["id"]]
    if not yeni:
        print("fatura: gonderilecek yeni fatura yok (%d siparis fatura yuklu)" % len(liste))
        return
    for o in yeni:
        print("fatura: yeni ->", o["name"], "(guncel)" if o["name"] in durum["gonderilen"] else "")
    if a.kuru:
        return
    if not posta.hazir():
        _uyar_bir_kez(durum, "smtp", "⚠️ Fatura e-postası gönderilemiyor: SMTP ayarları (GitHub secrets) eksik.")
        _durum_yaz(durum)
        return

    try:
        for o in yeni:
            fid = o["fatura"]["reference"]["id"]
            guncel = o["name"] in durum["gonderilen"]
            alici = (o.get("email") or "").strip()
            if not alici:
                _uyar_bir_kez(durum, fid, "⚠️ %s faturası yüklendi ama siparişte e-posta yok; müşteriye elle iletin." % o["name"])
                continue
            try:
                url, pdf = _dosya_hazirla(o)
                _url_yaz(o, url)
                posta.gonder(mesaj_kur(o, pdf, alici, posta.user, guncel=guncel))
            except Exception as h:
                print("fatura: HATA", o["name"], h)
                _uyar_bir_kez(durum, fid, "⚠️ %s faturası e-postayla GÖNDERİLEMEDİ: %s" % (o["name"], html.escape(str(h))[:300]))
                continue
            durum["gonderilen"][o["name"]] = {"dosya": fid, "tarih": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
            durum["uyarilan"].pop(fid, None)
            _durum_yaz(durum)
            print(telegram("🧾 %s %s müşteriye e-postayla gönderildi; sipariş sayfasında da görünüyor."
                           % (o["name"], "güncellenmiş faturası" if guncel else "faturası")))
    finally:
        posta.kapat()
        _durum_yaz(durum)


if __name__ == "__main__":
    main()
