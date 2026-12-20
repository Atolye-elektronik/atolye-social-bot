# -*- coding: utf-8 -*-
"""Videonun sonuna "Nereden alınır?" kartı (kit + kod kısa adresi). python nereden.py [ad]"""
import subprocess, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
K = Path(__file__).parent; A = K / "adres"; LOGO = "D:/Masaustu/atolye-temiz/posts/media/marka/logo.png"
SARI, BEYAZ, KOYU, TEAL, GRI = (255, 200, 61), (244, 247, 252), (13, 24, 48), (51, 195, 182), (159, 176, 204)
F = lambda b: ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", b); SN = 3.6
V = {"kodlu-03-engelden-kacan-robot": ("engel", "Engelden Kaçan Robot Kiti"), "ir-robot-kurulum": ("ir", "IR Kumandalı Robot Kiti"), "kodlu-04-bluetooth-robot": ("bt", "Bluetooth Robot Kiti"),
     "engel-robot-kurulum": ("engel", "Engelden Kaçan Robot Kiti"), "bluetooth-robot-kurulum": ("bt", "Bluetooth Robot Kiti"),
     "sesli-park-sensoru": ("s-park", "Sesli Park Sensörü Kiti"), "sesli-akilli-cop-kutusu": ("s-radar", "Sesli Akıllı Çöp Kutusu Kiti"), "sesli-rfid-yoklama": ("s-yoklama", "Sesli RFID Yoklama Kiti"),
     "sesli-bluetooth-ev": ("s-ev", "Sesli Bluetooth Ev Kiti"), "sesli-trafik-lambasi": ("s-trafik", "Sesli Trafik Lambası Kiti"), "sesli-hareket-alarmi": ("s-alarm", "Sesli Hareket Alarmı Kiti"),
     "sesli-dijital-saat": ("s-saat", "Sesli Dijital Saat Kiti"), "sesli-rfid-kilit": ("s-kilit", "Sesli RFID Kilit Kiti"), "dfplayer-hoparlor-seti": ("mp3", "DFPlayer + Hoparlör Seti"), "dfplayer-uno-seti": ("mp3-uno", "Arduino Uno + DFPlayer Seti")}
def kart(kit, ad, kod, yol, W=1080, H=1920, dy=0):
    """kare dizisi yazar: adresler harf harf yazılır"""
    yol.mkdir(parents=True, exist_ok=True); lg = Image.open(LOGO).convert("RGBA").resize((190, 190))
    z = Image.new("RGB", (W, H), KOYU); z.paste(lg, ((W - 190) // 2, 190 + dy), lg); d = ImageDraw.Draw(z)
    def o(y, m, f, r): d.text(((W - d.textlength(m, font=f)) / 2, y), m, font=f, fill=r)
    o(410 + dy, "Nereden alınır?", F(96), BEYAZ); o(540 + dy, ad, F(54), TEAL)
    S = [(680 + dy, "Kiti al", f"atolyeelektronik.com/kit-{kit}"), (950 + dy, "Hazır kod ve şema", f"atolyeelektronik.com/kod-{kod}")]
    b = 56
    while max(d.textlength(u, font=F(b)) for *_, u in S) > 860: b -= 1
    for y, m, u in S:
        d.text((60, y), m, font=F(46), fill=SARI); d.rounded_rectangle((50, y + 66, W - 50, y + 190), 34, fill=BEYAZ, outline=SARI, width=6)
    o(1230 + dy, "Link açılmıyorsa adresi tarayıcına yaz", F(46), BEYAZ); o(1300 + dy, "ya da Google'da ara: Atölye Elektronik", F(42), GRI)
    N = round(SN * 30)
    for i in range(N):
        im = z.copy(); d = ImageDraw.Draw(im); t = i / 30
        for j, (y, m, u) in enumerate(S):
            n = max(0, min(len(u), int((t - .05 - j * .55) / .5 * len(u))))
            d.text((100, y + 128), u[:n], font=F(b), fill=KOYU, anchor="lm")
        im.save(yol / f"{i:03d}.jpg", quality=94)
def yap(ad, gir=None, cik=None):
    kit, isim = V[ad]; kod = "mp3" if kit == "mp3-uno" else kit; k = A / "kart" / ad; kart(kit, isim, kod, k)
    gir, cik = gir or A / "eski" / f"{ad}.mp4", cik or A / f"{ad}.mp4"
    T = float(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", str(gir)], text=True).strip().strip(","))
    R = "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709"
    f = (f"[0:v]fps=30,setsar=1,{R}[a];[1:v]setsar=1,{R}[b];[a][b]concat=n=2:v=1:a=0[v];"
         f"[0:a]aresample=48000,asplit[x][y];[x]atrim=0:{T},apad=whole_dur={T}[x1];[y]atrim=1:{1 + SN},asetpts=N/SR/TB,afade=t=in:d=0.3,afade=t=out:st={SN - 1}:d=1[y1];[x1][y1]concat=n=2:v=0:a=1[s]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(gir), "-framerate", "30", "-i", str(k / "%03d.jpg"), "-filter_complex", f, "-map", "[v]", "-map", "[s]", "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-threads", "4",
                    "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(cik)], check=True)
    return ad, T, cik.stat().st_size // 1000
if __name__ == "__main__":
    L = sys.argv[1:] or list(V)
    with ThreadPoolExecutor(3) as h:
        for r in h.map(yap, L): print(*r, flush=True)
