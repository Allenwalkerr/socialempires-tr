"""Godot pencerelerinin özgün parçaları: istemcinin çerçeve, şerit, çubuk ve düğmeleri; görev kartının köy kesiti.

Burada hiçbir şey çizilmez: istemcinin SWF'sindeki şekil ile oyunun yapı/birlik çizimi olduğu gibi boyanır, kırpılır, üst üste konur
(CLAUDE.md "Görseller"). Hepsini tek sayfada görmek için: araclar/arayuz_parcalari.py.
"""

import functools
import os
import re
import threading

from flask import send_file

from oyun import godot
from oyun.config import get_client_game_config
from oyun.kaynaklar import ISTEMCI_YOLU
from oyun.sunucu import OYUN_DILI, app
from oyun.varliklar import varlik_yolu

BALON_KUTU = [-22, -20, 104, 104]  # balonun ve patlarken saçılan parçalarının sığdığı yer
DART_KUTU = [-40, -8, 80, 236]
# ad -> (istemcide durduğu yer, şekil no, kaç kat büyük, kırpma (x0, y0, x1, y1: şeklin oranı) ya da None)
PARCALAR = {
    "cerceve": ("PopupCollectMC", 1397, 2, None),
    "tomar": ("PopupNewDailyBonusMC", 616, 2, None),
    "gun_kapali": ("NewDailyBonusItemMC unactive", 1513, 2, None),
    "ozel": ("crossUnitMC", 2512, 2, None),
    "kurdele": ("crossUnitMC", 2512, 2, (0, 0, 1, 0.088)),
    "isin": ("crossUnitMC", 19, 2, None),
    "altin_cerceve": ("goldenFrameMC", 2620, 2, None),
    "satir": ("PlayerInfoTournamentMC", 3265, 3, None),
    "cubuk": ("kompuGacha.ProgressBarMC", 2291, 2, None),
    "cubuk_dolu": ("kompuGacha.ProgressBarMC", 2289, 2, None),
    "yesil": ("ButtonGetPrize", 445, 3, None),
    "gri": ("ButtonGetPrize, basılamazken", 445, 3, None),
    "mavi": ("BotonAzul", 450, 2, None),
    "serit": ("PanelCollection", 251, 2, None),
    "tik": ("StepRewardMC tick", 2626, 2, None),
    "kilit": ("NewQuestIslandButtonMC mcLevelLock", 3144, 2, None),
    "tac": ("GoalLinkMC", 758, 2, None),
    "ahsap": ("ahşap düğme (kahverengi)", 789, 2, None),
    # 2. grup pencereler. Beşinci değer: kare: filmin kareleri (birden çoksa kutu boyunda yan yana), kat: şeklin yalnız bu katları
    "tahta": ("PopupDartsMC", 918, 2, None, {"kat": [1, 2, 3]}),
    "balon_k": ("PopupDartsMC balloon01", 926, 3, None, {"kare": range(4), "kutu": BALON_KUTU}),
    "balon_y": ("PopupDartsMC balloon02", 934, 3, None, {"kare": range(4), "kutu": BALON_KUTU}),
    "balon_s": ("PopupDartsMC balloon04", 942, 3, None, {"kare": range(4), "kutu": BALON_KUTU}),
    "balon_m": ("PopupDartsMC balloon05", 950, 3, None, {"kare": range(4), "kutu": BALON_KUTU}),
    "dart": ("DartTargetMC", 3219, 3, None, {"kare": range(1, 8), "kutu": DART_KUTU}),
    "dart_duran": ("DartTargetMC", 3218, 3, None, {"kare": [0]}),
    "nisan": ("DartTargetMC", 3217, 3, None),
    "ok": ("btNextMc (sola bakar)", 1210, 4, None, {"kare": [0]}),
    "kasa": ("PopupSuperMisteryBoxMC box1", 1802, 3, None, {"kare": [0]}),
    "kasa_acik": ("PopupSuperMisteryBoxMC box1", 1802, 3, None, {"kare": [1]}),
    "ates": ("PopupFirstBuyMC", 2114, 2, None, {"kare": [0]}),
    "sandik": ("PopupFirstBuyMC", 2117, 2, None, {"kare": [0]}),
    "sandik_on": ("PopupFirstBuyMC", 2151, 2, None, {"kare": [0]}),
    "yumurta0": ("PopupFirstBuyMC egg0", 2143, 2, None, {"kare": [0]}),
    "yumurta1": ("PopupFirstBuyMC egg1", 2129, 2, None, {"kare": [0]}),
    "yumurta2": ("PopupFirstBuyMC egg2", 2136, 2, None, {"kare": [0]}),
    "demir": ("PopupFirstBuyMC marco", 2157, 2, None, {"kare": [0]}),
    "sayac": ("PopupFirstBuyMC", 2171, 2, None, {"kare": [0]}),
    "hediye0": ("MondayBonusPopUpAsset selectState", 480, 3, None, {"kare": [0], "kutu": [-42, -24, 160, 192]}),
    "hediye1": ("MondayBonusPopUpAsset selectState", 480, 3, None, {"kare": [0], "kutu": [160, -24, 160, 192]}),
    "hediye2": ("MondayBonusPopUpAsset selectState", 480, 3, None, {"kare": [0], "kutu": [364, -24, 164, 192]}),
}
KENAR = 320  # kare kesitin kenarı
ONDEN = 3  # duran birliğin sağ öne bakan karesi: duruş 0 + yön 4 - 1 (godot/betik/birlik.gd)
ASIL_KENAR = 640  # dükkân kartındaki çizimin uzun kenarı
CIM = "terreno"  # 1000 numaralı eşyanın çizimi: köyün çimi


_kilit = threading.Lock()  # SWF açmak ve boyamak işlemciyi doldurur: aynı anda bir iş


def parca_resmi(ad):
    """İstemci şeklinin tamamı (bütün katları), düz saydamlıkla. İlk istekte hepsi birden çıkarılır: SWF bir kez açılır."""
    yol = os.path.join(godot.CIZIM_DIR, f"parca-{ad}.png")
    if os.path.isfile(yol):
        return yol
    with _kilit:
        if os.path.isfile(yol):
            return yol
        from oyun import cizim_boya
        from oyun.cizim import Cizim
        with open(varlik_yolu(ISTEMCI_YOLU), "rb") as d:
            c = Cizim(d.read())
        for ad_, (_, no, olcek, kes, *ek) in PARCALAR.items():
            r = _film_parcasi(c, no, olcek, *ek) if ek else None
            if r is None:
                k = c.sekil[no]["kutu"]
                kutu = [int(k[0] * olcek) - 1, int(k[1] * olcek) - 1, int((k[2] - k[0]) * olcek) + 3, int((k[3] - k[1]) * olcek) + 3]
                r = cizim_boya.carpmayi_geri_al(_ciz(c, no, kutu, olcek))
                r = r.crop(r.getbbox())
            if ad_ == "gri":
                alfa = r.getchannel("A")
                r = r.convert("L").convert("RGBA")
                r.putalpha(alfa)
            if kes:
                r = r.crop([round(a * b) for a, b in zip(kes, r.size * 2)])
            _sakla(os.path.join(godot.CIZIM_DIR, f"parca-{ad_}.png"), r)
    return yol


def _film_parcasi(c, no, olcek, ek):
    """Filmin istenen kareleri ya da şeklin istenen katları. Tek kare kendi sınırına kırpılır, çok kare kutu boyunda yan yana durur."""
    from PIL import Image
    from oyun import cizim_boya
    if "kat" in ek:
        s = c.sekil[no]
        c.sekil[-3] = {**s, "kat": [s["kat"][i] for i in ek["kat"]]}
        k = s["kutu"]
        r = _ciz(c, -3, [int(k[0] * olcek) - 1, int(k[1] * olcek) - 1, int((k[2] - k[0]) * olcek) + 3, int((k[3] - k[1]) * olcek) + 3], olcek)
        r = cizim_boya.carpmayi_geri_al(r)
        return r.crop(r.getbbox())
    L = []
    for i in ek["kare"]:
        k = [1e9, 1e9, -1e9, -1e9]
        cizim_boya._sinir(c, no, i, [1, 0, 0, 1, 0, 0], k)
        x, y, en, boy = ek.get("kutu") or [k[0] - 1, k[1] - 1, k[2] - k[0] + 2, k[3] - k[1] + 2]
        L.append(cizim_boya.carpmayi_geri_al(_ciz(c, no, [int(x * olcek), int(y * olcek), int(en * olcek), int(boy * olcek)], olcek, kare=i)))
    if len(L) == 1:
        return L[0].crop(L[0].getbbox())
    s = Image.new("RGBA", (sum(r.width for r in L), L[0].height))
    for i, r in enumerate(L):
        s.paste(r, (i * r.width, 0))
    return s


def _ciz(c, no, kutu, olcek, kare=None, ic=0):
    """Tek şekli ya da filmi boyar (film verilirse kendi karesi)."""
    from oyun import cizim_boya
    from oyun.pisir import dondur, pisir
    if kare is None:
        c.film[-2] = {"etiket": {}, "kare": [[{"no": no, "m": [1, 0, 0, 1, 0, 0], "bas": 0}]]}
        no, kare = -2, 0
    no = dondur(c, no, kare, ic)
    pisir(c, no, olcek)
    return cizim_boya.ciz(c, no, 0, kutu, olcek)


def _sakla(yol, r):
    os.makedirs(godot.CIZIM_DIR, exist_ok=True)
    godot._yaz(os.path.basename(yol), lambda d: r.save(d, "PNG", compress_level=6))


def _film(img, kare=0, ic=0, kat=2, kenar=900):
    """Yapı ya da birlik çiziminin bir karesi (ic: içindeki filmlerin karesi), kendi sınırına kırpılmış. En çok kat kadar büyür, kenarı aşmaz."""
    from oyun import cizim_boya
    from oyun.cizim import Cizim
    from oyun.pisir import dondur, pisir
    with open(varlik_yolu(f"buildingsprites/{img}.swf"), "rb") as d:
        c = Cizim(d.read())
    no = c.ad.get(img) or c.kok["kare"][0][0]["no"]
    k = [1e9, 1e9, -1e9, -1e9]
    kare = kare if kare < len(c.film[no]["kare"]) else 0
    cizim_boya._sinir(c, no, kare, [1, 0, 0, 1, 0, 0], k)
    o = min(kat, kenar / max(k[2] - k[0], k[3] - k[1]))
    no, kare, ic = dondur(c, no, kare, ic), 0, 0
    pisir(c, no, o)
    k = [1e9, 1e9, -1e9, -1e9]  # maske ve süzgeç sınırı değiştirir
    cizim_boya._sinir(c, no, kare, [1, 0, 0, 1, 0, 0], k)
    o = min(kat, kenar / max(k[2] - k[0], k[3] - k[1]))
    pay = 120  # içteki film sınırın üstüne taşabilir
    kutu = [int(k[0] * o) - pay, int(k[1] * o) - pay, int((k[2] - k[0]) * o) + 2 * pay, int((k[3] - k[1]) * o) + 2 * pay]
    r = _ciz(c, no, kutu, o, kare=kare, ic=ic)
    r = r.crop(r.getbbox())
    dolu = r.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
    return r.crop(dolu) if dolu and dolu[3] - dolu[1] < 0.75 * r.height else r  # uzaktaki soluk duman (1457 Yanardağ) yapıyı küçültmesin


@functools.lru_cache(maxsize=1)
def _cim():
    from PIL import Image
    r = _film(CIM)
    x, y = r.width // 2, r.height // 2
    return r.crop((x - 110, y - 110, x + 110, y + 110)).resize((KENAR, KENAR), Image.Resampling.BICUBIC).convert("RGB")


def beyazsiz(r, kat=2):
    """Beyaz zeminli küçük resmi (JPEG) büyütüp zeminini siler: kenardan başlayan beyaz alan saydamlaşır, içerideki beyazlar (elbise) kalır.
    Sınırdaki pikselden beyaz payı geri alınır, yoksa koyu kartta açık renkli çerçeve kalır."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    r = r.convert("RGB").resize((r.width * kat, r.height * kat), Image.Resampling.LANCZOS)
    koyu = ImageChops.invert(functools.reduce(ImageChops.darker, r.split()))  # 0: bembeyaz
    m = koyu.point(lambda v: 0 if v < 26 else 255)
    m = _cevrele(m)
    ImageDraw.floodfill(m, (0, 0), 128)
    m = m.crop((1, 1, m.width - 1, m.height - 1)).point(lambda v: 255 if v == 128 else 0)
    sinir = m.filter(ImageFilter.MaxFilter(2 * kat + 1))
    alfa = Image.composite(koyu.point(lambda v: min(255, max(0, v - 10) * 3 // 2)), Image.new("L", r.size, 255), sinir)
    alfa = ImageChops.subtract(alfa, m)
    L = [(tuple(max(0, min(255, (k * 255 - (255 - a) * 255) // a)) for k in p) if 0 < a < 255 else p) + (a,)
         for p, a in zip(r.getdata(), alfa.getdata())]
    s = Image.new("RGBA", r.size)
    s.putdata(L)
    return s


def _cevrele(m):
    """Çevresine bir piksellik zemin ekler: dolgu her kenardan içeri girebilsin."""
    from PIL import Image
    b = Image.new("L", (m.width + 2, m.height + 2), 0)
    b.paste(m, (1, 1))
    return b


def _sigdir(r, en, boy):
    from PIL import Image, ImageChops
    o = min(en / r.width, boy / r.height)
    r = r.resize((max(1, round(r.width * o)), max(1, round(r.height * o))), Image.Resampling.LANCZOS)
    a = r.getchannel("A")  # renk alfayı aşarsa kenarda açık renkli çizgi kalır (önceden çarpılmış resim)
    return Image.merge("RGBA", [ImageChops.darker(k, a) for k in r.split()[:3]] + [a])


def kesit(nolar, binalar):
    """Köy kesiti: çimin üstünde yapı, istenirse önünde birlik. "10i9": 10 numaralı yapı, iç filminin 9. karesi. Çizimi yoksa None."""
    yol = os.path.join(godot.CIZIM_DIR, "kesit-" + "-".join(nolar) + ".png")
    with _kilit:
        return yol if os.path.isfile(yol) or _kesit_yap(yol, nolar, binalar) else None


def _esya_resmi(img, kare, ic):
    """Eşyanın çizimi; çizimi yoksa ya da dosyası boşsa (1410 Bahamut Yüreği) dükkân resmi zeminsiz. O da yoksa None."""
    from PIL import Image
    yol = varlik_yolu(f"buildingsprites/{img}.swf")
    if yol and os.path.getsize(yol):
        return _film(img, kare, ic)
    yol = varlik_yolu(f"buildingthumbs/{img}.jpg")
    if not yol:
        return None
    with Image.open(yol) as r:
        r = beyazsiz(r)
    return r.crop(r.getbbox())


def _kesit_yap(yol, nolar, binalar):
    esyalar = [binalar.get(n.partition("i")[0]) for n in nolar]
    if not all(esyalar):
        return False
    from oyun import cizim_boya
    zemin = _cim().convert("RGBA")
    for i, e in enumerate(esyalar):
        tek = len(esyalar) == 1
        yapi = e["type"] == "b"
        # yapı kareyi doldurup kenarlarından taşar (kesit), birlik önde durur
        r = _esya_resmi(e["img_name"], 0 if yapi else ONDEN, int(nolar[i].partition("i")[2] or 0))
        if r is None:
            return False
        yassi = yapi and r.width > 1.4 * r.height  # tarla gibi yassı yapı küçük kalmasın: kenarları karenin dışına taşar
        r = _sigdir(r, KENAR * (1.5 if yassi else 1.12 if yapi else 0.9), KENAR * (0.9 if yapi else 0.86 if tek else 0.5))
        x = (KENAR - r.width) // 2 if tek or yapi else round(KENAR * 0.92) - r.width
        y = (KENAR - r.height) // 2 if yapi else round(KENAR * 0.95) - r.height
        kat = zemin.copy()
        kat.paste((0, 0, 0, 0), (0, 0, KENAR, KENAR))
        kat.paste(r, (x, y))
        zemin = cizim_boya.ust_uste(zemin, kat)
    _sakla(yol, zemin.convert("RGB"))
    return True


def asil(e):
    """Eşyanın zeminsiz asıl çizimi (buildingsprites), dükkân kartı için. İlk kare bitmiş yapıdır: inşaat iskelesi ayrı dosyadadır. Yoksa None."""
    yol = os.path.join(godot.CIZIM_DIR, f"asil-{e['id']}.png")
    with _kilit:
        if not os.path.isfile(yol):
            kaynak = varlik_yolu(f"buildingsprites/{e['img_name']}.swf")
            if kaynak and os.path.getsize(kaynak):
                from oyun import cizim_boya
                r = cizim_boya.carpmayi_geri_al(_film(e["img_name"], 0 if e["type"] == "b" else ONDEN, kat=6, kenar=ASIL_KENAR))
            else:
                r = _esya_resmi(e["img_name"], 0, 0)
            if r is None:
                return None
            _sakla(yol, r)
    return yol


@app.route("/godot/asil/<int:no>.png")
def godot_asil(no):
    e = next((i for i in get_client_game_config(OYUN_DILI)["items"] if i["id"] == str(no)), None)
    yol = asil(e) if e else None
    return send_file(yol) if yol else ("", 404)


HEDIYE = ("images_new/NoGiftsIcon.png", (44, 44, 168, 164))  # oyunun hediye kutusu, kendi resminin içindeki yeri


def _hediye():
    """NoGiftsIcon.png'deki hediye, zeminsiz: dışarıdan girilen renksiz alan (kart, beyaz çevre, soluk gölge) saydamlaşır."""
    from PIL import Image, ImageChops, ImageDraw
    with Image.open(varlik_yolu(HEDIYE[0])) as r:
        r = r.convert("RGB").crop(HEDIYE[1]).resize([4 * (b - a) for a, b in ((HEDIYE[1][0], HEDIYE[1][2]), (HEDIYE[1][1], HEDIYE[1][3]))], Image.Resampling.LANCZOS)
    k = r.split()
    canli = ImageChops.subtract(functools.reduce(ImageChops.lighter, k), functools.reduce(ImageChops.darker, k))
    m = _cevrele(canli.point(lambda v: 0 if v < 60 else 255))
    ImageDraw.floodfill(m, (0, 0), 128)
    r.putalpha(m.crop((1, 1, m.width - 1, m.height - 1)).point(lambda v: 0 if v == 128 else 255))
    return r.crop(r.getbbox())


def _cevreli(r, en_cok=280):
    """Köyün üstünde seçilsin diye beyaz çevre çizgisi (oyunun kendi düğmelerindeki gibi)."""
    from PIL import Image, ImageFilter
    kat = en_cok / max(r.size)
    r = r.resize((round(r.width * kat), round(r.height * kat)), Image.Resampling.LANCZOS)
    s = Image.new("RGBA", (r.width + 16, r.height + 16), (255, 255, 255, 0))
    alfa = Image.new("L", s.size, 0)
    alfa.paste(r.getchannel("A").point(lambda v: 255 if v > 150 else 0), (8, 8))
    s.putalpha(alfa.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(1)))
    s.alpha_composite(r, (8, 8))
    return s


SILUET = (5, 10, 30)  # bekleyen ruh siyaha boyanır (PopupSoulMixer/update: tint 0); dumanla kaynaşsın diye lacivertin en koyusu


def _isikli(r, tur, en_cok=420):
    """Ruh Kazanı: arkasında ışık duran birlik ("parlak") ya da aynı birliğin düz gölgesi ("siluet")."""
    from PIL import Image, ImageFilter
    kat = en_cok / max(r.size)
    r = r.resize((round(r.width * kat), round(r.height * kat)), Image.Resampling.LANCZOS)
    pay = 36
    alfa = Image.new("L", (r.width + 2 * pay, r.height + 2 * pay), 0)
    govde = r.getchannel("A").point(lambda v: 255 if v > 150 else 0)  # gölgesi ışığa karışmaz
    alfa.paste(govde, (pay, pay))
    s = Image.new("RGBA", alfa.size, (255, 244, 200) if tur == "parlak" else (150, 196, 255))
    s.putalpha(alfa.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(11)).point(lambda v: v if tur == "parlak" else v * 3 // 5))
    if tur == "siluet":
        r = Image.new("RGBA", r.size, SILUET)
        r.putalpha(govde.filter(ImageFilter.GaussianBlur(0.8)))
    s.alpha_composite(r, (pay, pay))
    return s


DUMAN = ("externalized/SoulMixer/SoulMixer_fx_smoke_2.swf", 28, 7)  # kare sayısı ve bir sıradaki kare


@app.route("/godot/ruh/duman.png")
def godot_duman():
    """Ruh Kazanı'nın dumanı (PopupSoulMixer'ın yüklediği film), kareleri yan yana. Lacivert ışıması ve yumuşaklığı filmin kendi süzgeçleridir:
    #00336A dışta 38 piksel (güç 1,59), içte 204 piksel (0,47), kökte 7 piksel bulanıklık."""
    from PIL import Image
    yol = os.path.join(godot.CIZIM_DIR, "duman.png")
    with _kilit:
        if not os.path.isfile(yol):
            from oyun import cizim_boya
            from oyun.cizim import Cizim
            with open(varlik_yolu(DUMAN[0]), "rb") as d:
                c = Cizim(d.read())
            y, en, boy = c.kok["kare"][0][0], 290, 330
            c.film[-5] = {"etiket": {}, "kare": c.kok["kare"][:1]}  # kökteki süzgeç ve renk de sayılsın
            o = 0.8 / y["m"][0]
            s = Image.new("RGBA", (en * DUMAN[2], boy * (DUMAN[1] // DUMAN[2])))
            for i in range(DUMAN[1]):
                r = _ciz(c, -5, [round(y["m"][4] * o) - 140, round(y["m"][5] * o) - 286, en, boy], o, kare=0, ic=i)
                s.paste(cizim_boya.carpmayi_geri_al(r), (i % DUMAN[2] * en, i // DUMAN[2] * boy))
            _sakla(yol, s)
    return send_file(yol)


@app.route("/godot/<any(parlak,siluet):tur>/<int:no>.png")
def godot_isikli(tur, no):
    e = next((i for i in get_client_game_config(OYUN_DILI)["items"] if i["id"] == str(no)), None)
    kaynak = asil(e) if e else None
    if kaynak is None:
        return "", 404
    from PIL import Image
    yol = os.path.join(godot.CIZIM_DIR, f"{tur}-{no}.png")
    with _kilit:
        if not os.path.isfile(yol):
            with Image.open(kaynak) as d:
                r = d.convert("RGBA")
            _sakla(yol, _isikli(r.crop(r.getchannel("A").point(lambda v: 255 if v > 150 else 0).getbbox()), tur))
    return send_file(yol)


@app.route("/godot/cevreli/<ad>.png")
def godot_cevreli(ad):
    """Köy ekranının düğme resimleri: hediye ya da numarası verilen eşya, beyaz çevre çizgisiyle."""
    e = next((i for i in get_client_game_config(OYUN_DILI)["items"] if i["id"] == ad), None)
    kaynak = asil(e) if e else None
    if kaynak is None and ad != "hediye":
        return "", 404
    from PIL import Image
    yol = os.path.join(godot.CIZIM_DIR, f"cevreli-{ad}.png")
    with _kilit:
        if not os.path.isfile(yol):
            if kaynak is None:
                r = _hediye()
            else:
                with Image.open(kaynak) as d:
                    r = d.convert("RGBA")
                r = r.crop(r.getchannel("A").point(lambda v: 255 if v > 150 else 0).getbbox())
            _sakla(yol, _cevreli(r))
    return send_file(yol)


@app.route("/godot/parcalar/<ad>.png")
def godot_parcalar(ad):
    return send_file(parca_resmi(ad)) if ad in PARCALAR else ("", 404)


@app.route("/godot/net/<ad>.png")
def godot_net(ad):
    """Üretim penceresinin köylüleri (images_new/collect_<kaynak><sıra>.jpg), beyaz zeminsiz."""
    kaynak = varlik_yolu(f"images_new/{ad}.jpg") if re.fullmatch(r"collect_[fgsw][0-3]", ad) else None
    if kaynak is None:
        return "", 404
    from PIL import Image
    yol = os.path.join(godot.CIZIM_DIR, f"net-{ad}.png")
    with _kilit:
        if not os.path.isfile(yol):
            with Image.open(kaynak) as r:
                _sakla(yol, beyazsiz(r, 3))
    return send_file(yol)


@app.route("/godot/kesit/<ad>.png")
def godot_kesit(ad):
    if not re.fullmatch(r"\d{1,5}(i\d{1,2})?(-\d{1,5})?", ad):
        return "", 404
    yol = kesit(ad.split("-"), {i["id"]: i for i in get_client_game_config(OYUN_DILI)["items"]})
    return send_file(yol) if yol else ("", 404)
