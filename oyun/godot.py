"""Godot istemcisinin uçları (docs/YOL_HARITASI_GODOT.md, G1): köyün çizilmesi için gerekenler ve çizim paketleri.

Çizimler oyunun kendi SWF'lerinden ilk istendiğinde çevrilir ve indirilen varlıkların yanında saklanır; uygulamanın içinde
ya da depoda oyun dosyası yoktur. Kurallar istemcinin bayt kodundan: konum IsoElement/setGraphic, sıra Utils$/assignZIndex.
"""

import json
import os
import tempfile
import threading

from flask import send_from_directory

from oyun.config import get_client_game_config
from oyun.ekonomi import timestamp_now
from oyun.istemci import _oturumdaki_kayit
from oyun.sunucu import OYUN_DILI, app
from oyun.varliklar import INDIRILEN_DIR, varlik_yolu
from oyun.yokken import uretim_suresi

PAKET_SURUMU = 2  # cizim.py ya da cizim_boya.py çıktısı değişince artar: eski paketler yeniden üretilir
CIZIM_DIR = os.path.join(INDIRILEN_DIR, "godot-cizim-%d" % PAKET_SURUMU)
TARLA = "122"  # Constants.SUBCATFUNC_BUILDING_FARM: assignZIndex tarlayı 20000 geriye alır
ARAZI = 1000  # Expandable Land; 1001... kutup, çöl gibi öbür zeminler (haritanın "skin" alanı)
_kilitler, _kilit = {}, threading.Lock()
_betikler = None


def _betik(ad):
    global _betikler
    if _betikler is None:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "cizim_betikleri.json"),
                  encoding="utf-8") as d:
            _betikler = json.load(d)
    return _betikler.get(ad)


def cizim_paketi(ad):
    """Paketi gerekirse üretir; bilgi dosyasının yolunu döndürür. Çizim yoksa None."""
    yol = os.path.join(CIZIM_DIR, ad + ".json")
    if os.path.isfile(yol):
        return yol
    with _kilit:
        kilit = _kilitler.setdefault(ad, threading.Lock())
    with kilit:
        if os.path.isfile(yol):
            return yol
        kaynak = varlik_yolu(f"buildingsprites/{ad}.swf")
        if kaynak is None:
            return None
        from oyun import cizim_boya
        from oyun.cizim import Cizim
        with open(kaynak, "rb") as d:
            bilgi, sayfalar = cizim_boya.paketle(Cizim(d.read()), ad, betik=_betik(ad))
        os.makedirs(CIZIM_DIR, exist_ok=True)
        for i, s in enumerate(sayfalar):
            _yaz(f"{ad}.{i}.png", lambda d, s=s: s.save(d, "PNG", compress_level=1))
        _yaz(ad + ".json", lambda d: d.write(json.dumps(bilgi, separators=(",", ":")).encode()))  # en son: varsa paket tamdır
    return yol


def _yaz(ad, yazan):
    fd, gecici = tempfile.mkstemp(dir=CIZIM_DIR, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as d:
            yazan(d)
        os.replace(gecici, os.path.join(CIZIM_DIR, ad))
    except BaseException:
        os.unlink(gecici)
        raise


@app.route("/godot/cizim/<dosya>")
def godot_cizim(dosya):
    ad = dosya.rsplit(".", 2 if dosya.endswith(".png") else 1)[0]
    if not ad or not ad.replace("_", "").replace("-", "").isalnum() or not dosya.endswith((".json", ".png")):
        return ("", 404)
    try:
        if cizim_paketi(ad) is None:
            return ("", 404)
    except (ValueError, KeyError, IndexError, OSError) as hata:
        print(f" ! {ad} Godot icin cevrilemedi: {hata}")
        return {"hata": str(hata)}, 422
    return send_from_directory(CIZIM_DIR, dosya)


KOYLULER = (500, 580)  # ID_UNIT_PEASANT_MALE, ID_UNIT_TROLL_PEASANT_MALE
CIFTLIK, SUNAK = "123", 225  # SUBCATFUNC_BUILDING_RANCH, ID_BUILDING_SACRIFICE


def ic_kare(esya, bina, sosyal, simdi, degiskenler=()):
    """Yapının iç filminin karesi (1'den başlar): artı sayıda durur, eksi sayıdan sonra oynar.

    Kaynak: IsoElement/setGraphic @253-268 (1'de durur) ve IsoElement/controlAnimation @547-1424.
    """
    icinde = esya[6] if len(esya) > 6 and isinstance(esya[6], list) else []
    if bina["subcat_functional"] == TARLA and icinde:
        sure = uretim_suresi(esya, bina, degiskenler)
        erkek = icinde[0] in KOYLULER
        if simdi - int(esya[4] or 0) >= sure:
            return 44 if erkek else 45
        return -2 if erkek else -22
    if bina["subcat_functional"] == CIFTLIK:
        return 1 + len(icinde)
    if int(esya[0]) == SUNAK and icinde:
        return -2
    if int(esya[0]) in sosyal:  # Base/IsBeingBuilt: attrs.si duruyorsa yapım sürüyor
        ozellik = esya[7] if len(esya) > 7 and isinstance(esya[7], dict) else {}
        return 2 if ozellik.get("si") is not None else 1  # @609-652: 2 iskeleli, 1 bitmiş hâli
    return 1


def koy_bilgisi(kayit, harita_no=0):
    """Köyün görünmesi için gerekenler. esya: [id, x, y, yön, iç kare]; tanim: {id: [çizim, ad, tür, en, boy, hız, sıra payı]}."""
    harita = kayit["maps"][harita_no]
    ayar = get_client_game_config(OYUN_DILI)
    binalar = {i["id"]: i for i in ayar["items"]}
    sosyal = {int(s["id"]) for s in ayar["social_items"]}
    degiskenler = {int(i) for i in ayar["globals"].get("COLLECT_VARIABLE_IDS") or []}
    simdi = timestamp_now()
    esya = [[int(e[0]), int(e[1]), int(e[2]), int(e[3] or 0),
             ic_kare(e, binalar[str(e[0])], sosyal, simdi, degiskenler) if str(e[0]) in binalar else 1] for e in harita["items"]]
    arazi = str(ARAZI + int(harita.get("skin") or 0))
    gerekli = {str(e[0]) for e in esya} | {arazi}
    tanim = {}
    for kimlik in gerekli & set(binalar):
        i = binalar[kimlik]
        tanim[kimlik] = [i["img_name"], i["name"], i["type"], int(i["width"]), int(i["height"]), float(i["velocity"] or 0),
                         -20000 if i["subcat_functional"] == TARLA else 0]
    return {"ad": harita.get("name") or kayit["playerInfo"].get("name", ""), "esya": [e for e in esya if str(e[0]) in tanim],
            "tanimsiz": sorted(gerekli - set(tanim)), "tanim": tanim, "arazi": arazi, "zemin": [int(g) for g in harita.get("expansions", [])],
            "seviye": harita.get("level"), "kaynak": {k: harita.get(k) for k in ("coins", "food", "wood", "stone", "xp")}}


@app.route("/godot/koy")
def godot_koy():
    _, kayit = _oturumdaki_kayit()
    if kayit is None:
        return {"hata": "Önce imparatorluğa girilmeli."}, 401
    return koy_bilgisi(kayit)
