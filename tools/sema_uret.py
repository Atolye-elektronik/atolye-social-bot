# -*- coding: utf-8 -*-
"""Set bağlantı şemaları: SVG üretir, Playwright ile PNG (web) + A4 yatay PDF (kargo) yazar.

Kullanım:  python tools/sema_uret.py [sema-adi ...]
Çıktı:     posts/media/sema/<ad>.svg / .jpg / .pdf
Stil: IR kumandalı robot şeması (kullanıcının referansı) ile aynı dil.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "posts" / "media" / "sema"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1600, 1000
RENK = {
    "bg": "#f7f9fc", "baslik": "#14213d", "marka": "#c8102e", "gri": "#5c6672",
    "teal": "#1a9e9a", "kirmizi": "#c62828", "lacivert": "#1f2a44", "koyu": "#2b2f36",
    "sari": "#fff3c4", "sari_k": "#e0b100",
    "red": "#e53935", "blk": "#1a1a1a", "org": "#f39c35", "grn": "#2e9e8f", "blu": "#3b6fc4",
    "pur": "#8e5ad4", "ylw": "#d8a800", "cyan": "#0aa6c9", "pnk": "#e0459b", "brn": "#8d5524",
}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Sema:
    def __init__(self, baslik, altbaslik, model, notlar):
        self.baslik, self.altbaslik, self.model, self.notlar = baslik, altbaslik, model, notlar
        self.parts = []
        self.pins = {}  # (comp, pin) -> (x, y, side)

    # --- bileşenler -------------------------------------------------------
    def kutu(self, ad, x, y, w, h, renk, baslik, alt="", pins=(), r=14, yazi="#fff", alt_renk="#cfd8e3", font=30, hiza="orta"):
        """pins: (isim, taraf, oran) taraf: l/r/t/b ; oran 0-1 boyunca konum"""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{renk}"/>')
        cy = y + h / 2
        tx, ta = (x + w / 2, "middle") if hiza == "orta" else ((x + w - 18, "end") if hiza == "sag" else (x + 18, "start"))
        self.parts.append(f'<text x="{tx}" y="{cy - (8 if alt else -10)}" text-anchor="{ta}" font-size="{font}" font-weight="700" fill="{yazi}">{esc(baslik)}</text>')
        if alt:
            self.parts.append(f'<text x="{tx}" y="{cy + 24}" text-anchor="{ta}" font-size="20" fill="{alt_renk}">{esc(alt)}</text>')
        for isim, taraf, oran in pins:
            if taraf == "l":
                px, py = x, y + h * oran
                self.parts.append(f'<text x="{x + 14}" y="{py + 7}" font-size="21" font-weight="700" fill="{yazi}">{esc(isim)}</text>')
            elif taraf == "r":
                px, py = x + w, y + h * oran
                self.parts.append(f'<text x="{x + w - 14}" y="{py + 7}" text-anchor="end" font-size="21" font-weight="700" fill="{yazi}">{esc(isim)}</text>')
            elif taraf == "t":
                px, py = x + w * oran, y
                self.parts.append(f'<text x="{px}" y="{y - 10}" text-anchor="middle" font-size="20" font-weight="700" fill="{RENK["baslik"]}">{esc(isim)}</text>')
            else:
                px, py = x + w * oran, y + h
                self.parts.append(f'<text x="{px}" y="{y + h + 26}" text-anchor="middle" font-size="20" font-weight="700" fill="{RENK["baslik"]}">{esc(isim)}</text>')
            self.pins[(ad, isim)] = (px, py, taraf)
            self.parts.append(f'<circle cx="{px}" cy="{py}" r="5" fill="#fff" stroke="{RENK["baslik"]}" stroke-width="2"/>')

    def motor(self, ad, x, y, etiket, alt):
        self.kutu(ad, x, y, 180, 100, RENK["lacivert"], etiket, alt, pins=(("", "l", 0.35), (" ", "l", 0.65)), font=24)
        self.parts.append(f'<circle cx="{x + 235}" cy="{y + 50}" r="36" fill="#2b2f36"/><circle cx="{x + 235}" cy="{y + 50}" r="12" fill="#f39c35"/>')

    def pil(self, ad, x, y, w, h, etiket="", hucre=(), alt=""):
        """Tek bir PİL GRUBU (batarya) simgesi. Kullanıcı 22.11: gerilim yazılmaz, yalnız "PİL GRUBU".
        (etiket/hucre/alt parametreleri geriye uyumluluk için duruyor, çizilmiyor.)"""
        nub = 14
        # 22.11 (kullanıcı): çıkıntılı uç gerçek pildeki gibi ARTI (+) tarafında olmalı — ters bağlantıyı önler.
        self.parts.append(f'<rect x="{x + nub}" y="{y}" width="{w - nub}" height="{h}" rx="14" fill="#fff" stroke="{RENK["koyu"]}" stroke-width="5"/>')
        self.parts.append(f'<rect x="{x + 2}" y="{y + h * 0.3}" width="{nub}" height="{h * 0.4}" rx="4" fill="{RENK["red"]}"/>')
        self.parts.append(f'<text x="{x + nub + (w - nub) / 2}" y="{y + h / 2 + 10}" text-anchor="middle" font-size="{min(28, (w - nub - 40) / 6.6):.0f}" font-weight="800" fill="{RENK["koyu"]}">PİL GRUBU</text>')
        self.parts.append(f'<text x="{x + 2}" y="{y - 8}" font-size="30" font-weight="800" fill="{RENK["red"]}">+</text>')
        self.parts.append(f'<text x="{x + w - 16}" y="{y + h + 30}" font-size="30" font-weight="800" fill="{RENK["blk"]}">−</text>')
        self.pins[(ad, "+")] = (x + 36, y, "t")
        self.pins[(ad, "-")] = (x + w - 36, y + h, "b")

    def etiket(self, x, y, metin, w=None):
        w = w or 18 + len(metin) * 11
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="6" fill="{RENK["sari"]}" stroke="{RENK["sari_k"]}" stroke-width="2"/>'
                          f'<text x="{x + w / 2}" y="{y + 21}" text-anchor="middle" font-size="17" font-weight="700" fill="#5a4a00">{esc(metin)}</text>')

    def yazi(self, x, y, metin, renk="#5c6672", boyut=18, kalin=False, anchor="start"):
        self.parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{boyut}" font-weight="{700 if kalin else 500}" fill="{renk}">{esc(metin)}</text>')

    # --- kablolar ----------------------------------------------------------
    def tel(self, renk, noktalar, w=5):
        d = " ".join(f"{'M' if i == 0 else 'L'} {x} {y}" for i, (x, y) in enumerate(noktalar))
        self.parts.append(f'<path d="{d}" fill="none" stroke="{RENK.get(renk, renk)}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>')

    def bagla(self, renk, a, b, via=None, w=5):
        """a,b: (comp,pin). via: ara noktalar listesi [(x,y)...] ya da None (L-biçimi)"""
        ax, ay, at = self.pins[a]
        bx, by, bt = self.pins[b]
        if via is None:
            mx = (ax + bx) / 2
            via = [(mx, ay), (mx, by)]
        self.tel(renk, [(ax, ay)] + list(via) + [(bx, by)], w)
        for x, y in ((ax, ay), (bx, by)):
            self.parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{RENK.get(renk, renk)}"/>')

    def dugum(self, x, y, renk):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{RENK.get(renk, renk)}"/>')

    # --- çıktı --------------------------------------------------------------
    def svg(self):
        import textwrap
        satirlar = []
        for n in self.notlar:
            par = textwrap.wrap(n, 52)
            satirlar.append("• " + par[0]); satirlar += ["   " + x for x in par[1:]]
        notlar = "".join(
            f'<text x="1110" y="{742 + i * 25}" font-size="16.5" fill="#14213d">{esc(n)}</text>' for i, n in enumerate(satirlar))
        nh = 52 + 25 * len(satirlar)
        return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">
<defs><pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.3" fill="#d6dde8"/></pattern></defs>
<rect width="{W}" height="{H}" fill="{RENK["bg"]}"/><rect width="{W}" height="{H}" fill="url(#dots)"/>
{filigran()}
<text x="50" y="58" font-size="40" font-weight="800" fill="{RENK["baslik"]}">{esc(self.baslik)} — Bağlantı Şeması</text>
<text x="50" y="92" font-size="21" fill="{RENK["gri"]}">{esc(self.altbaslik)}</text>
<text x="{W - 50}" y="52" text-anchor="end" font-size="22" font-weight="800" fill="{RENK["marka"]}">ATÖLYE ELEKTRONİK</text>
<text x="{W - 50}" y="84" text-anchor="end" font-size="18" fill="{RENK["gri"]}">Model: {esc(self.model)} · atolyeelektronik.com</text>
{"".join(self.parts)}
<rect x="1090" y="680" width="490" height="{nh}" rx="12" fill="#fff" stroke="#cfd8e3"/>
<rect x="1090" y="680" width="490" height="42" rx="12" fill="{RENK["baslik"]}"/><rect x="1090" y="700" width="490" height="22" fill="{RENK["baslik"]}"/>
<text x="1108" y="709" font-size="22" font-weight="700" fill="#fff">Önemli Notlar</text>
{notlar}
<text x="50" y="{H - 20}" font-size="14" fill="{RENK["gri"]}">© 2026 Atölye Elektronik · Şema No {esc(self.model)} — 5846 sayılı FSEK ile korunur; izinsiz kopyalanamaz, çoğaltılamaz, başka ürün sayfalarında kullanılamaz.</text>
</svg>'''


def filigran():
    """Kırpılması zor, yarı saydam çapraz marka deseni."""
    out = ['<g opacity="0.045" font-weight="800" font-size="40" fill="#003360">']
    for i, y in enumerate(range(160, H + 200, 230)):
        for x in range(-300 + (i % 2) * 300, W + 300, 640):
            out.append(f'<text x="{x}" y="{y}" transform="rotate(-22 {x} {y})">ATÖLYE ELEKTRONİK</text>')
    out.append('</g>')
    return "".join(out)


# ============================ ŞEMALAR =====================================
def arduino(s, x=250, y=280, pins_r=(), pins_l=(), pins_t=(("5V", 0.3), ("VIN", 0.52)), pins_b=(("GND", 0.5),), kart="UNO R3"):
    p = [(n, "r", o) for n, o in pins_r] + [(n, "l", o) for n, o in pins_l] + [(n, "t", o) for n, o in pins_t] + [(n, "b", o) for n, o in pins_b]
    esp = kart.startswith("ESP32")
    s.kutu("ard", x, y, 300, 380, "#24364f" if esp else RENK["teal"], "ESP32" if esp else "Arduino", kart[6:] if esp else kart, pins=p, font=34, alt_renk="#ffffff")
    if esp:   # Wi-Fi modülü (metal kapak) + anten
        s.parts.append(f'<rect x="{x + 95}" y="{y + 18}" width="110" height="62" rx="5" fill="#b9c2cc" stroke="#8a949e" stroke-width="2"/>'
                       f'<path d="M {x + 110} {y + 30} h 80 v 10 h -80 v 10 h 80" fill="none" stroke="#e0b100" stroke-width="3"/>')
    else:
        s.parts.append(f'<rect x="{x + 20}" y="{y + 20}" width="56" height="40" rx="6" fill="#cfd8e3"/>')


def l298n(s, x=760, y=270, ins=("IN1", "IN2", "IN3", "IN4"), bes_kullan=False, en_jumper=True):
    pins = [("ENA", "l", 0.13)] + [(n, "l", 0.28 + i * 0.13) for i, n in enumerate(ins)] + [("ENB", "l", 0.82),
            ("OUT1", "r", 0.12), ("OUT2", "r", 0.24), ("OUT3", "r", 0.62), ("OUT4", "r", 0.74),
            ("+12V", "b", 0.18), ("GND", "b", 0.5), ("+5V", "b", 0.82)]
    s.kutu("l298", x, y, 280, 320, RENK["kirmizi"], "L298N", "Motor Sürücü", pins=pins, font=30, alt_renk="#ffd5d5")
    s.parts.append(f'<rect x="{x + 105}" y="{y + 50}" width="80" height="70" rx="8" fill="#2b2f36"/><text x="{x + 145}" y="{y + 92}" text-anchor="middle" font-size="14" fill="#fff">L298</text>')
    s.parts.append(f'<rect x="{x + 20}" y="{y + 300}" width="240" height="22" rx="4" fill="#2e7d32"/>')
    if en_jumper:
        s.etiket(x - 190, y + 28, "JUMPER TAKILI", 170)
        s.etiket(x - 190, y + 248, "JUMPER TAKILI", 170)
    else:   # ESP32 hız kontrolü (PWM) için ENA/ENB jumper'ları çıkarılır
        s.etiket(x + 20, y - 44, "ENA / ENB jumper'ını ÇIKARIN", 240)
    if W4:
        s.etiket(x - 210, y + 298, "5V jumper takılı olmalı", 200)
    else:
        s.etiket(x + 300, y + 280, "5V jumper takılı olmalı", 200)
    s.yazi(x + 230, y + 352, "(sensör beslemesi)" if bes_kullan else "(kullanılmıyor)", boyut=15, anchor="middle")


W4 = False  # True: 4WD şasi (4 motor, aynı taraftakiler paralel)


def motorlar(s, x=1190):
    if W4:
        s.motor("mA", x, 222, "SAĞ ÖN", "(Motor A)")
        s.motor("mA2", x, 334, "SAĞ ARKA", "(A'ya paralel)")
        s.motor("mB", x, 456, "SOL ÖN", "(Motor B)")
        s.motor("mB2", x, 568, "SOL ARKA", "(B'ye paralel)")
        return
    # 22.12.2026: Tahir Hoca'nın denenmiş montajına göre OUT1-OUT2 = SAĞ motor, OUT3-OUT4 = SOL motor
    s.motor("mA", x, 280, "SAĞ MOTOR", "(Motor A)")
    s.motor("mB", x, 440, "SOL MOTOR", "(Motor B)")


AA = False  # True: 4xAA (6V) pil kutusu
ARD_X = 300   # robot semalarinda Arduino sol kenari
L298_X = 800


def robot_govde(s, ek_l=(), bes_kullan=False, ek_b=(), pwm=False, in4="D9"):
    """IR/BT/engel ortak iskelet: Arduino + L298N + motorlar + pil.
    pwm=True: ENA/ENB jumper'ları çıkarılır, hız D5/D6 PWM ile; yön IN1-4 → D4, D7, D8, D9 (BT robot kodu, 12.12)."""
    if pwm:   # pin konumları L298N sol pinleriyle aynı hizada (düz tel)
        arduino(s, x=ARD_X, pins_r=(("D5", 0.083), ("D4", 0.209), ("D7", 0.318), ("D8", 0.429), (in4, 0.537), ("D6", 0.663)) + tuple(ek_l),
                pins_b=(("GND", 0.5),) + tuple(ek_b))
    else:
        arduino(s, x=ARD_X, pins_r=(("D5", 0.2), ("D6", 0.31), ("D9", 0.42), ("D10", 0.53)) + tuple(ek_l),
                pins_b=(("GND", 0.5),) + tuple(ek_b))
    l298n(s, x=L298_X, bes_kullan=bes_kullan, en_jumper=not pwm)
    motorlar(s, x=L298_X + 430)
    if AA:
        s.pil("pil", 540, 745, 280, 125, "4'lü AA Pil Kutusu (seri) = 6V", hucre=("AA", "AA", "AA", "AA"), alt="Kırmızı kablo +, siyah kablo −")
    else:
        s.pil("pil", 540, 760, 280, 110, "18650 Pil Yuvası (2'li seri) = 7.4V", alt="2 x 18650 Li-Ion (pil dahil değildir)")
    eslesme = ((("D5", "ENA", "pnk"), ("D4", "IN1", "org"), ("D7", "IN2", "grn"), ("D8", "IN3", "blu"), (in4, "IN4", "pur"), ("D6", "ENB", "brn")) if pwm
               else (("D5", "IN1", "org"), ("D6", "IN2", "grn"), ("D9", "IN3", "blu"), ("D10", "IN4", "pur")))
    for pin, inn, renk in eslesme:
        s.bagla(renk, ("ard", pin), ("l298", inn), via=[])
    # motorlar
    s.bagla("red", ("l298", "OUT1"), ("mA", ""), via=[]); s.bagla("blk", ("l298", "OUT2"), ("mA", " "), via=[])
    s.bagla("red", ("l298", "OUT3"), ("mB", ""), via=[]); s.bagla("blk", ("l298", "OUT4"), ("mB", " "), via=[])
    if W4:
        for ana, ikinci in ((("mA", "mA2"), ("mB", "mB2")) if W4 else ()):
            for pin, renk, dx in (("", "red", -22), (" ", "blk", -10)):
                ax, ay, _ = s.pins[(ana, pin)]; bx, by, _ = s.pins[(ikinci, pin)]
                s.tel(renk, [(ax, ay), (ax + dx, ay), (ax + dx, by), (bx, by)])
                s.dugum(bx, by, renk); s.dugum(ax + dx, ay, renk)
    # güç
    px, py, _ = s.pins[("pil", "+")]
    s.tel("red", [(px, py), (px, 720), (L298_X + 50, 720), (L298_X + 50, 590)]); s.dugum(L298_X + 50, 590, "red")
    s.tel("red", [(L298_X + 50, 720), (1585, 720), (1585, 130), (ARD_X + 156, 130), (ARD_X + 156, 280)], w=5); s.dugum(ARD_X + 156, 280, "red")
    s.yazi(900, 112, "Pil + → Arduino VIN", RENK["red"], 19, True, "middle")
    nx, ny, _ = s.pins[("pil", "-")]
    s.tel("blk", [(nx, ny), (nx, 905), (100, 905)]); s.tel("blk", [(nx, 905), (L298_X + 140, 905), (L298_X + 140, 590)]); s.dugum(L298_X + 140, 590, "blk")
    s.tel("blk", [(ARD_X + 150, 660), (ARD_X + 150, 905)]); s.dugum(ARD_X + 150, 905, "blk"); s.dugum(L298_X + 140, 905, "blk")
    s.yazi(60, 913, "GND", RENK["baslik"], 22, True); s.yazi(850, 945, "ORTAK GND HATTI", RENK["baslik"], 19, True, "middle")


def sema_ir():
    s = Sema("IR Kumandalı Robot Araba Kiti", "2WD Şasi + Arduino UNO + L298N + IR Alıcı + " + ("4'lü AA Pil Kutusu" if AA else "18650 Pil Yuvası") + " — blogdaki hazır kodla birebir uyumludur", "AEIRRAK" if AA else "AEIRRAK-LI",
             ["ENA→D5, ENB→D6 (PWM, jumper'ları çıkarın); IN1→D4, IN2→D7, IN3→D8, IN4→D9.",
              "IR alıcı OUT→D11; VCC/GND ters bağlanırsa alıcı yanar.",
              "Arduino pilden VIN ile beslenir (" + ("6V" if AA else "7.4V") + "); L298N 5V jumper'ı takılı, GND'ler ortak.",
              "Hız HIZ=160; halıda ya da zayıf pilde 180-200.",
              "Motor ters dönerse OUT uçlarını yer değiştirin.",
              "IRremote 4.x kütüphanesi kurulmalıdır."])
    robot_govde(s, pwm=True)
    s.kutu("ir", 40, 320, 170, 130, RENK["lacivert"], "", "", pins=(("VCC", "t", 0.5), ("GND", "b", 0.5), ("OUT", "r", 0.75)), font=26)
    s.yazi(125, 360, "IR ALICI", "#fff", 26, True, "middle"); s.yazi(125, 385, "VS1838B", "#cfd8e3", 17, anchor="middle")
    s.pins[("ard", "D11")] = (ARD_X, 280 + 380 * 0.72, "l"); s.parts.append(f'<text x="{ARD_X + 14}" y="560" font-size="21" font-weight="700" fill="#fff">D11</text>'); s.parts.append(f'<circle cx="{ARD_X}" cy="553.6" r="5" fill="#fff" stroke="#14213d" stroke-width="2"/>')
    s.bagla("ylw", ("ir", "OUT"), ("ard", "D11"), via=[(238, 417.5), (238, 553.6)])
    s.tel("red", [(125, 320), (125, 170), (ARD_X + 90, 170), (ARD_X + 90, 280)]); s.dugum(ARD_X + 90, 280, "red"); s.dugum(125, 320, "red")
    s.yazi(40, 150, "+5V", RENK["red"], 22, True); s.yazi(ARD_X + 130, 176, "Arduino 5V çıkışı → IR alıcı beslemesi", RENK["red"], 17)
    s.tel("blk", [(125, 450), (125, 905)]); s.dugum(125, 450, "blk")
    return s


def sema_bt():
    s = Sema("Bluetooth Kontrollü Robot Araba Kiti", "2WD Şasi + Arduino UNO + L298N + HC-06 Bluetooth + " + ("4'lü AA Pil Kutusu" if AA else "18650 Pil Yuvası") + " — blogdaki hazır kodla birebir uyumludur", "AEHC06RAK" if AA else "AEHC06RAK-LI",
             ["ENA→D5, ENB→D6 (hız, PWM): ENA/ENB jumper'larını çıkarın. IN1→D4, IN2→D7, IN3→D8, IN4→D9.",
              "HC-06 TXD→D0 (RX), RXD→D1 (TX). Kod yüklerken bu iki kabloyu çıkarın.",
              "Hız koddaki HIZ değeri (0-255): AA pilde ~200, 18650'de 120-150.",
              "Arduino pilden VIN ile beslenir (" + ("6V" if AA else "7.4V") + "); L298N 5V jumper'ı takılı, GND'ler ortak.",
              "Telefonda 'BT Car Control' uygulamasıyla F/B/L/R/S komutları gönderilir.",
              "Eşleştirme şifresi genelde 1234."])
    robot_govde(s, ek_l=(), pwm=True)
    s.kutu("bt", 40, 300, 170, 150, RENK["lacivert"], "", "", pins=(("VCC", "t", 0.5), ("GND", "b", 0.5), ("TXD", "r", 0.6), ("RXD", "r", 0.82)), font=26)
    s.yazi(125, 335, "HC-06", "#fff", 26, True, "middle"); s.yazi(125, 360, "Bluetooth", "#cfd8e3", 18, anchor="middle")
    # ekstra arduino pinleri
    s.pins[("ard", "D0")] = (ARD_X, 280 + 380 * 0.72, "l"); s.parts.append(f'<text x="{ARD_X + 14}" y="560" font-size="21" font-weight="700" fill="#fff">D0 RX</text>'); s.parts.append(f'<circle cx="{ARD_X}" cy="553.6" r="5" fill="#fff" stroke="#14213d" stroke-width="2"/>')
    s.pins[("ard", "D1")] = (ARD_X, 280 + 380 * 0.85, "l"); s.parts.append(f'<text x="{ARD_X + 14}" y="610" font-size="21" font-weight="700" fill="#fff">D1 TX</text>'); s.parts.append(f'<circle cx="{ARD_X}" cy="603" r="5" fill="#fff" stroke="#14213d" stroke-width="2"/>')
    s.bagla("ylw", ("bt", "TXD"), ("ard", "D0"), via=[(238, 390), (238, 553.6)])
    s.bagla("cyan", ("bt", "RXD"), ("ard", "D1"), via=[(224, 423), (224, 603)])
    # 5V
    s.tel("red", [(125, 300), (125, 170), (ARD_X + 90, 170), (ARD_X + 90, 280)]); s.dugum(ARD_X + 90, 280, "red"); s.dugum(125, 300, "red")
    s.yazi(60, 150, "+5V", RENK["red"], 22, True); s.yazi(ARD_X + 130, 176, "Arduino 5V çıkışı → HC-06 VCC", RENK["red"], 17)
    s.tel("blk", [(125, 450), (125, 905)]); s.dugum(125, 450, "blk")
    return s


def sema_engel():
    s = Sema("Engelden Kaçan Robot Araba Kiti", "2WD Şasi + Arduino UNO + L298N + HC-SR04 + SG90 Servo + " + ("4'lü AA Pil Kutusu" if AA else "18650 Pil Yuvası") + " — blogdaki kodla uyumludur", "AE2WDEKRBT" if AA else "AE2WDEKRBT-LI",
             ["ENA→D5, ENB→D6 (hız, PWM): ENA/ENB jumper'larını çıkarın. IN1→D4, IN2→D7, IN3→D8, IN4→D9.",
              "HC-SR04 TRIG→A0, ECHO→A1. Servo (turuncu)→D3; servo 90 derecede sensör tam öne baksın.",
              "HC-SR04 ve servo L298N'in 5V çıkışından beslenir; L298N 5V jumper'ı takılı, GND'ler ortak.",
              "Arduino pilden VIN ile beslenir (" + ("6V" if AA else "7.4V") + "). 5V pinine güç verilmez.",
              "Hız koddaki ILERI/GERI/DONUS_HIZ: AA pilde ~200, 18650'de 120-150."])
    robot_govde(s, bes_kullan=True, pwm=True)
    s.kutu("sr", 30, 290, 190, 140, RENK["lacivert"], "HC-SR04", "Ultrasonik", pins=(("VCC", "r", 0.2), ("TRIG", "r", 0.45), ("ECHO", "r", 0.7), ("GND", "t", 0.75)), font=22, hiza="sol")
    s.kutu("sv", 30, 520, 190, 120, RENK["lacivert"], "SG90", "Servo", pins=(("SIG", "r", 0.3), ("5V", "r", 0.55), ("GND", "r", 0.8)), font=24, hiza="sol")
    for n, o in (("A0", 0.62), ("A1", 0.72), ("D3", 0.85)):
        s.pins[("ard", n)] = (ARD_X, 280 + 380 * o, "l"); s.parts.append(f'<text x="{ARD_X + 14}" y="{280 + 380 * o + 7}" font-size="21" font-weight="700" fill="#fff">{n}</text>'); s.parts.append(f'<circle cx="{ARD_X}" cy="{280 + 380 * o}" r="5" fill="#fff" stroke="#14213d" stroke-width="2"/>')
    s.bagla("ylw", ("sr", "TRIG"), ("ard", "A0"), via=[(252, 353), (252, 515.6)])
    s.bagla("cyan", ("sr", "ECHO"), ("ard", "A1"), via=[(238, 388), (238, 553.6)])
    s.bagla("pur", ("sv", "SIG"), ("ard", "D3"), via=[(224, 556), (224, 603)])
    s.tel("red", [(220, 318), (280, 318), (280, 690), (L298_X + 229.6, 690), (L298_X + 229.6, 590)]); s.dugum(220, 318, "red"); s.dugum(L298_X + 229.6, 590, "red")
    s.tel("red", [(220, 586), (280, 586)]); s.dugum(280, 586, "red"); s.dugum(220, 586, "red")
    s.yazi(640, 682, "L298N 5V çıkışı → HC-SR04 ve servo beslemesi", RENK["red"], 17)
    s.tel("blk", [(172, 290), (172, 230), (15, 230), (15, 905), (100, 905)]); s.dugum(172, 290, "blk")
    s.tel("blk", [(220, 616), (230, 616), (230, 905)]); s.dugum(230, 905, "blk")
    return s


def sema_3u1(dort=False):
    if dort:
        s = Sema("4'ü 1 Arada Robot Araba Kiti", "Bluetooth + IR Kumanda + Engelden Kaçan + Çizgi İzleyen — " + ("4'lü AA" if AA else "18650") + "; tek şasi, tek kod", "AE4IN1ROBOT" if AA else "AE4IN1ROBOT-LI",
             ["ENA→D5, ENB→D6 (PWM): ENA/ENB jumper'larını çıkarın. IN1→D4, IN2→D7, IN3→D8, IN4→D9.",
              "HC-06: TXD→D0, RXD→D1 (yüklerken çıkarın). IR OUT→D11.",
              "HC-SR04: TRIG→A0, ECHO→A1. Servo→D3 (90 derecede sensör öne baksın).",
              "Çizgi sensörü: OUT1…OUT4 → A2…A5 (S1 en sol).",
              "Mod: telefon A/C/M, kumanda OK/*/#. GND'ler ortak."])
    else:
      s = Sema("3'ü 1 Arada Robot Araba Kiti", "Bluetooth + IR Kumanda + Engelden Kaçan — " + ("4'lü AA Pil Kutusu" if AA else "18650 Pil Yuvası") + "; tek şasi, tek kod", "AE3IN1ROBOT" if AA else "AE3IN1ROBOT-LI",
             ["ENA→D5, ENB→D6 (hız, PWM): ENA/ENB jumper'larını çıkarın. IN1→D4, IN2→D7, IN3→D8, IN4→D9.",
              "HC-06: TXD→D0, RXD→D1 (kod yüklerken çıkarın). IR alıcı OUT→D11.",
              "HC-SR04: TRIG→A0, ECHO→A1. SG90 servo sinyal→D3.",
              "HC-06 ve IR alıcı Arduino 5V'tan; HC-SR04 ve servo L298N 5V çıkışından beslenir. Arduino VIN pilden (" + ("6V" if AA else "7.4V") + ").",
              "Tüm GND'ler ortak olmalı. Kod yüklerken pil şalteri kapalı.",
              "Blogdaki 3'ü 1 arada kod: IR tuşuyla ya da telefondan 'A' ile otonom mod."])
    robot_govde(s, bes_kullan=True, ek_b=(("A2", 0.06), ("A3", 0.16), ("A4", 0.26), ("A5", 0.36)) if dort else (), pwm=True)
    s.kutu("sr", 40, 215, 170, 95, RENK["lacivert"], "HC-SR04", "TRIG A0 · ECHO A1", pins=(("", "r", 0.35), (" ", "r", 0.65), ("5V", "l", 0.5)), font=22)
    s.kutu("bt", 40, 345, 170, 95, RENK["lacivert"], "HC-06", "TXD D0 · RXD D1", pins=(("", "r", 0.35), (" ", "r", 0.65)), font=22)
    s.kutu("ir", 40, 475, 170, 90, RENK["lacivert"], "IR ALICI", "OUT D11", pins=(("", "r", 0.5),), font=22)
    s.kutu("sv", 40, 600, 170, 90, RENK["lacivert"], "SG90 Servo", "SIG D3", pins=(("", "r", 0.5), ("5V", "l", 0.85)), font=22)
    for n, o in (("A0", 0.62), ("A1", 0.69), ("D0", 0.76), ("D1", 0.83), ("D11", 0.9), ("D3", 0.97)):
        y = 280 + 380 * o
        s.pins[("ard", n)] = (ARD_X, y, "l"); s.parts.append(f'<text x="{ARD_X + 14}" y="{y + 7}" font-size="19" font-weight="700" fill="#fff">{n}</text>'); s.parts.append(f'<circle cx="{ARD_X}" cy="{y}" r="5" fill="#fff" stroke="#14213d" stroke-width="2"/>')
    s.bagla("ylw", ("sr", ""), ("ard", "A0"), via=[(294, 248.25), (294, 515.6)])
    s.bagla("cyan", ("sr", " "), ("ard", "A1"), via=[(280, 276.75), (280, 542.2)])
    s.bagla("grn", ("bt", ""), ("ard", "D0"), via=[(266, 378.25), (266, 568.8)])
    s.bagla("blu", ("bt", " "), ("ard", "D1"), via=[(252, 406.75), (252, 595.4)])
    s.bagla("org", ("ir", ""), ("ard", "D11"), via=[(238, 520), (238, 622)])
    s.bagla("pnk", ("sv", ""), ("ard", "D3"), via=[(224, 645), (224, 648.6)])
    s.tel("red", [(125, 345), (125, 330), (20, 330), (20, 170), (ARD_X + 90, 170), (ARD_X + 90, 280)]); s.dugum(ARD_X + 90, 280, "red"); s.dugum(125, 345, "red")
    s.tel("red", [(125, 475), (125, 458), (20, 458)]); s.dugum(125, 475, "red"); s.dugum(20, 458, "red")
    s.yazi(40, 150, "+5V Arduino → HC-06, IR alıcı", RENK["red"], 19, True)
    s.tel("red", [(40, 262.5), (28, 262.5), (28, 300), (8, 300), (8, 705), (230, 705), (230, 676.5), (40, 676.5)]); s.dugum(40, 262.5, "red"); s.dugum(40, 676.5, "red")
    s.tel("red", [(230, 705), (L298_X + 229.6, 705), (L298_X + 229.6, 590)]); s.dugum(230, 705, "red"); s.dugum(L298_X + 229.6, 590, "red")
    s.yazi(640, 697, ("L298N 5V çıkışı → HC-SR04, servo ve çizgi sensörü" if dort else "L298N 5V çıkışı → HC-SR04 ve servo beslemesi"), RENK["red"], 17)
    s.tel("blk", [(20, 905), (100, 905)])
    if not dort:
        s.yazi(40, 770, "GND: tüm modüllerin GND'si ortak hatta", RENK["gri"], 16)
        return s
    # 4 kanal çizgi sensörü kartı (sol alt) -> Arduino alt kenarındaki A2-A5
    s.kutu("cz", 50, 745, 220, 135, RENK["lacivert"], "", "", pins=(("VCC", "t", 0.5), ("GND", "b", 0.75), ("OUT1", "r", 0.15), ("OUT2", "r", 0.38), ("OUT3", "r", 0.62), ("OUT4", "r", 0.85)), font=18)
    s.yazi(125, 790, "4 KANAL ÇİZGİ", "#fff", 19, True, "middle"); s.yazi(125, 815, "SENSÖRÜ", "#fff", 19, True, "middle"); s.yazi(125, 845, "4x TCRT5000", "#cfd8e3", 14, anchor="middle")
    for (out, a, renk) in (("OUT1", "A2", "ylw"), ("OUT2", "A3", "cyan"), ("OUT3", "A4", "pnk"), ("OUT4", "A5", "brn")):
        ox, oy, _ = s.pins[("cz", out)]; ax, ay, _ = s.pins[("ard", a)]
        s.bagla(renk, ("cz", out), ("ard", a), via=[(ax, oy)])
    s.tel("red", [(160, 745), (160, 705), (230, 705)]); s.dugum(160, 745, "red")
    s.tel("blk", [(215, 880), (215, 905), (100, 905)]); s.dugum(215, 880, "blk"); s.dugum(215, 905, "blk")
    return s


def proje_kiti(baslik, alt, model, notlar, moduller, teller):
    """Arduino (solda) + modüller (sağda). moduller: [(ad, baslik, alt, y, pins[(isim,oran)])]; teller: [(renk, (ard_pin, oran_ard), (mod, pin))]"""
    s = Sema(baslik, alt, model, notlar)
    pins_r = tuple((p, o) for p, o in {t[1] for t in teller})
    arduino(s, x=200, y=260, pins_r=pins_r, pins_t=(("5V", 0.3), ("3.3V", 0.52)), pins_b=(("GND", 0.5),))
    for ad, bas, altm, y, pins in moduller:
        s.kutu(ad, 780, y, 300, 40 + 36 * len(pins), RENK["lacivert"], bas, altm, pins=tuple((p, "l", (i + 1) / (len(pins) + 1)) for i, p in enumerate(pins)), font=26, hiza="sag")
    for i, (renk, (ap, _), (m, mp)) in enumerate(teller):
        s.bagla(renk, ("ard", ap), (m, mp), via=[(540 + i * 24, s.pins[("ard", ap)][1]), (540 + i * 24, s.pins[(m, mp)][1])])
    return s


def sema_dht():
    s = proje_kiti("Sıcaklık-Nem İzleme Ekran Kiti", "Arduino UNO + DHT11 + 16x2 LCD (I2C) — blogdaki kodla birebir uyumludur", "AEDHTLCDSET",
                   ["DHT11 DATA→D7; LCD SDA→A4, SCL→A5 (I2C).", "DHT11 ve LCD 5V'tan beslenir; GND ortak.", "LCD adresi 0x27 değilse 0x3F deneyin (I2C tarama kodu).",
                    "Kütüphaneler: DHT sensor library (Adafruit), LiquidCrystal I2C.", "Ekran boşsa arka yüzdeki kontrast potunu çevirin."],
                   [("dht", "DHT11", "Sıcaklık-Nem", 280, ["VCC", "DATA", "GND"]), ("lcd", "16x2 LCD", "I2C Modüllü", 520, ["GND", "VCC", "SDA", "SCL"])],
                   [("org", ("D7", 0.35), ("dht", "DATA")), ("blu", ("A4", 0.6), ("lcd", "SDA")), ("grn", ("A5", 0.7), ("lcd", "SCL"))])
    guc_hatti(s, [("dht", "VCC"), ("lcd", "VCC")], [("dht", "GND"), ("lcd", "GND")])
    return s


def sema_rtc():
    s = proje_kiti("Dijital Saat & Takvim Projesi Kiti", "Arduino UNO + DS1302 RTC + 16x2 LCD (I2C) — blogdaki kodla birebir uyumludur", "AERTCLCDSET",
                   ["DS1302: DAT→D4, CLK→D5, RST→D2 (ThreeWire(4,5,2)).", "LCD SDA→A4, SCL→A5. Modüller 5V'tan beslenir; GND ortak.",
                    "Kütüphaneler: Rtc by Makuna, LiquidCrystal I2C.", "İlk yüklemede kod bilgisayar saatini RTC'ye aktarır.", "RTC üzerindeki CR2032 pil takılı olmalı."],
                   [("rtc", "DS1302", "RTC Modülü", 270, ["VCC", "GND", "CLK", "DAT", "RST"]), ("lcd", "16x2 LCD", "I2C Modüllü", 560, ["GND", "VCC", "SDA", "SCL"])],
                   [("pnk", ("D2", 0.25), ("rtc", "RST")), ("org", ("D4", 0.35), ("rtc", "DAT")), ("cyan", ("D5", 0.45), ("rtc", "CLK")), ("blu", ("A4", 0.65), ("lcd", "SDA")), ("grn", ("A5", 0.75), ("lcd", "SCL"))])
    guc_hatti(s, [("rtc", "VCC"), ("lcd", "VCC")], [("rtc", "GND"), ("lcd", "GND")])
    return s


def sema_alarm():
    s = proje_kiti("Hareket Algılayan Sesli Alarm Kiti", "Arduino UNO + HC-SR501 PIR + Röle + Buzzer — blogdaki kodla birebir uyumludur", "AEPIRALARMSET",
                   ["PIR OUT→D7, Röle IN→D8, Buzzer (+)→D9.", "PIR, röle ve buzzer 5V'tan beslenir; GND ortak.", "PIR ilk açılışta ~30 sn ısınır; kod bunu bekler.",
                    "PIR üzerindeki potlar: hassasiyet ve gecikme süresi.", "Röle çıkışına (COM/NO) 220V bağlarken yetişkin gözetimi şart."],
                   [("pir", "HC-SR501", "PIR Hareket Sensörü", 270, ["VCC", "OUT", "GND"]), ("rol", "Röle Modülü", "Tek Kanal 5V", 470, ["VCC", "IN", "GND"]), ("buz", "Buzzer", "5V Aktif", 660, ["+", "−"])],
                   [("org", ("D7", 0.3), ("pir", "OUT")), ("blu", ("D8", 0.42), ("rol", "IN")), ("grn", ("D9", 0.54), ("buz", "+"))])
    guc_hatti(s, [("pir", "VCC"), ("rol", "VCC")], [("pir", "GND"), ("rol", "GND"), ("buz", "−")])
    return s


def sema_rfid():
    s = proje_kiti("RFID Kartlı Akıllı Kilit Kiti", "Arduino UNO + RC522 RFID + SG90 Servo — blogdaki kodla birebir uyumludur", "AERFIDKILITSET",
                   ["RC522: SDA(SS)→D10, SCK→D13, MOSI→D11, MISO→D12, RST→D9.", "RC522 3.3V ile beslenir (5V'a bağlamayın!). GND ortak.",
                    "Servo sinyal→D6, kırmızı→5V, kahverengi→GND.", "Kütüphaneler: MFRC522, Servo. Kart UID'sini Seri Monitör'den okuyup koda yazın.", "IRQ pini boş kalır."],
                   [("rc", "RC522", "RFID Okuyucu 13,56 MHz", 250, ["3.3V", "RST", "GND", "MISO", "MOSI", "SCK", "SDA"]), ("sv", "SG90 Servo", "Kilit Kolu", 600, ["SIG", "5V", "GND"])],
                   [("pur", ("D9", 0.2), ("rc", "RST")), ("org", ("D10", 0.3), ("rc", "SDA")), ("pnk", ("D11", 0.4), ("rc", "MOSI")), ("grn", ("D12", 0.5), ("rc", "MISO")), ("blu", ("D13", 0.6), ("rc", "SCK")), ("cyan", ("D6", 0.72), ("sv", "SIG"))])
    guc_hatti(s, [("sv", "5V")], [("rc", "GND"), ("sv", "GND")], v33=[("rc", "3.3V")])
    return s


def sema_step():
    s = proje_kiti("Step Motor Hassas Konumlandırma Kiti", "Arduino UNO + ULN2003 Sürücü + 28BYJ-48 Step Motor — blogdaki kodla birebir uyumludur", "AESTEPSET",
                   ["ULN2003: IN1→D8, IN2→D9, IN3→D10, IN4→D11.", "Kodda Stepper(2048, 8, 10, 9, 11) sırası ULN2003 için doğrudur.",
                    "Sürücü 5V ve GND Arduino'dan; motor 5 pinli soketle sürücüye takılır.", "Uzun süreli kullanımda sürücüyü harici 5V adaptörle besleyin (GND ortak).", "Stepper kütüphanesi IDE ile gelir."],
                   [("uln", "ULN2003", "Step Motor Sürücü", 270, ["IN1", "IN2", "IN3", "IN4", "5V", "GND"]), ("mot", "28BYJ-48", "Step Motor (5 pin soket)", 620, ["  "])],
                   [("org", ("D8", 0.25), ("uln", "IN1")), ("pnk", ("D9", 0.35), ("uln", "IN2")), ("grn", ("D10", 0.45), ("uln", "IN3")), ("blu", ("D11", 0.55), ("uln", "IN4"))])
    guc_hatti(s, [("uln", "5V")], [("uln", "GND")])
    s.tel("blk", [(930, 554), (930, 620)], w=10); s.yazi(945, 595, "5 pinli soket", RENK["gri"], 16)
    return s


def guc_hatti(s, v5, gnd, v33=(), v5ad="5V", v33ad="3.3V"):
    """Arduino 5V/3.3V/GND -> modül pinleri (sağ blok). ESP32 için v5ad="VIN", v33ad="3V3"."""
    ax5 = s.pins[("ard", v5ad)][0]; ay = 260
    if v5:
        s.tel("red", [(ax5, ay), (ax5, 180), (740, 180)])
        s.yazi(ax5 + 20, 172, "+5V" if v5ad == "5V" else "VIN (5V)", RENK["red"], 20, True)
    for m, p in v5:
        x, y, _ = s.pins[(m, p)]
        s.tel("red", [(x, y), (740, y), (740, 180)]); s.dugum(740, 180, "red"); s.dugum(x, y, "red")
    if v33:
        ax3 = s.pins[("ard", v33ad)][0]
        s.tel("org", [(ax3, ay), (ax3, 205), (715, 205)])
        s.yazi(ax3 + 20, 200, "3.3V", RENK["org"], 18, True)
        for m, p in v33:
            x, y, _ = s.pins[(m, p)]
            s.tel("org", [(x, y), (715, y), (715, 205)]); s.dugum(x, y, "org")
    gx, gy, _ = s.pins[("ard", "GND")]
    s.tel("blk", [(gx, gy), (gx, 930), (760, 930)]); s.yazi(gx - 60, 955, "GND", RENK["baslik"], 20, True)
    for m, p in gnd:
        x, y, _ = s.pins[(m, p)]
        s.tel("blk", [(x, y), (690, y), (690, 930)]); s.dugum(690, 930, "blk"); s.dugum(x, y, "blk")
    s.yazi(560, 955, "ORTAK GND HATTI", RENK["baslik"], 18, True, "middle")


def basit_devre(baslik, alt, model, notlar, lamba=True, motor=True, iki_anahtar=False, breadboard=False):
    s = Sema(baslik, alt, model, notlar)
    s.pil("pil", 120, 380, 220, 180, "2'li AA Pil Kutusu = 3V", hucre=("AA 1.5V", "AA 1.5V"))
    px, py, _ = s.pins[("pil", "+")]; nx, ny, _ = s.pins[("pil", "-")]
    if breadboard:
        s.parts.append('<rect x="640" y="160" width="420" height="700" rx="14" fill="#f1f3f6" stroke="#c5ccd6" stroke-width="3"/>')
        for r in range(0, 30):
            for c in range(0, 10):
                s.parts.append(f'<circle cx="{700 + c * 30 + (30 if c >= 5 else 0)}" cy="{190 + r * 22}" r="3" fill="#9aa5b1"/>')
        s.parts.append('<line x1="668" y1="180" x2="668" y2="840" stroke="#e53935" stroke-width="3"/><line x1="684" y1="180" x2="684" y2="840" stroke="#3b6fc4" stroke-width="3"/>')
        s.parts.append('<line x1="1018" y1="180" x2="1018" y2="840" stroke="#e53935" stroke-width="3"/><line x1="1034" y1="180" x2="1034" y2="840" stroke="#3b6fc4" stroke-width="3"/>')
        s.yazi(850, 900, "400 pin küçük breadboard (+ ve − rayları)", RENK["gri"], 16, anchor="middle")
    # anahtar 1
    s.kutu("sw1", 440, 250, 150, 90, RENK["koyu"], "ANAHTAR", "on / off", pins=(("", "l", 0.5), (" ", "r", 0.5)), font=22)
    s.tel("red", [(px, py), (px, 295), (440, 295)]); s.dugum(440, 295, "red")
    if motor:
        s.kutu("mot", 1150, 230, 220, 110, RENK["lacivert"], "DC MOTOR", "3V yassı + pervane", pins=(("", "l", 0.35), (" ", "l", 0.65)), font=24)
        s.parts.append('<circle cx="1420" cy="285" r="40" fill="#e53935"/><circle cx="1420" cy="285" r="12" fill="#b71c1c"/>')
        s.tel("red", [(590, 295), (900, 295), (900, 268.5), (1150, 268.5)]); s.dugum(1150, 268.5, "red")
        s.tel("blk", [(1150, 301.5), (1100, 301.5), (1100, 760), (nx, 760), (nx, ny)]); s.dugum(1150, 301.5, "blk")
    if lamba:
        y = 500
        if iki_anahtar:
            s.kutu("sw2", 440, 470, 150, 90, RENK["koyu"], "ANAHTAR 2", "on / off", pins=(("", "l", 0.5), (" ", "r", 0.5)), font=22)
            s.tel("red", [(px, 295), (90, 295), (90, 610), (400, 610), (400, 515), (440, 515)]); s.dugum(px, 295, "red")   # pil gövdesinin etrafından
            s.tel("red", [(590, 515), (1150, 515)])
        else:
            s.tel("red", [(590, 295), (700, 295), (700, 515), (1150, 515)]); s.dugum(700, 295, "red")
        s.kutu("lmb", 1150, 470, 220, 100, RENK["kirmizi"], "DUY + AMPUL", "2,5V mini ampul", pins=(("", "l", 0.35), (" ", "l", 0.65)), font=24)
        s.parts.append('<circle cx="1420" cy="520" r="34" fill="#fff8d6" stroke="#e0b100" stroke-width="4"/>')
        s.tel("blk", [(1150, 535), (1100, 535)]); s.dugum(1100, 535, "blk")
    s.yazi(60, 660, "Pil kutusu: kırmızı kablo = +, siyah kablo = −", RENK["gri"], 17)
    return s


def sema_vantilator():
    return basit_devre("Mini Vantilatör Seti", "2'li AA Pil Kutusu + On-Off Anahtar + 3V DC Motor + Pervane — lehim gerektirmez", "AEVANTSET",
                       ["Pil + (kırmızı) → anahtar → motor; motor diğer ucu → pil − (siyah).", "Kablo uçları motor bacaklarına sarılır ya da bantlanır.",
                        "Pervane motor miline bastırarak takılır.", "Motor ters dönerse iki kabloyu yer değiştirin.", "Piller dahil değildir (2 x AA)."], lamba=False)


def sema_fen():
    return basit_devre("Fen Deney Seti", "Küçük Breadboard + 2'li AA Pil Kutusu + Anahtar + 3V DC Motor + Pervane", "AEFENSET",
                       ["Pil + → breadboard + rayı; pil − → − rayı.", "Anahtar ve motor bacakları breadboard deliklerine takılır, jumper ile raylara bağlanır.",
                        "Breadboard'da aynı sütundaki 5 delik birbirine bağlıdır.", "Seri/paralel devre deneyleri için ikinci bir tüketici ekleyin.", "Piller dahil değildir (2 x AA)."], lamba=False, breadboard=True)


def sema_temel():
    return basit_devre("Temel Devre Seti", "Breadboard + Pil Kutusu + 2 Anahtar + DC Motor/Pervane + Duy-Ampul — her tüketici kendi anahtarıyla (paralel devre)", "AETEMELSET",
                       ["Anahtar 1 → motor, Anahtar 2 → lamba; ikisi de pil + hattından beslenir (paralel).", "Seri devre için lamba ve motoru aynı hatta arka arkaya bağlayın.",
                        "Ampul duya çevrilerek takılır; duy vidalı terminalli.", "Jumper kablolu sette bağlantılar jumper ile yapılır.", "Piller dahil değildir (2 x AA)."], lamba=True, motor=True, iki_anahtar=True, breadboard=True)


def sema_cizgi():
    s = Sema("Çizgi İzleyen Robot Araba Kiti", "2WD Şasi + Arduino UNO + L298N + 4 Kanal Çizgi Sensörü + " + ("4'lü AA" if AA else "18650") + " — blog koduyla uyumlu", "AECIZGIRBT" if AA else "AECIZGIRBT-LI",
             ["ENA→D5, ENB→D6 (hız, PWM): ENA/ENB jumper'larını çıkarın. IN1→D4, IN2→D7, IN3→D8, IN4→D9. Sensör OUT1→A0 … OUT4→A3 (S1 en sol).",
              "Sensör kartı Arduino 5V'tan beslenir; problar renkli kablolarla takılır.",
              "Trimpotla ayarlayın: beyazda prob LED'i yanar, siyah bantta söner.",
              "Pil + → VIN (" + ("6V" if AA else "7.4V") + ") ve L298N +12V; GND'ler ortak.",
              "L298N 5V jumper'ı takılı kalmalı; kod yüklerken pili kapatın."])
    robot_govde(s, pwm=True)
    s.kutu("cz", 30, 290, 190, 270, RENK["lacivert"], "", "", pins=(("VCC", "t", 0.5), ("GND", "b", 0.5), ("OUT1", "r", 0.2), ("OUT2", "r", 0.4), ("OUT3", "r", 0.6), ("OUT4", "r", 0.8)), font=22)
    s.yazi(80, 330, "4 KANAL", "#fff", 22, True, "middle"); s.yazi(80, 356, "ÇİZGİ", "#fff", 22, True, "middle"); s.yazi(80, 380, "SENSÖRÜ", "#cfd8e3", 16, anchor="middle")
    s.yazi(80, 520, "4x TCRT5000", "#cfd8e3", 14, anchor="middle")
    for n, o in (("A0", 0.55), ("A1", 0.65), ("A2", 0.75), ("A3", 0.85)):
        y = 280 + 380 * o
        s.pins[("ard", n)] = (ARD_X, y, "l"); s.parts.append(f'<text x="{ARD_X + 14}" y="{y + 7}" font-size="21" font-weight="700" fill="#fff">{n}</text>'); s.parts.append(f'<circle cx="{ARD_X}" cy="{y}" r="5" fill="#fff" stroke="#14213d" stroke-width="2"/>')
    for (out, a, renk, lane) in (("OUT1", "A0", "ylw", 280), ("OUT2", "A1", "cyan", 266), ("OUT3", "A2", "pnk", 252), ("OUT4", "A3", "brn", 238)):
        ox, oy, _ = s.pins[("cz", out)]; ax, ay, _ = s.pins[("ard", a)]
        s.bagla(renk, ("cz", out), ("ard", a), via=[(lane, oy), (lane, ay)])
    s.tel("red", [(125, 290), (125, 170), (ARD_X + 90, 170), (ARD_X + 90, 280)]); s.dugum(ARD_X + 90, 280, "red"); s.dugum(125, 290, "red")
    s.yazi(40, 150, "+5V", RENK["red"], 22, True); s.yazi(ARD_X + 130, 176, "Arduino 5V çıkışı → sensör kartı VCC", RENK["red"], 17)
    s.tel("blk", [(125, 560), (125, 905)]); s.dugum(125, 560, "blk")
    return s


LED_AD = {"KIRMIZI": "Kırmızı", "YEŞİL": "Yeşil", "MAVİ": "Mavi", "SARI": "Sarı"}
LED_RENK = {"KIRMIZI": "#e53935", "YEŞİL": "#2eaa4a", "MAVİ": "#3b6fc4", "SARI": "#f2c200"}
BANT = {"330": ("#f39c35", "#f39c35", "#8d5524"), "10k": ("#8d5524", "#1a1a1a", "#f39c35"), "1k": ("#8d5524", "#1a1a1a", "#e53935")}


def _direnc_yatay(s, x, y, deger="330"):
    s.parts.append(f'<rect x="{x}" y="{y - 9}" width="50" height="18" rx="6" fill="#ead7ae" stroke="{RENK["koyu"]}" stroke-width="2"/>')
    for dx, c in zip((9, 18, 27), BANT[deger]):
        s.parts.append(f'<rect x="{x + dx}" y="{y - 9}" width="5" height="18" fill="{c}"/>')
    s.parts.append(f'<rect x="{x + 39}" y="{y - 9}" width="5" height="18" fill="#c9a227"/>')


def _led_sembol(s, x, y, renk):
    """Anot solda, katot (çizgi) sağda; ışık okları yukarı."""
    s.parts.append(f'<polygon points="{x},{y - 11} {x},{y + 11} {x + 20},{y}" fill="{renk}" stroke="{RENK["koyu"]}" stroke-width="2"/>'
                   f'<line x1="{x + 21}" y1="{y - 12}" x2="{x + 21}" y2="{y + 12}" stroke="{RENK["koyu"]}" stroke-width="3"/>')
    for dx in (8, 16):
        s.parts.append(f'<line x1="{x + dx}" y1="{y - 13}" x2="{x + dx + 8}" y2="{y - 22}" stroke="{renk}" stroke-width="2.5"/>')


def devre_blogu(s, ad, x, y, w, h, baslik, pins, tip):
    """Setin içinde modül olarak gelmeyen gevşek parçalar (LED+direnç, LDR+direnç): kutu yerine
    breadboard'daki gerçek bağlantıyı çizer (29.11.2026 kullanıcı: "4x LDR" gibi hayali modül olmasın)."""
    s.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#ffffff" stroke="#9aa7b8" stroke-width="2.5" stroke-dasharray="9 5"/>')
    s.yazi(x + w - 12, y + h - 9, baslik, RENK["gri"], 13, True, "end")
    n = len(pins)
    ys = [y + h * (i + 1) / (n + 1) for i in range(n)]
    for p, py in zip(pins, ys):
        s.pins[(ad, p)] = (x, py, "l")
    bus = x + w - 26
    if tip == "led":
        g = [i for i, p in enumerate(pins) if p in ("GND", "−")][0]
        for p, py in zip(pins, ys):
            if p in ("GND", "−"):
                continue
            s.tel(RENK["koyu"], [(x, py), (bus, py)], w=3)
            _direnc_yatay(s, x + 92, py); _led_sembol(s, x + 182, py, LED_RENK.get(p, "#e53935"))
            s.dugum(bus, py, "blk")
            s.yazi(x + 12, py - 7, LED_AD.get(p, p), RENK["baslik"], 14, True)
        s.tel("blk", [(x, ys[g]), (bus, ys[g]), (bus, min(ys))], w=3)
        s.yazi(x + 12, ys[g] - 7, "GND", RENK["baslik"], 14, True)
    elif tip == "ldr":                     # pins: [VCC, ORTA, GND]
        y0, y1, y2 = ys; xc = x + 205
        for p, py in zip(pins, ys):
            s.tel(RENK["koyu"] if p != "GND" else "blk", [(x, py), (xc, py)], w=3)
            s.yazi(x + 12, py - 7, p, RENK["baslik"], 14, True)
        r = max(9, min(14, (y1 - y0) / 2 - 3)); m = (y0 + y1) / 2
        s.tel(RENK["koyu"], [(xc, y0), (xc, y2)], w=3)
        s.parts.append(f'<circle cx="{xc}" cy="{m}" r="{r}" fill="#fff" stroke="{RENK["koyu"]}" stroke-width="2.5"/>'
                       f'<path d="M {xc} {m - r + 3} l 5 3 l -10 4 l 10 4 l -10 4 l 5 3" fill="none" stroke="{RENK["koyu"]}" stroke-width="2"/>')
        _ok(s, xc - r - 22, m - r - 10, xc - r - 3, m - 4)
        m2 = (y1 + y2) / 2; hh = min(30, y2 - y1 - 8)
        s.parts.append(f'<rect x="{xc - 8}" y="{m2 - hh / 2}" width="16" height="{hh}" rx="5" fill="#ead7ae" stroke="{RENK["koyu"]}" stroke-width="2"/>')
        for k, c in enumerate(BANT["10k"]):
            s.parts.append(f'<rect x="{xc - 8}" y="{m2 - hh / 2 + 4 + k * 5}" width="16" height="3" fill="{c}"/>')
        s.dugum(xc, y1, "cyan")
        s.yazi(xc + r + 8, m + 5, "LDR", RENK["baslik"], 14, True); s.yazi(xc + 14, m2 + 5, "10 kΩ", RENK["baslik"], 14, True)
    for py in ys:
        s.parts.append(f'<circle cx="{x}" cy="{py}" r="5" fill="#fff" stroke="{RENK["baslik"]}" stroke-width="2"/>')


def proje_kiti_oto(baslik, alt, model, notlar, moduller, teller, kart="UNO R3", y0=150, y1=905, ust=(("5V", 0.3), ("3.3V", 0.52))):
    """proje_kiti gibi; modüller otomatik dikey dizilir, pin aralığı sığacak kadar daralır.
    moduller: [(ad, baslik, alt, pins[...])]; teller: [(renk, ard_pin, (mod, pin))]."""
    s = Sema(baslik, alt, model, notlar)
    n = len(teller)
    pins_r = tuple((ap, 0.1 + 0.85 * (i + 0.5) / n) for i, (_, ap, _) in enumerate(teller))
    arduino(s, x=200, y=260, pins_r=pins_r, pins_t=ust, pins_b=(("GND", 0.5),), kart=kart)
    toplam_pin = sum(len(m[3]) for m in moduller)
    bosluk = 18
    adim = min(36, (y1 - y0 - bosluk * (len(moduller) - 1) - 40 * len(moduller)) / toplam_pin)
    y = y0
    for mod in moduller:
        ad, bas, altm, pins = mod[:4]
        h = 40 + adim * len(pins)
        if len(mod) > 4:      # gevşek parça (LED+direnç / LDR+direnç): gerçek devre çizilir
            devre_blogu(s, ad, 780, y, 300, h, bas, pins, mod[4])
        else:
            s.kutu(ad, 780, y, 300, h, RENK["lacivert"], bas, altm, pins=tuple((p, "l", (i + 1) / (len(pins) + 1)) for i, p in enumerate(pins)), font=24 if adim < 32 else 26, hiza="sag")
        y += h + bosluk
    serit = min(24, 215 / max(1, n))
    for i, (renk, ap, (m, mp)) in enumerate(teller):
        s.bagla(renk, ("ard", ap), (m, mp), via=[(540 + i * serit, s.pins[("ard", ap)][1]), (540 + i * serit, s.pins[(m, mp)][1])])
    return s


def sema_park():
    s = proje_kiti_oto("Park Sensörü Proje Kiti", "Arduino UNO + HC-SR04 + Buzzer + 3 LED — blogdaki kodla birebir uyumludur", "AEPARKPS",
                       ["HC-SR04: TRIG→D9, ECHO→D10. Buzzer (+)→D8.", "LED'ler 330 Ω dirençle seri: yeşil→D5, mavi→D6, kırmızı→D7.",
                        "LED'in uzun bacağı (+) dirence/pine, kısa bacağı GND'ye.", "Mesafe azaldıkça buzzer sıklaşır; 10 cm altında sürekli öter.", "Tüm GND'ler ortak hatta."],
                       [("hc", "HC-SR04", "Mesafe Sensörü", ["VCC", "TRIG", "ECHO", "GND"]), ("buz", "Buzzer", "5V Aktif", ["+", "−"]),
                        ("led", "3 LED · her LED'e seri 330 Ω", "", ["YEŞİL", "MAVİ", "KIRMIZI", "GND"], "led")],
                       [("org", "D9", ("hc", "TRIG")), ("cyan", "D10", ("hc", "ECHO")), ("pnk", "D8", ("buz", "+")),
                        ("grn", "D5", ("led", "YEŞİL")), ("blu", "D6", ("led", "MAVİ")), ("red", "D7", ("led", "KIRMIZI"))])
    guc_hatti(s, [("hc", "VCC")], [("hc", "GND"), ("buz", "−"), ("led", "GND")])
    return s


def sema_radar():
    s = proje_kiti_oto("Radar ve Akıllı Çöp Kutusu Kiti", "Arduino UNO + HC-SR04 + SG90 Servo — iki proje aynı bağlantıyla", "AERADARPS",
                       ["HC-SR04: TRIG→D10, ECHO→D11. Servo sinyal→D9.", "Radar: sensör servo kolunun üstüne bantlanır; ekran için Processing kodu blogda.",
                        "Çöp kutusu: sensör kapağın önüne, servo menteşe tarafına.", "Servo kırmızı→5V, kahverengi→GND, turuncu→D9.", "Kütüphane: Servo (IDE ile gelir)."],
                       [("hc", "HC-SR04", "Mesafe Sensörü", ["VCC", "TRIG", "ECHO", "GND"]), ("sv", "SG90 Servo", "Tarama / kapak", ["SIG", "5V", "GND"])],
                       [("org", "D10", ("hc", "TRIG")), ("cyan", "D11", ("hc", "ECHO")), ("pnk", "D9", ("sv", "SIG"))])
    guc_hatti(s, [("hc", "VCC"), ("sv", "5V")], [("hc", "GND"), ("sv", "GND")])
    return s


def sema_fan():
    s = proje_kiti_oto("Akıllı Fan / Termostat Kiti", "Arduino UNO + DHT11 + 16x2 LCD (I2C) + Röle + DC Motor — blogdaki kodla birebir uyumludur", "AEFANPS",
                       ["DHT11 DATA→D7; LCD SDA→A4, SCL→A5; Röle IN→D8.", "Fan devresi: pil + → röle COM, röle NO → motor, motor diğer ucu → pil −.",
                        "Sıcaklık eşiği kodda (varsayılan 28 °C) değiştirilebilir.", "LCD adresi 0x27 değilse 0x3F deneyin.", "Kütüphaneler: DHT sensor library, LiquidCrystal I2C. Piller dahil değildir."],
                       [("dht", "DHT11", "Sıcaklık-Nem", ["VCC", "DATA", "GND"]), ("lcd", "16x2 LCD", "I2C Modüllü", ["GND", "VCC", "SDA", "SCL"]),
                        ("rol", "Röle Modülü", "COM/NO → fan", ["VCC", "IN", "GND"])],
                       [("org", "D7", ("dht", "DATA")), ("blu", "A4", ("lcd", "SDA")), ("grn", "A5", ("lcd", "SCL")), ("pnk", "D8", ("rol", "IN"))])
    guc_hatti(s, [("dht", "VCC"), ("lcd", "VCC"), ("rol", "VCC")], [("dht", "GND"), ("lcd", "GND"), ("rol", "GND")])
    return s


def _hop_yatay(s, renk, y, x0, x1, hoplar, w=5, r=9):
    """Yatay tel; hoplar listesindeki x'lerde üstünden atlar (kesişme yok, köprü)."""
    d = [f"M {x0} {y}"]
    for h in sorted(hoplar):
        d.append(f"L {h - r} {y} A {r} {r} 0 0 1 {h + r} {y}")
    d.append(f"L {x1} {y}")
    s.parts.append(f'<path d="{" ".join(d)}" fill="none" stroke="{RENK.get(renk, renk)}" stroke-width="{w}" stroke-linecap="round"/>')


def _ok(s, x1, y1, x2, y2, renk="#e0b100"):
    import math
    a = math.atan2(y2 - y1, x2 - x1); L = 11
    p1 = (x2 - L * math.cos(a - 0.45), y2 - L * math.sin(a - 0.45)); p2 = (x2 - L * math.cos(a + 0.45), y2 - L * math.sin(a + 0.45))
    s.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{renk}" stroke-width="3"/>'
                   f'<polygon points="{x2},{y2} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{renk}"/>')


def _ldr(s, cx, cy):
    s.parts.append(f'<circle cx="{cx}" cy="{cy}" r="26" fill="#fff" stroke="{RENK["koyu"]}" stroke-width="3"/>')
    z = " ".join(f"L {cx + (7 if i % 2 else -7)} {cy - 15 + i * 5}" for i in range(1, 6))
    s.parts.append(f'<path d="M {cx} {cy - 22} L {cx} {cy - 15} {z} L {cx} {cy + 15} L {cx} {cy + 22}" fill="none" stroke="{RENK["koyu"]}" stroke-width="3"/>')
    _ok(s, cx - 58, cy - 34, cx - 30, cy - 14); _ok(s, cx - 58, cy - 12, cx - 31, cy + 2)


def _direnc(s, cx, y):
    s.parts.append(f'<rect x="{cx - 14}" y="{y}" width="28" height="74" rx="9" fill="#ead7ae" stroke="{RENK["koyu"]}" stroke-width="2.5"/>')
    for dy, c in ((12, "#8d5524"), (25, "#1a1a1a"), (38, "#f39c35"), (56, "#c9a227")):   # 10 kΩ: kahve-siyah-turuncu-altın
        s.parts.append(f'<rect x="{cx - 14}" y="{y + dy}" width="28" height="7" fill="{c}"/>')


def sema_gunes():
    """29.11.2026 (kullanıcı): eski şemada setin içinde olmayan hazır "4x LDR" modülü vardı; 5V/GND'nin
    nereden geldiği anlaşılmıyordu. Artık breadboard + ve − hatları, 4 LDR ve 4 adet 10 kΩ tek tek çizili."""
    s = Sema("Güneş Takip Sistemi Kiti", "Arduino UNO + 4 LDR + 4 × 10 kΩ + 2 SG90 Servo — breadboard üzerinde, blogdaki kodla birebir uyumludur", "AEGUNESPS",
             ["LDR: bir bacak + hattına, öbürü kendi sütununa; 10 kΩ aynı sütundan − hattına.",
              "Birleşme noktası analog pine: sol üst A0, sağ üst A1, sol alt A2, sağ alt A3.",
              "Servo: turuncu D9 / D10, kırmızı + hattı, kahverengi − hattı.",
              "LDR'ler başlıkta kartonla ayrılır, kabloyla breadboard'a uzatılır.",
              "Servolar zorlanırsa Arduino'yu adaptörle besleyin."])
    # Arduino: tüm bağlantılar sağ kenarda (5V üstte, GND altta)
    NY = (320, 365, 410, 455)                                   # A0..A3 / sütun orta noktaları
    AY, AH = 230, 400
    pins_r = (("5V", (262 - AY) / AH),) + tuple((f"A{i}", (y - AY) / AH) for i, y in enumerate(NY)) + \
             (("D9", (500 - AY) / AH), ("D10", (530 - AY) / AH), ("GND", (598 - AY) / AH))
    arduino(s, x=80, y=AY, pins_r=pins_r, pins_t=(), pins_b=())
    # breadboard
    s.parts.append('<rect x="455" y="112" width="620" height="568" rx="18" fill="#ffffff" stroke="#c3ccd8" stroke-width="2.5" stroke-dasharray="10 6"/>')
    s.yazi(1060, 138, "BREADBOARD", RENK["gri"], 16, True, "end")
    YP, YM = 160, 660
    s.tel("red", [(380, 262), (430, 262), (430, YP), (1060, YP)], w=7)
    s.tel("blk", [(380, 598), (430, 598), (430, YM), (1060, YM)], w=7)
    s.yazi(470, YP - 14, "+ hattı  (Arduino 5V)", RENK["red"], 18, True)
    s.yazi(470, YM + 26, "− hattı  (Arduino GND)", RENK["blk"], 18, True)
    XS = (560, 680, 800, 920)
    ADLAR = ("SOL ÜST", "SAĞ ÜST", "SOL ALT", "SAĞ ALT")
    RENKLER = ("org", "ylw", "cyan", "brn")
    for i, (x, ny, ad, rk) in enumerate(zip(XS, NY, ADLAR, RENKLER)):
        s.tel(RENK["koyu"], [(x, YP), (x, 204)], w=4); _ldr(s, x, 230)
        s.tel(RENK["koyu"], [(x, 256), (x, 560)], w=4); _direnc(s, x, 560)
        s.tel(RENK["koyu"], [(x, 634), (x, YM)], w=4)
        s.dugum(x, YP, "red"); s.dugum(x, YM, "blk")
        s.yazi(x + 10, 282, "LDR", RENK["baslik"], 15, True); s.yazi(x + 10, 300, ad, RENK["gri"], 14, True)
        s.yazi(x + 22, 594, "10 kΩ", RENK["baslik"], 16, True)
        _hop_yatay(s, rk, ny, 380, x, XS[:i])
        s.dugum(x, ny, rk); s.parts.append(f'<circle cx="380" cy="{ny}" r="6" fill="{RENK[rk]}"/>')
    # servolar
    s.kutu("sv1", 1150, 200, 260, 130, RENK["lacivert"], "Servo 1", "Yatay · SG90", pins=(("SIG", "l", 0.5), ("5V", "r", 0.35), ("GND", "r", 0.7)), font=24)
    s.kutu("sv2", 1150, 380, 260, 130, RENK["lacivert"], "Servo 2", "Dikey · SG90", pins=(("SIG", "l", 0.5), ("5V", "r", 0.35), ("GND", "r", 0.7)), font=24)
    _hop_yatay(s, "pnk", 500, 380, 1100, XS); s.tel("pnk", [(1100, 500), (1100, 265), (1150, 265)])
    _hop_yatay(s, "pur", 530, 380, 1120, XS); s.tel("pur", [(1120, 530), (1120, 445), (1150, 445)])
    for y in (500, 530):
        s.dugum(380, y, "pnk" if y == 500 else "pur")
    s.dugum(1150, 265, "pnk"); s.dugum(1150, 445, "pur")
    s.tel("red", [(1060, YP), (1450, YP), (1450, 425.5), (1410, 425.5)]); s.tel("red", [(1410, 245.5), (1450, 245.5)])
    s.dugum(1450, 245.5, "red"); s.dugum(1410, 245.5, "red"); s.dugum(1410, 425.5, "red")
    s.tel("blk", [(1060, YM), (1478, YM), (1478, 471), (1410, 471)]); s.tel("blk", [(1478, 471), (1478, 291)])
    _hop_yatay(s, "blk", 291, 1410, 1478, [1450]); s.dugum(1410, 291, "blk"); s.dugum(1410, 471, "blk"); s.dugum(1478, 471, "blk")
    s.yazi(1280, 186, "kablo: turuncu SIG · kırmızı 5V · kahve GND", RENK["gri"], 14, True, "middle")
    s.etiket(1125, 560, "D9 → yatay servo,  D10 → dikey servo", 360)
    return s


def sema_btev():
    s = proje_kiti_oto("Bluetooth Ev Otomasyonu Kiti", "Arduino UNO + HC-06 + 2 Röle + 3 LED — blogdaki kodla birebir uyumludur", "AEBTEVPS",
                       ["HC-06 TXD→D2, RXD→D3 (SoftwareSerial; kod yüklerken modülü sökmeye gerek yok).", "Röle 1 IN→D7, Röle 2 IN→D8. LED'ler 330 Ω ile: D4, D5, D6.",
                        "Telefonda Bluetooth terminal uygulamasıyla eşleşin (şifre 1234 / 0000).", "Komutlar kodda: 1/0 röle 1, 2/3 röle 2, K/Y/M LED'ler.", "Röle çıkışına 220 V bağlantı yalnız eğitmen gözetiminde."],
                       [("bt", "HC-06", "Bluetooth Modülü", ["VCC", "GND", "TXD", "RXD"]), ("r1", "Röle 1", "Lamba / cihaz", ["VCC", "IN", "GND"]),
                        ("r2", "Röle 2", "Lamba / cihaz", ["VCC", "IN", "GND"]), ("led", "3 LED · her LED'e seri 330 Ω", "", ["KIRMIZI", "YEŞİL", "MAVİ", "GND"], "led")],
                       [("org", "D2", ("bt", "TXD")), ("cyan", "D3", ("bt", "RXD")), ("pnk", "D7", ("r1", "IN")), ("pur", "D8", ("r2", "IN")),
                        ("red", "D4", ("led", "KIRMIZI")), ("grn", "D5", ("led", "YEŞİL")), ("blu", "D6", ("led", "MAVİ"))])
    guc_hatti(s, [("bt", "VCC"), ("r1", "VCC"), ("r2", "VCC")], [("bt", "GND"), ("r1", "GND"), ("r2", "GND"), ("led", "GND")])
    return s


def sema_rfidlcd():
    s = proje_kiti_oto("RFID Kartlı Geçiş ve Yoklama Kiti", "Arduino UNO + RC522 + 16x2 LCD (I2C) + Servo + Buzzer + LED — blogdaki kodla uyumlu", "AERFIDLCD",
                       ["RC522: SDA→D10, SCK→D13, MOSI→D11, MISO→D12, RST→D9; 3.3V ile beslenir!", "LCD SDA→A4, SCL→A5. Servo→D6.",
                        "Buzzer (+)→D5; yeşil LED→D3, kırmızı LED→D4 (330 Ω ile).", "Kart UID'lerini Seri Monitör'den okuyup koddaki listeye isimle yazın.", "Kütüphaneler: MFRC522, LiquidCrystal I2C, Servo."],
                       [("rc", "RC522", "RFID Okuyucu", ["3.3V", "RST", "GND", "MISO", "MOSI", "SCK", "SDA"]), ("lcd", "16x2 LCD", "I2C Modüllü", ["GND", "VCC", "SDA", "SCL"]),
                        ("sv", "SG90 Servo", "Kapı kilidi", ["SIG", "5V", "GND"]), ("buz", "Buzzer", "5V Aktif", ["+", "−"]), ("led", "2 LED · her LED'e seri 330 Ω", "", ["YEŞİL", "KIRMIZI", "GND"], "led")],
                       [("pur", "D9", ("rc", "RST")), ("grn", "D12", ("rc", "MISO")), ("pnk", "D11", ("rc", "MOSI")), ("blu", "D13", ("rc", "SCK")), ("org", "D10", ("rc", "SDA")),
                        ("cyan", "A4", ("lcd", "SDA")), ("brn", "A5", ("lcd", "SCL")), ("ylw", "D6", ("sv", "SIG")),
                        ("pnk", "D5", ("buz", "+")), ("grn", "D3", ("led", "YEŞİL")), ("red", "D4", ("led", "KIRMIZI"))])
    guc_hatti(s, [("lcd", "VCC"), ("sv", "5V")], [("rc", "GND"), ("lcd", "GND"), ("sv", "GND"), ("buz", "−"), ("led", "GND")], v33=[("rc", "3.3V")])
    return s


def sema_trafik():
    s = proje_kiti_oto("Trafik Lambası ve Yaya Butonu Kiti", "Arduino Nano + 5 LED + Buton + Buzzer — blogdaki kodla birebir uyumludur", "AETRAFIKPS",
                       ["Araç: kırmızı→D2, sarı→D3, yeşil→D4. Yaya: kırmızı→D5, yeşil→D6.", "Her LED 330 Ω dirençle seri; LED'in kısa bacağı GND'ye.",
                        "Buton D7 ile GND arasında: INPUT_PULLUP kullanıldığı için 10 kΩ direnç GEREKMEZ.", "Buzzer (+)→D8: yaya geçişinde sesli uyarı.", "Nano breadboard'un ortasına, iki yarıya basacak şekilde takılır."],
                       [("arac", "Araç lambası · 3 LED + 3×330 Ω", "", ["KIRMIZI", "SARI", "YEŞİL", "GND"], "led"), ("yaya", "Yaya lambası · 2 LED + 2×330 Ω", "", ["KIRMIZI", "YEŞİL", "GND"], "led"),
                        ("btn", "Buton", "Yaya isteği", ["SİNYAL", "GND"]), ("buz", "Buzzer", "5V Aktif", ["+", "−"])],
                       [("red", "D2", ("arac", "KIRMIZI")), ("ylw", "D3", ("arac", "SARI")), ("grn", "D4", ("arac", "YEŞİL")),
                        ("pnk", "D5", ("yaya", "KIRMIZI")), ("cyan", "D6", ("yaya", "YEŞİL")), ("blu", "D7", ("btn", "SİNYAL")), ("pur", "D8", ("buz", "+"))], kart="NANO")
    guc_hatti(s, [], [("arac", "GND"), ("yaya", "GND"), ("btn", "GND"), ("buz", "−")])
    return s


def sema_dfplayer(uno=False):
    """06.12.2026: DFPlayer Mini + 3W 8 ohm hoparlör + 1 kΩ direnç seti (AEDFPSET). Direnç D11→RX hattında gerçek parça olarak çizilir.
    uno=True: Arduino UNO dahil set (AEDFPUNOSET; UNO + DFPlayer + hoparlör + 1 kΩ + mini breadboard + jumper)."""
    if uno:
        baslik, alt, model = "Arduino UNO + DFPlayer Mini MP3 Seti", "Arduino UNO + DFPlayer Mini + 3W 8Ω Hoparlör + 1 kΩ + Breadboard + Kablolar", "AEDFPUNOSET"
        sd = "Micro SD (FAT32) köküne 0001.mp3, 0002.mp3 … şeklinde adlandırıp kopyalayın. Arduino UNO sete dahildir; Micro SD kart dahil değildir."
    else:
        baslik, alt, model = "DFPlayer Mini MP3 + Hoparlör Seti", "Arduino UNO + DFPlayer Mini + 3W 8Ω Hoparlör + 1 kΩ direnç — blogdaki kodla birebir uyumludur", "AEDFPSET"
        sd = "Micro SD (FAT32) köküne 0001.mp3, 0002.mp3 … şeklinde adlandırıp kopyalayın. Micro SD kart ve UNO kartı sete dahil değildir."
    s = proje_kiti_oto(baslik, alt, model,
                       ["D11 → 1 kΩ direnç → DFPlayer RX; DFPlayer TX → D10.", "Hoparlör uçları SPK_1 ve SPK_2'ye; yönü önemsiz.",
                        sd,
                        "Kütüphane: DFRobotDFPlayerMini (Kütüphane Yöneticisi).", "Seri Port Ekranı 9600: n sonraki, p önceki, + / − ses, 1–9 parça seç."],
                       [("dfp", "DFPlayer Mini", "MP3 Modülü", ["VCC", "RX", "TX", "GND", "SPK_1", "SPK_2"]),
                        ("hop", "Hoparlör", "3W · 8Ω", ["+", "−"])],
                       [("org", "D11", ("dfp", "RX")), ("cyan", "D10", ("dfp", "TX"))], y0=170)
    guc_hatti(s, [("dfp", "VCC")], [("dfp", "GND")])
    rx, ry, _ = s.pins[("dfp", "RX")]
    _direnc_yatay(s, 660, ry, "1k"); s.yazi(685, ry - 16, "1 kΩ", RENK["baslik"], 16, True, "middle")
    for (a1, b1, renk, vx) in (("SPK_1", "+", "pur", 765), ("SPK_2", "−", "brn", 752)):
        ya = s.pins[("dfp", a1)][1]; yb = s.pins[("hop", b1)][1]
        s.bagla(renk, ("dfp", a1), ("hop", b1), via=[(vx, ya), (vx, yb)])
    hx, hy, _ = s.pins[("hop", "+")]
    cy = (hy + s.pins[("hop", "−")][1]) / 2
    s.parts.append(f'<circle cx="880" cy="{cy}" r="26" fill="#2b2f36" stroke="#8a949e" stroke-width="4"/><circle cx="880" cy="{cy}" r="9" fill="#5c6672"/>')
    return s


# ---------------- SESLİ kitler (06.12.2026): kit + DFPlayer Mini + 3W 8Ω hoparlör + 1 kΩ ----------------
DFP_MOD = [("dfp", "DFPlayer Mini", "MP3 Modülü", ["VCC", "RX", "TX", "GND", "SPK_1", "SPK_2"]), ("hop", "Hoparlör", "3W · 8Ω", ["+", "−"])]


def sesli_kit(baslik, alt, model, notlar, moduller, teller, d_tx, d_rx, v5, gnd, v33=(), kart="UNO R3"):
    """d_tx: Arduino'da DFPlayer RX'e (1 kΩ üzerinden) giden pin; d_rx: DFPlayer TX'in geldiği pin."""
    teller = list(teller) + [("ylw", d_tx, ("dfp", "RX")), ("brn", d_rx, ("dfp", "TX"))]
    s = proje_kiti_oto(baslik, alt, model, notlar, list(moduller) + DFP_MOD, teller, kart=kart, y0=150 if len(moduller) < 4 else 140)
    guc_hatti(s, list(v5) + [("dfp", "VCC")], list(gnd) + [("dfp", "GND")], v33=v33)
    # 1 kΩ direnç: D_tx -> RX hattında, en geniş yatay boşluğa
    n = len(teller); serit = min(24, 215 / max(1, n)); lane = 540 + (n - 2) * serit
    ax, ay, _ = s.pins[("ard", d_tx)]; mx, my, _ = s.pins[("dfp", "RX")]
    if lane - ax >= 780 - lane:
        x = (ax + lane) / 2 - 25; y = ay
    else:
        x = (lane + 780) / 2 - 25; y = my
    _direnc_yatay(s, x, y, "1k"); s.yazi(x + 25, y - 15, "1 kΩ", RENK["baslik"], 15, True, "middle")
    for (a1, b1, renk, vx) in (("SPK_1", "+", "pur", 768), ("SPK_2", "−", "pnk", 757)):
        ya = s.pins[("dfp", a1)][1]; yb = s.pins[("hop", b1)][1]
        s.bagla(renk, ("dfp", a1), ("hop", b1), via=[(vx, ya), (vx, yb)])
    cy = (s.pins[("hop", "+")][1] + s.pins[("hop", "−")][1]) / 2
    s.parts.append(f'<circle cx="890" cy="{cy}" r="17" fill="#2b2f36" stroke="#8a949e" stroke-width="3"/><circle cx="890" cy="{cy}" r="6" fill="#5c6672"/>')
    return s


SD_NOT = "Micro SD (FAT32) içinde 'mp3' klasörüne hazır ses dosyalarını kopyalayın; SD kart dahil değildir."


def sema_alarm_ses():
    return sesli_kit("SESLİ Hareket Algılayan Alarm Kiti", "Arduino UNO + PIR + Röle + Buzzer + DFPlayer Mini + Hoparlör — blogdaki kodla birebir uyumludur", "AEHSPS-SES",
                     ["PIR OUT→D7, Röle IN→D8, Buzzer (+)→D9.", "DFPlayer: D11 → 1 kΩ → RX, TX → D10; hoparlör SPK_1/SPK_2.", SD_NOT,
                      "PIR ilk açılışta ~30 sn ısınır; hazır olunca sesli bildirir.", "Kütüphane: DFRobotDFPlayerMini."],
                     [("pir", "HC-SR501", "PIR Hareket Sensörü", ["VCC", "OUT", "GND"]), ("rol", "Röle Modülü", "Tek Kanal 5V", ["VCC", "IN", "GND"]), ("buz", "Buzzer", "5V Aktif", ["+", "−"])],
                     [("org", "D7", ("pir", "OUT")), ("blu", "D8", ("rol", "IN")), ("grn", "D9", ("buz", "+"))], "D11", "D10",
                     [("pir", "VCC"), ("rol", "VCC")], [("pir", "GND"), ("rol", "GND"), ("buz", "−")])


def sema_rtc_ses():
    return sesli_kit("SESLİ Dijital Saat & Takvim Kiti", "Arduino UNO + DS1302 + 16x2 LCD (I2C) + DFPlayer Mini + Hoparlör — saat başı sesli anons", "AERTCPS-SES",
                     ["DS1302: DAT→D4, CLK→D5, RST→D2. LCD SDA→A4, SCL→A5.", "DFPlayer: D11 → 1 kΩ → RX, TX → D10; hoparlör SPK_1/SPK_2.", SD_NOT,
                      "Her saat başı saati sesli söyler; Seri Port'tan 's' ile anında söyletilir.", "Kütüphaneler: Rtc by Makuna, LiquidCrystal I2C, DFRobotDFPlayerMini."],
                     [("rtc", "DS1302", "RTC Modülü", ["VCC", "GND", "CLK", "DAT", "RST"]), ("lcd", "16x2 LCD", "I2C Modüllü", ["GND", "VCC", "SDA", "SCL"])],
                     [("pnk", "D2", ("rtc", "RST")), ("org", "D4", ("rtc", "DAT")), ("cyan", "D5", ("rtc", "CLK")), ("blu", "A4", ("lcd", "SDA")), ("grn", "A5", ("lcd", "SCL"))], "D11", "D10",
                     [("rtc", "VCC"), ("lcd", "VCC")], [("rtc", "GND"), ("lcd", "GND")])


def sema_rfid_ses():
    return sesli_kit("SESLİ RFID Kartlı Akıllı Kilit Kiti", "Arduino UNO + RC522 + SG90 Servo + DFPlayer Mini + Hoparlör — blogdaki kodla birebir uyumludur", "AERFIDPS-SES",
                     ["RC522: SDA→D10, SCK→D13, MOSI→D11, MISO→D12, RST→D9; 3.3V ile beslenir!", "Servo sinyal→D6. DFPlayer: D3 → 1 kΩ → RX, TX → D2.", SD_NOT,
                      "Kart UID'sini Seri Port Ekranı'ndan okuyup koda yazın.", "Kütüphaneler: MFRC522, Servo, DFRobotDFPlayerMini."],
                     [("rc", "RC522", "RFID Okuyucu", ["3.3V", "RST", "GND", "MISO", "MOSI", "SCK", "SDA"]), ("sv", "SG90 Servo", "Kilit Kolu", ["SIG", "5V", "GND"])],
                     [("pur", "D9", ("rc", "RST")), ("grn", "D12", ("rc", "MISO")), ("pnk", "D11", ("rc", "MOSI")), ("blu", "D13", ("rc", "SCK")), ("org", "D10", ("rc", "SDA")), ("cyan", "D6", ("sv", "SIG"))], "D3", "D2",
                     [("sv", "5V")], [("rc", "GND"), ("sv", "GND")], v33=[("rc", "3.3V")])


def sema_park_ses():
    return sesli_kit("SESLİ Park Sensörü Proje Kiti", "Arduino UNO + HC-SR04 + Buzzer + 3 LED + DFPlayer Mini + Hoparlör — blogdaki kodla birebir uyumludur", "AEPARKPS-SES",
                     ["HC-SR04: TRIG→D9, ECHO→D10. Buzzer (+)→D8.", "LED'ler 330 Ω ile: yeşil→D5, mavi→D6, kırmızı→D7.", "DFPlayer: D3 → 1 kΩ → RX, TX → D2; hoparlör SPK_1/SPK_2.", SD_NOT,
                      "Bölge değişince 'Engel yaklaşıyor' / 'Dur, çok yakın' der."],
                     [("hc", "HC-SR04", "Mesafe Sensörü", ["VCC", "TRIG", "ECHO", "GND"]), ("buz", "Buzzer", "5V Aktif", ["+", "−"]),
                      ("led", "3 LED · her LED'e seri 330 Ω", "", ["YEŞİL", "MAVİ", "KIRMIZI", "GND"], "led")],
                     [("org", "D9", ("hc", "TRIG")), ("cyan", "D10", ("hc", "ECHO")), ("pnk", "D8", ("buz", "+")),
                      ("grn", "D5", ("led", "YEŞİL")), ("blu", "D6", ("led", "MAVİ")), ("red", "D7", ("led", "KIRMIZI"))], "D3", "D2",
                     [("hc", "VCC")], [("hc", "GND"), ("buz", "−"), ("led", "GND")])


def sema_radar_ses():
    return sesli_kit("SESLİ Radar ve Akıllı Çöp Kutusu Kiti", "Arduino UNO + HC-SR04 + SG90 Servo + DFPlayer Mini + Hoparlör — konuşan çöp kutusu", "AERADARPS-SES",
                     ["HC-SR04: TRIG→D10, ECHO→D11. Servo sinyal→D9.", "DFPlayer: D3 → 1 kΩ → RX, TX → D2; hoparlör SPK_1/SPK_2.", SD_NOT,
                      "Çöp kutusu kapak açılırken ve kapanırken konuşur.", "Kütüphaneler: Servo, DFRobotDFPlayerMini."],
                     [("hc", "HC-SR04", "Mesafe Sensörü", ["VCC", "TRIG", "ECHO", "GND"]), ("sv", "SG90 Servo", "Tarama / kapak", ["SIG", "5V", "GND"])],
                     [("org", "D10", ("hc", "TRIG")), ("cyan", "D11", ("hc", "ECHO")), ("pnk", "D9", ("sv", "SIG"))], "D3", "D2",
                     [("hc", "VCC"), ("sv", "5V")], [("hc", "GND"), ("sv", "GND")])


def sema_btev_ses():
    return sesli_kit("SESLİ Bluetooth Ev Otomasyonu Kiti", "Arduino UNO + HC-06 + 2 Röle + 3 LED + DFPlayer Mini + Hoparlör — sesli geri bildirim", "AEBTEVPS-SES",
                     ["HC-06 TXD→D2, RXD→D3. Röle 1→D7, Röle 2→D8. LED'ler 330 Ω ile D4, D5, D6.", "DFPlayer: A1 → 1 kΩ → RX, TX → A0; hoparlör SPK_1/SPK_2.", SD_NOT,
                      "Her komutta 'Lamba bir açıldı' gibi sesli geri bildirim verir.", "Röle çıkışına 220 V bağlantı yalnız eğitmen gözetiminde."],
                     [("bt", "HC-06", "Bluetooth Modülü", ["VCC", "GND", "TXD", "RXD"]), ("r1", "Röle 1", "Lamba / cihaz", ["VCC", "IN", "GND"]),
                      ("r2", "Röle 2", "Lamba / cihaz", ["VCC", "IN", "GND"]), ("led", "3 LED · her LED'e seri 330 Ω", "", ["KIRMIZI", "YEŞİL", "MAVİ", "GND"], "led")],
                     [("org", "D2", ("bt", "TXD")), ("cyan", "D3", ("bt", "RXD")), ("pnk", "D7", ("r1", "IN")), ("pur", "D8", ("r2", "IN")),
                      ("red", "D4", ("led", "KIRMIZI")), ("grn", "D5", ("led", "YEŞİL")), ("blu", "D6", ("led", "MAVİ"))], "A1", "A0",
                     [("bt", "VCC"), ("r1", "VCC"), ("r2", "VCC")], [("bt", "GND"), ("r1", "GND"), ("r2", "GND"), ("led", "GND")])


def sema_rfidlcd_ses():
    return sesli_kit("SESLİ RFID Kartlı Geçiş ve Yoklama Kiti", "Arduino UNO + RC522 + LCD + Servo + Buzzer + LED + DFPlayer Mini + Hoparlör", "AERFIDLCD-SES",
                     ["RC522: SDA→D10, SCK→D13, MOSI→D11, MISO→D12, RST→D9; 3.3V!", "LCD SDA→A4, SCL→A5. Servo→D6. Buzzer→D5. LED: yeşil D3, kırmızı D4.",
                      "DFPlayer: D8 → 1 kΩ → RX, TX → D7.", SD_NOT],
                     [("rc", "RC522", "RFID Okuyucu", ["3.3V", "RST", "GND", "MISO", "MOSI", "SCK", "SDA"]), ("lcd", "16x2 LCD", "I2C Modüllü", ["GND", "VCC", "SDA", "SCL"]),
                      ("sv", "SG90 Servo", "Kapı kilidi", ["SIG", "5V", "GND"]), ("buz", "Buzzer", "5V Aktif", ["+", "−"]), ("led", "2 LED · her LED'e seri 330 Ω", "", ["YEŞİL", "KIRMIZI", "GND"], "led")],
                     [("pur", "D9", ("rc", "RST")), ("grn", "D12", ("rc", "MISO")), ("pnk", "D11", ("rc", "MOSI")), ("blu", "D13", ("rc", "SCK")), ("org", "D10", ("rc", "SDA")),
                      ("cyan", "A4", ("lcd", "SDA")), ("brn", "A5", ("lcd", "SCL")), ("ylw", "D6", ("sv", "SIG")),
                      ("pnk", "D5", ("buz", "+")), ("grn", "D3", ("led", "YEŞİL")), ("red", "D4", ("led", "KIRMIZI"))], "D8", "D7",
                     [("lcd", "VCC"), ("sv", "5V")], [("rc", "GND"), ("lcd", "GND"), ("sv", "GND"), ("buz", "−"), ("led", "GND")], v33=[("rc", "3.3V")])


def sema_trafik_ses():
    return sesli_kit("SESLİ Trafik Lambası ve Yaya Butonu Kiti", "Arduino Nano + 5 LED + Buton + Buzzer + DFPlayer Mini + Hoparlör — sesli yaya geçidi", "AETRAFIKPS-SES",
                     ["Araç: kırmızı D2, sarı D3, yeşil D4. Yaya: kırmızı D5, yeşil D6 (330 Ω ile).", "Buton D7–GND (INPUT_PULLUP). Buzzer (+)→D8.",
                      "DFPlayer: D10 → 1 kΩ → RX, TX → D9; hoparlör SPK_1/SPK_2.", SD_NOT, "Görme engelli yayalar için 'Geçebilirsiniz' anonsu."],
                     [("arac", "Araç lambası · 3 LED + 3×330 Ω", "", ["KIRMIZI", "SARI", "YEŞİL", "GND"], "led"), ("yaya", "Yaya lambası · 2 LED + 2×330 Ω", "", ["KIRMIZI", "YEŞİL", "GND"], "led"),
                      ("btn", "Buton", "Yaya isteği", ["SİNYAL", "GND"]), ("buz", "Buzzer", "5V Aktif", ["+", "−"])],
                     [("red", "D2", ("arac", "KIRMIZI")), ("ylw", "D3", ("arac", "SARI")), ("grn", "D4", ("arac", "YEŞİL")),
                      ("pnk", "D5", ("yaya", "KIRMIZI")), ("cyan", "D6", ("yaya", "YEŞİL")), ("blu", "D7", ("btn", "SİNYAL")), ("pur", "D8", ("buz", "+"))], "D10", "D9",
                     [], [("arac", "GND"), ("yaya", "GND"), ("btn", "GND"), ("buz", "−")], kart="NANO")


# ---------------- ESP32 Wi-Fi setleri (23.11) ----------------
ESP_UST = (("VIN", 0.3), ("3V3", 0.52))


def sema_esp_ev():
    s = proje_kiti_oto("ESP32 Wi-Fi Akıllı Ev Kiti", "ESP32 + 2 Röle + DHT11 + PIR + Buzzer + 3 LED — telefondan, uygulamasız kontrol", "AEESPEVPS",
                       ["Röle 1 IN→G26, Röle 2 IN→G27; DHT11 DATA→G4; PIR OUT→G34.", "Buzzer (+)→G25. LED'ler 330 Ω ile: kırmızı G18, yeşil G19, mavi G21.",
                        "Röle ve PIR VIN'den (USB 5V), DHT11 3V3'ten beslenir.", "Telefon: 'AtolyeEv' ağına bağlan (şifre 12345678), tarayıcıda 192.168.4.1.",
                        "Röle çıkışına 220 V bağlantı yalnız eğitmen gözetiminde."],
                       [("r1", "Röle 1", "Lamba", ["VCC", "IN", "GND"]), ("r2", "Röle 2", "Fan", ["VCC", "IN", "GND"]),
                        ("dht", "DHT11", "Sıcaklık-Nem", ["VCC", "DATA", "GND"]), ("pir", "HC-SR501", "Hareket (PIR)", ["VCC", "OUT", "GND"]),
                        ("buz", "Buzzer", "Aktif", ["+", "−"]), ("led", "3 LED · her LED'e seri 330 Ω", "", ["KIRMIZI", "YEŞİL", "MAVİ", "GND"], "led")],
                       [("pnk", "G26", ("r1", "IN")), ("pur", "G27", ("r2", "IN")), ("org", "G4", ("dht", "DATA")), ("cyan", "G34", ("pir", "OUT")),
                        ("brn", "G25", ("buz", "+")), ("red", "G18", ("led", "KIRMIZI")), ("grn", "G19", ("led", "YEŞİL")), ("blu", "G21", ("led", "MAVİ"))],
                       kart="ESP32 DevKit · 30 pin", ust=ESP_UST)
    guc_hatti(s, [("r1", "VCC"), ("r2", "VCC"), ("pir", "VCC")], [("r1", "GND"), ("r2", "GND"), ("dht", "GND"), ("pir", "GND"), ("buz", "−"), ("led", "GND")],
              v33=[("dht", "VCC")], v5ad="VIN", v33ad="3V3")
    return s


def sema_esp_hava():
    s = proje_kiti_oto("ESP32 Wi-Fi Hava İstasyonu Kiti", "ESP32 + DHT11 + 16x2 LCD (I2C) + LDR + Buzzer — ölçümler LCD'de ve telefonda", "AEESPHAVAPS",
                       ["DHT11 DATA→G4; LCD SDA→G21, SCL→G22; Buzzer (+)→G25.", "LDR gerilim bölücü: 3V3→LDR→G34→10 kΩ→GND (orta nokta G34).",
                        "LCD VIN'den (5V), DHT11 ve LDR 3V3'ten beslenir.", "LCD adresi 0x27 değilse 0x3F deneyin; yazı soluksa arkadaki mavi trimpotu çevirin.",
                        "Telefon: 'AtolyeHava' ağına bağlan (şifre 12345678), tarayıcıda 192.168.4.1."],
                       [("dht", "DHT11", "Sıcaklık-Nem", ["VCC", "DATA", "GND"]), ("lcd", "16x2 LCD", "I2C Modüllü", ["GND", "VCC", "SDA", "SCL"]),
                        ("ldr", "LDR + 10 kΩ gerilim bölücü", "", ["3V3", "ORTA", "GND"], "ldr"), ("buz", "Buzzer", "Sıcaklık alarmı", ["+", "−"])],
                       [("org", "G4", ("dht", "DATA")), ("blu", "G21", ("lcd", "SDA")), ("grn", "G22", ("lcd", "SCL")), ("cyan", "G34", ("ldr", "ORTA")), ("pnk", "G25", ("buz", "+"))],
                       kart="ESP32 DevKit · 30 pin", ust=ESP_UST)
    guc_hatti(s, [("lcd", "VCC")], [("dht", "GND"), ("lcd", "GND"), ("ldr", "GND"), ("buz", "−")], v33=[("dht", "VCC"), ("ldr", "3V3")], v5ad="VIN", v33ad="3V3")
    return s


def sema_esp_robot(wd2=False):
    """wd2=True: 15.12 ESP32 2WD robot (AEESP2WD-LI) — kod/pinler 4WD ile aynı, yalnız 2 motor."""
    global W4
    W4 = not wd2
    try:
        s = Sema("ESP32 Wi-Fi Kontrollü " + ("2WD" if wd2 else "4WD") + " Robot Kiti", ("2WD" if wd2 else "4WD") + " Şasi + ESP32 + L298N + HC-SR04 + SG90 + Pil Grubu — telefonda joystick, otomatik engelden kaçma", "AEESP2WD-LI" if wd2 else "AEESP4WD-LI",
                 ["L298N: ENA→G14, IN1→G27, IN2→G26, IN3→G25, IN4→G33, ENB→G32 (ENA/ENB jumper'ı çıkarılır).",
                  "HC-SR04: TRIG→G5; ECHO 5V verir → 10 kΩ + 2×10 kΩ bölücüyle G18'e.",
                  "Servo sinyal (turuncu)→G13.",
                  "Pil + → L298N +12V. L298N 5V çıkışı → ESP32 VIN, HC-SR04 ve servo (5V jumper takılı).",
                  "Telefon: 'AtolyeRobot' ağı (şifre 12345678) → 192.168.4.1.",
                  "Kod yüklerken pil şalterini kapatın; GND'ler ortak."])
        X = ARD_X
        L298_Y = 270
        sag = []
        for n, inn in (("G14", "ENA"), ("G27", "IN1"), ("G26", "IN2"), ("G25", "IN3"), ("G33", "IN4"), ("G32", "ENB")):
            o = {"ENA": 0.13, "IN1": 0.28, "IN2": 0.41, "IN3": 0.54, "IN4": 0.67, "ENB": 0.82}[inn]
            sag.append((n, (L298_Y + 320 * o - 280) / 380))
        arduino(s, x=X, y=280, pins_r=tuple(sag), pins_l=(("G5", 0.3), ("G18", 0.46), ("G13", 0.7)), pins_t=(("VIN", 0.5),), pins_b=(("GND", 0.5),), kart="ESP32 DevKit · 30 pin")
        l298n(s, x=L298_X, y=L298_Y, bes_kullan=True, en_jumper=False)
        s.parts.pop()   # "(sensör beslemesi)" yazısı +5V etiketine biniyor: aşağı al
        s.yazi(L298_X + 300, L298_Y + 370, "+5V → ESP32 + sensörler", RENK["red"], 15, True, "middle")
        motorlar(s, x=L298_X + 430)
        renk = {"ENA": "ylw", "IN1": "org", "IN2": "grn", "IN3": "blu", "IN4": "pur", "ENB": "brn"}
        for (n, _), inn in zip(sag, ("ENA", "IN1", "IN2", "IN3", "IN4", "ENB")):
            s.bagla(renk[inn], ("ard", n), ("l298", inn), via=[])
        s.bagla("red", ("l298", "OUT1"), ("mA", ""), via=[]); s.bagla("blk", ("l298", "OUT2"), ("mA", " "), via=[])
        s.bagla("red", ("l298", "OUT3"), ("mB", ""), via=[]); s.bagla("blk", ("l298", "OUT4"), ("mB", " "), via=[])
        for ana, ikinci in ((("mA", "mA2"), ("mB", "mB2")) if W4 else ()):
            for pin, r, dx in (("", "red", -22), (" ", "blk", -10)):
                ax, ay, _ = s.pins[(ana, pin)]; bx, by, _ = s.pins[(ikinci, pin)]
                s.tel(r, [(ax, ay), (ax + dx, ay), (ax + dx, by), (bx, by)]); s.dugum(bx, by, r); s.dugum(ax + dx, ay, r)
        # modüller (solda)
        s.kutu("sr", 30, 300, 190, 150, RENK["lacivert"], "HC-SR04", "Ultrasonik", pins=(("VCC", "t", 0.3), ("GND", "t", 0.75), ("TRIG", "r", 0.42), ("ECHO", "r", 0.72)), font=22, hiza="sol")
        s.kutu("sv", 30, 540, 190, 120, RENK["lacivert"], "SG90", "Servo", pins=(("SIG", "r", 0.4), ("5V", "b", 0.3), ("GND", "b", 0.75)), font=24, hiza="sol")
        g5 = s.pins[("ard", "G5")][1]; g18 = s.pins[("ard", "G18")][1]; g13 = s.pins[("ard", "G13")][1]
        s.bagla("ylw", ("sr", "TRIG"), ("ard", "G5"), via=[(255, 363), (255, g5)])
        s.bagla("cyan", ("sr", "ECHO"), ("ard", "G18"), via=[(240, 408), (240, g18)])
        s.etiket(30, 468, "ECHO: 10k + 2×10k bölücü", 222)
        s.bagla("pur", ("sv", "SIG"), ("ard", "G13"), via=[(255, 588), (255, g13)])
        # pil
        s.pil("pil", 540, 770, 280, 100)
        px, py, _ = s.pins[("pil", "+")]
        s.tel("red", [(px, py), (px, 720), (L298_X + 50, 720), (L298_X + 50, 590)]); s.dugum(L298_X + 50, 590, "red")
        s.yazi(592, 711, "Pil + → L298N +12V", RENK["red"], 16, True)
        # 5V hattı: L298N +5V → ESP32 VIN, HC-SR04 VCC, servo 5V
        vx = L298_X + 229.6
        s.tel("red", [(vx, 590), (vx, 690), (12, 690), (12, 215), (X + 150, 215), (X + 150, 280)]); s.dugum(X + 150, 280, "red")
        s.yazi(X + 170, 207, "L298N 5V çıkışı → ESP32 VIN · HC-SR04 · Servo", RENK["red"], 17, True)
        hx, hy, _ = s.pins[("sr", "VCC")]; s.tel("red", [(hx, hy), (hx, 215)]); s.dugum(hx, 215, "red")
        vx2, vy2, _ = s.pins[("sv", "5V")]; s.tel("red", [(vx2, vy2), (vx2, 690)]); s.dugum(vx2, 690, "red")
        # GND
        nx, ny, _ = s.pins[("pil", "-")]
        s.tel("blk", [(nx, ny), (nx, 905), (30, 905)]); s.tel("blk", [(nx, 905), (L298_X + 140, 905), (L298_X + 140, 590)]); s.dugum(L298_X + 140, 590, "blk")
        s.tel("blk", [(X + 150, 660), (X + 150, 905)]); s.dugum(X + 150, 905, "blk"); s.dugum(L298_X + 140, 905, "blk")
        gx, gy, _ = s.pins[("sr", "GND")]; s.tel("blk", [(gx, gy), (gx, 250), (270, 250), (270, 905)]); s.dugum(270, 905, "blk")
        sx, sy, _ = s.pins[("sv", "GND")]; s.tel("blk", [(sx, sy), (sx, 905)]); s.dugum(sx, 905, "blk")
        s.yazi(40, 935, "GND", RENK["baslik"], 22, True); s.yazi(850, 945, "ORTAK GND HATTI", RENK["baslik"], 19, True, "middle")
    finally:
        W4 = False
    return s


# 27.12.2026 (kullanıcı): TP4056 Type-C + tekli 18650 — yalnız şarj ve çalışan sistem (motor + LED + anahtar)
def _tp4056(s, x, y, k=1.0, vurgu=("B+", "B-")):
    """Modül üstten: Type-C solda, OUT+ B+ B− OUT− uçları sağ kenarda (üstten alta, gerçek kartla aynı sıra)."""
    w, h = 460 * k, 290 * k; q = s.parts
    q.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#114c9e" stroke="#0b356f" stroke-width="3"/>')
    q.append(f'<rect x="{x - 26 * k}" y="{y + 70 * k}" width="{125 * k}" height="{150 * k}" rx="{16 * k}" fill="#cfd5dc" stroke="#7d8894" stroke-width="3"/><rect x="{x - 26 * k}" y="{y + 88 * k}" width="{12 * k}" height="{114 * k}" rx="{5 * k}" fill="#2b2f36"/>')
    q.append(f'<text x="{x + 40 * k}" y="{y + 152 * k}" text-anchor="middle" font-size="{21 * k:.0f}" font-weight="800" fill="#2b2f36">Type-C</text>')
    for cx, cy, cw, ch in ((190, 105, 92, 80), (318, 146, 50, 66), (322, 60, 42, 50)):
        q.append(f'<rect x="{x + cx * k}" y="{y + cy * k}" width="{cw * k}" height="{ch * k}" rx="4" fill="#16181b"/>')
        for i in range(4):
            for yy in (cy - 9, cy + ch): q.append(f'<rect x="{x + (cx + 6 + i * (cw - 12) / 3.4) * k:.1f}" y="{y + yy * k}" width="{7 * k}" height="{9 * k}" fill="#cfd5dc"/>')
    for cx, r, ad in ((150, "#ff3b30", "şarj"), (232, "#3f8cff", "doldu")):
        q.append(f'<rect x="{x + cx * k}" y="{y + 18 * k}" width="{40 * k}" height="{22 * k}" rx="4" fill="{r}" stroke="#fff" stroke-width="2"/><text x="{x + (cx + 20) * k}" y="{y + 60 * k}" text-anchor="middle" font-size="{16 * k:.0f}" fill="#dbe8ff">{ad}</text>')
    q.append(f'<text x="{x + 205 * k}" y="{y + 262 * k}" text-anchor="middle" font-size="{34 * k:.0f}" font-weight="800" fill="#fff">TP4056</text>')
    for ad, oy in (("OUT+", 0.12), ("B+", 0.36), ("B-", 0.64), ("OUT-", 0.88)):
        py = y + h * oy; on = ad in vurgu
        q.append(f'<rect x="{x + w - 34 * k}" y="{py - 17 * k}" width="{34 * k}" height="{34 * k}" fill="#d5dae0" stroke="#8b95a1" stroke-width="2"/><circle cx="{x + w - 17 * k}" cy="{py}" r="{7 * k}" fill="#20252c"/>')
        q.append(f'<text x="{x + w - 44 * k}" y="{py + 9 * k}" text-anchor="end" font-size="{(26 if on else 22) * k:.0f}" font-weight="800" fill="{"#ffe14a" if on else "#cfe0ff"}">{ad.replace("-", "−")}</text>')
        s.pins[("tp", ad)] = (x + w - 17 * k, py, "r")


def _yuva18650(s, x, y, w=470, h=120):
    """Tekli yuva + pil, üstten. Çıkıntılı uç = artı (sol), yay = eksi (sağ). Kablolar yuvanın iki ucundan."""
    q = s.parts; q.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#1b1b1e"/>')
    q.append(f'<rect x="{x + 34}" y="{y + 40}" width="16" height="{h - 80}" rx="4" fill="#cfd5dc"/><rect x="{x + 48}" y="{y + 16}" width="{w - 112}" height="{h - 32}" rx="14" fill="#15803d"/><rect x="{x + 48}" y="{y + 16}" width="52" height="{h - 32}" rx="14" fill="#f7c52b"/>')
    d = f"M {x + w - 62} {y + h / 2}" + "".join(f" L {x + w - 58 + i * 7} {y + h / 2 + (26 if i % 2 else -26)}" for i in range(6)); q.append(f'<path d="{d}" fill="none" stroke="#cfd5dc" stroke-width="4" stroke-linejoin="round"/>')
    q.append(f'<text x="{x + 74}" y="{y + h / 2 + 15}" text-anchor="middle" font-size="46" font-weight="800" fill="#c21d1d">+</text><text x="{x + w - 88}" y="{y + h / 2 + 14}" text-anchor="middle" font-size="46" font-weight="800" fill="#fff">−</text>')
    q.append(f'<text x="{x + w / 2 - 6}" y="{y + h / 2 + 10}" text-anchor="middle" font-size="{28 if w > 450 else 23}" font-weight="800" fill="#fff">18650 Li-ion 3,7 V</text>')
    s.pins[("yv", "+")] = (x, y + h / 2, "l"); s.pins[("yv", "-")] = (x + w, y + h / 2, "r")


def sema_tp4056_sarj():
    s = Sema("TP4056 ile Tekli 18650 Şarj Devresi", "TP4056 Type-C şarj modülü + tekli 18650 pil yuvası — yalnız şarj için 2 kablo yeter", "AESARJKT1",
             ["Kırmızı kablo → B+, siyah kablo → B−. İkisi de lehimlenir.", "OUT+ ve OUT− uçları yalnız şarj için boş kalır.", "Lehim yaparken yuvada pil olmasın; pili ters takmayın.",
              "Kırmızı ışık: şarj oluyor. Diğer ışık: pil doldu.", "Yalnız TEK hücreli 3,7 V Li-ion / Li-Po pil içindir."])
    _tp4056(s, 300, 330, 1.15); _yuva18650(s, 1010, 330)
    s.tel("koyu", [(80, 497), (262, 497)], 22); s.parts.append('<rect x="196" y="450" width="74" height="94" rx="14" fill="#f4f4f6" stroke="#9aa5b1" stroke-width="3"/>')
    s.yazi(60, 440, "Telefon şarj aleti", RENK["baslik"], 21, True); s.yazi(60, 466, "5 V, Type-C", RENK["gri"], 18)
    ax, ay, _ = s.pins[("tp", "B+")]; bx, by, _ = s.pins[("yv", "+")]; s.tel("red", [(ax, ay), (930, ay), (930, by), (bx, by)], 8); s.dugum(ax, ay, "red"); s.dugum(bx, by, "red")
    ax, ay, _ = s.pins[("tp", "B-")]; bx, by, _ = s.pins[("yv", "-")]; s.tel("blk", [(ax, ay), (930, ay), (930, 600), (1530, 600), (1530, by), (bx, by)], 8); s.dugum(ax, ay, "blk"); s.dugum(bx, by, "blk")
    s.yazi(1245, 310, "Tekli 18650 pil yuvası", RENK["baslik"], 24, True, "middle"); s.yazi(565, 310, "TP4056 Type-C şarj modülü", RENK["baslik"], 24, True, "middle")
    s.etiket(850, 352, "KIRMIZI → B+", 146); s.etiket(1160, 612, "SİYAH → B−", 140)
    for i, (r, a, b) in enumerate((("red", "Kırmızı kablo", "yuvanın artı ucu → B+"), ("blk", "Siyah kablo", "yuvanın yaylı eksi ucu → B−"))):
        s.tel(r, [(70, 790 + i * 52), (150, 790 + i * 52)], 9); s.yazi(170, 797 + i * 52, a, RENK["baslik"], 23, True); s.yazi(345, 797 + i * 52, b, RENK["gri"], 22)
    s.yazi(70, 740, "Kablo listesi", RENK["baslik"], 26, True)
    return s


def sema_tp4056_sistem():
    s = Sema("TP4056 ile Şarjlı Motor + LED Devresi", "TP4056 Type-C + tekli 18650 + açma/kapama anahtarı + 3–6 V motor + LED — tek pille çalışır, Type-C ile şarj olur", "TP4056",
             ["Pil B+ / B− uçlarına, motor ve LED OUT+ / OUT− uçlarına.", "Motor ve LED paralel: anahtar ikisini birlikte açar.", "LED'e 330 Ω direnç şart; uzun bacak dirence gelir.",
              "Şarj ederken anahtarı kapatın.", "İlk takışta çıkış yoksa Type-C kabloyu bir kez takın.", "Çıkış pil gerilimidir (3–4,2 V), 5 V değildir."])
    _tp4056(s, 130, 420, 1.0, ("OUT+", "B+", "B-", "OUT-")); _yuva18650(s, 760, 505, 440, 110)
    s.tel("koyu", [(24, 565), (70, 565)], 16); s.parts.append('<rect x="56" y="524" width="50" height="82" rx="12" fill="#f4f4f6" stroke="#9aa5b1" stroke-width="3"/>'); s.yazi(18, 500, "5 V şarj", RENK["gri"], 18, True)
    P = lambda a, b: s.pins[(a, b)][:2]
    ax, ay = P("tp", "B+"); bx, by = P("yv", "+"); s.tel("red", [(ax, ay), (690, ay), (690, by), (bx, by)], 6); s.dugum(ax, ay, "red"); s.dugum(bx, by, "red")
    ax, ay = P("tp", "B-"); bx, by = P("yv", "-"); s.tel("blk", [(ax, ay), (690, ay), (690, 645), (1235, 645), (1235, by), (bx, by)], 6); s.dugum(ax, ay, "blk"); s.dugum(bx, by, "blk")
    s.yazi(980, 494, "Tekli 18650 pil yuvası", RENK["baslik"], 21, True, "middle"); s.yazi(360, 738, "TP4056 Type-C şarj modülü", RENK["baslik"], 21, True, "middle")
    # + hattı: OUT+ → anahtar → düğüm → motor / direnç+LED
    ax, ay = P("tp", "OUT+"); s.kutu("sw", 700, 175, 170, 95, RENK["koyu"], "ANAHTAR", "açma / kapama", pins=(("", "l", 0.5), (" ", "r", 0.5)), font=24); gy = 222.5
    s.tel("red", [(ax, ay), (630, ay), (630, gy), (700, gy)], 6); s.dugum(ax, ay, "red"); s.dugum(700, gy, "red")
    s.kutu("mot", 1130, 170, 190, 105, RENK["lacivert"], "MOTOR", "3–6 V DC", pins=(("+", "l", 0.5), ("−", "r", 0.5)), font=26)
    s.tel("red", [(870, gy), (1130, gy)], 6); s.dugum(870, gy, "red"); s.dugum(960, gy, "red"); s.dugum(1130, gy, "red")
    ly = 380; s.tel("red", [(960, gy), (960, ly), (1010, ly)], 6); _direnc_yatay(s, 1010, ly); s.tel("red", [(1060, ly), (1165, ly)], 6)
    s.parts.append(f'<circle cx="1190" cy="{ly}" r="30" fill="#ffe3e0" stroke="{RENK["red"]}" stroke-width="3"/>'); _led_sembol(s, 1180, ly, "#e53935")
    s.yazi(1035, ly - 20, "330 Ω", RENK["baslik"], 20, True, "middle"); s.yazi(1250, ly - 28, "LED", RENK["baslik"], 22, True); s.yazi(1118, ly + 30, "uzun +", RENK["red"], 16, True, "middle"); s.yazi(1262, ly + 30, "kısa −", RENK["blk"], 16, True, "middle")
    s.tel("blk", [(1202, ly), (1430, ly)], 6); s.dugum(1430, ly, "blk")
    ax, ay = P("tp", "OUT-"); s.tel("blk", [(1320, gy), (1430, gy), (1430, 665), (650, 665), (650, ay), (ax, ay)], 6); s.dugum(1320, gy, "blk"); s.dugum(ax, ay, "blk")
    s.parts.append('<circle cx="1510" cy="222" r="46" fill="#1b1b1d"/><circle cx="1510" cy="222" r="26" fill="#f6c20a"/><circle cx="1510" cy="222" r="8" fill="#fff"/><path d="M 1470 160 A 74 74 0 0 1 1556 164" fill="none" stroke="#1c7c46" stroke-width="6" stroke-linecap="round"/><polygon points="1548,150 1570,172 1542,176" fill="#1c7c46"/>')
    s.etiket(640, 300, "OUT+ → anahtar"); s.etiket(700, 674, "motor ve LED → OUT−", 200)
    s.yazi(60, 790, "Kablo listesi", RENK["baslik"], 24, True)
    for i, (r, t) in enumerate((("red", "Yuva kırmızı → B+"), ("blk", "Yuva siyah → B−"), ("red", "OUT+ → anahtar 1. bacak"))): s.tel(r, [(60, 825 + i * 40), (115, 825 + i * 40)], 7); s.yazi(130, 832 + i * 40, t, RENK["baslik"], 20)
    for i, (r, t) in enumerate((("red", "Anahtar 2. bacak → motor"), ("red", "Anahtar 2. bacak → 330 Ω → LED uzun bacak"), ("blk", "Motor ve LED kısa bacak → OUT−"))): s.tel(r, [(470, 825 + i * 40), (525, 825 + i * 40)], 7); s.yazi(540, 832 + i * 40, t, RENK["baslik"], 20)
    return s


SEMALAR = {
    "tp4056-sarj": sema_tp4056_sarj, "tp4056-sistem": sema_tp4056_sistem,
    "ir-robot": sema_ir, "cizgi-robot": sema_cizgi,
    "bluetooth-robot": sema_bt, "engelden-kacan-robot": sema_engel, "3u1-robot": sema_3u1, "4u1-robot": lambda: sema_3u1(dort=True),
    "dht11-lcd-kiti": sema_dht, "rtc-lcd-kiti": sema_rtc, "pir-alarm-kiti": sema_alarm,
    "rfid-kilit-kiti": sema_rfid, "step-motor-kiti": sema_step,
    "park-sensoru-kiti": sema_park, "radar-cop-kutusu-kiti": sema_radar, "akilli-fan-kiti": sema_fan,
    "gunes-takip-kiti": sema_gunes, "esp32-akilli-ev-kiti": sema_esp_ev, "esp32-hava-istasyonu-kiti": sema_esp_hava, "esp32-wifi-robot-kiti": sema_esp_robot, "esp32-wifi-2wd-robot-kiti": lambda: sema_esp_robot(wd2=True), "bluetooth-ev-kiti": sema_btev, "rfid-yoklama-kiti": sema_rfidlcd, "trafik-lambasi-kiti": sema_trafik, "dfplayer-hoparlor-seti": sema_dfplayer, "dfplayer-uno-seti": lambda: sema_dfplayer(uno=True),
    "sesli-pir-alarm-kiti": sema_alarm_ses, "sesli-rtc-saat-kiti": sema_rtc_ses, "sesli-rfid-kilit-kiti": sema_rfid_ses, "sesli-park-sensoru-kiti": sema_park_ses,
    "sesli-radar-cop-kutusu-kiti": sema_radar_ses, "sesli-bluetooth-ev-kiti": sema_btev_ses, "sesli-rfid-yoklama-kiti": sema_rfidlcd_ses, "sesli-trafik-lambasi-kiti": sema_trafik_ses,
    "mini-vantilator-seti": sema_vantilator, "fen-deney-seti": sema_fen, "temel-devre-seti": sema_temel,
}


MODEL4 = {"ir-robot": "AE4WDIRRAK-LI", "bluetooth-robot": "AE4WDHC06-LI", "engelden-kacan-robot": "AE4WDEKRBT-LI",
          "cizgi-robot": "AE4WDCIZGI-LI", "3u1-robot": "AE4WD3IN1-LI", "4u1-robot": "AE4WD4IN1-LI"}


def sema_4wd(ad):
    global W4, AA
    W4, AA = True, False
    try:
        s = SEMALAR[ad]()
    finally:
        W4 = False
    s.baslik = "4WD " + s.baslik
    s.altbaslik = s.altbaslik.replace("2WD Şasi", "4WD Şasi")
    if "4WD" not in s.altbaslik:
        s.altbaslik = "4WD Şasi · " + s.altbaslik
    s.model = MODEL4[ad]
    s.notlar = ["4WD: aynı taraftaki iki motor L298N'in aynı çıkışına paralel bağlanır; kod 2WD ile aynıdır."] + list(s.notlar)
    import textwrap
    kalan, satir = [], 0
    for n in s.notlar:          # notlar kutusu taşmasın: en fazla 10 satır
        k = len(textwrap.wrap(n, 52))
        if satir + k > 10:
            break
        kalan.append(n); satir += k
    s.notlar = kalan
    return s


def sema_genel(ad):
    """Blog için pil türünden bağımsız tek şema (AA ve 18650 setler aynı bağlanır): gerilim yazmaz."""
    global AA
    AA = False
    s = SEMALAR[ad]()
    import re as _re
    s.altbaslik = (s.altbaslik.replace("18650 Pil Yuvası", "Pil Grubu").replace("+ 18650 ", "+ Pil Grubu ")
                   .replace("— 18650;", "— Pil Grubu;"))
    s.model = s.model[:-3] + " / " + s.model if s.model.endswith("-LI") else s.model
    s.notlar = [_re.sub(r"\s*\((?:6V|7\.4V)[^)]*\)", "", n) for n in s.notlar]
    import textwrap
    kalan, satir = [], 0
    for n in s.notlar:          # notlar kutusu taşmasın: en fazla 10 satır
        k = len(textwrap.wrap(n, 52))
        if satir + k > 10:
            break
        kalan.append(n); satir += k
    s.notlar = kalan
    return s


def py_temizle(svg: str) -> str:
    """Pazaryeri sürümü: site adresi, IP/şifre, 'blogdaki kod', yasaklı 'bölücü', başka marka adı çıkar."""
    import re as _re
    for a, b in [(" · atolyeelektronik.com", ""), (" — blogdaki kodla birebir uyumludur", ""), (", blogdaki kodla birebir uyumludur", ""), (" — blogdaki kodla uyumludur", ""), (" — blogdaki kodla uyumlu", ""),
                 ("gerilim bölücü", "bağlantısı"), ("bölücüyle", "direnç devresiyle"), ("bölücü", "direnç devresi"),
                 ("Arduino UNO", "UNO R3"), ("Arduino Uno", "UNO R3"), ("Arduino Nano", "Nano"), ("Arduino'yu", "kartı"),
                 (">Arduino<", ">Kart<"), ("Arduino ", "kart "), ("(şifre 1234 / 0000)", "(eşleşme kodu 1234 / 0000)")]:
        svg = svg.replace(a, b)
    svg = _re.sub(r"\s*—\s*blog[^<]*", "", svg)
    for a, b in [("Arduino Bluetooth Controller", "Bluetooth Controller"), ("• Arduino", "• Kart"), ("Arduino'dan", "karttan"), ("Arduino'ya", "karta"), ("Arduino'nun", "kartın"), ("Arduino,", "Kart,"),
                 ("Arduino", "kart"), ("şifresi", "kodu"), ("kodu blogda", "kodu rehberde"), ("blogda", "rehberde"), ("blog", "rehber")]:
        svg = svg.replace(a, b)
    return svg


# 15.12.2026 (kullanıcı): basılı A4 şemadaki karekod, robotun/projenin AYNI ADLI blog yazısına gider
# (ortak karekoddan robot aramasınlar). Yalnız PDF'te, şemanın altındaki boş şeritte; web JPG değişmez.
# AA pilli 2WD şemaları 2WD yazısına gider (kod aynı). Yeni robot şeması eklerken buraya da ekle.
BLOG = "https://atolyeelektronik.com/blogs/haberler/"
QR_BLOG = {
    "ir-robot": "kumandayla-kontrol-edilen-robot-araba-nasil-yapilir",
    "bluetooth-robot": "bluetooth-ile-kontrol-edilen-robot-nasil-yapilir",
    "engelden-kacan-robot": "engelden-kacan-robot-nasil-yapilir-hc-sr04-servo-l298n",
    "cizgi-robot": "cizgi-izleyen-robot-araba-nasil-yapilir",
    "3u1-robot": "3u-1-arada-robot-kiti-bluetooth-kumanda-ve-engelden-kacma-tek-kodda",
    "4u1-robot": "4u-1-arada-robot-kiti-bluetooth-kumanda-engel-ve-cizgi-izleme-tek-kodda",
    "ir-robot-4wd": "4wd-ir-kumandali-robot-araba-nasil-yapilir",
    "bluetooth-robot-4wd": "4wd-bluetooth-kontrollu-robot-araba-nasil-yapilir",
    "engelden-kacan-robot-4wd": "4wd-engelden-kacan-robot-araba-nasil-yapilir",
    "cizgi-robot-4wd": "4wd-cizgi-izleyen-robot-araba-nasil-yapilir",
    "3u1-robot-4wd": "4wd-3u-1-arada-robot-kiti-bluetooth-kumanda-ve-engelden-kacma-tek-kodda",
    "4u1-robot-4wd": "4wd-4u-1-arada-robot-kiti-bluetooth-kumanda-engel-ve-cizgi-izleme-tek-kodda",
    "esp32-wifi-robot-kiti": "esp32-ile-wifi-kontrollu-4wd-robot-nasil-yapilir",
    "esp32-wifi-2wd-robot-kiti": "esp32-ile-wifi-kontrollu-2wd-robot-nasil-yapilir",
    # 15.12 (kullanıcı): tüm proje setleri de kendi yazısına
    "esp32-akilli-ev-kiti": "esp32-ile-wifi-akilli-ev-nasil-yapilir",
    "esp32-hava-istasyonu-kiti": "esp32-ile-wifi-hava-istasyonu-nasil-yapilir",
    "akilli-fan-kiti": "arduino-ile-akilli-fan-termostat",
    "bluetooth-ev-kiti": "arduino-ile-bluetooth-ev-otomasyonu",
    "gunes-takip-kiti": "arduino-ile-gunes-takip-sistemi",
    "park-sensoru-kiti": "arduino-ile-park-sensoru-nasil-yapilir",
    "radar-cop-kutusu-kiti": "arduino-ile-radar-ve-akilli-cop-kutusu",
    "rfid-yoklama-kiti": "arduino-ile-rfid-kartli-gecis-ve-yoklama",
    "rfid-kilit-kiti": "rfid-kartli-akilli-kilit-sistemi-nasil-kurulur",
    "trafik-lambasi-kiti": "arduino-nano-ile-trafik-lambasi-ve-yaya-butonu",
    "pir-alarm-kiti": "pir-sensorlu-hareket-algilayan-alarm-sistemi-nasil-yapilir",
    "dht11-lcd-kiti": "arduino-ile-mini-hava-istasyonu-nasil-yapilir",
    "rtc-lcd-kiti": "arduino-ile-dijital-saat-ve-takvim-projesi-nasil-yapilir",
    "step-motor-kiti": "step-motor-ile-hassas-konumlandirma-nasil-yapilir",
    "dfplayer-hoparlor-seti": "arduino-ile-mp3-calma-dfplayer-mini-hoparlor",
    "dfplayer-uno-seti": "arduino-ile-mp3-calma-dfplayer-mini-hoparlor",
    "sesli-park-sensoru-kiti": "arduino-ile-sesli-park-sensoru",
    "sesli-radar-cop-kutusu-kiti": "arduino-ile-sesli-akilli-cop-kutusu",
    "sesli-rfid-yoklama-kiti": "arduino-ile-sesli-rfid-yoklama-sistemi",
    "sesli-bluetooth-ev-kiti": "arduino-ile-sesli-bluetooth-ev-otomasyonu",
    "sesli-trafik-lambasi-kiti": "arduino-nano-ile-sesli-trafik-lambasi",
    "sesli-pir-alarm-kiti": "arduino-ile-sesli-hareket-alarmi",
    "sesli-rtc-saat-kiti": "arduino-ile-sesli-dijital-saat-takvim",
    "sesli-rfid-kilit-kiti": "arduino-ile-sesli-rfid-akilli-kilit",
    # kodsuz fen setleri: ayrı yazı yok, ortak fen deneyleri yazısı
    "fen-deney-seti": "breadboardda-ilk-devre-pil-anahtar-motor-ve-ampulle-fen-deneyleri",
    "temel-devre-seti": "breadboardda-ilk-devre-pil-anahtar-motor-ve-ampulle-fen-deneyleri",
    "mini-vantilator-seti": "breadboardda-ilk-devre-pil-anahtar-motor-ve-ampulle-fen-deneyleri",
}
KODSUZ = {"fen-deney-seti", "temel-devre-seti", "mini-vantilator-seti"}


# 20.12 (kullanıcı): videosu olan projelerin şemasına ikinci karekod = kurulum videosu.
# Adres sitedeki kısa yönlendirme (content/kisa_linkler.json); video değişirse yalnız yönlendirme güncellenir, baskı geçerli kalır.
QR_VIDEO = {"ir-robot": "video-ir", "bluetooth-robot": "video-bt", "engelden-kacan-robot": "video-engel",
            "dht11-lcd-kiti": "video-nem", "rtc-lcd-kiti": "video-saat"}


def _qr_svg(url, boy=150):
    import qrcode
    from qrcode.image.svg import SvgPathImage
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=1, image_factory=SvgPathImage)
    q.add_data(url); q.make(fit=True)
    return q.make_image().to_string(encoding="unicode").replace(
        "<svg ", f'<svg style="width:{boy}px;height:{boy}px;display:block;flex:none" ', 1)


def _qr_cift(ad, url, vurl):
    """27.12 (kullanıcı): videosu olan HER şemada solda "VİDEOLU KURULUM" karekodu, sağda kod/anlatım karekodu."""
    def kutu(svg, ust, alt, adres, punto):
        return (f'<div style="flex:1;min-width:0;display:flex;align-items:center;gap:20px">{svg}<div style="min-width:0">'
                f'<div style="font-size:31px;font-weight:800;display:flex;align-items:center;gap:12px;white-space:nowrap">{ust}</div>'
                f'<div style="font-size:20px;margin-top:6px;color:{RENK["gri"]}">{alt}</div>'
                f'<div style="font-size:{punto}px;font-weight:700;margin-top:6px;color:{RENK["baslik"]};overflow-wrap:anywhere">{esc(adres)}</div></div></div>')
    ok = ('<svg width="42" height="42" viewBox="0 0 42 42" style="flex:none"><circle cx="21" cy="21" r="20" fill="#e5322d"/>'
          '<path d="M16 12 L31 21 L16 30 Z" fill="#fff"/></svg>')
    kisa = "/blogs/" not in vurl
    sade = lambda x: x.replace("https://", "")
    sol = kutu(_qr_svg(vurl), ok + "VİDEOLU KURULUM", "Karekodu telefonunla okut, adım adım izleyerek kur.",
               sade(vurl) if kisa else "", 19)
    sag = kutu(_qr_svg(url), "Kod ve anlatım", "Hazır Arduino kodu · adım adım kurulum · sorun giderme",
               sade(vurl).replace("/video-", "/kod-") if kisa else sade(url), 19 if kisa else 13)
    return (f'<div style="width:{W}px;height:166px;margin-top:8px;display:flex;align-items:center;gap:24px;'
            f'font-family:Segoe UI,Arial,sans-serif;color:{RENK["baslik"]};box-sizing:border-box;padding:8px 20px;'
            f'border:2px solid #cfd8e3;border-radius:14px;background:#fff">{sol}'
            f'<div style="width:2px;height:130px;background:#cfd8e3;flex:none"></div>{sag}</div>')


def qr_serit(ad):
    """PDF altı şerit: karekod + açıklama. Eşleşme yoksa boş."""
    taban = ad[:-3] if ad.endswith("-aa") else ad
    if taban not in QR_BLOG:
        return ""
    import qrcode
    from qrcode.image.svg import SvgPathImage
    url = BLOG + QR_BLOG[taban]
    if taban not in KODSUZ:   # kendi YouTube videosu yoksa blog yazısındaki kablolama videosuna iner (temada id="kurulum-videosu")
        return _qr_cift(taban, url, "https://atolyeelektronik.com/" + QR_VIDEO[taban] if taban in QR_VIDEO else url + "#kurulum-videosu")
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=1, image_factory=SvgPathImage)
    q.add_data(url); q.make(fit=True)
    svg = q.make_image().to_string(encoding="unicode")
    svg = svg.replace("<svg ", '<svg style="width:150px;height:150px;display:block" ', 1)
    if taban in KODSUZ:
        ust = "Deneyler ve kurulum anlatımı için karekodu okutun"
        alt = "Seri/paralel devre deneyleri · bağlantı adımları · sorun giderme — bu sete uygun sayfa açılır."
    else:
        nesne = "robotun" if "robot" in taban else "projenin"
        ust = f"Bu {nesne} kodu ve kurulum anlatımı için karekodu okutun"
        alt = f"Arduino kodu · bağlantı şeması · adım adım kurulum · sorun giderme — yalnızca bu {"robota" if "robot" in taban else "projeye"} özel sayfa açılır."
    return (f'<div style="width:{W}px;height:166px;margin-top:8px;display:flex;align-items:center;gap:26px;'
            f'font-family:Segoe UI,Arial,sans-serif;color:{RENK["baslik"]};box-sizing:border-box;padding:8px 20px;'
            f'border:2px solid #cfd8e3;border-radius:14px;background:#fff">{svg}'
            f'<div><div style="font-size:30px;font-weight:800">{ust}</div>'
            f'<div style="font-size:21px;margin-top:8px;color:{RENK["gri"]}">{alt}</div>'
            f'<div style="font-size:17px;margin-top:8px;color:{RENK["gri"]}">{esc(url)}</div></div></div>')


async def render(adlar):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        global AA
        for ad in adlar:
            PY = ad.endswith("-py")
            if PY:
                taban = ad[:-3]
                if taban.endswith("-4wd"):
                    s = sema_4wd(taban[:-4])
                elif taban.endswith("-aa"):
                    AA = True
                    try:
                        s = SEMALAR[taban[:-3]]()
                    finally:
                        AA = False
                else:
                    s = SEMALAR[taban]()
                s.notlar = [n for n in s.notlar if "192.168" not in n and "Telefon:" not in n]
                import textwrap as _tw
                _kalan, _sat = [], 0
                for _n in s.notlar:          # notlar kutusu görselden taşmasın (en fazla 9 satır)
                    _k = len(_tw.wrap(_n, 52))
                    if _sat + _k > 9:
                        break
                    _kalan.append(_n); _sat += _k
                s.notlar = _kalan
                svg = py_temizle(s.svg())
                (OUT / f"{ad}.svg").write_text(svg, encoding="utf-8")
                await pg.set_content(f'<html><body style="margin:0">{svg}</body></html>')
                await pg.screenshot(path=str(OUT / f"{ad}.jpg"), type="jpeg", quality=92, clip={"x": 0, "y": 0, "width": W, "height": H})
                print("OK", ad)
                continue
            AA = ad.endswith("-aa")
            if ad.endswith("-4wd"):
                svg = sema_4wd(ad[:-4]).svg()
            elif ad.endswith("-genel"):
                svg = sema_genel(ad[:-6]).svg()
            else:
                svg = SEMALAR[ad[:-3] if AA else ad]().svg()
            (OUT / f"{ad}.svg").write_text(svg, encoding="utf-8")
            html = f'<html><body style="margin:0">{svg}{qr_serit(ad)}</body></html>'
            await pg.set_content(html)
            await pg.screenshot(path=str(OUT / f"{ad}.jpg"), type="jpeg", quality=92, clip={"x": 0, "y": 0, "width": W, "height": H})
            await pg.pdf(path=str(OUT / f"{ad}.pdf"), format="A4", landscape=True, print_background=True,
                         margin={"top": "8mm", "bottom": "8mm", "left": "8mm", "right": "8mm"}, scale=0.62)
            meta_yaz(OUT / f"{ad}.jpg", OUT / f"{ad}.pdf", ad)
            print("OK", ad)
        await b.close()


def meta_yaz(jpg, pdf, ad):
    """Telif bilgisini dosyanın içine göm (EXIF + XMP + PDF info)."""
    from PIL import Image
    telif = "Copyright (c) 2026 Atolye Elektronik. All rights reserved. Izinsiz kullanilamaz."
    im = Image.open(jpg)
    ex = im.getexif()
    ex[0x013B] = "Atolye Elektronik"        # Artist
    ex[0x8298] = telif                       # Copyright
    ex[0x010E] = f"Atolye Elektronik baglanti semasi - {ad}"  # ImageDescription
    ex[0x0131] = "atolyeelektronik.com sema_uret"             # Software
    xmp = (f'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
           f'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
           f'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:xmpRights="http://ns.adobe.com/xap/1.0/rights/">'
           f'<dc:creator><rdf:Seq><rdf:li>Atolye Elektronik</rdf:li></rdf:Seq></dc:creator>'
           f'<dc:rights><rdf:Alt><rdf:li xml:lang="x-default">{telif}</rdf:li></rdf:Alt></dc:rights>'
           f'<xmpRights:Marked>True</xmpRights:Marked><xmpRights:WebStatement>https://atolyeelektronik.com</xmpRights:WebStatement>'
           f'</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>').encode("utf-8")
    im.save(jpg, "JPEG", quality=92, exif=ex.tobytes(), xmp=xmp)
    from pypdf import PdfReader, PdfWriter
    r = PdfReader(pdf); w = PdfWriter(); w.append(r)
    w.add_metadata({"/Author": "Atolye Elektronik", "/Title": f"Baglanti Semasi - {ad}", "/Subject": telif,
                    "/Creator": "atolyeelektronik.com", "/Producer": "Atolye Elektronik"})
    with open(pdf, "wb") as f: w.write(f)


if __name__ == "__main__":
    secim = sys.argv[1:] or (list(SEMALAR) + ["ir-robot-aa", "bluetooth-robot-aa", "engelden-kacan-robot-aa", "3u1-robot-aa"])
    asyncio.run(render(secim))
