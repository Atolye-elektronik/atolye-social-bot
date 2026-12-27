# -*- coding: utf-8 -*-
"""27.12 Hazır proje kitleri pazaryeri ürün videosu (TY 8-120 sn): çalışırken 3D + hızlı adım adım kablolama + kapanış.
Filigran YOK, sosyal çağrı YOK, 'Arduino'/blog/karekod yönlendirmesi YOK.  python pz_proje.py <kit> [--onizleme]"""
import sys, types, json
sys.modules['filigran'] = types.SimpleNamespace(uygula=lambda p: None)
from PIL import ImageDraw
_t = ImageDraw.ImageDraw.text
DEG = {"Arduino": "Ana kart", "BT Car Control": "Telefon", "Bluetooth RC": "Telefon"}
def _text(self, xy, text, *a, **k):
    if isinstance(text, str): text = DEG.get(text, text.replace("Arduino", "kart"))
    return _t(self, xy, text, *a, **k)
ImageDraw.ImageDraw.text = _text
import viral_robot as vr, viral_proje as vp, viral_yeni as vy, robot_cizim as rc
def video(k):
    D = {**vp.P, **vp.G, **vp.S}[k if k != "mp3" else "s-mp3-uno"]; ad = D["ad"].replace("Arduino ", "")
    A = vr.Akis(); kl = f"pkablo-{k}"; tanit = f"proje-{D.get('r3d', k) if k.startswith('s-') else k}"
    tus = [json.loads(x) for x in (rc.R3D / kl / "tus.txt").read_text(encoding="utf-8").splitlines()]; FPW = 60; K = tus[-1]["K"]
    nk = sum(1 for a in range(K) if tus[a * FPW].get("tip") != "parca"); npar = K - nk
    if (rc.R3D / tanit / "tus.txt").exists():
        A.ekle(lambda i, n: vy.ust_alt(rc._r3d(tanit, i, n)[0], [(ad.replace(" Kiti", ""), vr.BEYAZ, 58), ("NASIL ÇALIŞIR?", vr.SARI, 84)], [("3D animasyon", vr.BEYAZ)]), 6.0,
               D.get("s_anim") or "Kurulunca böyle çalışır.")
    sn = max(0.55, min(1.8, 34.0 / K))
    alt = f"{npar} parça + {nk} kablo · tek tek" if npar else f"{nk} kablo · tek tek"
    for a in range(K):
        A.ekle(lambda i, n, a=a: vy.ust_alt(rc.kablo_kare(kl, a * FPW + FPW - 1), [("Adım adım kurulum", vr.SARI, 70)], [(f"Adım {a + 1} / {K}  ·  {alt}", vr.BEYAZ)]), sn,
               ("Kurulum adım adım videolu anlatılır. " + (f"{npar} parça ve {nk} kablo, " if npar else f"{nk} kablo, ") + "hepsi tek tek gösterilir.") if a == 0 else None)
    son = vr.karart(rc._r3d(kl, len(tus) - 1, len(tus))[0])
    def bitis(i, n):
        im = son.copy(); d = ImageDraw.Draw(im)
        for j, (s_, r, b) in enumerate([("Kutudan çıkar,", vr.BEYAZ, 88), ("kur ve çalıştır", vr.SARI, 92)]): vr.ortali(d, 700 + j * 130, s_, b, r, 40, vr.W - 40)
        vr.ortali(d, 1040, "Bağlantı şeması ve kod kutuda", 50, vr.YESIL, 40, vr.W - 40); return vr.logo(im)
    kart = [bitis(i, 60) for i in range(int(2.4 * vr.FPS))]
    return A, kart, D["muzik"], None, f"pz-proje-{k}", "Kutudan çıkar, kur ve çalıştır."
if __name__ == "__main__":
    vr.yaz(*video(sys.argv[1]), onizleme="--onizleme" in sys.argv)
