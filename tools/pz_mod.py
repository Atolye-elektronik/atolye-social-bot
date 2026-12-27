# -*- coding: utf-8 -*-
"""27.12 Pazaryeri ürün videosu (TY/HB): mod videosunun filigransız, sosyal kapanışsız, site fotoğrafsız sürümü.
python pz_mod.py <kit> <2|4> [--onizleme]  ->  cikti/pz-mod-<2wd|4wd>-<kit>.mp4"""
import sys, types
sys.modules['filigran'] = types.SimpleNamespace(uygula=lambda p: None)   # filigran YOK (URL içeriyor)
from PIL import ImageDraw
_t = ImageDraw.ImageDraw.text
DEG = {"Arduino": "Ana kart", "BT Car Control": "Telefon", "Bluetooth RC": "Telefon", "Hazır kod: blogda, kutudaki karekodda": "Hazır kod kit ile birlikte gelir"}
def _text(self, xy, text, *a, **k):
    if isinstance(text, str): text = DEG.get(text, text.replace("Arduino", "kart"))
    return _t(self, xy, text, *a, **k)
ImageDraw.ImageDraw.text = _text   # TY: videoda 'Arduino' ve başka platform yönlendirmesi olmasın
import viral_mod as vm, viral_robot as vr
def video(kit, wd):
    A, kart, muzik, bip, ad, kses = vm.video(kit, wd)
    A.sahneler = [s for s in A.sahneler if not (s[2] or '').startswith(('Kutudan bunlar', 'Sen ilk hangi', 'Kurmak kaç'))]
    C = vm.KIT[kit]; son = vm.karart(vm.kare3(vm.klasor(C['modlar'][-1], kit, wd), 9, 10, ''))
    def bitis(i, n):
        im = son.copy(); d = ImageDraw.Draw(im)
        for k, (s_, r, b) in enumerate([("Kutudan çıkar,", vm.BEYAZ, 88), ("kur ve çalıştır", vm.SARI, 92)]): vm.ortali(d, 700 + k * 130, s_, b, r, 40, vm.W - 40)
        vm.ortali(d, 1040, "Bağlantı şeması ve kod kutuda", 50, vm.YESIL, 40, vm.W - 40); return vr.logo(im)
    kart = [bitis(i, 60) for i in range(int(2.2 * vr.FPS))]
    return A, kart, muzik, bip, f"pz-mod-{wd}wd-{kit}", "Kutudan çıkar, kur ve çalıştır."
if __name__ == "__main__":
    vr.yaz(*video(sys.argv[1], int(sys.argv[2])), onizleme="--onizleme" in sys.argv)
