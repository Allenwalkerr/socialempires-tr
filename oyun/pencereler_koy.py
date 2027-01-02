"""Köydeki yapılardan açılan pencereler (1.4.07 EP_SelfCustomActionBuilding/initDictionary). Kurallar, adı geçen pencere sınıflarının
bayt kodundandır; komutlar istemcininkilerle aynıdır. Yanına birlik konan düğmeler `yakin` taşır: boş kareyi köy bulur, "@x" ve "@y"
yerine yazar (IsoEngine/encontrarTileProximaLibre)."""

import json
from datetime import datetime, timezone

from oyun import dukkan
from oyun.ekonomi import timestamp_now
from oyun.komutlar import KAHRAMANLAR, RESURRECT_MULTIPLIER, _paket_sayaci
from oyun.pencereler import dugme, kart, pencere

# Yapının numarası ya da işlevi -> penceresi
YAPI_PENCERESI = {"150": "kahramanlar", "239": "diriltme", "486": "mezarlik", "416": "buyuler", "1463": "zaman", "1233": "ejderha",
                  "1255": "canavar", "1345": "binici", "1346": "ehlilestirme", "1394": "tapinak", "1284": "birim_deposu",
                  "266": "dost_pazari", "352": "dost_pazari", "387": "askere_alma", "389": "yuvarlak_masa", "470": "ulu_kilise",
                  "234": "sosyal", "361": "sosyal", "1529": "kazan", "373": "hava"}
ISLEV_PENCERESI = {"132": "pazar", "139": "adalar"}  # SUBCATFUNC_BUILDING_MARKET; 139: liman ve zeplin kulesi (EP_Harbour, EP_Zeppelin)
KAYNAK_ADI = {"g": "altın", "w": "odun", "s": "taş", "f": "yiyecek", "m": "mana", "c": "nakit"}


def _say(x):
    try:
        return int(float(x or 0))
    except (TypeError, ValueError):
        return 0


def _yapi(o, *nolar):
    """Pencerenin yapısı: açılırken gelen kare, yoksa haritadaki ilk uygun yapı."""
    L = [e for e in o.harita["items"] if int(e[0]) in nolar]
    return next((e for e in L if [e[1], e[2]] == list(o.deger[:2])), L[0] if L else None)


def _yanina(e, *komutlar):
    return {"komut": komutlar, "yakin": [int(e[1]), int(e[2])]}


def _bedava(no, kasaba):
    """MapInitializer/buyElementNoResources."""
    return ("buy", [no, "@x", "@y", 0, kasaba, 1, 1, "u"])


def _resim(b):
    return "kucuk/" + b["img_name"]


def _yer_var(o, b):
    n, en_cok = dukkan.nufus(o.harita, o.ps.get("barracksQueues"), o.binalar)
    return n + _say(b.get("population")) <= en_cok


# --- pazar

TAKAS_MIKTARI = {23: 100, 335: 100, 188: 200, 345: 200, 189: 300, 346: 300}  # Config.MARKET_AMOUNT_TRADE
TAKAS_SINIRI = 20  # Config.MARKET_MAX_NUM_TRADES


def takas_bedeli(o, kaynak, satis, miktar):
    """ButtonMarket/refreshCost."""
    g = o.ayar["globals"]
    sayac = o.harita.get("resourcesTraded")
    n = _say(sayac.get(kaynak)) if isinstance(sayac, dict) else 0
    taban = g["MARKET_BASE_COSTS"][kaynak] * miktar / 100
    f = int(taban + taban * n * g["MARKET_INCREMENT"] + 0.5)
    return int(f * g["MARKET_SELL_PERCENTAGE"] + 0.5) if satis else f


@pencere("pazar")
def pazar(o):
    """PopupMarket, ButtonMarket/onTrade. Nakit bozdurma: PopupMoreCash'in altın karşılığı (exchange_cash_new)."""
    e = _yapi(o, *TAKAS_MIKTARI)
    miktar = TAKAS_MIKTARI.get(e[0] if e else 23, 100)
    k = []
    for kaynak in "wsf":
        al, sat = takas_bedeli(o, kaynak, False, miktar), takas_bedeli(o, kaynak, True, miktar)
        k.append(kart(f"{miktar} {KAYNAK_ADI[kaynak]}", "resim/" + kaynak, f"Al: {al} altın, sat: {sat} altın", dugmeler=[
            dugme("Al", [("trade_resource_b", [o.no, kaynak, 0, miktar])], ("g", al)),
            dugme("Sat", [("trade_resource_b", [o.no, kaynak, 1, miktar])], acik=_say(o.harita.get(dukkan_alani(kaynak))) >= miktar)]))
    g = o.ayar["globals"]
    k.append(kart(f"{g['EXCHANGE_GOLD']} altın", "resim/g", "Nakdini altına çevir.", dugmeler=[
        dugme("Çevir", [("exchange_cash_new", [o.no])], ("c", int(g["EXCHANGE_CASH"])))]))
    return {"baslik": o.esya(e[0])["name"] if e else "Pazar", "metin": "Aldıkça fiyat artar, sattıkça düşer.", "kart": k}


def dukkan_alani(kaynak):
    return {"w": "wood", "s": "stone", "f": "food", "g": "coins"}[kaynak]


# --- zaman makinesi

@pencere("zaman")
def zaman(o):
    """PopupSelectTime."""
    k = []
    sayac = _paket_sayaci(o.kayit, len(o.ayar["globals"]["TIME_MACHINE"]) - 1)
    for i, p in enumerate(o.ayar["globals"]["TIME_MACHINE"]):
        n = _say(sayac[i])
        saat = float(p["hours"])
        k.append(kart(f"{round(saat * 60)} dakika" if saat < 1 else f"{saat:g} saat", "resim/sure", f"Elinde: {n}", dugmeler=[
            dugme("Al", [("buy_time_packet", [i])], ("c", int(p["price"]))), dugme("Kullan", [("time_ff", [i])], acik=n > 0)]))
    return {"baslik": "Zaman Makinesi", "metin": "Üretim, eğitim ve bekleme sürelerini ileri alır.", "kart": k}


# --- büyüler

@pencere("buyuler")
def buyuler(o):
    """PopupWizardry, SelectedMagic/onBuyWith*, PopupBuyMana. Büyü savaşta kullanılır."""
    g, seviye = o.ayar["globals"], _say(o.harita.get("level"))
    bilinen = o.ps.get("magics") if isinstance(o.ps.get("magics"), dict) else {}
    mana = [dugme("Al", [("buy_mana_new", [o.no, 0])], ("g", int(g["COST_MANA_GOLD"]))),
            dugme("Al", [("buy_mana_new", [o.no, 1])], ("c", int(g["COST_MANA_CASH"])))]
    k = []
    for m in sorted(o.ayar["magics"], key=lambda m: _say(m["level"])):
        durum = "bilinen" if str(m["id"]) in bilinen else "acik" if seviye >= _say(m["level"]) else "kilitli"
        d = [dugme("Öğren", [("buy_magic", [int(m["id"]), o.no, n])], (t, _say(m[a]))) for n, t, a in
             ((0, "g", "gold"), (1, "c", "cash"))] if durum == "acik" else []
        k.append({**kart(m["name"], f"v/{m['img_name']}.jpg", m["description"], dugmeler=d), "no": int(m["id"]), "durum": durum,
                  "seviye": _say(m["level"]), "mana": _say(m["mana"]), "buyuk": f"v/prev_{m['img_name']}.jpg"})
    return {"baslik": "Büyü Kitabı", "duzen": "buyu", "kart": k, "metin": f"Manan: {_say(o.ps.get('mana'))}. Her alışta {g['MANA_PER_PURCHASE']} mana.",
            "hepsi": mana}


# --- kahramanlar ve mezarlık

@pencere("kahramanlar")
def kahramanlar(o):
    """PopupHeroes/onBuyItem."""
    e = _yapi(o, 150)
    k = []
    for no in o.ayar["globals"]["HEROES"]:
        b = o.esya(no)
        d = [dugme("Çağır", bedel=("c", _say(b.get("cost_unit_cash"))), **_yanina(e, ("buy_cash", [no, "@x", "@y", 0, o.no])))] if e else []
        k.append(kart(b["name"], _resim(b), f"Can {b['life']}, saldırı {b['attack']}, savunma {b['defense']}", dugmeler=d))
    return {"baslik": "Kahramanlar", "kart": k}


@pencere("diriltme")
def diriltme(o):
    """PopupResurrectHeroes/onBuyItem: ölen kahraman nakit bedelinin 500 katı altınla döner."""
    e = _yapi(o, 239)
    k = []
    for no, adet in sorted((o.ps.get("deadHeroes") or {}).items()):
        if int(no) not in KAHRAMANLAR or _say(adet) < 1 or e is None:
            continue
        b = o.esya(no)
        k.append(kart(b["name"], _resim(b), f"Mezarda: {adet}", dugmeler=[
            dugme("Dirilt", bedel=("g", _say(b.get("cost_unit_cash")) * RESURRECT_MULTIPLIER),
                  **_yanina(e, ("resurrect_hero", [int(no), "@x", "@y", o.no])))]))
    return {"baslik": "Kahramanlar Mezarı", "metin": "" if k else "Mezarda kahraman yok.", "kart": k}


@pencere("mezarlik")
def mezarlik(o):
    """PopupGraveyard/onBuyItem: nüfusta yer varsa birim, iksir karşılığında dirilir."""
    e, iksir, g = _yapi(o, 486), _say(o.ps.get("potion")), o.ayar["globals"]["GRAVEYARD_POTIONS"]
    k = [kart("İksir", "resim/p", f"Elinde: {iksir}", dugmeler=[
        dugme(f"{g['amount']} iksir al", [("graveyard_buy_potions", [])], ("c", int(g["price"]["c"])))])]
    sayi = {}
    for no in o.ps.get("resurrectableUnits") or []:
        sayi[int(no)] = sayi.get(int(no), 0) + 1
    for no, adet in sorted(sayi.items()):
        b = o.esya(no)
        if e is None or "life" not in b:
            continue
        p = _say(b.get("potion"))
        k.append(kart(b["name"], _resim(b), f"Mezarda: {adet}" + ("" if _yer_var(o, b) else ". Nüfusta yer yok."), dugmeler=[
            dugme("Dirilt", bedel=("p", p), acik=_yer_var(o, b), **_yanina(e, ("resurrect_hero", [no, "@x", "@y", o.no, "1"])))]))
    return {"baslik": "Mezarlık", "metin": "" if len(k) > 1 else "Mezarda birlik yok.", "kart": k}


# --- ejderha ve canavar yuvası

BAKIM_SURESI = 21600  # PopupDragons._stepTime
BAKIM_ADIMI = 10  # TOTAL_STEPS_X_DRAGON
YUVALAR = {
    "ejderha": {"yapi": 1233, "sira": (638, 649, 651, 684, 698, 695), "hizlandir": (3, 15), "ac": "DRAGON", "etkin": "dragonNestActive",
                "no": "dragonNumber", "adim": "stepNumber", "zaman": "timeStampTakeCare", "ileri": "next_step", "al": "buy_step_cash",
                "sonraki": "next_dragon", "kapat": "desactivate_dragon", "ac_komutu": "activate_dragon", "ad": "Ejderha Yuvası"},
    "canavar": {"yapi": 1255, "sira": (717, 713, 742, 653), "hizlandir": (7, 7), "ac": "MONSTER", "etkin": "monsterNestActive",
                "no": "monsterNumber", "adim": "stepMonsterNumber", "zaman": "timeStampTakeCareMonster", "ileri": "next_monster_step",
                "al": "buy_monster_step_cash", "sonraki": "next_monster", "kapat": "desactivate_monster", "ac_komutu": "activate_monster",
                "ad": "Canavar Yuvası"}}


def _yuva(o, y):
    """PopupInactiveNest, PopupDragons ve PopupMonstersNest: on bakımda bir yaratık; bakımlar altı saat arayla, hızlandırma nakitle."""
    e, g, simdi = _yapi(o, y["yapi"]), o.ayar["globals"], timestamp_now()
    if e is None:
        return {"baslik": y["ad"], "metin": "Önce yuvayı kurmalısın."}
    if not _say(o.ps.get(y["etkin"])):
        bedel = [int(g[f"ACTIVATE_{y['ac']}_NEST_{t}"]) for t in ("GOLD", "CASH")]
        return {"baslik": y["ad"], "metin": "Yuva kapalı. Açınca yavruları büyütebilirsin.", "kart": [
            kart("Yuvayı aç", _resim(o.esya(y["yapi"])), dugmeler=[dugme("Aç", [(y["ac_komutu"], ["g"])], ("g", bedel[0])),
                                                               dugme("Aç", [(y["ac_komutu"], ["c"])], ("c", bedel[1]))])]}
    sira, adim, son = min(_say(o.ps.get(y["no"])), len(y["sira"]) - 1), _say(o.ps.get(y["adim"])), _say(o.ps.get(y["zaman"]))
    bekle = son + BAKIM_SURESI if son > 0 and son + BAKIM_SURESI > simdi else 0
    k = []
    for i, no in enumerate(y["sira"]):
        b = o.esya(no)
        d, yazi, oran = [], "Büyüttün." if i < sira else "Sırası gelince." if i > sira else "", ()
        if i == sira:
            oran = (min(adim, BAKIM_ADIMI), BAKIM_ADIMI)
            if bekle:
                n = y["hizlandir"][i % 2]
                d = [dugme("Hemen", [(y["al"], [n])], ("c", n))]
                yazi = "Sonraki bakıma kadar dinleniyor."
            elif adim >= BAKIM_ADIMI:
                # Sonuncudan sonra yuva kapanır (PopupDragons/init: dragonNumber > length - 1 -> desactivateNest)
                bitis = [(y["sonraki"], ["0"])] + ([(y["kapat"], [])] if i == len(y["sira"]) - 1 else [])
                d = [dugme("Yuvadan çıkar", ac="-", **_yanina(e, _bedava(no, o.no), *bitis))]
                yazi = "Büyüdü, köyüne katılmaya hazır."
            else:
                d = [dugme("Besle" if i % 2 or adim else "Bak", [(y["ileri"], [0])])]
                yazi = "Bakım zamanı."
        k.append(kart(b["name"], _resim(b), yazi, oran, dugmeler=d, sure=bekle if i == sira else 0))
    k.sort(key=lambda x: not x["oran"])
    return {"baslik": y["ad"], "metin": "Altı saatte bir bakım ister. On bakımda büyür.", "kart": k}


@pencere("ejderha")
def ejderha(o):
    return _yuva(o, YUVALAR["ejderha"])


@pencere("canavar")
def canavar(o):
    return _yuva(o, YUVALAR["canavar"])


# --- ejderha binicisi

BINICILER = (822, 823, 824)  # Constants.ID_UNIT_DRAGON_RIDER_1..3
BINICI_SURESI = 15 * 3600  # PopupDragonRiderTraining.STEP_TIME


@pencere("binici")
def binici(o):
    """PopupDragonRiders ve PopupDragonRiderTraining. İstemcideki küçük oyunun yerine "Fast train" yolu kullanılır (onFastTrainClick
    doğrudan onGameSuccess'i çağırır)."""
    e, tablo, seviye = _yapi(o, 1345), o.ayar["globals"]["DRAGON_RIDERS"], _say(o.harita.get("level"))
    secili, adim, son, simdi = (_say(o.ps.get("riderNumber")), _say(o.ps.get("riderStepNumber")), _say(o.ps.get("riderTimeStamp")), timestamp_now())
    if e is None:
        return {"baslik": "Binici Akademisi", "metin": "Önce akademiyi kurmalısın."}
    bekle = son + BINICI_SURESI if secili and son > 0 and son + BINICI_SURESI > simdi else 0
    k = []
    for i, no in enumerate(BINICILER, 1):
        b, t = o.esya(no), tablo[str(i)]
        d, oran, yazi, sure = [], (), "", 0
        if secili == i:
            oran, sure = (min(adim, int(t["steps"])), int(t["steps"])), bekle
            if bekle:
                d, yazi = [dugme("Hemen", [("rider_buy_step_cash", [int(t["stepCost"])])], ("c", int(t["stepCost"])))], "Dinleniyor."
            elif adim >= int(t["steps"]):
                d, yazi = [dugme("Göreve al", ac="-", **_yanina(e, _bedava(no, o.no), ("rider_select", ["0"])))], "Eğitimi bitti."
            else:
                d, yazi = [dugme("Eğit", [("rider_next_step", ["1"])])], "Eğitime hazır."
        elif seviye < int(t["unlockLevel"]):
            yazi = f"{t['unlockLevel']}. seviyede açılır."
        elif not secili:
            d, yazi = [dugme("Seç", [("rider_select", [i])])], f"{t['steps']} eğitimde yetişir."
        k.append(kart(b["name"], _resim(b), yazi, oran, dugmeler=d, sure=sure))
    return {"baslik": "Binici Akademisi", "metin": "Binici, Binicilik Meydanı'nda ejderhasıyla birleşir.", "kart": k}


@pencere("ehlilestirme")
def ehlilestirme(o):
    """PopupDragonTaming/createTamedDragon: meydandaki binici ile ona uyan ejderha tek birlik olur (globals.DRAGONS)."""
    e = _yapi(o, 1346)
    tablo = o.ayar["globals"]["DRAGONS"]
    icinde = [int(i) for i in dukkan._icindekiler(e)] if e else []
    k = []
    for no in icinde:
        b = o.esya(no)
        k.append(kart(b["name"], _resim(b), "Meydanda."))
    if e and len(icinde) == 2:
        ejder = next((i for i in icinde if str(i) in tablo), None)
        biri = next((i for i in icinde if i in BINICILER), None)
        if ejder and biri and int(tablo[str(ejder)]["rider"]) == BINICILER.index(biri) + 1:
            yeni = int(tablo[str(ejder)]["tamedId"])
            cikar = [("pop_unit", [int(e[1]), int(e[2]), o.no, i]) for i in icinde]
            k.append(kart(o.esya(yeni)["name"], _resim(o.esya(yeni)), "İkisi birleşir.", dugmeler=[
                dugme("Ehlileştir", ac="-", **_yanina(e, *cikar, _bedava(yeni, o.no)))]))
            return {"baslik": "Binicilik Meydanı", "kart": k}
        return {"baslik": "Binicilik Meydanı", "metin": "Bu binici bu ejderhaya uymuyor.", "kart": k}
    return {"baslik": "Binicilik Meydanı", "metin": "Meydana bir binici ile bir ejderha sok.", "kart": k}


# --- Yüce Ejderha Tapınağı

TAPINAK_BEKLEME, TAPINAK_NAKIT, YUCE_EJDERHA = 48 * 3600, 5, 2003  # TIME_WAIT_STEP, CASH_PRICE_TIME, ID_UNIT_BAHAMUT_SUPREME
TAPINAK = ([("kaynak", t, n) for t, n in (("g", 100000), ("s", 100000), ("w", 100000), ("f", 100000), ("m", 50), ("c", 50))]
           + [("kurban", i, 1) for i in (649, 684, 695, 853, 875)] + [("koleksiyon", 23, 1)])  # _configTemple


@pencere("tapinak")
def tapinak(o):
    """PopupBahamutSupremeInvocationTemple: 12 adım istenen sırayla, adımlar arasında 48 saat; sonunda Yüce Ejderha gelir."""
    from oyun.komutlar import _koleksiyon
    e, simdi = _yapi(o, 1394), timestamp_now()
    yapilan = {_say(i) for i in o.ps.get("templeStep") or []}
    son = _say(o.ps.get("timeStampTemple"))
    bekle = son + TAPINAK_BEKLEME if yapilan and son > 0 and son + TAPINAK_BEKLEME > simdi else 0
    if e is None:
        return {"baslik": "Yüce Ejderha Tapınağı", "metin": "Önce tapınağı kurmalısın."}
    k = []
    if bekle:
        k.append(kart("Tapınak dinleniyor", "resim/sure", "Sonraki adıma kalan süre.", sure=bekle, dugmeler=[
            dugme("Hemen", [("buy_temple_step_cash", [TAPINAK_NAKIT])], ("c", TAPINAK_NAKIT))]))
    elif len(yapilan) >= len(TAPINAK):
        b = o.esya(YUCE_EJDERHA)
        k.append(kart(b["name"], _resim(b), "Bütün adımlar tamam.", dugmeler=[
            dugme("Çağır", ac="-", **_yanina(e, _bedava(YUCE_EJDERHA, o.no), ("reset_temple", [])))]))
    for i, (tur, ne, n) in enumerate(TAPINAK):
        komut, bedel, acik = [], (), not bekle
        if tur == "kaynak":
            ad, resim, bedel, veri = f"{n} {KAYNAK_ADI[ne]}", "resim/" + ne, (ne, n), {ne: n}
        elif tur == "kurban":
            b = o.esya(ne)
            ad, resim, veri = f"{b['name']} kurbanı", _resim(b), {"u": ne}
            kurban = next((x for x in o.harita["items"] if int(x[0]) == ne), None)
            acik = acik and kurban is not None
            if kurban:  # MapInitializer/removeFromMapNoResources(SELL_REASON_DEBUG)
                komut.append(("sell", [int(kurban[1]), int(kurban[2]), ne, o.no, 1, "DEBUG"]))
        else:
            ad, resim, veri = o.metin(koleksiyon_adi(ne)) + " koleksiyonu", "parca/23-1", {"collection": ne}
            acik = acik and all(_say(p) > 0 for p in _koleksiyon(o.kayit, ne)[1:6])
        bitti = i in yapilan
        k.append(kart(ad, resim, "Verildi." if bitti else "", dugmeler=[] if bitti else [
            dugme("Ver", [*komut, ("next_temple_step", [json.dumps(veri), i])], bedel, acik=acik)]))
    return {"baslik": "Yüce Ejderha Tapınağı", "metin": f"{len(yapilan)} / {len(TAPINAK)} adım tamam.", "kart": k}


def koleksiyon_adi(c):
    from oyun.koleksiyon import tablo
    return tablo()[c - 1]["ad"]


# --- birim deposu

@pencere("birim_deposu")
def birim_deposu(o):
    """PopupUnitWarehouse: depodaki birlikler haritaya geri konur."""
    e = _yapi(o, 1284)
    sayi = {}
    for no in o.harita.get("warehousedUnits") or []:
        sayi[int(no)] = sayi.get(int(no), 0) + 1
    k = []
    for no, adet in sorted(sayi.items()):
        b = o.esya(no)
        if e is not None:
            k.append(kart(b["name"], _resim(b), f"Depoda: {adet}", dugmeler=[
                dugme("Çıkar", acik=_yer_var(o, b), **_yanina(e, ("place_warehoused_item", [no, "@x", "@y", 0, o.no])))]))
    return {"baslik": "Birlik Deposu", "metin": "" if k else "Depo boş. Bir birlik seçip depoya dokunarak içeri gönder.", "kart": k}


# --- dart

BALON = 25  # PopupDarts.NUM_BALLOONS


def dart_ayari(ayar, simdi):
    """GameDataManager/getDartsItems: başlangıcı geçmiş son liste."""
    def an(x):
        return datetime.strptime(x["start_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    L = [x for x in ayar["darts_items"] if an(x) < simdi and x["items"]]
    return (L[-1], int(an(L[-1]))) if L else (None, 0)


def balonlar(tohum):
    """PopupDarts/initBalloonItems ve GameStatic$/shuffleArrayWithSeed (RandomGenerator: 16807 mod 2^31-1)."""
    L, cikti = [0, 1] + [2, 3] * 4 + [4] * 7 + [5] * 8, []
    while L:
        tohum = tohum * 16807 % 2147483647
        cikti.append(L.pop(int(tohum / 2147483647 * len(L))))
    return cikti


BALON_RENGI = "kyksmsskysmmymkmkkysysmkm"  # PopupDartsMC balloon01-25: kırmızı, yeşil, sarı, mavi


@pencere("dart")
def dart(o):
    """PopupDarts: oyuncu balonu seçer; her gün bir atış bedava, sonrakiler nakitle; altı ödülün hepsi çıkınca ek ödül.

    balon: [[renk, patladı mı, düğme ya da None]...25]; odul: [[no, ad, çıktı mı, ne sıklıkta]...6]; ek: aynısı."""
    simdi = timestamp_now()
    liste, baslangic = dart_ayari(o.ayar, simdi)
    if liste is None:
        return {"baslik": "Dart", "kucuk": ["parcalar/dart_duran", "Bugün dart yok. Yarın yine bak."]}
    vurulan = [_say(i) for i in o.ps.get("dartsBalloonsShot") or []]
    bedava, ek_verildi = bool(o.ps.get("dartsHasFree")), bool(o.ps.get("dartsGotExtra"))
    yeni = _say(o.ps.get("timeStampDartsReset")) < baslangic  # checkForDartsReset: yeni ödüller, dolu tahta
    if yeni:
        vurulan, bedava, ek_verildi = [], True, False
    dizi = balonlar(max(1, _say(o.ps.get("dartsRandomSeed"))))
    cikan = {dizi[i] for i in vurulan if 0 <= i < BALON}
    once = []
    if not bedava and len(vurulan) < BALON and _say(o.ps.get("timeStampDartsNewFree")) // 86400 != simdi // 86400:
        bedava, once = True, [("darts_new_free", [])]  # istemci bedava atışı açılışta alır; burada ilk atışla birlikte alınır
    bedel = int(o.ayar["globals"]["DART_COST_CASH"])

    def atis(i):
        hepsi = cikan | {dizi[i]} == set(range(6)) and not ek_verildi
        nolar = [liste["items"][dizi[i]]] + ([liste["extra_item"]] if hepsi else [])
        d = dugme("Patlat", [*once, ("darts_shoot_balloon", [i, 0 if bedava else 1, int(hepsi)]), ("store_add_items", [json.dumps(nolar)])],
                  () if bedava else ("c", bedel))
        return {**d, "cikan": [[int(n), o.esya(n)["name"], 0] for n in nolar]}
    odul = [[int(no), o.esya(no)["name"], i in cikan, "Çok nadir" if i < 2 else "Nadir" if i < 4 else "Sık çıkar"] for i, no in enumerate(liste["items"])]
    ek = [int(liste["extra_item"]), o.esya(liste["extra_item"])["name"], ek_verildi, "Ek ödül"]
    biten = len(vurulan) >= BALON
    return {"baslik": "Dart", "durum": "yeni" if yeni else "bitti" if biten else "bedava" if bedava else "parali", "bedel": bedel,
            "metin": "Yeni ödüller geldi!" if yeni else "Bütün ödüller senin oldu!" if biten else
            "Bedava dartın var. Bir balon seç!" if bedava else "Altı ödülü topla, ek ödülü kap.",
            "odul": odul, "ek": ek, "balon": [[r, i in vurulan, None if yeni or i in vurulan else atis(i)] for i, r in enumerate(BALON_RENGI)],
            "basla": dugme("Başla", [("darts_reset", [simdi % 2147483646 + 1])]) if yeni else None}


# --- birlik koleksiyonları

@pencere("birlikler")
def birlikler(o):
    """PopupAllUnits: takımın bütün birlikleri olunca 1 nakit; eksik birlik nakitle depoya alınır (buyUnit)."""
    alinan = {str(i) for i in o.ps.get("unitCollectionsCompleted") or []}
    sahip = {_say(i) for i in o.ps.get("boughtUnits") or []} | {int(e[0]) for e in o.harita["items"]}
    sahip |= {i for i, n in enumerate(o.ps.get("gifts") or []) if _say(n) > 0}
    k = []
    for t in sorted(o.ayar["units_collections_categories"].values(), key=lambda t: _say(t["position"])):
        L = [_say(i) for i in t["units"]]
        bedel = t.get("costs") or []
        bedel = bedel if isinstance(bedel, list) else [x for x in str(bedel).split(",") if x]
        var = [i in sahip for i in L]
        d, no = [], str(t["category_id"])
        if all(var) and no not in alinan:
            d = [dugme("Ödülü al", [("unit_collections_completed", [t["category_id"]])])]
        elif not all(var):
            i = var.index(False)
            n = _say(bedel[i]) if i < len(bedel) else _say(t["cost"])
            d = [dugme(o.esya(L[i])["name"] + " al", [("buy_stored_item_cash", [o.no, L[i], n])], ("c", n))]
        k.append(kart(o.metin(_say(t["category_lang_id"])) or "Takım", _resim(o.esya(L[-1])), "Tamamlandı." if no in alinan else "",
                      (sum(var), len(L)), [(_resim(o.esya(i)), "", not v) for i, v in zip(L, var)], d))
    k.sort(key=lambda x: -(x["oran"][0] / max(1, x["oran"][1])) if x["yazi"] == "" else 1)
    return {"baslik": "Birlik takımları", "metin": "Takımı tamamlayana 1 nakit.", "kart": k}



# --- dost isteyen yapılar

def _ozellik(e):
    return e[7] if len(e) > 7 and isinstance(e[7], dict) else {}


def _dostlar(e):
    oz = _ozellik(e)
    return oz["si"] if isinstance(oz.get("si"), list) else []


def _isteme(o, e, nakit=0):
    """Dosttan iste (bot yardımı) ve istemcide varsa nakitle doldurma (btBuy, worker_cost)."""
    L = [dugme("Dosttan iste", [("dosttan_iste", [{"tur": "sosyal", "tx": e[1], "ty": e[2], "town": o.no, "id": int(e[0])}])])]
    return L + ([dugme("Doldur", [("buy_si_help", [e[1], e[2], o.no, int(e[0])])], ("c", nakit))] if nakit else [])


def _calisanlar(o, no):
    s = next((s for s in o.ayar["social_items"] if int(s["id"]) == no), {})
    return len([w for w in str(s.get("workers") or "").split(",") if w.strip()]), _say(s.get("worker_cost"))


@pencere("sosyal")
def sosyal(o):
    """PopupSocialBuilding: çalışanları tamamlanınca yapı açılır. Zirve'de (234) dokuz İttifak Şövalyesi gelir (spawnAlliedTroops),
    nüfusta dokuz kişilik yer ister."""
    L = {int(s["id"]) for s in o.ayar["social_items"]}
    e = next((e for e in o.harita["items"] if int(e[0]) in L and [e[1], e[2]] == list(o.deger[:2])), None)
    if e is None or not isinstance(_ozellik(e).get("si"), list) and int(e[0]) not in (234, 361):
        return {"baslik": "Yapı", "metin": "Yapım bitti."}
    gerekli, nakit = _calisanlar(o, int(e[0]))
    n, b, bitis = len(_dostlar(e)), o.esya(e[0]), ("finish_si", [e[1], e[2], o.no, int(e[0])])
    zirve = int(e[0]) in (234, 361)
    if n < gerekli:
        d, yazi = _isteme(o, e, nakit), "Her gün bir dost yardıma gelir."
    elif zirve:
        sigar = dukkan.nufus(o.harita, o.ps.get("barracksQueues"), o.binalar)
        yer = sigar[0] + 9 <= sigar[1]
        d = [dugme("Çağır", acik=yer, ac="-", **_yanina(e, *[_bedava(576, o.no)] * 9, bitis))]
        yazi = "Dokuz İttifak Şövalyesi geldi." if yer else "Nüfusta dokuz kişilik yer aç."
    else:
        d, yazi = [dugme("Aç", [bitis], ac="-")], "Herkes tamam."
    return {"baslik": b["name"], "kart": [kart("Yardım edenler", _resim(b), yazi, (min(n, gerekli), gerekli), dugmeler=d)]}


@pencere("dost_pazari")
def dost_pazari(o):
    """PopupSelectResource, PopupSocialBuilding/refreshAlliedMarketTop, IsoElement/collect @252-560: seçilen kaynaktan günde
    125 * (dost + 1)."""
    from oyun.komutlar import MUTTEFIK_PAZARI, RESOURCES_MARKET_PER_ALLY
    e = _yapi(o, *MUTTEFIK_PAZARI)
    if e is None:
        return {"baslik": "Müttefik Pazarı", "metin": "Önce pazarı kurmalısın."}
    yer, secili = [e[1], e[2], o.no, int(e[0])], o.harita.get("resourceAlliesMarket")
    ad = o.esya(e[0])["name"]
    if secili not in KAYNAK_ADI:
        gerekli = _calisanlar(o, int(e[0]))[0]
        return {"baslik": ad, "metin": "Müttefiklerin hangi kaynağı getirsin?", "kart": [
            kart(KAYNAK_ADI[t].capitalize(), "resim/" + t, f"En çok {RESOURCES_MARKET_PER_ALLY * (gerekli + 1)}", dugmeler=[
                dugme("Seç", [("set_resource_allies", [t, *yer])])]) for t in "wsfg"]}
    gerekli, nakit = _calisanlar(o, int(e[0]))
    n, hazir = len(_dostlar(e)), _say(e[4]) + 86400
    bitti = hazir <= timestamp_now()
    k = [kart(f"{RESOURCES_MARKET_PER_ALLY * (n + 1)} {KAYNAK_ADI[secili]}", "resim/" + secili, "Hazır." if bitti else "Yolda.", sure=0 if bitti else hazir,
              dugmeler=[dugme("Topla", [("finish_si", yer), ("set_resource_allies", ["n", *yer])])] if bitti else [])]
    if not bitti:
        k.append(kart("Müttefikler", _resim(o.esya(e[0])), f"Her dost {RESOURCES_MARKET_PER_ALLY} daha getirir.", (n, gerekli),
                      dugmeler=_isteme(o, e, nakit) if n < gerekli else []))
    return {"baslik": ad, "kart": k}


@pencere("askere_alma")
def askere_alma(o):
    """PopupRecruitment: toplanan dost sayısına göre sırayla ödül birlikleri, her biri bir kez; birlik depoya gelir."""
    e = _yapi(o, 387)
    if e is None:
        return {"baslik": "Asker Toplama", "metin": "Önce yapıyı kurmalısın."}
    n, seviye = min(4, len(_dostlar(e))), _say(o.harita.get("level"))
    alinan = {_say(i) for i in o.ps.get("recruitmentPrices") or []}
    k = [kart("Toplanan dost", _resim(o.esya(387)), "Her gün bir dost gelir.", (n, 4), dugmeler=_isteme(o, e) if n < 4 else [])]
    for r in o.ayar["recruitment_prices"]:
        L = [_say(i) for i in str(r["units"]).split(",")]
        b, no = o.esya(L[0]), _say(r["id"])
        d, yazi, oran = [], "Aldın.", ()
        if no not in alinan:
            acik = seviye >= _say(r["unlock_level"])
            oran = (min(n, _say(r["num_recruitments"])), _say(r["num_recruitments"])) if acik else ()
            yazi = "" if acik else f"{r['unlock_level']}. seviyede açılır."
            if acik:
                d = [dugme("Al", [("finish_si_recruitment", [e[1], e[2], o.no, 387, no])], acik=n >= _say(r["num_recruitments"]))]
        k.append(kart(b["name"] + (f" x{len(L)}" if len(L) > 1 else ""), _resim(b), yazi, oran, dugmeler=d))
    return {"baslik": "Asker Toplama", "metin": "Birlikler depona gelir.", "kart": k}


@pencere("ulu_kilise")
def ulu_kilise(o):
    """PopupRecruitmentPopulation: dört yeni dost nüfus sınırını 10 artırır, en çok beş kez."""
    g = o.ayar["globals"]
    e, adim, en_cok = _yapi(o, 470), int(g["POPULATION_INCREASE"]), int(g["POPULATION_INCREASE_QTY"])
    if e is None:
        return {"baslik": "Ulu Kilise", "metin": "Önce yapıyı kurmalısın."}
    n, artan = min(4, len(_dostlar(e))), _say(o.harita.get("increasedPopulation"))
    if artan >= en_cok:
        d, yazi = [], f"Nüfus sınırın {artan * adim} arttı. Daha fazla artmaz."
    elif n >= 4:
        d, yazi = [dugme(f"+{adim} nüfus", [("increase_population", [o.no])])], "Dört dost tamam."
    else:
        d, yazi = _isteme(o, e), f"Şimdiye dek {artan * adim} arttı, en çok {en_cok * adim}."
    return {"baslik": o.esya(470)["name"], "metin": f"Dört dost nüfus sınırını {adim} artırır.", "kart": [
        kart("Nüfus sınırı", "resim/nufus_simge", yazi, (4 if artan >= en_cok else n, 4), dugmeler=d)]}


@pencere("yuvarlak_masa")
def yuvarlak_masa(o):
    """PopupSocialFeeds: günde bir kez, masadaki dost sayısına göre ödül."""
    from oyun.komutlar import MASA_KAHRAMANLARI
    e = _yapi(o, 389)
    if e is None:
        return {"baslik": "Yuvarlak Masa", "metin": "Önce masayı kurmalısın."}
    n, hazir = min(8, len(_dostlar(e))), _say(e[4]) + 86400
    bitti = hazir <= timestamp_now()
    kahraman = MASA_KAHRAMANLARI[_say(e[4]) % 4]  # istemci rastgele seçer; pencere açık kaldıkça değişmesin diye ana bağlıdır
    odul = [1000 if n >= 4 else 0, 100 if n >= 6 else 0, kahraman if n >= 8 else 0]
    yer = [e[1], e[2], o.no, 389]
    al = [dugme("Ödülü al", [("finish_si", yer + odul), ("collect_new", yer)])] if bitti and n >= 4 else []
    k = [kart("Masadakiler", _resim(o.esya(389)), f"{n} / 8 dost. Ödül günde bir.", (n, 8), dugmeler=al + (_isteme(o, e) if n < 8 else []), sure=0 if bitti else hazir),
         kart("4 dost", "resim/g", "1000 altın"), kart("6 dost", "resim/g", "1000 altın ve 100 XP"),
         kart("8 dost", _resim(o.esya(kahraman)), "Altın, XP ve bir kahraman")]
    return {"baslik": o.esya(389)["name"], "metin": "Dostlarını masaya çağır.", "kart": k}
