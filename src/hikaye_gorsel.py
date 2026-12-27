# -*- coding: utf-8 -*-
"""Feed gorselini kirpilmadan hikayeye sigdirir.

Instagram hikayesi 9:16. Feed gorsellerimiz 1080x1350 (4:5) ve carousel
slaytlari 1080x1080; bunlari oldugu gibi hikaye olarak atinca Instagram
genisligi doldurup SAGDAN VE SOLDAN KIRPIYOR — basliklarin bas ve son
harfleri kesiliyordu (13.09.2026 kullanici bildirimi).

Cozum: 1080x1920 tuval, gorsel genisligi bozmadan ortalanir, ust/alt bantlar
gorselin KENDI zemin rengiyle doldurulur. Zemin duz koyu lacivert oldugu icin
ek bant gozukmez; hikaye tek parca gibi durur.

Video icin: 9:16 disindaki videolar ayni mantikla pillarbox/letterbox edilir.
"""
from __future__ import annotations

import pathlib
import subprocess

from PIL import Image

from . import medya_cdn

W, H = 1080, 1920
EK = "-hikaye"
VIDEO_UZANTI = (".mp4", ".mov", ".m4v")


def _zemin_rengi(img: Image.Image) -> tuple[int, int, int]:
    """Gorselin kose piksellerinin medyani — zemin rengi."""
    k = 6
    n = [img.getpixel(p) for p in ((k, k), (img.width - k, k), (k, img.height - k), (img.width - k, img.height - k))]
    return tuple(sorted(c[i] for c in n)[len(n) // 2] for i in range(3))


def hikaye_yolu(kaynak: str | pathlib.Path) -> pathlib.Path:
    p = pathlib.Path(kaynak)
    return p.with_name(p.stem + EK + p.suffix)


def gorsel_hikaye(kaynak: str | pathlib.Path, hedef: str | pathlib.Path | None = None) -> pathlib.Path:
    kaynak = pathlib.Path(kaynak)
    hedef = pathlib.Path(hedef) if hedef else hikaye_yolu(kaynak)
    img = Image.open(kaynak).convert("RGB")
    if img.width * H == img.height * W:          # zaten 9:16
        return kaynak
    olcek = min(W / img.width, H / img.height)
    yeni = img.resize((round(img.width * olcek), round(img.height * olcek)), Image.LANCZOS)
    tuval = Image.new("RGB", (W, H), _zemin_rengi(img))
    tuval.paste(yeni, ((W - yeni.width) // 2, (H - yeni.height) // 2))
    hedef.parent.mkdir(parents=True, exist_ok=True)
    tuval.save(hedef, quality=92, subsampling=0)
    return hedef


HIKAYE_MAX_SN = 59.0      # Instagram video hikaye siniri 60 sn
ON_IZLEME_SN = 20.0       # uzun videoda hikayeye giden bas kisim
DEVAMI_SN = 4.0           # sona eklenen "Tamami Reels'te" karti


def _sure(p: pathlib.Path) -> float:
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(p)], capture_output=True, text=True, timeout=60)
    return float(o.stdout.strip() or 0)


def _devami_karti(hedef: pathlib.Path) -> pathlib.Path:
    """Yari saydam alt bant: 'Tamamı Reels'te ▶ profile dokun'."""
    from PIL import ImageDraw, ImageFont
    kok = pathlib.Path(__file__).resolve().parent.parent / "assets" / "fonts"
    try:
        f1 = ImageFont.truetype(str(kok / "Montserrat-ExtraBold.ttf"), 76)
        f2 = ImageFont.truetype(str(kok / "Montserrat-SemiBold.ttf"), 46)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((70, 1330, W - 70, 1640), 48, fill=(11, 20, 32, 225), outline=(255, 196, 0, 255), width=6)
    for txt, font, y, renk in (("Tamamı Reels'te", f1, 1410, (255, 196, 0, 255)),
                               ("Devamı için profile dokun", f2, 1545, (255, 255, 255, 255))):
        w = d.textlength(txt, font=font)
        d.text(((W - w) / 2, y), txt, font=font, fill=renk, anchor="lm")
    img.save(hedef)
    return hedef


def uzun_video_hikaye(kaynak: pathlib.Path, hedef: pathlib.Path) -> pathlib.Path:
    """60 sn'yi asan videonun ilk ON_IZLEME_SN saniyesi + son DEVAMI_SN sn'de
    'Tamamı Reels'te' karti. 25.12.2026: 63 sn'lik Reels'in hikayesi API'de
    'Fatal' ile dustu; kullanici 'en azindan basini at, devami Reels'te' dedi."""
    kart = hedef.with_suffix(".kart.png")
    _devami_karti(kart)
    t0 = ON_IZLEME_SN - DEVAMI_SN
    fc = ("[0:v]scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=0x0B1420,"
          "setsar=1[v];[v][1:v]overlay=0:0:enable='gte(t,%.2f)'[o];[0:a]afade=t=out:st=%.2f:d=1.5[a]"
          % (W, H, W, H, t0, ON_IZLEME_SN - 1.5))
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-t", "%.2f" % ON_IZLEME_SN, "-i", str(kaynak),
                        "-loop", "1", "-t", "%.2f" % ON_IZLEME_SN, "-i", str(kart),
                        "-filter_complex", fc, "-map", "[o]", "-map", "[a]",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(hedef)],
                       capture_output=True, text=True, timeout=900)
    kart.unlink(missing_ok=True)
    if r.returncode != 0:
        print("  ! uzun video hikaye:", r.stderr[-300:])
    return hedef if r.returncode == 0 and hedef.exists() else kaynak


def video_hikaye(kaynak: str | pathlib.Path, hedef: str | pathlib.Path | None = None) -> pathlib.Path:
    kaynak = pathlib.Path(kaynak)
    hedef = pathlib.Path(hedef) if hedef else hikaye_yolu(kaynak)
    try:
        if _sure(kaynak) > HIKAYE_MAX_SN:
            return uzun_video_hikaye(kaynak, hedef)
    except Exception:
        pass
    try:
        o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(kaynak)],
                           capture_output=True, text=True, timeout=60)
        g, y = (int(x) for x in o.stdout.strip().split("x")[:2])
        if g * H == y * W:
            return kaynak
    except Exception:
        return kaynak
    vf = ("scale=%d:%d:force_original_aspect_ratio=decrease,"
          "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=0x0B1420" % (W, H, W, H))
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(kaynak), "-vf", vf,
                        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                        "-pix_fmt", "yuv420p", "-c:a", "copy", str(hedef)],
                       capture_output=True, text=True, timeout=900)
    return hedef if r.returncode == 0 and hedef.exists() else kaynak


def hikaye_surumu(kaynak: str | pathlib.Path, video: bool = False) -> pathlib.Path:
    """Varsa hazir hikaye surumunu, yoksa uretip dondurur; uretemezse kaynagi.

    03.10.2026: post dosyalarinda Windows'ta yazilmis ters egik cizgili yollar var
    (Windows ayiraci). Linux runner'da bunlar tek dosya adi sayiliyor,
    exists() False donuyordu ve ham kare gorsel hikayeye gidip kirpiliyordu."""
    kaynak = pathlib.Path(str(kaynak).replace("\\", "/"))
    hazir = hikaye_yolu(kaynak)
    if hazir.exists() or medya_cdn.adres(hazir):
        return hazir
    if not kaynak.exists():
        return kaynak
    try:
        if video or kaynak.suffix.lower() in VIDEO_UZANTI:
            return video_hikaye(kaynak)
        return gorsel_hikaye(kaynak)
    except Exception:
        return kaynak


def eksikleri_uret(kok: str | pathlib.Path = "posts/media") -> int:
    """Hikayeye giden gorsellerin 9:16 surumunu uretir.

    Hikaye yalniz postun ILK medyasini kullaniyor: ust dizindeki post gorselleri
    ve carousel kapaklari. Ic slaytlar (02-urun.jpg ...) hikayeye hic gitmiyor,
    onlara surum uretmiyoruz - bosuna 70 MB depo sismesin.
    """
    kok = pathlib.Path(kok)
    hedefler = [p for p in sorted(kok.glob("*")) if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    # 03.10.2026: yalniz 01-kapak.jpg aliniyordu; senaryo carousel'lerinin ilk slaydi
    # 01-kanca.jpg oldugu icin hikaye surumu hic uretilmedi ve hikaye kirpildi.
    # Her carousel klasorunun ILK slaydi (01-*) hikayeye gider.
    hedefler += sorted(p for p in kok.glob("carousel/*/01-*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    # 01.11.2026: kanca/, bilgi/ ve bayram/ klasorleri taranmiyordu. Hikaye surumu
    # publish sirasinda runner'da uretiliyor ama depoya itilmedigi icin raw URL 404
    # veriyordu -> Instagram "Only photo or video can be accepted" (29-31.10 hikayeleri).
    for alt in ("kanca", "bilgi", "video-slayt"):
        hedefler += sorted(p for p in kok.glob(f"{alt}/*/01-*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    hedefler += sorted(p for p in kok.glob("bayram/*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    n = 0
    for p in hedefler:
        if EK in p.stem or hikaye_yolu(p).exists():
            continue
        try:
            if gorsel_hikaye(p) != p:
                n += 1
        except Exception as e:
            print("  ! %s: %s" % (p.name, str(e)[:80]))
    n += _uzun_videolar(kok)
    return n


def _uzun_videolar(kok: pathlib.Path) -> int:
    """Instagram'a gidecek, 60 sn'yi asan videolarin kisa hikaye surumu.
    Runner'da uretilip depoya itilir (raw URL 404 olmasin). Yalniz son 1 gun /
    onumuzdeki 2 gunun postlari taranir; tum arsivi bastan uretmeyiz."""
    import datetime as _dt
    import re
    posts = kok.parent
    bugun = _dt.date.today()
    n = 0
    for md in sorted(posts.glob("*.md")):
        m = re.match(r"(\d{4}-\d{2}-\d{2})", md.name)
        if not m:
            continue
        try:
            fark = (_dt.date.fromisoformat(m.group(1)) - bugun).days
        except ValueError:
            continue
        if not -1 <= fark <= 2:
            continue
        metin = md.read_text(encoding="utf-8", errors="ignore")
        if "instagram" not in metin:
            continue
        for yol in re.findall(r"media[/\\][^\s\"'\],]+?\.(?:mp4|mov|m4v)", metin):
            p = posts / yol.replace("\\", "/")
            if not p.exists() or EK in p.stem or hikaye_yolu(p).exists():
                continue
            try:
                if _sure(p) > HIKAYE_MAX_SN and uzun_video_hikaye(p, hikaye_yolu(p)) != p:
                    n += 1
                    print("  + uzun video hikaye:", hikaye_yolu(p).name)
            except Exception as e:
                print("  ! %s: %s" % (p.name, str(e)[:80]))
    return n


if __name__ == "__main__":
    import sys
    kok = sys.argv[1] if len(sys.argv) > 1 else "posts/media"
    print("%d hikaye surumu uretildi" % eksikleri_uret(kok))
