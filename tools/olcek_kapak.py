# -*- coding: utf-8 -*-
"""06.12 — Ölçekli kapak: tüm parçalar GERÇEK boyutlarına göre (tek ortak px/mm) dizilir.
Kullanıcı: "Boyutlar birbirini tutmuyor ... küçük olanları küçük, büyük olanları daha büyük yap."
MM = kırpılmış parça fotoğrafının YATAY genişliğinin gerçek karşılığı (mm, perspektif dahil yaklaşık).
Jumper demetleri 20 cm; gerçek ölçekte kapağı kaplayacağı için yükseklikleri sınırlanır (yatay, en altta)."""
from PIL import Image, ImageFilter

MM = {
    "uno": 95, "nano": 58, "esp32": 60, "hcsr04": 48, "sg90": 38, "sg90b": 45, "buzzer": 12, "lcd": 80,
    "dht11": 26, "role": 50, "hc06": 40, "rfid": 100, "motorprv": 80, "aa2": 70, "bb830": 160,
    "bb170": 50, "bb170y": 50, "pir": 36, "l298n": 47, "py18650": 120, "tutucu": 48, "sasi4wd": 250,
    "sasi2wd": 260, "sasi2wdli": 260, "cizgi4": 70, "irkmnd": 120, "srsg": 95,
    "led_k": 5.8, "led_y": 5.8, "led_m": 5.8, "led_s": 5.8, "led_rgb": 5.8,
    "r330": 2.6, "r10k": 2.6, "ldr": 7, "buton": 11, "jumper": 200,
    "dfp": 24, "hop": 75, "rtc": 45,
}
KUCUK = {"led_k", "led_y", "led_m", "led_s", "led_rgb", "r330", "r10k", "buton", "ldr", "buzzer"}
JUMPER = ("jumperde", "jumperee", "jumperdd")


def _maske(r):
    return r.convert("L").point(lambda v: 0 if v > 247 else 255).filter(ImageFilter.MaxFilter(3))


HIZLI = [False]
US = 0.75          # ölçek yumuşatma: px ~ mm^0.75 (sıra korunur, LED/direnç telefonda yine seçilir)


def _px(key, s):
    return s * (MM[key] ** US) * (10 ** (1 - US))


def _olc(r, key, s):
    f = _px(key, s) / r.width
    return r.resize((max(1, int(r.width * f)), max(1, int(r.height * f))), Image.NEAREST if HIZLI[0] else Image.LANCZOS)


def _grup(r, key, n):
    """aynı parçadan n tane: ince parçalar yan yana aralıklı, büyükler hafif bindirmeli"""
    if n == 1:
        return r, [(0, 0)]
    if key in KUCUK:
        adim = int(r.width * (2.2 if r.width * 3 < r.height else 1.15))
        return None, [(i * adim, 0) for i in range(n)]
    return None, [(int(i * r.width * .62), int(i * r.height * .32)) for i in range(n)]


def _boyut(r, ofs):
    return max(x for x, _ in ofs) + r.width, max(y for _, y in ofs) + r.height


def _raf(ogeler, gen, bosluk):
    raflar, raf, rw = [], [], 0
    for o in ogeler:
        if o[5] > gen:
            return None
        if raf and (rw + bosluk + o[5] > gen or o[0] != raf[-1][0]):
            raflar.append(raf); raf, rw = [], 0
        rw += (bosluk if raf else 0) + o[5]
        raf.append(o)
    if raf:
        raflar.append(raf)
    return raflar


def yerlesim(k, resim, s, W, H, kenar=40, bosluk=44):
    """s ölçeği için yerleşim; sığmazsa None. Dönüş: [(img, x, y)]
    Düzen: üstte solda ana kart, sağda diğer parçalar (raf); EN ALTTA jumper demetleri yan yana, yatay."""
    jl = [key for key, _ in k["kalem"] if key in JUMPER]
    jh = 0
    jimg = []
    if jl:
        jw = (W - 2 * kenar - bosluk * (len(jl) - 1)) / len(jl)
        for key in jl:
            j = resim(key)
            if j.height > j.width:
                j = j.rotate(90, expand=True, fillcolor="white")
            f = min(_px("jumper", s) / j.width, jw * .9 / j.width, 230 * W / 1800 / j.height)
            j = j.resize((max(1, int(j.width * f)), max(1, int(j.height * f))), Image.NEAREST if HIZLI[0] else Image.LANCZOS)
            jimg.append(j)
        jh = max(j.height for j in jimg)
    ust_h = H - 2 * kenar - (jh + bosluk if jl else 0)
    ana = _olc(resim(k["ana"]), k["ana"], s)
    if ana.height > ust_h:
        return None
    x_sag = kenar + ana.width + bosluk * 2
    sag_w = W - kenar - x_sag
    if sag_w < 150:
        return None
    ogeler = []
    for key, n in k["sag"]:
        r = _olc(resim(key), key, s)
        _, ofs = _grup(r, key, n)
        w, h = _boyut(r, ofs)
        ogeler.append((key in KUCUK, -w * h, key, r, ofs, w, h))
    ogeler.sort(key=lambda o: (o[0], o[1]))
    raflar = _raf(ogeler, sag_w, bosluk)
    if raflar is None:
        return None
    yuks = [max(o[6] for o in rf) for rf in raflar]
    toplam_h = sum(yuks) + bosluk * (len(raflar) - 1)
    if toplam_h > ust_h:
        return None
    out = [(ana, kenar, kenar + (ust_h - ana.height) // 2)]
    y = kenar + (ust_h - toplam_h) // 2
    for rf, rh in zip(raflar, yuks):
        top_w = sum(o[5] for o in rf)
        ara = bosluk if len(rf) == 1 else min(bosluk * 3, (sag_w - top_w) // (len(rf) - 1))
        x = x_sag + (sag_w - top_w - ara * (len(rf) - 1)) // 2
        for o in rf:
            _, _, key, r, ofs, w, h = o
            for dx, dy in ofs:
                out.append((r, x + dx, y + (rh - h) // 2 + dy))
            x += w + ara
        y += rh + bosluk
    if jl:
        top_w = sum(j.width for j in jimg) + bosluk * 2 * (len(jimg) - 1)
        x = (W - top_w) // 2
        for j in jimg:
            out.append((j, x, H - kenar - jh + (jh - j.height) // 2)); x += j.width + bosluk * 2
    return out


def kapak(k, resim, yol, W=1800, H=1200, kenar=60):
    onbellek = {}
    def resim_(key, _r=resim):
        if key not in onbellek:
            onbellek[key] = _r(key)
        return onbellek[key].copy()
    # 2x tuvalde kur, içerik kutusunu kırp, kenar boşluğuyla 1800x1200'e sığdır (her zaman küçültme)
    B = 2
    HIZLI[0] = True
    en = None
    s = 30.0
    while s > 1:
        if yerlesim(k, resim_, s, W * B, H * B):
            en = s; break
        s *= 0.97
    HIZLI[0] = False
    big = Image.new("RGB", (W * B, H * B), "white")
    for r, x, y in yerlesim(k, resim_, en, W * B, H * B):
        big.paste(r, (int(x), int(y)), _maske(r))
    from PIL import ImageChops
    bb = ImageChops.difference(big, Image.new("RGB", big.size, "white")).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
    c = big.crop(bb)
    c.thumbnail((W - 2 * kenar, H - 2 * kenar), Image.LANCZOS)
    im = Image.new("RGB", (W, H), "white")
    im.paste(c, ((W - c.width) // 2, (H - c.height) // 2))
    im.save(yol, quality=92, optimize=True) if yol.endswith(".jpg") else im.save(yol, optimize=True)
    return yol, round(en, 2)
