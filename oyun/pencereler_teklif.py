"""Ruh Karıştırıcı, birlik paketleri, özel teklifler, Ada Ocağı, haftalık ödül ve hava durumu pencereleri (1.4.07).

İstemcinin kendi attığı zarlar (paketten çıkan birlik, haftalık ödül) burada sunucuda atılır: düğme `sunucu_isi` komutu yollar, sunucu onu
istemcinin komutlarına çevirir ve ne çıktığını bildirim olarak döndürür."""

import collections
import json
import math
import random
import time

from oyun import dukkan
from oyun.config import get_item_from_id, teklif_pencereleri
from oyun.ekonomi import timestamp_now
from oyun.komutlar import (ADA_DAVET_MALZEMESI, ADA_VIRAL_TEKLIFI, COLLECT_MINUTES, _ada_miktari, ada_paket_bedeli, egitim_suresi, kuyruklar, paket_bedeli)
from oyun.pencereler import dugme, kart, pencere
from oyun.pencereler_koy import _resim, _say, _yanina, _yapi, _yer_var

ISLER = {}


def is_(ad):
    def kaydet(f):
        ISLER[ad] = f
        return f
    return kaydet


def _is(ad, *deger):
    """Düğmenin komutu: sunucunun çevireceği iş."""
    return ("sunucu_isi", [ad, *deger])


def sunucu_isi(o, ad, *deger):
    """(bildirim, [(komut, değerler)...])"""
    return ISLER[ad](o, *deger) if ad in ISLER else ("", [])


def cikanlar(o, komutlar):
    """Sunucunun attığı zardan çıkanlar, açılış sahnesi için: [[birlik no ya da kaynak türü, ad, renk takımı]...].

    Renk takımı paketin türüdür (UnitPacksManager/selectUnits group = pack_category); istemci en iyiyi sona bırakır (sortOn group)."""
    L = []
    for ad, a in komutlar:
        if ad == "weekly_reward" and a[0] != "u":
            return [[a[0], f"{a[1]:,} {'altın' if a[0] == 'g' else 'nakit'}".replace(",", "."), 0]]
        L += [a[1]] if ad == "weekly_reward" else json.loads(a[0]) if ad == "store_add_items" else [a[2]] if ad == "buy_offer_pack" and len(a) > 2 \
            else a[2].split(",") if ad == "buy_super_offer_pack" else []
    return sorted(([int(n), o.esya(n)["name"], min(3, _say(o.esya(n).get("pack_category")))] for n in L), key=lambda x: x[2])


def _depoya(*nolar):
    return ("store_add_items", [json.dumps([int(n) for n in nolar])])


def _nakit(o):
    return _say(o.kayit["playerInfo"].get("cash"))


# --- Ruh Karıştırıcı

KAZAN = 1529
GUCLU = 400  # bu güçten sonra sonuç 400 ile en yüksek güç arasından rastgele seçilir


def _sira(L, guc, haric):
    """getUnitIndexByPower: haric olmayan ve gücü yeten ilk birlik; yoksa sonuncu."""
    return next((i for i, (g, n) in enumerate(L) if n not in haric and g >= guc), len(L) - 1)


def kazan_sonucu(items, icinde, guclendirme, seviyeler, zar):
    """PopupSoulMixer/generateResultUnit, getResultPower, applyPowerup. zar(a, b): a <= x < b."""
    L = sorted(((_say(b.get("breeding_order")), int(b["id"])) for b in items if _say(b.get("breeding_order")) > 0), key=lambda x: x[0])
    en_cok = L[-1][0]
    haric = {n for _, n in L if n in icinde}
    guc = [g for g, n in L if n in icinde]
    if not guc:
        return None
    guc = guc * 2 if len(guc) == 1 else guc
    p = max(10, math.ceil(min(guc[:2]) * 0.3 + max(guc[:2]) * 0.7)) + int(zar(0, 12))
    p += p == max(guc[:2])
    if p >= GUCLU:
        p = int(zar(GUCLU, en_cok))
    i = _sira(L, p, haric)
    for s in range(1, guclendirme + 1):
        haric.add(L[i][1])
        if L[i][0] >= GUCLU:
            i = _sira(L, int(zar(GUCLU, en_cok)), haric)
            continue
        i = min(len(L) - 1, _sira(L, L[i][0], haric) + _say(seviyeler[min(s, len(seviyeler) - 1)]["order_increment"]))
        while L[i][1] in haric and i < len(L) - 1:
            i += 1
    return L[i][1]


# PopupSoulMixer/checkLegacy: bu ejderhalar 20. seviyeden önce karıştırılamaz (Galaxy, Rainbow, Crystal, Infernal)
ESKI_EJDERHA, ESKI_SEVIYE = {2048, 2037, 777, 758}, 20


def _kazan(o, guc):
    e = _yapi(o, KAZAN)
    icinde = [int(i) for i in dukkan._icindekiler(e)] if e else []
    if len(icinde) < 2 or _say(o.harita.get("level")) < ESKI_SEVIYE and ESKI_EJDERHA & set(icinde):
        return e, icinde, None
    zar = random.Random(f"{sorted(icinde)} {o.ps.get('kazan_no', 0)}")  # pencereyi yeniden açmak sonucu değiştirmez
    return e, icinde, kazan_sonucu(o.ayar["items"], icinde, guc, o.ayar["globals"]["SOUL_MIXER_POWERUPS_LEVELS"], zar.uniform)


def _ruh_suresi(no):
    """Komutların kullandığı süre: o.esya istemcinin config'idir, orada süre zaten zaman ölçeğine bölünmüştür."""
    return egitim_suresi(get_item_from_id(int(no)), True)


def _guc_bedeli(o, guc):
    L = o.ayar["globals"]["SOUL_MIXER_POWERUPS_LEVELS"]
    return sum(_say(L[min(i, len(L) - 1)]["cash_cost"]) for i in range(guc))


def _adaylar(o):
    """PopupGenericUnitSelector/getArmy: köydeki, karışabilen (breeding_order > 0) birlikler, türüne göre: [no, ad, kaç tane, kilitli mi (checkLegacy)]."""
    sayi = collections.Counter(int(e[0]) for e in o.harita["items"])
    guc = {no: _say(b.get("breeding_order")) for no in sayi if (b := o.binalar.get(str(no))) and b["type"] == "u"}
    genc = _say(o.harita.get("level")) < ESKI_SEVIYE
    return [[no, o.esya(no)["name"], sayi[no], genc and no in ESKI_EJDERHA] for no in sorted((n for n, g in guc.items() if g > 0), key=lambda n: (guc[n], n))]


@pencere("kazan")
def kazan(o):
    """İstemci güçlendirmenin nakdini her dokunuşta alır; burada hepsi karıştırırken bir kez alınır, vazgeçen ödemez.
    durum: yok (yapı kurulmamış), sec, kilitli, hazir, pisiyor, al. Kazandaki kart ilk sıradadır."""
    b = o.esya(KAZAN)
    ortak = {"baslik": b["name"], "duzen": "kazan", "yer": [], "icinde": [], "liste": [], "kart": [], "durum": "yok"}
    guc = min(20, max(0, o.deger[2])) if len(o.deger) > 2 else 0
    e, icinde, sonuc = _kazan(o, guc)
    if e is None:
        alt = _say(o.ayar["globals"]["SOUL_MIXER_MIN_LEVEL"])
        depoda = _say(((o.ps.get("gifts") or []) + [0] * (KAZAN + 1))[KAZAN]) > 0
        return {**ortak, "kucuk": [f"asil/{KAZAN}", "Kazanın depoda. Köyüne kurunca çalışır." if depoda else f"{alt}. seviyede köyüne bedava gelir."
                                   if _say(o.harita.get("level")) < alt else "Köyünde boş yer açınca bedava gelir."]}
    yer = f"{e[1]},{e[2]}"
    ortak.update(yer=[int(e[1]), int(e[2])], icinde=[[i, o.esya(i)["name"]] for i in icinde])
    qid = str((e[7] if len(e) > 7 and isinstance(e[7], dict) else {}).get("bq"))
    kuyruk = kuyruklar(o.kayit).get(qid)
    if kuyruk:
        b = o.esya(kuyruk["unit"])
        sure = _ruh_suresi(kuyruk["unit"])
        bitis = _say(kuyruk.get("ts")) + sure
        kalan = bitis - timestamp_now()
        if kalan > 0:
            d = [dugme("Hemen", [("speed_up_queue", [qid])], ("c", math.ceil(kalan / 3600)))]
        else:  # onBtnGet: nüfusta yer varsa birlik çıkar, içeridekiler de geri döner
            d = [dugme("Al", ac="-", acik=_yer_var(o, b), **_yanina(e, ("pop_queue_unit", [qid, "@x", "@y", KAZAN]), *[
                ("pop_unit", [int(e[1]), int(e[2]), o.no, i, "@x", "@y", 0]) for i in icinde]))]
        metin = "Ruhlar karışıyor…" if kalan > 0 else f"{b['name']} hazır!" if d[0]["acik"] else "Nüfusta yer yok. Ev kurunca alabilirsin."
        return {**ortak, "durum": "pisiyor" if kalan > 0 else "al", "metin": metin, "sonuc": int(kuyruk["unit"]), "toplam": sure, "kart": [
            kart(b["name"], _resim(b), "", dugmeler=d, sure=bitis if kalan > 0 else 0)]}
    if sonuc is None:
        ortak["liste"] = _adaylar(o) if len(icinde) < 2 else []
        kilitli = len(icinde) > 1
        if not icinde and not ortak["liste"]:  # tek cümlelik iş: resimli küçük pencere
            return {**ortak, "durum": "sec", "kucuk": [f"asil/{KAZAN}", "Kazana iki birlik gerekir. Önce ocaklarda birlik eğit."]}
        metin = f"Bu ejderha {ESKI_SEVIYE}. seviyede karışır." if kilitli else "İki birlik seç, ruhlarından yenisi doğsun."
        return {**ortak, "durum": "kilitli" if kilitli else "sec", "metin": metin}
    b, bedel = o.esya(sonuc), _guc_bedeli(o, guc)
    sure = _ruh_suresi(sonuc)
    saat, dk = divmod(math.ceil(sure / 60), 60)
    sure = f"{saat} saat {dk} dakikada" if saat and dk else f"{saat} saatte" if saat else f"{dk} dakikada"
    engel = dukkan.engel(b, o.harita, o.binalar, o.ayar, lambda ad: ad, (0, 10 ** 6))
    ek = _guc_bedeli(o, guc + 1) - bedel
    return {**ortak, "durum": "hazir", "sonuc": int(sonuc), "metin": (f"{guc} kez güçlendi. Birlik değişirse güçlendirme silinir." if guc else "Güçlendirirsen daha iyi birlik çıkar.") if not engel else
            "Bu birlikten daha fazla alamazsın.", "kart": [
        kart(b["name"], _resim(b), f"Can {b['life']}, saldırı {b['attack']}. {sure} çıkar.", dugmeler=[
            dugme("Karıştır", [_is("karistir", guc, int(e[1]), int(e[2]))], ("c", bedel) if bedel else (), acik=not engel),
            dugme("Güçlendir", bedel=("c", ek), ac=f"kazan?{yer},{guc + 1}")])]}


@is_("karistir")
def _karistir(o, guc, x, y):
    o.deger = [x, y]
    guc = min(20, max(0, int(guc)))
    e, icinde, sonuc = _kazan(o, guc)
    if sonuc is None or _nakit(o) < _guc_bedeli(o, guc):
        return "", []
    o.ps["kazan_no"] = _say(o.ps.get("kazan_no")) + 1
    qid = max([int(k) for k in kuyruklar(o.kayit) if str(k).isdigit()], default=0) + 1
    return "", [("buy_powerups", [i]) for i in range(guc)] + [("push_queue_unit", [int(e[1]), int(e[2]), KAZAN, sonuc, qid, 0])]


# --- birlik paketleri

def paketten(o, paket, zar=random.random):
    """UnitPacksManager/selectUnits: paket numarası ve türü ağırlığına göre, içinden birlik şansına göre."""
    def sec(L):
        hedef, toplam = zar() * sum(w for _, w in L), 0
        for ne, w in L:
            toplam += w
            if hedef < toplam:
                return ne
        return L[-1][0]
    cikan = []
    for _ in range(_say(paket["units_given"])):
        no = _say(sec([(k, float(v)) for k, v in paket["pack_num"].items()]))
        tur = sec([(k, float(v)) for k, v in paket["pack_category"].items()]) if no == 1 else None
        if tur == "custom" and paket.get("custom"):
            havuz = [(c["id"], float(c["chances"])) for c in paket["custom"]]
        else:
            havuz = [(int(b["id"]), float(b["pack_chance"])) for b in o.ayar["items"]
                     if b.get("pack_num") is not None and _say(b["pack_num"]) == no and (tur is None or _say(b.get("pack_category")) == _say(tur))]
        if havuz:
            cikan.append(int(sec(havuz)))
    return cikan


def _kalan_paket(o, p):
    sinir = _say(p.get("max_purchable"))
    alinan = _say((o.ps.get("unitPacks") or {}).get(str(p["id"])))
    en_cok = _say(o.ayar["globals"].get("MAX_PACKS_ALLOWED_TO_BUY")) or 8
    return min(en_cok, sinir - alinan) if sinir else en_cok


def _sayfa_karti(s):
    return kart(s["ad"], _resim_no(s), s["yazi"], dugmeler=s["dugme"])


def _resim_no(s):
    return s.get("serit") or "v/caja200.png"


@pencere("paketler")
def paketler(o):
    """PopupShowPack: bir ya da toplu alım; ikiden sonra %10, sekizden sonra %15 indirim (UnitPacksManager/buyPack).

    sayfa: okla gezilen paketler. birlik: paketten çıkabilenlerin geçit sırası (carrusel)."""
    L, simdi, seviye = [], timestamp_now(), _say(o.harita.get("level"))
    for p in sorted(o.ayar["unit_packs"], key=lambda p: _say(p["store_order"])):
        suresiz = not _say(p["duration"]) or _say(p["starts_at"]) <= simdi <= _say(p["starts_at"]) + _say(p["duration"])
        if not _say(p["in_store"]) or not suresiz or seviye < _say(p["min_level"]) or _say(p["max_level"]) and seviye > _say(p["max_level"]):
            continue
        n = _kalan_paket(o, p)
        if n <= 0:
            continue
        d = [dugme("Aç", [_is("paket", p["id"], 1)], paket_bedeli(p, 1))]
        if n > 1:
            d.append(dugme(f"{n} tane", [_is("paket", p["id"], n)], paket_bedeli(p, n)))
        nolar = [int(c["id"]) for c in p["carrusel"] if str(c["id"]) in o.binalar]
        L.append({"tur": "paket", "ad": p["name"], "serit": "v/paket-" + p["img"], "yazi": p["description"], "dugme": d,
                  "not": f"{n} kez alabilirsin" if _say(p.get("max_purchable")) else "",
                  "birlik": [[i, o.esya(i)["name"], 1, ""] for i in dict.fromkeys(nolar)]})
    return {"baslik": "Birlik Paketleri", "metin": "Çıkan birlikler depona gelir.", "kart": [_sayfa_karti(s) for s in L], "sayfa": L}


@is_("paket")
def _paket_ac(o, no, adet):
    p = next((p for p in o.ayar["unit_packs"] if p["id"] == no), None)
    adet = int(adet)
    if p is None or not 1 <= adet <= _kalan_paket(o, p):
        return "", []
    tur, bedel = paket_bedeli(p, adet)
    if (_nakit(o) if tur == "c" else _say(o.harita.get("coins"))) < bedel:
        return "", []
    cikan = [i for _ in range(adet) for i in paketten(o, p)]
    return "Çıkan: " + ", ".join(o.esya(i)["name"] for i in cikan), [("buy_unit_pack", [no, adet]), _depoya(*cikan)]


# --- kampanya paketleri (PromotionPacks)

SUPER_FIYAT = {19: (30, 60, 100)}  # PromotionPacks.PACK_PRICES
SUPER_TABAN = (60, 100, 200)  # PopupSuperMistery/<kurucu>@69


NADIR = ("Çok nadir", "Nadir", "Sık çıkar")
OFFER_KAYNAK = (("gold", "g", "altın"), ("wood", "w", "odun"), ("stone", "s", "taş"), ("food", "f", "yemek"), ("mana", "m", "mana"))


@pencere("kampanyalar")
def kampanyalar(o):
    """PopupGetPack (al: içindekilerin hepsi verilir), PopupMistery (gizem: biri çıkar), PopupSuperMistery (super: 1, 2, 4 kasa)."""
    L = []
    for p in sorted(o.ayar["offer_packs"], key=lambda p: _say(p["position"])):
        tur = _say(p["pack_type"])
        if not _say(p["enabled"]) or not p["items"]:
            continue
        kaynak = [[t, f"{_say(p[a])} {ad}", 0] for a, t, ad in OFFER_KAYNAK if _say(p.get(a))]
        s = {"kaynak": [[t, _say(p[a])] for a, t, _ in OFFER_KAYNAK if _say(p.get(a))], "yazi": ""}
        if tur == 0:
            sayi = collections.Counter(int(i) for i in p["items"])
            d = dugme("Al", [("buy_offer_pack", [o.no, p["id"]])], ("c", _say(p["cost_cash"])))
            birlik = [[i, o.esya(i)["name"], n, ""] for i, n in sayi.items()]
            L.append({**s, "tur": "al", "ad": birlik[0][1] + " paketi", "birlik": birlik, "yazi": "İçindekilerin hepsi senin olur.",
                      "dugme": [{**d, "cikan": [[i, f"{ad} x{n}" if n > 1 else ad, 0] for i, ad, n, _ in birlik] + kaynak}]})
        elif tur == 1:  # items: [no, birikimli yüzde]; POPUP_MISTERY_*: sonuncusu nadir, ilk ikisi yaygın
            adlar = ("Sık çıkar", "Sık çıkar", "Nadir", "Çok nadir")
            L.append({**s, "tur": "gizem", "ad": "Gizemli kasa", "birlik": [[int(i), o.esya(i)["name"], 1, adlar[min(j, 3)]] for j, (i, _) in enumerate(p["items"])],
                      "yazi": "Bunlardan biri çıkar.", "dugme": [dugme("Aç", [_is("kutu", p["id"])], ("c", _say(p["cost_cash"])))]})
        elif tur == 2:
            f = SUPER_FIYAT.get(p["id"], SUPER_TABAN)
            birlik = [[int(i), o.esya(i)["name"], 1, NADIR[g]] for g, grup in enumerate(p["items"]) for i in grup]
            L.append({**s, "tur": "super", "ad": "Süper gizemli kasa", "birlik": birlik, "yazi": f"Her birlik bu {len(birlik)} birlikten biridir.",
                      "aciklama": list(SUPER_ACIKLAMA), "dugme": [dugme("Aç", [_is("super_kutu", p["id"], mod)], ("c", f[mod])) for mod in range(3)]})
    return {"baslik": "Kampanyalar", "metin": "Birlikler depona gelir.", "kart": [_sayfa_karti(s) for s in L], "sayfa": L}


SUPER_ACIKLAMA = ("1 birlik", "2 birlik, biri çok nadir olabilir", "4 birlik, biri kesin çok nadir")


@is_("kutu")
def _kutu(o, no):
    """buyPack TYPE_RANDOM_PACK: [birlik, birikimli yüzde]."""
    p = next((p for p in o.ayar["offer_packs"] if p["id"] == no and _say(p["enabled"]) and _say(p["pack_type"]) == 1), None)
    if p is None or _nakit(o) < _say(p["cost_cash"]):
        return "", []
    z = random.random() * 100
    i = next((int(i) for i, y in p["items"] if z < y), int(p["items"][-1][0]))
    return f"Çıkan: {o.esya(i)['name']}", [("buy_offer_pack", [o.no, no, i])]


@is_("super_kutu")
def _super_kutu(o, no, mod):
    """PromotionPacks$/buySuperPack: items = [çok nadir, nadir, sık]; her çekilişte grubun içinden eşit şansla."""
    p = next((p for p in o.ayar["offer_packs"] if p["id"] == no and _say(p["enabled"]) and _say(p["pack_type"]) == 2), None)
    if p is None or mod not in (0, 1, 2) or _nakit(o) < SUPER_FIYAT.get(no, SUPER_TABAN)[mod]:
        return "", []
    nadir, oteki = p["items"][0], p["items"][1] + p["items"][2]
    havuzlar = ([oteki], [nadir + oteki, oteki], [nadir, oteki, oteki, oteki])[mod]
    cikan = [int(random.choice(h)) for h in havuzlar]
    return "Çıkan: " + ", ".join(o.esya(i)["name"] for i in cikan), [
        ("buy_super_offer_pack", [o.no, no, ",".join(map(str, cikan)), SUPER_FIYAT.get(no, SUPER_TABAN)[mod]])]


# --- ilk alım (FirstOfferButton, PopupFirstBuy)

def ilk_alim_acik(o):
    damga = _say(o.ps.get("firstPurchaseTimestamp"))
    sure = _say(o.ayar["globals"].get("POPUP_FIRST_PURCHASE_OFFER_TIME"))
    return _say(o.ps.get("numDayLogged")) < 3 if damga == 0 else timestamp_now() - damga < sure


@pencere("ilk_alim")
def ilk_alim(o):
    """İstemci süreyi pencere ilk açılınca başlatır; burada oyuncu "Teklifi aç"a basınca başlar."""
    g = o.ayar["globals"]
    odul = g["POPUP_FIRST_PURCHASE_OFFER_REWARD"]
    if not ilk_alim_acik(o):
        return {"baslik": "Hoş geldin", "kucuk": ["parcalar/sandik", "Bu teklif bitti. Bir kez, ilk günlerde alınır."]}
    damga = _say(o.ps.get("firstPurchaseTimestamp"))
    yumurta = [[int(i), o.esya(i)["name"]] for i in odul["units"]]
    kaynak = [[t, _say(odul[t])] for t in "gf"]
    d = dugme("Al", [("buy_first_purchase", [])], ("c", _say(g["POPUP_FIRST_PURCHASE_OFFER_COST"]))) if damga else \
        dugme("Teklifi aç", [("set_first_purchase_timestamp", [])])
    if damga:
        d = {**d, "cikan": [[*y, 0] for y in yumurta] + [[t, f"{n:,} {'altın' if t == 'g' else 'yemek'}".replace(",", "."), 0] for t, n in kaynak]}
    return {"baslik": "Hoş geldin", "metin": "Üç ejderha yavrusu" if damga else "Açınca 24 saat sürer, bir kez alınır.", "yumurta": yumurta, "kaynak": kaynak,
            "kart": [kart("Ejderha yavruları", "", "", dugmeler=[d], sure=damga + _say(g["POPUP_FIRST_PURCHASE_OFFER_TIME"]) if damga else 0)]}


# --- pazartesi ödülü (MondayBonusPopUp)

PAZAR_GUNU, PAZARTESI = 6, 0


def haftalik_durum(o, simdi=None):
    """Base/loadPlayerInfoSuccess@1706-1824: pazar bekler, pazartesi alınır, öbür günler düğme yoktur."""
    t = time.localtime(timestamp_now() if simdi is None else simdi)
    if t.tm_wday == PAZAR_GUNU:
        return "yarin"
    if t.tm_wday != PAZARTESI:
        return ""
    son = _say(o.ps.get("timeStampMondayBonus"))
    return "alindi" if son and time.localtime(son)[:3] == t[:3] else "hazir"


@pencere("haftalik")
def haftalik(o):
    """MondayBonusPopUp: pazartesi üç kutudan biri seçilir; öbür günler ne çıkabileceği gösterilir."""
    durum, g = haftalik_durum(o), o.ayar["globals"]
    if durum == "alindi":
        return {"baslik": "Pazartesi ödülü", "kucuk": ["parcalar/hediye1", "Ödülünü aldın. Pazartesi yine gel."]}
    hazir = durum == "hazir"
    odul = [["u", 0, [int(i) for i in g["MONDAY_BONUS_UNITS"]]] if r["type"] == "u" else [r["type"], _say(r["value"]), []] for r in g["MONDAY_BONUS_REWARDS"]]
    return {"baslik": "Pazartesi ödülü", "durum": durum, "odul": odul,
            "metin": "Bir kutu seç!" if hazir else "Kutular yarın açılır." if durum == "yarin" else "Kutular pazartesi günü açılır.",
            "kart": [kart(f"{i}. kutu", "v/caja200.png", dugmeler=[dugme("Seç", [_is("haftalik")])]) for i in (1, 2, 3)] if hazir else []}


@is_("haftalik")
def _haftalik_al(o):
    """_collectClickHandler: seçilen kutu ne olursa olsun ödül üçü arasından eşit şansla."""
    if haftalik_durum(o) != "hazir":
        return "", []
    g = o.ayar["globals"]
    odul = random.choice(g["MONDAY_BONUS_REWARDS"])
    tur, deger = odul["type"], _say(odul["value"])
    if tur == "u":
        deger = int(random.choice(g["MONDAY_BONUS_UNITS"]))
    return "Çıkan: " + (o.esya(deger)["name"] if tur == "u" else f"{deger} {'altın' if tur == 'g' else 'nakit'}"), [("weekly_reward", [tur, deger])]


# --- dostlarla kazanılan birlik (SpecialDayOfferManager, PopupSpecialDayOffer) ve Ada Ocağı (CollectGameManager, PopupIslandForge)

def _acik_teklif(o):
    return teklif_pencereleri(_say(o.harita.get("level")))


def _viral(o, no):
    """(teklif, yardım edenler, bitiş) ya da None."""
    t = o.ayar["viral_offers"].get(str(no))
    bas, sure = _acik_teklif(o).get(("viral", no), (0, 0))
    durum = (o.ps.get("viralOffers") or {}).get(str(no)) or {}
    if not t or not sure or _say(durum.get("rewarded")):
        return None
    return t, list(durum.get("friends") or []), bas + sure


@pencere("dost_teklifi")
def dost_teklifi(o):
    k = []
    for no in (1, 3, 4, 5):
        v = _viral(o, no)
        if v is None:
            continue
        t, dostlar, bitis = v
        b, n, gerek = o.esya(t["unit_id"]), len(dostlar), _say(t["num_workers"])
        if n >= gerek:
            d = [dugme("Ödülü al", [_is("viral_odul", no)])]
        else:
            d = [dugme("Dosttan iste", [("dosttan_iste", [{"tur": "teklif", "no": no}])]),
                 dugme("Birini doldur", [("buy_viral_offer_friend", [no])], ("c", _say(t["buy_cost"][n])))]
            if gerek - n > 1:
                d.append(dugme("Hepsini doldur", [("buy_viral_offer_all", [no])], ("c", _say(t["buy_all_cost"][n]))))
        k.append(kart(b["name"], _resim(b), "Dostların gelince senin olur.", oran=(n, gerek), dugmeler=d, sure=bitis))
    return {"baslik": "Özel teklif", "metin": "" if k else "Şu an açık özel teklif yok.", "kart": k}


@is_("viral_odul")
def _viral_odul(o, no):
    v = _viral(o, no)
    if v is None or "unit_id" not in v[0] or len(v[1]) < _say(v[0]["num_workers"]):
        return "", []
    i = int(v[0]["unit_id"])
    return o.esya(i)["name"] + " deponda.", [_depoya(i), ("reward_viral_offer", [no, 0, 0, 0, o.no])]


GOREV_MALZEMESI, DIS, DEMIR, KAFATASI, CEKIC = 1, 2, 3, 4, 6


def ada_bitisi(o):
    bas, sure = _acik_teklif(o).get(("ada", 1), (0, 0))
    return bas + sure if sure and _say(((o.ps.get("viralOffers") or {}).get(str(ADA_VIRAL_TEKLIFI)) or {}).get("rewarded")) == 0 else 0


@pencere("ada")
def ada(o):
    bitis = ada_bitisi(o)
    if not bitis:
        return {"baslik": "Ada Ocağı", "metin": "Ada şu an burada değil."}
    dil, simdi = {m["name"]: " ".join(m["text"].split()) for m in o.ayar["localization_strings"]}, timestamp_now()
    k, toplam, malzeme = [], 0, o.ayar["collect_game_items"]
    for no in sorted(map(int, malzeme)):
        m = malzeme[str(no)]
        n, gerek = _ada_miktari(o.kayit, no), _say(m["required"])
        toplam += n
        d, son = [], 0
        if n < gerek:
            bedel = _say(m["last_cost"] if n == gerek - 1 else m["cost"])
            if bedel:
                d.append(dugme("Al", [("collect_game_add_item", [no, 1])], ("c", bedel)))
            if no == ADA_DAVET_MALZEMESI:
                d.insert(0, dugme("Dosttan iste", [("dosttan_iste", [{"tur": "teklif", "no": ADA_VIRAL_TEKLIFI}])]))
            elif no == CEKIC:
                son = _say(((o.ps.get("collectGame") or {}).get(str(no)) or {}).get("timestamp")) + _say(m["cooldown"])
                if son > simdi:
                    d.append(dugme("Hemen", [("collect_game_speed_up", [no])], ("c", _say(m["speedup_cost"]))))
                else:
                    d, son = [dugme("Vur", [_is("cekic")])], 0
        k.append(kart(dil.get(m["name"], ""), f"v/ocak-{no}.png", dil.get(m["tooltip"], ""), oran=(n, gerek), dugmeler=d, sure=son))
    verilen = o.ps.get("collectGameGivenPrizes") or []
    for esik, odul in sorted(o.ayar["collect_game"]["1"]["rewards"].items(), key=lambda x: int(x[0])):
        b = o.esya(odul[0])
        al = toplam >= int(esik) and odul[0] not in verilen
        k.insert(0, kart(b["name"], _resim(b), "Aldın." if odul[0] in verilen else "", oran=(min(toplam, int(esik)), int(esik)),
                         dugmeler=[dugme("Al", [_is("ada_odul", odul[0])])] if al else []))
    if toplam < sum(_say(m["required"]) for m in malzeme.values()):
        k.insert(0, kart("Hepsini tamamla", "v/ocak-6.png", "Kalan bütün malzemeler.", dugmeler=[
            dugme("Al", [("collect_game_buy_all", [1])], ("c", ada_paket_bedeli(o.kayit)))], sure=bitis))
    return {"baslik": "Ada Ocağı", "metin": "Malzeme topla, ocakta ejderhanı döv.", "kart": k}


@is_("cekic")
def _cekic(o):
    """PopupIslandForge/actionClick: günlük çekiç bekleme bitince bedava."""
    m = o.ayar["collect_game_items"][str(CEKIC)]
    son = _say(((o.ps.get("collectGame") or {}).get(str(CEKIC)) or {}).get("timestamp"))
    return "", [("collect_game_add_item", [CEKIC, 0])] if ada_bitisi(o) and timestamp_now() - son >= _say(m["cooldown"]) else []


@is_("ada_odul")
def _ada_odul(o, no):
    """CollectGameManager/giveReward: son ödülle ada gider (viral teklif 2 ödüllü sayılır)."""
    oduller = {int(v[0]): int(e) for e, v in o.ayar["collect_game"]["1"]["rewards"].items()}
    verilen = o.ps.get("collectGameGivenPrizes") or []
    if not ada_bitisi(o) or no not in oduller or no in verilen or sum(_ada_miktari(o.kayit, m) for m in o.ayar["collect_game_items"]) < oduller[no]:
        return "", []
    L = [("collect_game_reward_given", [no]), _depoya(no)]
    if set(oduller) <= set(verilen) | {no}:
        L.append(("reward_viral_offer", [ADA_VIRAL_TEKLIFI, 0, 0, 0, o.no]))
    return o.esya(no)["name"] + " deponda.", L


def ada_dusen(o, toplanan, olen, zar=random.random):
    """CollectGameManager/generate, onResourceCollected, onEnemyKilled: toplarken demir, köye gelen düşmandan diş.
    toplanan: toplanan yapıların özellikleri; olen: ölen düşman sayısı. Düşen malzemelerin numaraları döner."""
    if (not toplanan and not olen) or not ada_bitisi(o) or _say(o.harita.get("level")) < 2:
        return []
    def tuttu(no, sans):
        m = o.ayar["collect_game_items"][str(no)]
        kalan = _say(m["required"]) - _ada_miktari(o.kayit, no) - L.count(no)
        return kalan > 0 and zar() * 100 <= 3 ** (kalan / 7) * sans
    L = []
    for ozellik in toplanan:
        cp = _say(ozellik.get("cp")) if isinstance(ozellik, dict) else 0
        if 1 <= cp <= len(COLLECT_MINUTES) and tuttu(DEMIR, COLLECT_MINUTES[cp - 1] * 60 / (8 * 3600)):
            L.append(DEMIR)
    son = _say(((o.ps.get("collectGame") or {}).get(str(DIS)) or {}).get("timestamp"))
    if timestamp_now() - son > _say(o.ayar["collect_game"]["1"]["game_data"]["trolls_cooldown"]):
        for _ in range(olen):
            if tuttu(DIS, 0.25):
                L.append(DIS)
                break  # bundan sonra bekleme başlar
    return L


# --- hava durumu makinesi (PopupWeather)

# PopupWeather themeIds, GameStatic.IMAGES_THEMES; ad oyunun kendi yazısıdır: POPUP_METEO_*
TEMALAR = ((0, "PRADERA", "CESPED"), (1, "DESIERTO", "DESIERTO"), (2, "ESTEPA", "NIEVE"), (4, "MONTANYA", "MINERAL"), (5, "JUNGLA", "SELVA"),
           (6, "NUBES", "nubes"))


@pencere("hava")
def hava(o):
    acik = o.ps.get("unlockedSkins") if isinstance(o.ps.get("unlockedSkins"), dict) else {}
    bedel, simdiki, k = _say(o.ayar["globals"]["COST_UNLOCK_SKIN"]), _say(o.harita.get("skin")), []
    dil = {m["name"]: m["text"] for m in o.ayar["localization_strings"]}
    for no, ad, resim in TEMALAR:
        sahip = no == 0 or bool(acik.get(str(no)))
        d = [] if no == simdiki else [dugme("Uygula", [("set_skin", [o.no, no])])] if sahip else \
            [dugme("Aç", [("unlock_skin", [str(no)]), ("set_skin", [o.no, no])], ("c", bedel))]
        k.append(kart(dil["POPUP_METEO_" + ad], f"v/{resim}.jpg", "Köyün şu an böyle." if no == simdiki else "", dugmeler=d))
    return {"baslik": "Hava Durumu Makinesi", "metin": "Köyünün toprağını değiştirir.", "kart": k}


# --- Büyücünün İksirleri (KompuManager, PopupKompuGacha)

CIRAKLAR = ("Çırak", "Kalfa", "Başbüyücü")


@pencere("iksirler")
def iksirler(o):
    from oyun.istemci import KOMPU_SANSLARI, kompu_donemini_guncelle, kompu_teklifi
    t = kompu_teklifi()
    en_az = _say(o.ayar["globals"].get("KOMPU_MIN_LEVEL")) or 10
    if t is None or _say(o.harita.get("level")) < en_az:
        return {"baslik": "Büyücünün İksirleri", "metin": f"Büyücü {en_az}. seviyede gelir."}
    kompu_donemini_guncelle(o.kayit)
    n, son = _say(o.ps.get("kompuSpells")), _say(o.ps.get("kompuLastTimeStamp"))
    bitti, bekle = t["id"] in (o.ps.get("kompuCompleted") or []), son + _say(t["timer_between"])
    k = []
    for r in sorted(t["rewards"], key=lambda r: _say(r["cost"])):
        b = o.esya(r["unit"][0])
        k.append(kart(b["name"], _resim(b), "Aldın." if n >= _say(r["cost"]) else "", oran=(min(n, _say(r["cost"])), _say(r["cost"]))))
    if bitti:
        metin = "Bütün iksirleri topladın. Büyücü yeni dönemde yine gelir."
    elif son > 0 and bekle > timestamp_now():
        metin = "Büyücü yeni iksir hazırlıyor."
        k.insert(0, kart("Sıradaki iksir", "resim/p", "", sure=bekle, dugmeler=[
            dugme("Hemen", [_is("iksir_cabuk")], ("c", _say(t["hurry_up_cost"])))]))
    else:
        metin = "Büyücülerden birine iksir yaptır. Tutarsa bir iksirin olur."
        for i, b in reversed(list(enumerate(o.ayar["globals"]["KOMPU_WIZZARD_COSTS"]))):
            tur = "c" if _say(b.get("c")) else "g"
            k.insert(0, kart(CIRAKLAR[i], "resim/p", f"Tutma şansı %{round(KOMPU_SANSLARI[i] * 100)}.", dugmeler=[
                dugme("Dene" if _say(b.get(tur)) else "Bedava dene", [_is("iksir", i)], (tur, _say(b.get(tur))) if _say(b.get(tur)) else ())]))
    return {"baslik": "Büyücünün İksirleri", "metin": metin, "kart": k}


@is_("iksir")
def _iksir(o, i):
    from oyun.istemci import kompu_dene
    sonuc = kompu_dene(o.kayit, int(i), o.no)
    return "" if sonuc is None else "İksir tuttu." if sonuc else "İksir tutmadı.", []


@is_("iksir_cabuk")
def _iksir_cabuk(o):
    from oyun.istemci import kompu_cabuk
    kompu_cabuk(o.kayit)
    return "", []


# --- teklifler (menünün alt sayfası; istemcide sağdaki düğmelerdir, viralButtonPanel)

@pencere("teklifler")
def teklifler(o):
    k = [kart("Birlik paketleri", "v/paket-gladiators.png", "Gladyatörler, ejderhalar, kahramanlar.", dugmeler=[dugme("Aç", ac="paketler")]),
         kart("Kampanyalar", "v/caja200.png", "Kaynak ve birlik bir arada.", dugmeler=[dugme("Aç", ac="kampanyalar")])]
    if _say(o.harita.get("level")) >= (_say(o.ayar["globals"].get("KOMPU_MIN_LEVEL")) or 10):
        k.append(kart("Büyücünün İksirleri", "resim/p", "İksir topla, ejderha kazan.", dugmeler=[dugme("Aç", ac="iksirler")]))
    if haftalik_durum(o):
        k.append(kart("Pazartesi ödülü", "v/caja200.png", "", dugmeler=[dugme("Aç", ac="haftalik")]))
    if ilk_alim_acik(o):
        k.append(kart("Hoş geldin teklifi", "v/caja200.png", "", dugmeler=[dugme("Aç", ac="ilk_alim")]))
    if ada_bitisi(o):
        k.insert(0, kart("Ada Ocağı", "v/ocak-6.png", "", dugmeler=[dugme("Aç", ac="ada")]))
    for no in (1, 3, 4, 5):
        v = _viral(o, no)
        if v:
            b = o.esya(v[0]["unit_id"])
            k.insert(0, kart(b["name"], _resim(b), "Sınırlı süre.", dugmeler=[dugme("Aç", ac="dost_teklifi")], sure=v[2]))
    return {"baslik": "Teklifler", "kart": k}
