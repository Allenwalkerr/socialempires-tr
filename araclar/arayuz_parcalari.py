"""İstemcinin özgün pencere, düğme, şerit, çubuk ve kart çizimlerini tek sayfada gösterir (sahibinin görüp seçmesi için).

python araclar/arayuz_parcalari.py <çıktı.png>
Çizimler 1.4.07 istemcisinin SWF'sinden ve oyun varlıklarından olduğu gibi alınır; sayfa depoya konmaz. "*" ile başlayanlar
günlük ödül ve görev pencerelerinde kullanılanlardır (oyun/sahne.py PARCALAR).
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

from oyun import cizim_boya  # noqa: E402
from oyun.cizim import Cizim  # noqa: E402

V = "assets/externalized/"
BOLUMLER = [
    ("Pencereler", 5, 190, [("* Kabartmalı çerçeve", 1397), ("Mağaza penceresi", 980), ("İnce çerçeve", 15), ("Günlük ödül zemini", V + "DailyBonus/bg.png"),
                            ("Dar parşömen", V + "DailyBonus/bg2.png")]),
    ("Başlıklar ve şeritler", 5, 76, [("* Tomar başlık", 616), ("İnce tomar", 2303), ("Beyaz başlık", 1398), ("* Kırmızı kurdele", 2512, (0, 0, 1, .088)),
                                      ("Sarı şerit", 251)]),
    ("Düğmeler", 7, 66, [("* Yeşil", 445), ("Mavi", 450), ("Kahverengi", 235), ("Bronz", 1495), ("Geniş kahverengi", 789), ("* Kapat", 77), ("Yön oku", 1533)]),
    ("Çubuklar", 2, 46, [("* Çubuk çerçevesi", 2291), ("* Çubuk dolgusu", 2289)]),
    ("Kartlar ve tablolar", 7, 190, [("* Alınmış gün", 1513), ("Bugünün kartı", 1520), ("* Başlıklı kart", 3265), ("* Altın kart", V + "popup_elements/popup_pvp/units_frame.png"),
                                     ("* Kurdeleli çerçeve", 2512), ("* Altın çerçeve", 2620), ("Depo kartı", 3221)]),
    ("Simgeler", 10, 84, [("Yıldız", 309), ("Nüfus", 295), ("* Onay", 2626), ("* Kilit", 3144), ("* Taç", 758), ("Yıldız yuvası", 3146), ("* Işın", 19), ("* Sandık", "assets/images_new/cofre.png"),
                         ("* Altın", 26), ("* Zemin dokusu", V + "UnitPacks/bg.jpg")]),
    ("Günlük ödülün özgün resimleri (beyaz zemini yok)", 5, 170, [(f"* {i}. gün", V + f"DailyBonus/imgs/day{i}.png") for i in range(1, 6)]),
]


def parca(c, no, olcek=2):
    k = c.sekil[no]["kutu"]
    c.film[-9] = {"etiket": {}, "kare": [[{"no": no, "m": [1, 0, 0, 1, 0, 0], "bas": 0}]]}
    r = cizim_boya.ciz(c, -9, 0, [int(k[0] * olcek) - 1, int(k[1] * olcek) - 1, int((k[2] - k[0]) * olcek) + 3, int((k[3] - k[1]) * olcek) + 3], olcek)
    r = cizim_boya.carpmayi_geri_al(r)
    return r.crop(r.getbbox())


def main(cikti):
    with open(os.path.join(KOK, "assets/flash/SocialEmpires1.4.07sec_fixed.swf"), "rb") as d:
        c = Cizim(d.read())

    def yazi(n):
        return ImageFont.truetype(os.path.join(KOK, "godot/varlik/yazi.ttf"), n)
    en, y = 1600, 96
    sayfa = Image.new("RGB", (en, 2400), (104, 132, 84))
    d = ImageDraw.Draw(sayfa)
    d.text((30, 20), "Oyunun özgün arayüz parçaları (* bu iki pencerede kullanılan)", fill="white", font=yazi(36))
    for ad, sutun, boy, parcalar in BOLUMLER:
        d.text((30, y), ad, fill=(255, 226, 140), font=yazi(26))
        y += 40
        adim = (en - 40) // sutun
        for i, (etiket, kaynak, *kes) in enumerate(parcalar):
            r = Image.open(os.path.join(KOK, kaynak)).convert("RGBA") if isinstance(kaynak, str) else parca(c, kaynak)
            if kes:
                r = r.crop([round(a * b) for a, b in zip(kes[0], r.size * 2)])
            r.thumbnail((adim - 20, boy), Image.Resampling.LANCZOS)
            x = 20 + i * adim
            sayfa.paste(r, (x + (adim - r.width) // 2, y + (boy - r.height) // 2), r)
            f = yazi(18)
            d.text((x + (adim - d.textlength(etiket, font=f)) // 2, y + boy + 4), etiket, fill="white", font=f)
        y += boy + 44
    sayfa.crop((0, 0, en, y + 10)).save(cikti)


if __name__ == "__main__":
    main(sys.argv[1])
