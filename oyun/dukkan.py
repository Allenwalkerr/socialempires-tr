"""Dükkân, depo, nüfus ve asker eğitimi kuralları: Godot istemcisi için (docs/YOL_HARITASI_GODOT.md, G2).

Oyunun 1.4.07 istemcisinde bu denetimler ekranda yapılır, sunucuya yalnızca sonuç gelir. Burada aynı kurallar bayt kodundan
yazıldı: BuildingWindow/createButtons (liste ve sıra), Base/checkBuildingConstructionLimit (yapı sınırları),
PlayerStatus/updatePopulation (nüfus), IsoBuilding/UnitTrainingStart (eğitim).
"""

import re

from oyun.config import get_item_from_id
from oyun.komutlar import KAYNAK_ALANI, KUYRUK_SINIRI, RUH_KARISTIRICI, egitim_bedeli, egitim_suresi

EN_COK_NUFUS = 175  # Config.MAX_POPULATION; harikalar üstüne eklenir
HARIKA, ULU_KILISE = "5", 470  # Constants.CAT_WONDER, ID_BUILDING_WONDER_SOCIAL
EV, HAMAM, KULE, PAZAR, KARTAL, SUR = "111", 230, "211", "132", "136", "221"  # SUBCATFUNC_BUILDING_* (HAMAM: ID_BUILDING_BATHS)
KULE_SINIRI = 10  # Config.MAX_TOWERS_PER_BIGTILE: açık her arazi için
KOYUN, INEK = (11, 190, 191), (12, 192, 193)  # BuildingLimits
SINIRSIZ_BIRLIK = (615, 635)  # ID_UNIT_MUMMY, ID_UNIT_ENT
# Aynı numaradan en çok bu kadar (Base/checkBuildingConstructionLimit @685-2280)
EN_COK = {no: 1 for no in (
    5, 6, 7, 13, 14, 15, 16, 17, 18, 77, 78, 79, 202, 203, 204, 205, 300, 301, 302, 312, 313, 314, 315, 316, 317, 318, 319, 320,
    22, 24, 25, 150, 151, 197, 212, 218, 220, 221, 222, 223, 224, 226, 229, 231, 232, 233, 234, 244, 261, 262, 266, 271, 299,
    325, 343, 344, 352, 363, 366, 378, 387, 389, 397, 415, 428, 430, 470, 486, 1232, 1233, 1255, 1283, 1284, 1299, 1316, 1345,
    1346, 1372, 1394, 1405, 1441, 1463, 1499)}
EN_COK[RUH_KARISTIRICI] = 2
EN_COK[226] = 3  # ID_BUILDING_HATCHERY


def _tam(x):
    try:
        return int(float(x or 0))
    except (TypeError, ValueError):
        return 0


def _icindekiler(e):
    return e[6] if len(e) > 6 and isinstance(e[6], list) else []


def kuyrugu(e, kuyruklar):
    """Yapının eğitim kuyruğu {"ts", "amount", "unit"} ya da None (attrs.bq)."""
    ozellik = e[7] if len(e) > 7 and isinstance(e[7], dict) else {}
    k = kuyruklar.get(str(ozellik.get("bq"))) if isinstance(kuyruklar, dict) else None
    return k if isinstance(k, dict) and _tam(k.get("amount")) > 0 else None


def nufus(harita, kuyruklar, binalar):
    """[şimdiki, en çok]. Birlikler, yapıların içindekiler ve eğitim kuyruğu sayılır; yapıların verdiği en çok 175'tir, harikalar
    ayrıca eklenir (IsoEngine/addElement @405-446, getAdditionalPopulation)."""
    simdiki = veren = ek = 0
    for e in harita["items"]:
        b = binalar.get(str(e[0]))
        if b is None:
            continue
        if b["type"] == "u":
            simdiki += _tam(b["population"])
            continue
        n = _tam(b["population"])
        k = kuyrugu(e, kuyruklar)
        if k:
            simdiki += _tam(k["amount"]) * _tam(binalar.get(str(k.get("unit")), {}).get("population"))
        if n > 0 or _tam(b["unit_capacity"]) > 0:
            veren += n
            simdiki += sum(_tam(binalar.get(str(i), {}).get("population")) for i in _icindekiler(e) if not isinstance(i, (list, dict)))
            ek += n if b["category_id"] == HARIKA and int(e[0]) != ULU_KILISE else 0
        if int(e[0]) == ULU_KILISE:  # kendi nüfusu değil, dostlarla artan pay eklenir; listeye bir kez girer (addElement @535: jump)
            ek += 10 * _tam(harita.get("increasedPopulation"))  # globals.POPULATION_INCREASE
    return [simdiki, min(EN_COK_NUFUS, veren) + ek]


def engel(bina, harita, binalar, ayar, yazi, nufus_=(0, 10 ** 9)):
    """Alınamıyorsa oyunun kendi uyarısı, alınabiliyorsa "". Kulelerin arazi başına sınırı yere bağlıdır, onu Godot denetler."""
    no, alt = int(bina["id"]), bina["subcat_functional"]
    sayilar = {}
    for e in harita["items"]:
        sayilar[int(e[0])] = sayilar.get(int(e[0]), 0) + 1

    def altsayi(aranan, haric=()):
        return sum(n for k, n in sayilar.items() if k not in haric and binalar.get(str(k), {}).get("subcat_functional") == aranan)

    if bina["type"] == "u":
        n = _tam(bina["population"])
        if n > 0 and nufus_[0] + n > nufus_[1]:
            return yazi("AVISO_TOPE_ALOJAMIENTO")
        sinir = _tam(bina.get("units_limit"))
        if n > 0 and sinir and sayilar.get(no, 0) >= sinir and no not in SINIRSIZ_BIRLIK:
            return yazi("AVISO_TOPE_UNIDADES")
        return ""
    if alt == KULE and altsayi(KULE) >= len(harita.get("expansions", [])) * KULE_SINIRI:
        return yazi("AVISO_TOPE_TORRES").replace("#0#", str(KULE_SINIRI))
    if alt == EV and no != HAMAM:
        sinirlar = ayar["globals"].get("TOWNHALL_HOUSE_LIMIT") or {}
        konak = next((binalar[str(k)] for k in sayilar if str(k) in sinirlar and str(k) in binalar), None)
        if konak and altsayi(EV, (HAMAM,)) >= _tam(sinirlar[konak["id"]]):
            return yazi("MAX_NUM_OF_HOUSES_REACHED").replace("#0#", konak["name"]).replace("#1#", str(sinirlar[konak["id"]])) \
                + (yazi("MAX_NUM_OF_HOUSES_REACHED_UPGRADE") if _tam(konak["upgrades_to"]) > 0 else "")
    for grup in (KOYUN, INEK):
        if no in grup and sum(sayilar.get(k, 0) for k in grup) >= 1:
            return yazi("POPUP_TOPE_EDIFICIOS_RANCH")
    if alt in (PAZAR, KARTAL) and altsayi(alt) >= 1 or sayilar.get(no, 0) >= EN_COK.get(no, 10 ** 9):
        return yazi("POPUP_TOPE_EDIFICIOS").replace("#0#", bina["name"])
    return ""


SIMGE = {1: 1, 2: 29, 3: 39, 4: 129, 5: 53, 12: 240}  # kategorinin düğmesindeki eşya; ırkın dükkânında yoksa kategorinin ilki
KAYNAK_ADI = {"g": "altın", "w": "odun", "f": "erzak", "s": "taş", "c": "nakit", "p": "iksir"}


def bilgi(b, binalar):
    """Kartta tek satır: eşya ne işe yarar. Sayılar eşyanın kendi kaydından; süs eşyasında ""."""
    guc, can, veren = _tam(b.get("attack")), _tam(b.get("life")), _tam(b.get("collect"))
    egitilen = binalar.get(str(b.get("trains")))
    if b["type"] == "u" or guc:
        return f"Saldırı {guc}, can {can}" if guc else f"Can {can}"
    if _tam(b["population"]) > 0:
        return f"+{_tam(b['population'])} nüfus"
    if egitilen:
        return egitilen["name"] + " eğitir"
    if veren and float(b.get("activation") or 0) > 0 and b.get("collect_type") in KAYNAK_ADI:
        return f"{veren} {KAYNAK_ADI[b['collect_type']]} üretir"
    return ""


# InfoButtonOver/updateInfo @4160-4281: kartta gösterilen değerler, oyunun sırasıyla. Son alan: büyüğü mü iyi (1), küçüğü mü (-1), fark yazılmaz (0)
KART_DEGERLERI = (("can", "life", 1), ("saldırı", "attack", 1), ("vuruş arası", "attack_interval", -1), ("hız", "velocity", 1), ("menzil", "attack_range", 1),
                  ("nüfus", "population", 0))
ACIKLAMA = {24: "STORE_EDIFICIO_IGLESIA_1", 1364: "STORE_EDIFICIO_IGLESIA_1", 212: "STORE_EDIFICIO_CATEDRAL", 362: "STORE_EDIFICIO_IGLESIA",  # @4311-4963
            213: "STORE_EDIFICIO_TALLER", 215: "STORE_EDIFICIO_DEMOLICION", 370: "STORE_EDIFICIO_ELEFANTE", 393: "STORE_EDIFICIO_CUARTEL1",
            385: "STORE_EDIFICIO_TAMBORILERO", 372: "STORE_EDIFICIO_RINOCERONTE", 371: "STORE_EDIFICIO_TORRE_MOVIL", 415: "STORE_EDIFICIO_PIRAMIDE"}


def kart(b, onceki, harita, binalar, yazi):
    """Dükkânın bilgi kartı (InfoButtonOver): yapının eğittiği birliğin ya da birliğin kendisinin değerleri. onceki: ailedeki bir önceki eşya.
    {asker: no, baslik, bedel: [[kaynak, miktar]], deger: [[ad, sayı, fark yazısı]], aciklama}; birlikle ilgisi yoksa None."""
    def birlik(x):
        return x if x and x["type"] == "u" else binalar.get(str(x.get("trains"))) if x else None
    u = birlik(b)
    if u is None:
        return None
    o = birlik(onceki)
    deger = []
    for ad, alan, yon in KART_DEGERLERI:
        fark = _tam(u[alan]) - _tam(o[alan]) if o else 0
        deger.append([ad, str(_tam(u[alan])), f"{fark:+d}".replace("-", "−") if fark * yon > 0 else ""])
    bedel = []
    if b["type"] == "b":
        para, yemek = egitim_bedeli(harita, u)
        bedel = [x for x in ([u["cost_type"], para], ["f", 0 if u["subcat_functional"] == KOYLU else yemek]) if x[1]]
    return {"asker": int(u["id"]), "baslik": u["name"] + " eğitir" if b["type"] == "b" else "", "bedel": bedel, "deger": deger,
            "aciklama": yazi(ACIKLAMA[int(b["id"])]) if int(b["id"]) in ACIKLAMA else ""}


OZELLI = (3, 12)  # özel ocakları ayrı raflarda duran bölümler: Ordu, Yeni
RAF_BOYU = 5  # ailesi olmayanlardan bir rafa en çok bu kadar
ROMA = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII")


def _tur_sozu(b, binalar):
    """Rafın alt yazısı: ailenin askeri nasıl dövüşür. Menzili 2-3 olanlar iri ya da uzun silahlı yakın dövüşçüdür."""
    u = b if b["type"] == "u" else binalar.get(str(b.get("trains")))
    if u is None or not _tam(u["attack"]):
        return ""
    return "Kuşatma aracı" if u["subcat_functional"] == KUSATMA_BIRLIGI else "Uzaktan vurur" if _tam(u["attack_range"]) > 3 else "Yakın dövüş"


def raflar(nolar, kategori, binalar):
    """Bir kategorinin rafları: [{ad, alt, urun: [[no, rafın önündeki yazı, altındaki küçük yazı]], aile, ozel}]. Aile yükseltme zinciridir
    (upgrades_to). Ailesi olmayan ocaklar "Özel Ocaklar", hazır satılan birlikler "Özel Birlikler" raflarındadır; kalanlar alt kategorisine
    göre. Hepsi türüne, sonra seviyesine göre sıralanır."""
    satilan = set(nolar)
    sonraki = {n: _tam(binalar[str(n)].get("upgrades_to")) for n in nolar}
    hedef = {s for s in sonraki.values() if s in satilan}
    kalan, aileler = set(nolar), []
    for n in sorted((n for n in nolar if n not in hedef), key=lambda n: (_tam(binalar[str(n)]["min_level"]), n)):
        zincir = []
        while n in kalan:
            zincir.append(n)
            kalan.discard(n)
            n = sonraki[n]
        if len(zincir) > 1:
            aileler.append(zincir)
        else:
            kalan.update(zincir)
    sira = {_tam(a["id"]): i for i, a in enumerate(kategori["sub"])}

    def altinin(n):
        return sira.get(_tam(binalar[str(n)]["subcategory_id"]), 99)
    L = []
    for z in sorted(aileler, key=lambda z: (altinin(z[0]), _tam(binalar[str(z[0])]["min_level"]))):
        kok = {re.sub(r"\s+([IVX]+|\d+)$", "", binalar[str(n)]["name"]) for n in z}
        ayni = len(kok) == 1
        L.append({"ad": kok.pop() if ayni else kategori["sub"][altinin(z[0])]["name"], "alt": _tur_sozu(binalar[str(z[0])], binalar), "aile": True, "ozel": False,
                  "urun": [[n, f"Seviye {ROMA[i]}" if ayni else binalar[str(n)]["name"], ""] for i, n in enumerate(z)]})
    def sirali(nolar):
        return sorted(nolar, key=lambda n: (altinin(n), _tam(binalar[str(n)]["min_level"]), n))
    if int(kategori["id"]) in OZELLI:
        for ad, L2 in (("Özel Ocaklar", [n for n in kalan if binalar[str(n)]["type"] == "b" and _tam(binalar[str(n)].get("trains"))]),
                       ("Özel Birlikler", [n for n in kalan if binalar[str(n)]["type"] == "u"])):
            kalan.difference_update(L2)
            boy = 4 if len(L2) == 4 else 3  # dört taneyse tek rafta; yoksa üçer üçer
            L += [{"ad": ad, "alt": "", "aile": False, "ozel": True, "urun": [[n, binalar[str(n)]["name"], _tur_sozu(binalar[str(n)], binalar)]
                                                                              for n in sirali(L2)[j:j + boy]]} for j in range(0, len(L2), boy)]
    for i, a in enumerate(kategori["sub"]):
        tek = sorted((n for n in kalan if altinin(n) == i), key=lambda n: (_tam(binalar[str(n)]["min_level"]), n))
        L += [{"ad": a["name"], "alt": "", "aile": False, "ozel": False, "urun": [[n, binalar[str(n)]["name"], ""] for n in tek[j:j + RAF_BOYU]]}
              for j in range(0, len(tek), RAF_BOYU)]
    return L


def satis(b):
    """Depodan satınca geri gelen (komutlar.satis_iadesi: bedelin %5'i, nakitle alınanda yok): "50 altın" ya da ""."""
    n = int(0.05 * _tam(b.get("cost")))
    return f"{n} {KAYNAK_ADI[b['cost_type']]}" if n > 0 and b.get("cost_type") in KAYNAK_ALANI else ""


def dukkan(kayit, harita_no, ayar):
    """{"kategori": [{id, ad, alt: [[id, ad]]}], "urun": [{no, ad, resim, kat, alt, bedel, tur, seviye, kilit, engel, tip, nufus, bilgi}],
    "depo": [[no, ad, resim, adet, tip, bilgi, satınca gelen]]}. Sıra: açıklar (önce nakitsizler), sonra seviyesi yetmeyenler, seviyesine göre."""
    harita = kayit["maps"][harita_no]
    binalar = {i["id"]: i for i in ayar["items"]}
    metin = {m["name"]: " ".join(m["text"].split()) for m in ayar["localization_strings"]}
    erken = kayit["privateState"].get("unlockedEarlyBuildings") or {}
    seviye = _tam(harita.get("level"))
    satilan = ("2", "4") if harita.get("race") == "t" else ("1", "3")
    n = nufus(harita, kayit["privateState"].get("barracksQueues"), binalar)
    kategoriler = [k for k in ayar["categories"].values() if k.get("id") is not None]
    gosterilen = {str(k["id"]) for k in kategoriler}
    urun = []
    for b in ayar["items"]:
        if b["in_store"] not in satilan or b["category_id"] not in gosterilen:
            continue
        kilit = _tam(b["min_level"]) > seviye and not erken.get(b["id"])
        urun.append(((kilit, _tam(b["min_level"]) if kilit else b["cost_type"] == "c", _tam(b["display_order"])), {
            "no": int(b["id"]), "ad": b["name"], "resim": b["img_name"], "kat": _tam(b["category_id"]), "alt": _tam(b["subcategory_id"]),
            "bedel": _tam(b["cost"]), "tur": b["cost_type"], "seviye": _tam(b["min_level"]), "kilit": kilit, "tip": b["type"],
            "engel": "" if kilit else engel(b, harita, binalar, ayar, metin.__getitem__, n), "nufus": _tam(b["population"]),
            "bilgi": bilgi(b, binalar)}))
    urun.sort(key=lambda x: x[0])
    depo = [[i, binalar[str(i)]["name"], binalar[str(i)]["img_name"], a, binalar[str(i)]["type"],
             bilgi(binalar[str(i)], binalar), satis(binalar[str(i)])]
            for i, a in enumerate(kayit["privateState"].get("gifts") or []) if _tam(a) > 0 and str(i) in binalar]
    def simge(kat):
        L = [u["no"] for _, u in urun if u["kat"] == kat]
        return SIMGE[kat] if SIMGE.get(kat) in L else L[0] if L else 0
    raf = {int(k["id"]): raflar([u["no"] for _, u in urun if u["kat"] == int(k["id"])], k, binalar) for k in kategoriler}
    onceki = {n: r["urun"][i - 1][0] if i else 0 for L in raf.values() for r in L if r["aile"] for i, (n, *_) in enumerate(r["urun"])}
    for _, u in urun:
        u["kart"] = kart(binalar[str(u["no"])], binalar.get(str(onceki.get(u["no"], 0))), harita, binalar, metin.__getitem__)
    return {"kategori": [{"id": int(k["id"]), "ad": k["name"], "simge": simge(int(k["id"])), "raf": raf[int(k["id"])], "alt": [[int(a["id"]), a["name"]] for a in k["sub"]]} for k in kategoriler],
            "urun": [u for _, u in urun], "depo": depo}


def egitim(e, bina, harita, kuyruklar, binalar):
    """Asker eğiten yapı: {birim, ad, resim, bedel, tur, yemek, sure, nufus, adet, baslangic, kuyruk, xp}; eğitmiyorsa None.
    Ruh Karıştırıcı'nın kendi penceresi vardır."""
    if bina is None or bina["type"] != "b" or _tam(bina.get("trains")) <= 0 or int(e[0]) == RUH_KARISTIRICI or str(bina["trains"]) not in binalar:
        return None
    b = binalar[str(bina["trains"])]
    bedel, yemek = egitim_bedeli(harita, b)
    k = kuyrugu(e, kuyruklar)
    ozellik = e[7] if len(e) > 7 and isinstance(e[7], dict) else {}
    return {"birim": int(b["id"]), "ad": b["name"], "resim": b["img_name"], "bedel": bedel, "tur": b["cost_type"],
            "yemek": 0 if b["subcat_functional"] == "71" else yemek, "sure": egitim_suresi(get_item_from_id(int(b["id"]))), "nufus": _tam(b["population"]),
            "adet": _tam(k["amount"]) if k else 0, "baslangic": _tam(k["ts"]) if k else 0, "kuyruk": str(ozellik.get("bq") or ""),
            "sinir": KUYRUK_SINIRI}


# IsoUnit/CanGetInside @299-1230: kim hangi yapıya girer (SUBCATFUNC_* ve kimlikler). Binicilik Meydanı (1346), Ruh Karıştırıcı (1529)
# ve Birim Deposu (1284) kendi pencereleriyle çalışır, burada yoktur (G5).
SIGINAK, TALIM_AHIRI, YAVRU_AGILI, SUNAK, HISAR = "1311", 227, 226, 225, 469
KUSATMA_BIRLIGI, KOYLU, AT = "81", "71", "88"
KOYLU_YAPILARI = ("121", "122", "124")  # değirmen, tarla, ocak
HAYVAN_AGILI = {"74": INEK, "75": KOYUN, "90": (340, 341, 342)}  # inek, koyun, domuz
YAVRULAR = (504, 505, 571, 584)  # beyaz inek, beyaz koyun, at, domuz

# Talim Ahırı'nda at varken giren okçu ve piyade atlı olur, at gider (IsoUnit/updateMove @934-1790; kimlikler Constants'tan)
BINICI = {516: 572, 517: 515, 518: 573, 540: 574, 509: 512, 510: 513, 511: 514, 539: 541}


def girebilir(birim, bina, icinde):
    """Birlik yapıya girebilir mi (yer varsa)."""
    no, b, alt = int(bina["id"]), int(birim["id"]), birim["subcat_functional"]
    if no == TALIM_AHIRI and b in BINICI:
        return bool(icinde)
    if len(icinde) >= _tam(bina["unit_capacity"]):
        return False
    if bina["subcat_functional"] == SIGINAK:
        return True
    if no == YAVRU_AGILI:
        return b in YAVRULAR and (not icinde or icinde[0] == b)
    if no == SUNAK:
        return alt != KUSATMA_BIRLIGI
    if alt == KOYLU:
        return bina["subcat_functional"] in KOYLU_YAPILARI
    if alt in HAYVAN_AGILI:
        return no in HAYVAN_AGILI[alt]
    if alt == AT:
        return no == TALIM_AHIRI
    return no == HISAR and _tam(birim["attack_range"]) > 1 and alt != KUSATMA_BIRLIGI


def girebilenler(bina, icinde, birimler):
    return [int(b["id"]) for b in birimler if girebilir(b, bina, icinde)] if bina and bina["type"] == "b" and _tam(bina["unit_capacity"]) else []
