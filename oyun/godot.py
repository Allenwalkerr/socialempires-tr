"""Godot istemcisinin uçları (docs/YOL_HARITASI_GODOT.md, G1): köyün çizilmesi için gerekenler ve çizim paketleri.

Çizimler oyunun kendi SWF'lerinden ilk istendiğinde çevrilir ve indirilen varlıkların yanında saklanır; uygulamanın içinde
ya da depoda oyun dosyası yoktur. Kurallar istemcinin bayt kodundan: konum IsoElement/setGraphic, sıra Utils$/assignZIndex.
"""

import json
import math
import os
import tempfile
import threading

from flask import request, send_file, send_from_directory

from oyun import dogal, dukkan, gunluk_odul, hedefler, koleksiyon, savas
from oyun.config import en_yuksek_seviye, get_client_game_config, get_item_from_id, seviye_araligi
from oyun.ekonomi import timestamp_now
from oyun.istemci import _oturumdaki_kayit, kaynak_bayraklari, kaynak_yenilendi
from oyun.kayit import neighbors, save_lock, save_session
from oyun.kaynaklar import ISTEMCI_YOLU
from oyun.komutlar import RUH_KARISTIRICI, Arg, add_collectable, command, egitim_suresi, seviye_manasi, yer_bildir
from oyun.oyuncu import giris_gunu_say
from oyun.sunucu import OYUN_DILI, app
from oyun.varliklar import INDIRILEN_DIR, varlik_yolu
from oyun.yokken import DOGAL_KAYNAKLAR, uretim_suresi

PAKET_SURUMU = 4  # cizim.py, pisir.py ya da cizim_boya.py çıktısı değişince artar: eski paketler yeniden üretilir
CIZIM_DIR = os.path.join(INDIRILEN_DIR, "godot-cizim-%d" % PAKET_SURUMU)
# İstemcinin kendi SWF'sindeki simgeler; adı olmayanlar içinde durdukları parçalardan bulunur. Seçili yapının menüsünde
# (menuTools) satış yoktur: 1.4.07'de satış depodan yapılır.
ARAYUZ = {"IconCollect": (), "IconResourcesMC": (), "BotonMove_MC": (), "BotonFlip_MC": (),
          "BotonSell_MC": (),  # adı satış, resmi ve işi yükseltme (AbstractEpIsoElement/initBasicButtons @149-178: upgradeItem)
          "BotonDepo": ("EP_House_MC", "menuTools", "btPutInStorage")}
ARAYUZ.update({"BarraVidaMC": (), "CanKirmizi": ("BarraVidaMC", "barraRoja")})  # can çubuğu
ARAYUZ["BotonKapi"] = ("SE_Lib_fla.buttonAbrirCerrarMuralla_516",)  # sur kapısı: 1 aç, 2 kapat
ARAYUZ.update({"FireMC": (), "BloodSpilled2MC": ()})  # canı azalan yapının yangını, vurulan birliğin kanı
ARAYUZ.update({"NewsButtonGraphic": (), "CollButtonGraphic": (), "AchievementButtonGraphic": ()})  # görevler, menü, dünya düğmeleri
ARAYUZ.update({"StoreButtonGraphic": (), "GiftButtonGraphic": (), "IconAssaultObjectivMC": ()})  # dükkân, depo, ordu düğmeleri
# Pencerelerin zeminleri: istemcinin SWF'sindeki şekillerin numarası. Oyunda nerede durdukları adlarından bellidir.
RESIMLER = {"pencere": ("StoreMC", 980), "kapat": ("closeButt", 77), "kart": ("GiftButtonMC", 3221), "dugme": ("buttonAnim", 450),
            "serit": ("PanelCollection", 251), "c": ("IconResourcesMC", 23), "g": ("IconResourcesMC", 26), "f": ("IconResourcesMC", 29),
            "w": ("IconResourcesMC", 31), "s": ("IconResourcesMC", 33), "nufus": ("topRight", 295), "seviye": ("experienceBar", 309),
            "sure": ("IconResourcesMC", 51), "m": ("IconResourcesMC", 53), "p": ("IconResourcesMC", 58), "sandik": ("IconResourcesMC", 49),
            "nufus_simge": ("IconResourcesMC", 47)}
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


PAKET_FILMLERI = dict.fromkeys(("openPackAnimationF", "rayDragonPack"), "externalized/UnitPacks")  # PopupOpenPack/loadAnim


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
        kaynak = varlik_yolu(ISTEMCI_YOLU if ad in ARAYUZ else f"{PAKET_FILMLERI.get(ad) or ('fx' if ad.startswith('p.') else 'buildingsprites')}/{ad}.swf")
        if kaynak is None:
            return None
        from oyun import cizim_boya
        from oyun.cizim import Cizim
        with open(kaynak, "rb") as d:
            c = Cizim(d.read())
        if ARAYUZ.get(ad):
            c.ad[ad] = _icinden(c, *ARAYUZ[ad])  # tek ad verilirse simgenin kendisi
        bilgi, sayfalar = cizim_boya.paketle(c, ad, betik=_betik(ad))
        os.makedirs(CIZIM_DIR, exist_ok=True)
        for i, s in enumerate(sayfalar):
            _yaz(f"{ad}.{i}.png", lambda d, s=s: s.save(d, "PNG", compress_level=1))
        _yaz(ad + ".json", lambda d: d.write(json.dumps(bilgi, separators=(",", ":")).encode()))  # en son: varsa paket tamdır
    return yol


def _icinden(c, kok, *adlar):
    """Adı verilen simgenin ilk karesinde, verilen adla duran parçanın numarası."""
    no = c.ad[kok]
    for ad in adlar:
        no = next(y["no"] for y in c.film[no]["kare"][0] if y.get("ad") == ad)
    return no


def _yaz(ad, yazan):
    fd, gecici = tempfile.mkstemp(dir=CIZIM_DIR, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as d:
            yazan(d)
        os.replace(gecici, os.path.join(CIZIM_DIR, ad))
    except BaseException:
        os.unlink(gecici)
        raise


def arayuz_resmi(ad):
    """Pencere zemini: şeklin en büyük parçası, düz saydamlıkla (Godot'nun StyleBoxTexture'ı önceden çarpılmışı beklemez)."""
    yol = os.path.join(CIZIM_DIR, f"resim-{ad}.png")
    if not os.path.isfile(yol):
        from oyun import cizim_boya
        from oyun.cizim import Cizim
        with open(varlik_yolu(ISTEMCI_YOLU), "rb") as d:
            c = Cizim(d.read())
        no = RESIMLER[ad][1]
        c.film[-1] = {"etiket": {}, "kare": [[{"no": no, "m": [1, 0, 0, 1, 0, 0], "bas": 0}]]}
        c.ad[ad] = -1
        bilgi, sayfalar = cizim_boya.paketle(c, ad)
        s, x, y, en, boy = max(bilgi["parca"], key=lambda p: p[3] * p[4])[:5]
        os.makedirs(CIZIM_DIR, exist_ok=True)
        _yaz(os.path.basename(yol), lambda d: cizim_boya.carpmayi_geri_al(sayfalar[s].crop((x, y, x + en, y + boy))).save(d, "PNG"))
    return yol


@app.route("/godot/resim/<ad>.png")
def godot_resim(ad):
    return send_file(arayuz_resmi(ad)) if ad in RESIMLER else ("", 404)


@app.route("/godot/kucuk/<ad>.jpg")
def godot_kucuk(ad):
    """Oyunun dükkânda ve depoda gösterdiği küçük resim (buildingthumbs)."""
    yol = varlik_yolu(f"buildingthumbs/{ad}.jpg")
    if yol and not os.path.getsize(yol):  # 2147 Kasırga Yardakçısı'nın küçük resmi kaynakta da boş: kendi çizimi oyunun çimi üstünde
        from oyun.sahne import kesit
        binalar = {i["id"]: i for i in get_client_game_config(OYUN_DILI)["items"]}
        no = next((n for n, i in binalar.items() if i["img_name"] == ad), None)
        yol = no and kesit([no], binalar)
    return send_file(yol) if yol else ("", 404)


@app.route("/godot/dukkan")
def godot_dukkan():
    _, kayit = _oturumdaki_kayit()
    if kayit is None:
        return {"hata": "Önce imparatorluğa girilmeli."}, 401
    ayar = get_client_game_config(OYUN_DILI)
    d = dukkan.dukkan(kayit, 0, ayar)
    binalar = {i["id"]: i for i in ayar["items"]}
    d["tanim"] = {str(n): tanim_satiri(binalar[str(n)], binalar) for n in [u["no"] for u in d["urun"]] + [x[0] for x in d["depo"]]}
    for u in d["urun"]:  # kartta yürüyen asker
        if u["kart"]:
            u["kart"]["cizim"] = binalar[str(u["kart"]["asker"])]["img_name"]
    return d


@app.route("/godot/cizim/<dosya>")
def godot_cizim(dosya):
    ad = dosya.rsplit(".", 2 if dosya.endswith(".png") else 1)[0]
    if not ad or not ad.removeprefix("p.").replace("_", "").replace("-", "").isalnum() or not dosya.endswith((".json", ".png")):
        return ("", 404)
    try:
        if cizim_paketi(ad) is None:
            return ("", 404)
    except (ValueError, KeyError, IndexError, OSError) as hata:
        print(f" ! {ad} Godot icin cevrilemedi: {hata}")
        return {"hata": str(hata)}, 422
    return send_from_directory(CIZIM_DIR, dosya)


# GameStatic/typeCostToFrame: kaynak türünün IconResourcesMC'deki karesi
KAYNAK_KARESI = {"c": 1, "g": 2, "f": 3, "w": 4, "s": 5}
# Toplanmayanlar: dost pazarları (266, 352; IsoElement/collect @212-571 ayrı kural) ve Yuvarlak Masa (389; @140 hemen döner)
TOPLANMAYAN = (266, 352, 389)


def hazir_olma(esya, bina, degiskenler=()):
    """Üretimin biteceği an (sn), üretmiyorsa 0. IsoElement/canCollect: collected_at süresi activation'ı geçince."""
    if bina["type"] != "b" or int(esya[0]) in TOPLANMAYAN or str(bina["subcat_functional"]) in DOGAL_KAYNAKLAR \
            or bina.get("collect_type") not in KAYNAK_KARESI:
        return 0
    sure = uretim_suresi(esya, bina, degiskenler)
    return int(esya[4] or 0) + sure if sure > 0 else 0


KOYLULER = (500, 580)  # ID_UNIT_PEASANT_MALE, ID_UNIT_TROLL_PEASANT_MALE
CIFTLIK, SUNAK = "123", 225  # SUBCATFUNC_BUILDING_RANCH, ID_BUILDING_SACRIFICE


def ic_kare(esya, bina, sosyal, simdi, degiskenler=(), tema=0):
    """Yapının iç filminin karesi (1'den başlar): artı sayıda durur, eksi sayıdan sonra oynar.

    Kaynak: IsoElement/setGraphic @253-268 (1'de durur) ve IsoElement/controlAnimation @547-1424.
    """
    icinde = esya[6] if len(esya) > 6 and isinstance(esya[6], list) else []
    if bina["subcat_functional"] == dogal.AGAC:  # setGraphic @1157-1180: ağaç toprağa uyar (skinMap + 1)
        return tema + 1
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
    if int(esya[0]) in sosyal and int(esya[0]) not in DAVETLI:  # Base/IsBeingBuilt: attrs.si duruyorsa yapım sürüyor
        ozellik = esya[7] if len(esya) > 7 and isinstance(esya[7], dict) else {}
        return 2 if ozellik.get("si") is not None else 1  # @609-652: 2 iskeleli, 1 bitmiş hâli
    return 1


# Oyunun kendi yazıları (Language sabitleri ALERT_CANT_MOVE_TRAINING, ALERT_CANT_STORE_TRAINING, ALERT_TOWNHALL_STORAGE,
# AVISO_NIVEL_MEJORAR, INFO_*_PLURAL)
YAZILAR = {"egitimde_tasinmaz": 1630, "egitimde_kalkmaz": 1632, "konak_kalkmaz": 1784, "seviye_yetmez": 161,
           "yer_yok": 160, "nufus_dolu": 159, "kule_dolu": 1863,
           "g": 311, "f": 313, "w": 315, "s": 317, "c": 319}
DAVETLI = (234, 361, 266, 352, 387, 389, 470)  # bitmiş hâlde dost toplayan yapılar: si'leri yapım sürdüğünü göstermez (clickItem @1684-1760)
KONAK = "135"  # SUBCATFUNC_BUILDING_TOWNHALL


def mesgul(esya, kuyruklar):
    """1: asker eğitiyor (bTrainingUnit), 2: yapımı sürüyor (fauxBar). AbstractEpIsoElement/moveItem, putItemInStorage
    bu hâldeyken iş yapmaz."""
    ozellik = esya[7] if len(esya) > 7 and isinstance(esya[7], dict) else {}
    kuyruk = kuyruklar.get(str(ozellik.get("bq"))) if isinstance(kuyruklar, dict) else None
    if isinstance(kuyruk, dict) and int(kuyruk.get("amount") or 0) > 0:
        return 1
    return 2 if ozellik.get("si") is not None and int(esya[0]) not in DAVETLI else 0


def yukseltme(bina, binalar):
    """[yeni binanın numarası, bedeli, kaynağı, en düşük seviye, tür] ya da None. IsoBuilding/getUpgradeBuilding: upgrades_to > 0;
    bedel yeni binanın tam bedelidir (IsoEngine/getDifferenceCost)."""
    yeni = binalar.get(str(bina.get("upgrades_to") or 0)) if bina["type"] == "b" and int(bina.get("upgrades_to") or 0) > 0 else None
    return yeni and [int(yeni["id"]), int(yeni["cost"] or 0), yeni["cost_type"], int(yeni["min_level"] or 0), yeni["type"]]


def tanim_satiri(i, binalar):
    return [i["img_name"], i["name"], i["type"], int(i["width"]), int(i["height"]), float(i["velocity"] or 0),
            -20000 if i["subcat_functional"] == TARLA else 0, KAYNAK_KARESI.get(i.get("collect_type"), 0), hasat_odunu(i),
            max(1, int(i["max_frame"] or 1)), i["subcat_functional"] == KONAK, yukseltme(i, binalar), i["subcat_functional"],
            *(int(float(i.get(a) or 0)) for a in ("unit_capacity", "life", "attack", "defense", "attack_range")), *savas.savas_satiri(i)]


def koy_bilgisi(kayit, harita_no=0):
    """Köyün görünmesi için gerekenler. esya: [id, x, y, yön, iç kare, hazır olma anı, içindeki birim, hazırken iç kare,
    meşgul, eğitim, içindekiler, girebilenler]; tanim: {id: [çizim, ad, tür, en, boy, hız, sıra payı, kaynak karesi, hasat odunu, yön sayısı, konak mı,
    yükseltme, işlevi, sığası, can, saldırı, savunma, menzil, vuruş aralığı, uçar mı, mermi, ırk, davranış, üstün olduğu işlev]}."""
    harita = kayit["maps"][harita_no]
    ayar = get_client_game_config(OYUN_DILI)
    binalar = {i["id"]: i for i in ayar["items"]}
    sosyal = {int(s["id"]) for s in ayar["social_items"]}
    degiskenler = {int(i) for i in ayar["globals"].get("COLLECT_VARIABLE_IDS") or []}
    simdi = timestamp_now()
    kuyruklar = kayit.get("privateState", {}).get("barracksQueues")
    birimler = [binalar[k] for k in sorted({str(e[0]) for e in harita["items"]}) if binalar.get(k, {}).get("type") == "u"]
    esya = [[int(e[0]), int(e[1]), int(e[2]), int(e[3] or 0),
             *_hal(e, binalar.get(str(e[0])), sosyal, simdi, degiskenler, int(harita.get("skin") or 0)), mesgul(e, kuyruklar),
             dukkan.egitim(e, binalar.get(str(e[0])), harita, kuyruklar, binalar), dukkan._icindekiler(e),
             dukkan.girebilenler(binalar.get(str(e[0])), dukkan._icindekiler(e), birimler)] for e in harita["items"]]
    kazan = bedava_kazan(kayit, harita, ayar)
    arazi = str(ARAZI + int(harita.get("skin") or 0))
    metinler = {int(m["id"]): m["text"] for m in ayar["localization_strings"]}
    saldiri = savas.saldiri_bilgisi(harita, metinler)
    koyde = {str(e[0]) for e in esya} | {arazi} | {str(n) for n in kazan[:1]}
    gerekli = koyde | {str(i) for e in esya for i in e[10]} | {str(i) for i in saldiri["tum"]} \
        | {str(n) for n in dogal.YENILENEN} | {str(dukkan.BINICI[n]) for n in {int(e[0]) for e in esya} & set(dukkan.BINICI)}
    tanim = {kimlik: tanim_satiri(binalar[kimlik], binalar) for kimlik in gerekli & set(binalar)}
    return {"ad": harita.get("name") or kayit["playerInfo"].get("name", ""), "esya": [e for e in esya if str(e[0]) in tanim],
            "tanimsiz": sorted(gerekli - set(tanim)), "tanim": tanim, "arazi": arazi, "zemin": [int(g) for g in harita.get("expansions", [])],
            "depo": sum(max(0, int(a or 0)) for a in (kayit.get("privateState") or {}).get("gifts") or []), "seviye": harita.get("level"), "kaynak": kaynaklar(kayit, harita), "simdi": simdi, "kasaba": harita_no,
            "savas": saldiri, "binici": dukkan.BINICI, "arazi_bedeli": arazi_bedeli(kayit, harita, ayar), "asama": seviye_bilgisi(harita, ayar),
            "dogal": dogal.dogal_bilgi(int(harita.get("level") or 1), binalar, harita), "degisken": sorted(degiskenler), "pencereli": _pencereli(koyde, binalar), "kazan": kazan, "karisan": {f"{e[1]},{e[2]}": n for e in harita["items"] if (n := kazan_bitisi(e, kuyruklar))}, "gerekli": sorted(koyde & set(tanim)),
            "kuyruk_no": max([int(k) for k in kuyruklar or {} if str(k).isdigit()], default=0),
            "nufus": dukkan.nufus(harita, kuyruklar, binalar), "azami_nufus": dukkan.EN_COK_NUFUS,
            "yazi": {k: " ".join(metinler[n].split()) for k, n in YAZILAR.items()}}


def bedava_kazan(kayit, harita, ayar):
    """IsoEngine/checkSoulMixer: seviyesi yeten, köyünde ve deposunda Ruh Kazanı olmayan oyuncuya bir tane bedava kurulur (59, 59 çevresi).
    Yerini Godot bulur ve istemcinin komutunu yollar: buy [1529, x, y, 0, kasaba, 1, 1, "b"]. [no, x, y] ya da []."""
    depo = (kayit.get("privateState") or {}).get("gifts") or []
    if int(harita.get("level") or 1) < int(ayar["globals"]["SOUL_MIXER_MIN_LEVEL"]) or any(int(e[0]) == RUH_KARISTIRICI for e in harita["items"]) \
            or len(depo) > RUH_KARISTIRICI and int(depo[RUH_KARISTIRICI] or 0) > 0:
        return []
    return [RUH_KARISTIRICI, 59, 59]


def kazan_bitisi(e, kuyruklar):
    """Kazanda karışan birliğin hazır olacağı an; karışan yoksa 0."""
    k = dukkan.kuyrugu(e, kuyruklar) if int(e[0]) == RUH_KARISTIRICI else None
    return int(k["ts"]) + egitim_suresi(get_item_from_id(int(k["unit"])), True) if k and int(k.get("amount") or 0) > 0 else 0


def _pencereli(nolar, binalar):
    from oyun.pencereler_koy import ISLEV_PENCERESI, YAPI_PENCERESI
    L = {n: YAPI_PENCERESI.get(n) or ISLEV_PENCERESI.get(binalar.get(n, {}).get("subcat_functional")) for n in nolar}
    return {n: p for n, p in L.items() if p}


def arazi_bedeli(kayit, harita, ayar):
    """Base/purchaseLand: [altın, nakit, altınla almak için gereken komşu, olan komşu]; ortadaki dokuz arazi açıldıysa []."""
    acik = {int(g) for g in harita.get("expansions") or []}
    fiyat = ayar["expansion_prices"]
    if acik >= set(dogal.ORTA):
        return []
    f = fiyat[min(len(acik) - 1, len(fiyat) - 1)]
    return [int(f["coins"]), int(f["cash"]), int(f["neighbors"]), len(neighbors(kayit["playerInfo"]["pid"]))]


def seviye_bilgisi(harita, ayar):
    """PlayerStatus/checkForLevelUp: [alt eşik, sonraki eşik, sonraki seviyenin ödülünün türü, miktarı, adı, açılan yapılar, mana]; son seviyede
    ödül yoktur. Yapılar PopupLevelUp/_getUnlockedBuildings'teki gibi süzülür; ırk, oyuncununkidir (istemci hep insanınkini gösterir)."""
    sv = int(harita.get("level") or 1)
    o = ayar["levels"][sv] if sv < en_yuksek_seviye() else {}
    return [*seviye_araligi(sv), o.get("reward_type") or "", int(o.get("reward_amount") or 0), o.get("name") or "",
            [[int(i["id"]), i["name"]] for i in ayar["items"] if i["type"] == "b" and i["race"] == harita.get("race", "h") and int(i.get("in_store") or 0) > 0
             and int(i.get("min_level") or 0) == sv + 1] if o else [], seviye_manasi(sv + 1) if o else 0]


def _hal(esya, bina, sosyal, simdi, degiskenler, tema=0):
    if bina is None:
        return [1, 0, 0, 1]
    icinde = esya[6] if len(esya) > 6 and isinstance(esya[6], list) else []
    hazir = hazir_olma(esya, bina, degiskenler)
    return [ic_kare(esya, bina, sosyal, simdi, degiskenler, tema), hazir, len(icinde), ic_kare(esya, bina, sosyal, max(simdi, hazir), degiskenler, tema)]


def hasat_odunu(bina):
    """Tarla hasadında istemcinin kendisinin düştüğü odun: Math.round(collect / 3) (IsoElement/collect @3438-3505)."""
    return math.floor(float(bina.get("collect") or 0) / 3 + 0.5) if bina["subcat_functional"] == TARLA else 0


def kaynaklar(kayit, harita):
    return {"c": kayit["playerInfo"].get("cash", 0), "g": harita.get("coins"), "f": harita.get("food"), "w": harita.get("wood"),
            "s": harita.get("stone"), "xp": harita.get("xp"), **{k: (kayit.get("privateState") or {}).get(a, 0) for k, a in (("m", "mana"), ("p", "potion"))}}


@app.route("/godot/koy")
def godot_koy():
    uid, kayit = _oturumdaki_kayit()
    if kayit is None:
        return {"hata": "Önce imparatorluğa girilmeli."}, 401
    yer_bildir(uid, True)  # kendi köyü: öldürülen düşmanın ödülü verilir (komutlar.kill)
    with save_lock:
        simdi = timestamp_now()
        giris_gunu_say(kayit, simdi)
        verildi, _ = gunluk_odul.isle(kayit)
        kayit["playerInfo"]["last_logged_in"] = simdi
        _kaynaklari_yenile(kayit, 0)
        save_session(uid)
        return {**koy_bilgisi(kayit), "gunluk_odul": verildi, **_gorev_bilgisi(kayit, 0)}


def _kaynaklari_yenile(kayit, no):
    """Köy açılırken: süresi dolan taş ve altın geri gelir, eksilen ağaç, maden ve hayvan günde bir tamamlanır."""
    harita, ayar = kayit["maps"][no], get_client_game_config(OYUN_DILI)
    binalar = {i["id"]: i for i in ayar["items"]}
    n = dogal.yenilenenler(harita, timestamp_now(), float(binalar["80"]["activation"]))
    if kaynak_bayraklari(kayit)[no]:
        n += dogal.tamamla(kayit, harita, binalar, int(ayar["globals"].get("ANIMALS_PER_DAY", 20)))
        kaynak_yenilendi(kayit, no)
        n += 1
    return n


def _gorev_bilgisi(kayit, no):
    ayar = get_client_game_config(OYUN_DILI)
    return {"odul_bekleyen": hedefler.odul_bekleyen(kayit, kayit["maps"][no], ayar),
            "gorev_turleri": sorted({h["types"] for h in hedefler.etkin(kayit, kayit["maps"][no], ayar) if not hedefler.bitti(kayit, h)})}


def _dosttan_iste(kayit, veri):
    """Pencerelerin "Dosttan iste" düğmesi: istemcide sayfanın açtığı pencereydi (showPopupSEHelp*), burada bot yardımıdır (KAR-26...29)."""
    istek = [k for k in veri["commands"] if isinstance(k, dict) and k.get("cmd") == "dosttan_iste"]
    veri["commands"] = [k for k in veri["commands"] if k not in istek]
    yazi = ""
    for k in istek:
        from oyun.bot_yardim import yardim_et
        cevap, kod = yardim_et(kayit, k["args"][0] if isinstance(k.get("args"), list) and k["args"] and isinstance(k["args"][0], dict) else {})
        yazi = "Bir dost yardıma geldi." if kod == 200 else \
            "Bugün bir dost geldi, yarın yenisi gelir." if cevap.get("yarin") else cevap["hata"].replace("bot", "dost")
    return yazi


def _sunucu_islerini_cevir(kayit, veri):
    """İstemcinin kendi attığı zarlar (oyun/pencereler_teklif.py): düğmenin işi yerinde istemcinin komutlarına çevrilir. (bildirim, çıkanlar)"""
    from oyun.pencereler import Ortam
    from oyun.pencereler_teklif import cikanlar, sunucu_isi
    yazi, L, cikan = "", [], []
    for k in veri["commands"]:
        if isinstance(k, dict) and k.get("cmd") == "sunucu_isi" and isinstance(k.get("args"), list) and k["args"]:
            try:
                o = Ortam(kayit)
                yazi, komutlar = sunucu_isi(o, *k["args"])
                cikan = cikanlar(o, komutlar)
            except (TypeError, ValueError):  # elle bozulmuş istek
                continue
            L += [{"cmd": ad, "args": a} for ad, a in komutlar]
        else:
            L.append(k)
    veri["commands"] = L
    return yazi, cikan


def _ada_malzemesi(uid, kayit, yapi, uygulanan, olaylar):
    """Ada Ocağı açıkken toplamaktan ve ölen düşmandan düşen malzeme."""
    from oyun.pencereler import Ortam
    from oyun.pencereler_teklif import ada_dusen
    from oyun.komutlar import bina_bul
    toplanan = [e[7] for k in uygulanan if isinstance(k, dict) and k.get("cmd") == "collect_new"
                for e in [bina_bul(yapi, *(int(x) for x in k["args"][:2]))] if e and len(e) > 7]
    olen = sum(n for ad, _, n in olaylar if ad == "dusman")
    if not toplanan and not olen:
        return []
    L = ada_dusen(Ortam(kayit), toplanan, olen)
    if L:
        command(uid, {"commands": [{"cmd": "collect_game_add_item", "args": [no, 0]} for no in L]})
    return L


_son_istek = {}


def _olaylari_isle(uid, kayit, veri):
    """Komutları uygular; uygulananları görevlere sayar, kesilen kaynaktan ve ölen düşmandan düşen koleksiyon parçasını verir."""
    istek = (veri.get("first_number"), json.dumps(veri["commands"], sort_keys=True))
    if istek[0] is not None and _son_istek.get(uid) == istek:  # yanıtı ulaşmamış paket: ne zar yeniden atılır ne dost bir daha gelir
        return {"biten_gorev": [], "parca": [], "bildirim": "", "cikan": []}
    _son_istek[uid] = istek
    ayar, harita = get_client_game_config(OYUN_DILI), kayit["maps"][0]
    binalar = {i["id"]: i for i in ayar["items"]}
    yapi = {"items": [[dict(a) if isinstance(a, dict) else a for a in e] for e in harita["items"]]}  # olayın yeri komuttan önceki haritadan okunur
    nakit = int(kayit["playerInfo"].get("cash") or 0)
    bildirim, cikan = _dosttan_iste(kayit, veri), []
    if not bildirim:
        bildirim, cikan = _sunucu_islerini_cevir(kayit, veri)
    uygulanan = command(uid, veri)
    harita = kayit["maps"][0]
    L = hedefler.komut_olaylari(yapi, uygulanan, binalar)
    harcanan = nakit - int(kayit["playerInfo"].get("cash") or 0)
    if harcanan > 0:
        L.append(("harca", {"no": "c"}, harcanan))
    biten = hedefler.say(kayit, harita, ayar, L, dukkan.nufus(harita, kayit["privateState"].get("barracksQueues"), binalar)[0])
    parcalar = []
    for ad, o, _ in L:
        b = binalar.get(str(o.get("no")), {})
        kaynak = koleksiyon.HASAT if ad == "topla" and str(o["islev"]) in (dogal.AGAC, dogal.TAS, dogal.ALTIN) \
            else None if ad != "dusman" else koleksiyon.PATRON if b.get("subcat_functional") == koleksiyon.PATRON_ISLEV else koleksiyon.DUSMAN
        d = None if kaynak is None else koleksiyon.dusen(kaynak, harita.get("race"))
        if d:
            add_collectable(kayit, Arg(list(d)))
            parcalar.append(list(d))
    if _ada_malzemesi(uid, kayit, yapi, uygulanan, L) and not bildirim:
        bildirim = "Ada Ocağı için malzeme buldun!"
    if biten or parcalar or L or bildirim:
        save_session(uid)
    return {"biten_gorev": biten, "parca": parcalar, "bildirim": bildirim, "cikan": cikan}


def _tamsayili(x):
    """Godot, JSON'dan okuduğu her sayıyı ondalıklı geri yollar (33 yerine 33.0). Numaraları yazı olarak karşılaştıran komut
    (buy_offer_pack, buy_super_offer_pack...) bunu bulamaz ve hiçbir şey yapmazdı; istemcinin yolladığı gibi tam sayıya çevrilir."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return [_tamsayili(v) for v in x] if isinstance(x, list) else {k: _tamsayili(v) for k, v in x.items()} if isinstance(x, dict) else x


@app.route("/godot/komut", methods=["POST"])
def godot_komut():
    """İstemcinin command.php ile yolladığı komutların aynısı: {"first_number", "commands": [{"cmd", "args"}]}. Yanıt: yeni kaynaklar."""
    uid, kayit = _oturumdaki_kayit()
    veri = request.get_json(silent=True)  # yalnız application/json: başka siteden form ile yollanamaz
    if kayit is None:
        return {"hata": "Önce imparatorluğa girilmeli."}, 401
    if not isinstance(veri, dict) or not isinstance(veri.get("commands"), list):
        return {"hata": "Komut paketi bozuk."}, 400
    veri = _tamsayili(veri)
    with save_lock:
        olanlar = _olaylari_isle(uid, kayit, veri)
        koy = koy_bilgisi(kayit)
        return {**olanlar, **_gorev_bilgisi(kayit, 0), **{k: koy[k] for k in ("kaynak", "depo", "seviye", "esya", "tanim", "simdi", "nufus", "kuyruk_no", "dogal", "zemin", "arazi", "arazi_bedeli", "asama", "pencereli", "kazan", "karisan")}}
