"""İstemcinin `command.php` ile gönderdiği oyun komutları.

Oyun mantığı istemcide (Flash) çalışır; istemci her değişikliği bir komut
olarak bildirir ve sunucu aynı değişikliği kayda uygular. Kayıt yeniden
yüklendiğinde istemcinin gördüğüyle aynı olmalıdır; bu yüzden işleyiciler
istemcinin yaptığını birebir taklit eder, kendi kurallarını uygulamaz.

Argüman sıraları istemci bytecode'undan çıkarılmıştır (her işleyicinin
belge dizesinde `[...]` olarak yazılı). Kaynaklar eksiye düşmez.
"""

import copy
import json
import math
import os
import traceback

from oyun import gunlukler, pvp, pvp_yeni
from oyun.config import (en_yuksek_seviye, get_game_config, get_item_from_id, get_item_from_subcat_functional,
                         get_level_from_xp, get_xp_from_level)
from oyun.ekonomi import Yetersiz, apply_collect, apply_collect_xp, apply_cost, bakiyeden_dus, timestamp_now
from oyun.kayit import all_saves_userid, neighbor_session, save_session, session
from oyun.oyuncu import acik_kasaba
from oyun.yollar import VILLAGES_DIR
from oyun.zaman import olcekle, zaman_olcegi

KOMUTLAR = {}

# İstemcideki Config sabitleri (game_config'te yok)
DIVISOR_SELL = 20
MULTIPLIER_UNLOCK = 1 / 3
TOWN_PRICE_CASH = 22
TOWN_PRICE_GOLD = 100000
NEST_PRICE_CASH = 50
NEST_PRICE_GOLD = 100000
COLLECT_MINUTES = [5, 60, 240, 480]
COLLECT_MULTIPLIER = [0.5, 1, 2, 3]  # istemci Config/<sınıf>: COLLECT_MINUTES ile aynı sırada (EKF-01)
MULTIPLIER_PEASANTS = 0.2  # istemci Config.MULTIPLIER_PEASANTS
SUBCATFUNC_BUILDING_FARM = "122"  # istemci Constants.SUBCATFUNC_BUILDING_FARM; config'te alt kategori yazıdır

KAYNAK_ALANI = {"g": "coins", "w": "wood", "f": "food", "s": "stone"}


def komut(*adlar):
    """Bir işleyiciyi istemci komut adlarıyla kaydeder."""
    def kaydet(fonksiyon):
        for ad in adlar:
            KOMUTLAR[ad] = fonksiyon
        return fonksiyon
    return kaydet


# ---------------------------------------------------------------------------
# Argümanlar ve kayıt yardımcıları
# ---------------------------------------------------------------------------

class Arg:
    """Komut argümanlarına güvenli erişim (eksik/bozuk değerde varsayılan)."""

    def __init__(self, liste):
        self.liste = list(liste) if isinstance(liste, (list, tuple)) else []

    def __len__(self):
        return len(self.liste)

    def ham(self, i, varsayilan=None):
        return self.liste[i] if i < len(self.liste) else varsayilan

    def tam(self, i, varsayilan=0):
        deger = self.ham(i)
        try:
            return int(float(deger))
        except (TypeError, ValueError):
            return varsayilan

    def ondalik(self, i, varsayilan=1.0):
        try:
            return float(self.ham(i))
        except (TypeError, ValueError):
            return varsayilan

    def metin(self, i, varsayilan=""):
        deger = self.ham(i)
        return varsayilan if deger is None else str(deger)

    def json(self, i, varsayilan=None):
        deger = self.ham(i)
        if isinstance(deger, (dict, list)):
            return deger
        try:
            return json.loads(deger)
        except (TypeError, ValueError):
            return varsayilan


def harita(save, town_id):
    haritalar = save["maps"]
    return haritalar[town_id] if 0 <= town_id < len(haritalar) else haritalar[0]


def esya_bul(h, x, y, esya_id=None):
    for esya in h["items"]:
        if esya[1] == x and esya[2] == y and (esya_id is None or esya[0] == esya_id):
            return esya
    return None


def bina_bul(h, x, y):
    """Kimlik taşımayan bina komutları (orient, upgrade, push_unit, pop_unit; istemci yalnızca x, y yollar) için: aynı
    karede birden çok eşya varsa binayı (config type "b") seçer. Birimler bina kapısında doğduğundan aynı karede birim
    olabilir; o zaman liste sırasındaki ilk eşya birim çıkıp yanlış eşya döner, yükselir ya da içine birim yazılırdı
    (DNT-29, denetim SNK-06). Karede bina yoksa eskisi gibi ilk eşya."""
    ilk = None
    for esya in h["items"]:
        if esya[1] == x and esya[2] == y:
            if (get_item_from_id(esya[0]) or {}).get("type") == "b":
                return esya
            ilk = ilk or esya
    return ilk


def esya_ekle(h, esya_id, x, y, yon=0):
    h["items"].append([esya_id, x, y, yon, timestamp_now(), 0])


def ozellikler(esya):
    """Eşyanın attrs sözlüğü (eşya 8 elemana tamamlanır)."""
    while len(esya) < 6:
        esya.append(0)
    if len(esya) < 7:
        esya.append([])
    if len(esya) < 8 or not isinstance(esya[7], dict):
        esya[7:] = [{}]
    return esya[7]


def cash_ekle(save, miktar):
    """Eksi miktar bedeldir: bakiyeyi aşarsa Yetersiz (KAR-18), komut uygulanmaz."""
    bakiyeden_dus(save["playerInfo"], "cash", -int(miktar))


def kaynak_ekle(save, h, tur, miktar):
    """tur: g/w/f/s (harita), c (cash), m (mana). Eksiye düşmez."""
    miktar = int(miktar)
    if tur == "c":
        cash_ekle(save, miktar)
    elif tur == "m":
        bakiyeden_dus(save["privateState"], "mana", -miktar)
    elif tur in KAYNAK_ALANI:
        bakiyeden_dus(h, KAYNAK_ALANI[tur], -miktar)


def depo_ekle(save, esya_id, adet=1):
    """Depo `gifts[id]` sayacıdır: liste id'ye kadar uzar. Oyunda olmayan id eklenmez; yoksa bozuk bir
    id (ör. 10⁸) kaydı yüz milyonlarca sıfırla şişirir."""
    if esya_id < 0 or adet <= 0 or get_item_from_id(esya_id) is None:
        return
    gifts = save["privateState"].setdefault("gifts", [])
    if len(gifts) <= esya_id:
        gifts.extend([0] * (esya_id - len(gifts) + 1))
    gifts[esya_id] += adet


def depo_cikar(save, esya_id):
    """Depodan bir eşya düşer; depoda yoksa False (tekrarlanan komut)."""
    gifts = save["privateState"].setdefault("gifts", [])
    if not 0 <= esya_id < len(gifts) or gifts[esya_id] <= 0:
        return False
    gifts[esya_id] -= 1
    while gifts and gifts[-1] == 0:
        gifts.pop()
    return True


def satis_iadesi(save, h, esya_id):
    """Satılan eşyanın %5'i iade edilir (cash ile alınanlar hariç)."""
    esya = get_item_from_id(esya_id)
    alan = KAYNAK_ALANI.get((esya or {}).get("cost_type"))
    if alan:
        bakiyeden_dus(h, alan, -int(0.05 * int(esya.get("cost") or 0)))


def listeye_ekle(kap, anahtar, deger):
    liste = kap.get(anahtar)
    if not isinstance(liste, list):
        liste = kap[anahtar] = []
    if deger not in liste:
        liste.append(deger)
    return liste


def globals_():
    return get_game_config().get("globals", {})


# ---------------------------------------------------------------------------
# Ana döngü
# ---------------------------------------------------------------------------

# Son uygulanan paket: {kimlik: (first_number, komutların JSON'u)}. İstemci yanıtı zamanında alamazsa aynı paketi
# aynı first_number ile, tries'ı artırarak yeniden yollar (CommandManager/processCommandsTimeout → sendPacket);
# ikinci kez uygulanırsa bina, bedel ve ödül çifte yazılır (SNK-02). Bellekte: oturum başında istemcinin sayacı
# yeniden başladığından diske yazılmaz.
_SON_PAKET = {}


def paket_gecmisini_sil(USERID):
    """Oyuncu kendi köyünü yeniden yükledi: istemcinin paket sayacı baştan başlar."""
    _SON_PAKET.pop(USERID, None)


def command(USERID, data):
    """Paketi uygular; uygulanan komutların listesi döner (aynı paket yeniden geldiyse boş)."""
    paket = (data.get("first_number"), json.dumps(data.get("commands", []), sort_keys=True))
    if paket[0] is not None and _SON_PAKET.get(USERID) == paket:
        print(f" * Ayni komut paketi yeniden geldi (first_number={paket[0]}, tries={data.get('tries')}), uygulanmadi")
        return []
    _SON_PAKET[USERID] = paket
    gunluk, uygulanan = [], []
    save = session(USERID)
    for komut_verisi in data.get("commands", []):
        if not isinstance(komut_verisi, dict):  # SNK-04: ["buy"] gibi bozuk öğe paketi düşürmesin
            print(f" ! Bozuk komut ogesi atlandi: {komut_verisi!r}"[:200])
            continue
        cmd = komut_verisi.get("cmd")
        args = komut_verisi.get("args", [])
        if not isinstance(args, list):
            args = []
        gunluk.append([cmd, args, None])
        once = copy.deepcopy(save) if isinstance(save, dict) else None
        try:
            do_command(USERID, cmd, args)
            uygulanan.append(komut_verisi)
        except Yetersiz as neden:
            # KAR-18: bedel karşılanamıyor; komut uygulanmaz. İstemci normalde göndermez (kendisi denetler):
            # buraya düşmesi sunucu ile istemcinin bakiyesinin ayrıştığını gösterir, günlüğe yazılır.
            print(f" ! YETERSIZ KAYNAK, uygulanmadi: {cmd} args={args} ({neden})")
            gunluk[-1][2] = f"yetersiz: {neden}"
            if once is not None:
                save.clear()
                save.update(once)
        except Exception:
            # Bozuk tek bir komut aynı paketteki diğerlerini düşürmesin; yarım bıraktığı değişiklik de kalmasın
            # (ör. nakit düşüp eşya verilmeden hata). Komşu kayıtlarına yazılan geri alınmaz.
            print(f" ! KOMUT HATASI: {cmd} args={args}")
            traceback.print_exc()
            if once is not None:
                save.clear()
                save.update(once)
    _gunluge_yaz(USERID, gunluk)
    save_session(USERID)
    from oyun import yokken
    yokken.etkinlik_kaydet(USERID, timestamp_now())  # ONR-02: kaydın dışında (komut değişmezleri bozulmasın)
    return uygulanan


def do_command(USERID, cmd, args):
    save = session(USERID)
    isleyici = KOMUTLAR.get(cmd)
    if isleyici is None:
        print(f" ! Bilinmeyen komut '{cmd}' args={args}")
        return
    print(f" [+] KOMUT: {cmd} {args}")
    isleyici(save, Arg(args))


def _gunluge_yaz(USERID, komutlar):
    """Paketteki komutları saves/komut_gunlugu.jsonl'a yazar (hata ayıklama)."""
    if not komutlar:
        return
    simdi = timestamp_now()
    for cmd, args, red in komutlar:
        satir = {"ts": simdi, "user": str(USERID), "cmd": cmd, "args": args}
        if red:
            satir["red"] = red
        metin = json.dumps(satir, ensure_ascii=False)
        if len(metin) >= gunlukler.SATIR_SINIRI:  # uzun argüman kısaltılır; satır geçerli JSON kalır (#46 incelemesi)
            satir["args"] = f"[kesildi: {len(metin)} karakter]"
            metin = json.dumps(satir, ensure_ascii=False)
        gunlukler.ekle("komut_gunlugu.jsonl", metin + "\n")  # sınır her komuta ayrı


# ---------------------------------------------------------------------------
# Kayıt değiştirmeyen komutlar
# ---------------------------------------------------------------------------

@komut("game_status", "ping", "system_set_count_hack", "perform_city_quest",
       "spy_player", "reset_position_univers",
       "rt_publish_achievement_unit", "gold_statue_conversion",
       # Quest$/start@81: argümansız, start_quest'in ardından; istemci başka bir şey değiştirmez
       "start_quest_new",
       "olay",  # Godot köyü: komutu olmayan görev olayı (oyun/hedefler.py)
       # Yalnızca istemcideki geliştirici panelinden gelenler (reset_dragon: AdminPanel/resetPopupDragon,
       # o da hiçbir yerden çağrılmıyor):
       "fast_forward", "load_map", "save_map", "reset", "clear_tiles_area", "set_variables", "reset_dragon")
def kayitsiz(save, a):
    pass


GOREV_ARALIGI = 21600  # Quest.DELAY_ALLOWED (sn); istemci saati de saniye (Base/clientTimestamp)
GOREV_HAKKI = 4  # Quest.MAX_QUESTS_ON_TIME; Odin heykeli yoksa istemci 1 eksik sayar (getNumQuestsAvailable@181-212)


@komut("start_quest")
def start_quest(save, a):
    """[görev, kasaba] (Quest$/start@58). KMT-08, KAR-25 (sahibi: "oyunun kuralı işlesin"): istemci kalan görev hakkını
    map.lastQuestTimes'tan sayar (Quest$/getNumQuestsAvailable: en yeniden geriye, aralarında DELAY_ALLOWED'dan az fark
    olanlar), ama listeye kendisi hiç yazmaz (Base/processAttacks@2085 yalnızca okur); yazan sunucudur. Sayım hakkı en çok
    GOREV_HAKKI olduğundan son GOREV_HAKKI başlangıç yeter."""
    _yer(save, False)
    h = harita(save, a.tam(1))
    zamanlar = [t for t in (h.get("lastQuestTimes") or []) if isinstance(t, (int, float))]
    h["lastQuestTimes"] = (zamanlar + [timestamp_now()])[-GOREV_HAKKI:]


# ---------------------------------------------------------------------------
# Eşyalar: satın alma, taşıma, satma, depo
# ---------------------------------------------------------------------------

@komut("buy")
def buy(save, a):
    """[id, x, y, yon, kasaba, kaynak_dusme(1=bedava), fiyat_carpani, tur]"""
    esya_id, town = a.tam(0), a.tam(4)
    h = harita(save, town)
    if not a.tam(5):
        apply_cost(save["playerInfo"], h, esya_id, a.ondalik(6, 1.0))
        h["xp"] = int(h.get("xp", 0)) + int((get_item_from_id(esya_id) or {}).get("xp", 0) or 0)
    esya_ekle(h, esya_id, a.tam(1), a.tam(2), a.tam(3))


@komut("move")
def move(save, a):
    """[eski_x, eski_y, id, yeni_x, yeni_y, yon, kasaba, neden]"""
    esya = esya_bul(harita(save, a.tam(6)), a.tam(0), a.tam(1), a.tam(2))
    if esya:
        esya[1], esya[2], esya[3] = a.tam(3), a.tam(4), a.tam(5)


@komut("orient")
def orient(save, a):
    """[x, y, yon, kasaba]"""
    esya = bina_bul(harita(save, a.tam(3)), a.tam(0), a.tam(1))
    if esya:
        esya[3] = a.tam(2)


@komut("sell")
def sell(save, a):
    """[x, y, id, kasaba, kaynak_dokunma(1), neden, (mezarliga_git)]"""
    esya_id = a.tam(2)
    h = harita(save, a.tam(3))
    esya = esya_bul(h, a.tam(0), a.tam(1), esya_id)
    if esya is None:
        return
    h["items"].remove(esya)
    # İadeyi istemci ekranda kendisi ekler: satışta Base/bulldozeBuilding, yükseltmede IsoBuilding/upgrade @358-380
    # (cost / DIVISOR_SELL; nakitle alınanda yok). Sunucu da vermezse kayıt ekrandan eksik kalır (GOD-07).
    if not a.tam(4):
        satis_iadesi(save, h, esya_id)
    if a.tam(6):
        mezarliga_ekle(save, esya_id)
    elif a.metin(5) == SELL_REASON_KILL and esya_id in KAHRAMANLAR:
        # IsoFightingElement/checkPutToGraveyard@295-390: kahraman Main.deadHeroes[id]++ ile ayrı mezarlığa girer ve
        # false döner, komutun mezarliga_git'i 0 gider (kill@774-797); sunucu bunu nedenden ve kimlikten çıkarır.
        mezarliga_ekle(save, esya_id, listeye=False)


# Oyuncu şu an kendi adasında mı (DNT-49). Bellekte tutulur, kayda yazılmaz: True ev, False başka harita ya da savaş,
# yok = bilinmiyor. get_player_info kendi adası için True, komşu/görev haritası için False yazar (oyun/istemci.py);
# savaş komutları başta False, sonda True yazar.
_EVDE = {}
OLDURME_ALTINI = 5  # IsoFightingElement/kill @398-405, @442-449: Token(TOKEN_GOLD, 5)
HAYVANLAR = {"74", "75", "88", "90"}  # SUBCATFUNC_UNIT_COW, _SHEEP, _HORSE, _BOAR (MapInitializer$/spawnRemainingResources)


def yer_bildir(uid, evde):
    _EVDE[str(uid)] = bool(evde)


def _yer(save, evde):
    yer_bildir(save["playerInfo"].get("pid", ""), evde)


def _dusman_odulu(save, h, esya_id, tur):
    """IsoFightingElement/kill @168-511: PLAYER_ENEMY öğe NORMAL kipte (saldırı, görev, survival, turnuva dışında)
    ölünce istemci jeton bırakır; Token/onComplete2 jetonu NORMAL kipte komut yollamadan ekler. Birim: 5 altın ve
    collect_xp. Bina: uiAttack > 0 ise 5 altın ve ceil(floor(cost / 4) × 0,02) xp (taş bedelliyse, yoksa 0). Tarafsız
    hayvanlara (PLAYER_NEUTRAL) jeton yok."""
    esya = get_item_from_id(esya_id) or {}
    if tur == "u":
        if str(esya.get("subcat_functional")) in HAYVANLAR:
            return
        xp = int(esya.get("collect_xp", 0) or 0)
    elif int(esya.get("attack", 0) or 0) > 0:
        tas = math.floor(int(esya.get("cost", 0) or 0) / 4) if esya.get("cost_type") == "s" else 0
        xp = math.ceil(tas * 0.02)
    else:
        return
    kaynak_ekle(save, h, "g", OLDURME_ALTINI)
    h["xp"] = int(h.get("xp", 0)) + xp


@komut("kill")
def kill(save, a):
    """[x, y, id, kasaba, tur]. IsoFightingElement/kill bunu kendi öğesi olmayan (PlayerID != PLAYER_SELF) birim ve
    bina için yollar (@903-967, @1082-1133)."""
    h = harita(save, a.tam(3))
    evde = _EVDE.get(str(save["playerInfo"].get("pid", "")))
    if evde is False:
        # DNT-49: saldırıda, görevde ya da komşuda öldürülen öğenin koordinatı o haritanındır; kendi adası değişmez
        return
    esya = esya_bul(h, a.tam(0), a.tam(1), a.tam(2))
    if not esya:
        if evde:  # istemcinin kendi adasında doğurduğu düşman (kuşatma, tehdit): kayıtta yok, ödülü jetondan
            _dusman_odulu(save, h, a.tam(2), a.metin(4))
        return
    if esya:
        # Tükenen çiftlik (TST-02): IsoElement/collect @3576-3675 odun yetmeyince çiftliği SELL_REASON_FARM_DEPLETED ile
        # kaldırır ve yalnızca kill yollar; local12 false olduğu için collect_xp'yi veren @3805-3831 atlanır. Çiftlik
        # oyuncunun kendi binasıdır; IsoFightingElement/kill'in bina yolu yalnızca PlayerID != PLAYER_SELF için kill
        # yollar (@1062-1091). Bu yüzden çiftliğin kill'i xp vermez.
        if str((get_item_from_id(esya[0]) or {}).get("subcat_functional")) != SUBCATFUNC_BUILDING_FARM:
            apply_collect_xp(h, esya[0])
        h["items"].remove(esya)


@komut("store_item", "store_item_frombug")
def store_item(save, a):
    """[x, y, kasaba, id]"""
    esya_id = a.tam(3)
    h = harita(save, a.tam(2))
    esya = esya_bul(h, a.tam(0), a.tam(1), esya_id)
    if not esya:
        # DNT-20 (denetim SNK-03): istemci Base/storeItem bunu (ve _frombug'ı) haritadaki öğenin tx, ty'siyle yollar;
        # haritada olmayanı depoya eklemek için store_add_items vardır. Bulunmayan eşya çoğaltılmaz.
        print(f" ! store_item: ({a.tam(0)}, {a.tam(1)}) konumunda {esya_id} yok, depoya eklenmedi")
        return
    h["items"].remove(esya)
    depo_ekle(save, esya_id)


SEVIYE_HEYKELI = 1478  # Constants.ID_BUILDING_LEVELUP_STATUE


@komut("place_gift")
def place_gift(save, a):
    """[id, x, y, yon, kasaba] - hediye kutusundan yerleştirme.

    Base/sendPlaceItemCmd @40-190 (1.4.07): giftId yolunda istemci xp verir. Seviye heykelinde (1478)
    uiExpMax − iExperience (bir sonraki seviyenin eşiğine kadar), öteki eşyada eşyanın config xp'si. Komut xp
    taşımaz; sunucu vermezse xp (heykelde seviye) yenilemede kaybolurdu (TST-02, DNT-43)."""
    esya_id = a.tam(0)
    if not depo_cikar(save, esya_id):
        return
    h = harita(save, a.tam(4))
    esya_ekle(h, esya_id, a.tam(1), a.tam(2), a.tam(3))
    if esya_id == SEVIYE_HEYKELI:
        from oyun.config import seviye_araligi
        xp = seviye_araligi(int(h.get("level", 1) or 1))[1] - int(h.get("xp", 0) or 0)
    else:
        xp = int(float((get_item_from_id(esya_id) or {}).get("xp") or 0))
    h["xp"] = int(h.get("xp", 0) or 0) + max(0, xp)


@komut("place_stored_item")
def place_stored_item(save, a):
    """[id, x, y, yon, kasaba] - Base/sendPlaceItemCmd @352-405: xp vermez (place_gift'ten farkı)."""
    esya_id = a.tam(0)
    if depo_cikar(save, esya_id):
        esya_ekle(harita(save, a.tam(4)), esya_id, a.tam(1), a.tam(2), a.tam(3))


@komut("sell_gift", "sell_stored_item")
def sell_gift(save, a):
    """[id, kasaba]"""
    esya_id = a.tam(0)
    if depo_cikar(save, esya_id):
        satis_iadesi(save, harita(save, a.tam(1)), esya_id)


@komut("buy_stored_item_cash")
def buy_stored_item_cash(save, a):
    """[kasaba, id, cash]"""
    cash_ekle(save, -max(0, a.tam(2)))
    depo_ekle(save, a.tam(1))


@komut("add_items_store")
def add_items_store(save, a):
    """[json id listesi, cash]"""
    cash_ekle(save, -max(0, a.tam(1)))
    for esya_id in a.json(0, []) or []:
        depo_ekle(save, int(esya_id))


@komut("store_add_items")
def store_add_items(save, a):
    """[json id listesi]"""
    for esya_id in a.json(0, []) or []:
        depo_ekle(save, int(esya_id))


@komut("upgrade")
def upgrade(save, a):
    """[x, y, kasaba] - aynı binanın seviyesi bir artar."""
    esya = bina_bul(harita(save, a.tam(2)), a.tam(0), a.tam(1))
    if esya:
        ozellikler(esya)
        esya[5] = int(esya[5] or 0) + 1


@komut("expand")
def expand(save, a):
    """[arazi_id, 'gold'|'cash', kasaba]"""
    arazi = a.tam(0)
    h = harita(save, a.tam(2))
    if arazi in h["expansions"]:
        return
    fiyatlar = get_game_config()["expansion_prices"]
    fiyat = fiyatlar[min(len(h["expansions"]) - 1, len(fiyatlar) - 1)]
    if a.metin(1) == "gold":
        kaynak_ekle(save, h, "g", -int(fiyat["coins"]))
    elif a.metin(1) == "cash":
        cash_ekle(save, -int(fiyat["cash"]))
    h["expansions"].append(arazi)


@komut("name_map")
def name_map(save, a):
    """[kasaba, ad]"""
    save["playerInfo"]["map_names"][a.tam(0)] = a.metin(1)


@komut("buy_map")
def buy_map(save, a):
    """[1, cash_ile(1|0), irk, mevcut_kasaba] - ikinci kasabayı açar."""
    if len(save["maps"]) > 1:
        return  # zaten açık (tekrarlanan komut): yeniden ücret alma
    if a.tam(1):
        cash_ekle(save, -TOWN_PRICE_CASH)
    else:
        kaynak_ekle(save, harita(save, a.tam(3)), "g", -TOWN_PRICE_GOLD)
    with open(os.path.join(VILLAGES_DIR, "initial.json"), encoding="utf-8") as f:
        yeni = json.load(f)["maps"][0]
    yeni.update({"id": 1, "race": a.metin(2) or "h", "timestamp": timestamp_now()})
    save["maps"].append(yeni)
    pi = save["playerInfo"]
    for alan, varsayilan in (("map_names", "Trol İmparatorluğu"), ("map_sizes", 0)):
        liste = pi.setdefault(alan, [])
        if len(liste) < 2:
            liste.append(varsayilan if alan == "map_names" or not liste else liste[0])


@komut("set_skin")
def set_skin(save, a):
    """[kasaba, tema_id]"""
    harita(save, a.tam(0))["skin"] = a.tam(1)


@komut("unlock_skin")
def unlock_skin(save, a):
    """[tema_id] - istemci COST_UNLOCK_SKIN cash düşer."""
    cash_ekle(save, -int(globals_().get("COST_UNLOCK_SKIN", 20)))
    save["privateState"].setdefault("unlockedSkins", {})[a.metin(0)] = True


@komut("unlock_building")
def unlock_building(save, a):
    """[bina_id] - erken açma bedeli ceil(min_level / 3) cash."""
    esya = get_item_from_id(a.tam(0)) or {}
    cash_ekle(save, -math.ceil(int(esya.get("min_level", 0) or 0) * MULTIPLIER_UNLOCK))
    save["privateState"].setdefault("unlockedEarlyBuildings", {})[a.metin(0)] = True


# ---------------------------------------------------------------------------
# Üretim ve toplama
# ---------------------------------------------------------------------------

def toplama_miktari(esya, esya_id, kaynak_carpani, birim):
    """İstemcinin IsoElement/collect hesabı (EKF-01). taban = floor(collect) * kaynak çarpanı. Bina
    globals.COLLECT_VARIABLE_IDS'teyse (PopupCollect$/doShit) seçilen üretim süresinin çarpanı
    COLLECT_MULTIPLIER[cp - 1]; içinde birden çok birim varsa her fazla birim tabana MULTIPLIER_PEASANTS katar:
    floor(floor(taban + (birim - 1) * taban * 0.2) * çarpan), yoksa floor(taban * çarpan)."""
    esya_bilgi = get_item_from_id(esya_id) or {}
    taban = int(float(esya_bilgi.get("collect") or 0)) * kaynak_carpani
    # Birim sayısı istemciden gelir; binanın kapasitesini (config unit_capacity) aşamaz (#45 incelemesi)
    birim = max(0, min(birim, int(float(esya_bilgi.get("unit_capacity") or 0))))
    secim = 1
    degiskenler = get_game_config().get("globals", {}).get("COLLECT_VARIABLE_IDS") or []
    if esya_id in [int(i) for i in degiskenler] and esya is not None:
        cp = ozellikler(esya).get("cp")
        if isinstance(cp, int) and 1 <= cp <= len(COLLECT_MULTIPLIER):
            secim = COLLECT_MULTIPLIER[cp - 1]
    if birim > 1:
        return int(int(taban + (birim - 1) * taban * MULTIPLIER_PEASANTS) * secim)
    return int(taban * secim)


@komut("collect_new")
def collect_new(save, a):
    """[x, y, kasaba, id, (icindeki_birim, carpan, cash)]"""
    esya_id = a.tam(3)
    h = harita(save, a.tam(2))
    carpan = max(1, min(a.tam(5, 1), 10))
    esya = esya_bul(h, a.tam(0), a.tam(1), esya_id)
    bina = get_item_from_id(esya_id) or {}
    if str(bina.get("subcat_functional")) == SUBCATFUNC_BUILDING_FARM:
        # DNT-19 (denetim EKF-02): istemci IsoElement/collect @3438-3505 çiftlik hasadında
        # Math.round(building.collect / 3) odunu kendisi düşer, komut göndermez. Odun yetmezse çiftliği kaldırıp
        # yalnızca kill yollar, collect yollamaz; buraya o durumda gelinmez (gelirse Yetersiz, KAR-18).
        bakiyeden_dus(h, "wood", math.floor(float(bina.get("collect") or 0) / 3 + 0.5))
    apply_collect(save["playerInfo"], h, esya_id, carpan, toplama_miktari(esya, esya_id, carpan, a.tam(4, 0)))
    cash_ekle(save, -max(0, a.tam(6)))
    if esya and len(esya) > 4:
        esya[4] = timestamp_now()


@komut("activate")
def activate(save, a):
    """[x, y, kasaba, id, uretim_secimi(0-4)]"""
    esya = esya_bul(harita(save, a.tam(2)), a.tam(0), a.tam(1), a.tam(3))
    if esya is None:
        return
    secim = a.tam(4)
    ozellikler(esya)["cp"] = secim
    if secim > 0:
        esya[4] = timestamp_now()


@komut("accept_collect_help")
def accept_collect_help(save, a):
    """[x, y, kasaba, id, arkadas] - üretim COLLECT_HELP_SECONDS kısalır."""
    esya = esya_bul(harita(save, a.tam(2)), a.tam(0), a.tam(1), a.tam(3))
    if esya:
        ozellikler(esya).setdefault("hc", {})[a.metin(4)] = True
        esya[4] = int(esya[4]) - int(globals_().get("COLLECT_HELP_SECONDS", 3600))


@komut("assist_send_feed")
def assist_send_feed(save, a):
    """[x, y, kasaba, id, arkadas]"""
    esya = esya_bul(harita(save, a.tam(2)), a.tam(0), a.tam(1), a.tam(3))
    if esya:
        ozellikler(esya).setdefault("sif", {})[a.metin(4)] = True


@komut("set_resource_allies")
def set_resource_allies(save, a):
    """[kaynak('g','f','w','s','n'), x, y, kasaba, id]"""
    h = harita(save, a.tam(3))
    h["resourceAlliesMarket"] = a.metin(0)
    if a.metin(0) != "n":
        esya = esya_bul(h, a.tam(1), a.tam(2), a.tam(4))
        if esya:
            esya[4] = timestamp_now()


@komut("trade_resource_b")
def trade_resource_b(save, a):
    """[kasaba, kaynak('w','s','f'), satis(1|0), miktar] - istemci formülüyle."""
    g = globals_()
    h = harita(save, a.tam(0))
    kaynak, satis, miktar = a.metin(1), a.tam(2) == 1, a.tam(3)
    if kaynak not in ("w", "s", "f") or miktar <= 0:
        return
    sayac = h.get("resourcesTraded")
    if not isinstance(sayac, dict):
        sayac = h["resourcesTraded"] = {}
    islem = int(sayac.get(kaynak, 0))
    taban = g["MARKET_BASE_COSTS"][kaynak] * miktar / 100
    fiyat = math.floor(taban + taban * islem * g["MARKET_INCREMENT"] + 0.5)
    if satis:
        fiyat = math.floor(fiyat * g["MARKET_SELL_PERCENTAGE"] + 0.5)
    yon = 1 if satis else -1
    kaynak_ekle(save, h, "g", yon * fiyat)
    kaynak_ekle(save, h, kaynak, -yon * miktar)
    sayac[kaynak] = max(-g["MARKET_MAX_DECREMENTS"], min(g["MARKET_MAX_INCREMENTS"], islem - yon))


@komut("exchange_cash_new")
def exchange_cash_new(save, a):
    """[kasaba]"""
    g = globals_()
    cash_ekle(save, -int(g.get("EXCHANGE_CASH", 5)))
    kaynak_ekle(save, harita(save, a.tam(0)), "g", int(g.get("EXCHANGE_GOLD", 2500)))


# ---------------------------------------------------------------------------
# Birimler ve binalar içindeki birimler
# ---------------------------------------------------------------------------

@komut("push_unit")
def push_unit(save, a):
    """[birim_x, birim_y, birim_id, bina_x, bina_y, kasaba]"""
    h = harita(save, a.tam(5))
    birim_id = a.tam(2)
    bina = bina_bul(h, a.tam(3), a.tam(4))
    if bina:
        ozellikler(bina)
        bina[6].append(birim_id)
    birim = esya_bul(h, a.tam(0), a.tam(1), birim_id)
    if birim:
        h["items"].remove(birim)


@komut("pop_unit")
def pop_unit(save, a):
    """[bina_x, bina_y, kasaba, birim_id, (x, y, yon)]"""
    h = harita(save, a.tam(2))
    birim_id = a.tam(3)
    bina = bina_bul(h, a.tam(0), a.tam(1))
    if bina and len(bina) > 6 and birim_id in bina[6]:
        bina[6].remove(birim_id)
    if len(a) > 4:
        esya_ekle(h, birim_id, a.tam(4), a.tam(5), a.tam(6))


@komut("pop_sell")
def pop_sell(save, a):
    """[bina_x, bina_y, kasaba, bina_id, birim_id] - kurban binası."""
    h = harita(save, a.tam(2))
    birim_id = a.tam(4)
    bina = esya_bul(h, a.tam(0), a.tam(1), a.tam(3))
    if bina is None:
        return
    if len(bina) > 6 and birim_id in bina[6]:
        bina[6].remove(birim_id)
    birim = get_item_from_id(birim_id) or {}
    if birim.get("cost_type") == "g":
        kaynak_ekle(save, h, "g", int(birim.get("cost", 0) or 0) // DIVISOR_SELL)
    if len(bina) > 6 and not bina[6]:
        bina[4] = timestamp_now()


# Eğitim kuyruğu (1.4.07, BuildingQueueManager / BuildingQueueData). Kuyruk privateState.barracksQueues[qid]
# = {"ts": sıradaki birimin eğitime başladığı an, "amount": kalan birim, "unit": birim id}; qid binanın
# attrs'ındaki "bq". Bedel ve iade formülü istemciden (docs/inceleme/1407-formuller.md). Ruh Karıştırıcı'da
# (1529) eğitim bedelsizdir, xp vermez ve sm_training_time kullanır.
KUYRUK_SINIRI = 5  # BuildingQueueManager/addUnit: remainingUnits < 5
RUH_KARISTIRICI = 1529
DEMIRCI, UNIVERSITE = 131, 134  # SUBCATFUNC_BUILDING_*
INDIRIM = 0.9  # REDUCTION_MULTIPLIER_BLACKSMITH / _UNIVERSITY
DEMIRCI_BIRIMLERI = (78, 79, 80)  # piyade, atlı, okçu
KUSATMA = 81
KOYLU = 71
EGITIM_YEMEGI = 2  # FOOD_PER_GOLD_INTRAINING
HIZLANDIRMA_SAATI = 1  # COST_SPEED_UP_UNIT_QUEUE: kalan her (başlamış) saat için nakit


def kuyruklar(save):
    ps = save["privateState"]
    if not isinstance(ps.get("barracksQueues"), dict):
        ps["barracksQueues"] = {}
    return ps["barracksQueues"]


def egitim_suresi(birim, ruh_karistirici=False):
    """İstemcinin gördüğü süre: config'te ölçeğe bölünür (config.get_client_game_config), istemci tam sayıya keser."""
    deger = birim.get("sm_training_time" if ruh_karistirici else "training_time")
    try:
        sayi = float(deger)
    except (TypeError, ValueError):
        return 0
    return int(olcekle(sayi, zaman_olcegi()))


def egitim_bedeli(h, birim):
    """(bedel, yemek) - BuildingQueueManager/addUnit, BuildingQueueData/returnCost.

    Haritada demirci varsa piyade/atlı/okçu, üniversite varsa kuşatma birimi %10 ucuz (yukarı yuvarlanır);
    üstüne bedelin iki katı yemek."""
    bedel = int(float(birim.get("cost", 0) or 0))
    alt = int(birim.get("subcat_functional", 0) or 0)
    if alt in DEMIRCI_BIRIMLERI:
        bina = DEMIRCI
    elif alt == KUSATMA:
        bina = UNIVERSITE
    else:
        bina = None
    if bina and any(int((get_item_from_id(e[0]) or {}).get("subcat_functional", 0) or 0) == bina
                    for e in h["items"]):
        bedel = math.ceil(bedel * INDIRIM)
    return bedel, math.ceil(bedel * EGITIM_YEMEGI)


def egitim_odemesi(h, birim, bina_id):
    """[(kaynak, miktar), ...]: eğitimde alınan. Ruh Karıştırıcı'da bedel yok, köylüde yemek yok."""
    if bina_id == RUH_KARISTIRICI:
        return []
    bedel, yemek = egitim_bedeli(h, birim)
    odeme = [(birim.get("cost_type"), bedel)]
    if int(birim.get("subcat_functional", 0) or 0) != KOYLU:
        odeme.append(("f", yemek))
    return odeme


@komut("push_queue_unit")
def push_queue_unit(save, a):
    """[bina_x, bina_y, bina_id, birim_id, kuyruk_no, ruh_karistirici_degil] - açık kasabada."""
    h = harita(save, acik_kasaba(save["playerInfo"].get("pid"), save))
    bina_id, birim_id, qid = a.tam(2), a.tam(3), str(a.tam(4))
    bina = esya_bul(h, a.tam(0), a.tam(1), bina_id)
    birim = get_item_from_id(birim_id)
    if bina is None or birim is None:
        print(" ! kuyruk: bina ya da birim yok")
        return
    kuyruk = kuyruklar(save).get(qid)
    if kuyruk and int(kuyruk.get("amount", 0)) >= KUYRUK_SINIRI:
        print(" ! kuyruk dolu")
        return
    ozellikler(bina)["bq"] = qid
    if kuyruk and int(kuyruk.get("amount", 0)) > 0:
        kuyruk["amount"] = int(kuyruk["amount"]) + 1
        kuyruk["unit"] = birim_id
    else:
        kuyruklar(save)[qid] = {"ts": timestamp_now(), "amount": 1, "unit": birim_id}
    for tur, miktar in egitim_odemesi(h, birim, bina_id):
        kaynak_ekle(save, h, tur, -miktar)


def _kuyruk_ve_bina(save, h, qid):
    kuyruk = kuyruklar(save).get(qid)
    bina = next((e for e in h["items"] if len(e) > 7 and isinstance(e[7], dict) and e[7].get("bq") == qid), None)
    return kuyruk, bina


def _kuyruktan_dus(save, qid, kuyruk, bina, sure=0):
    kuyruk["amount"] = int(kuyruk.get("amount", 0)) - 1
    kuyruk["ts"] = int(kuyruk.get("ts", 0)) + sure
    if kuyruk["amount"] <= 0:
        del kuyruklar(save)[qid]
        if bina is not None:
            bina[7].pop("bq", None)


@komut("pop_queue_unit")
def pop_queue_unit(save, a):
    """[kuyruk_no, x, y, bina_id] - sıradaki birim eğitimi bitince haritaya çıkar.

    Sıradakinin başlangıcı bir öncekinin bitişidir (BuildingQueueData/setData zinciri)."""
    h = harita(save, acik_kasaba(save["playerInfo"].get("pid"), save))
    qid = a.metin(0)
    kuyruk, bina = _kuyruk_ve_bina(save, h, qid)
    if not kuyruk:
        print(" ! kuyruk yok:", qid)
        return
    birim_id = int(kuyruk.get("unit", 0))
    birim = get_item_from_id(birim_id) or {}
    ruh = a.tam(3) == RUH_KARISTIRICI
    esya_ekle(h, birim_id, a.tam(1), a.tam(2))
    if not ruh:
        h["xp"] = int(h.get("xp", 0)) + int(birim.get("xp", 0) or 0)
    _kuyruktan_dus(save, qid, kuyruk, bina, egitim_suresi(birim, ruh))


@komut("unqueue_unit")
def unqueue_unit(save, a):
    """[kuyruk_no, bina_id] - kuyruktan bir birim çıkar, eğitimde alınan iade edilir.

    İstemcinin iadesi (BuildingQueueData/returnCost) köylüde alınmayan yemeği, Ruh Karıştırıcı'da alınmayan bedeli
    de verir; sahibinin kararıyla sunucu yalnızca alınanı iade eder (KAR-11, KYT-04). İstemci fazlayı o oturumda
    gösterir, yeniden yüklenince kayıttaki değer görünür."""
    h = harita(save, acik_kasaba(save["playerInfo"].get("pid"), save))
    qid = a.metin(0)
    kuyruk, bina = _kuyruk_ve_bina(save, h, qid)
    if not kuyruk:
        print(" ! kuyruk yok:", qid)
        return
    birim = get_item_from_id(int(kuyruk.get("unit", 0))) or {}
    for tur, miktar in egitim_odemesi(h, birim, a.tam(1)):
        kaynak_ekle(save, h, tur, miktar)
    _kuyruktan_dus(save, qid, kuyruk, bina)  # istemci sondakini çıkarır: sıradakinin başlangıcı değişmez


@komut("speed_up_queue")
def speed_up_queue(save, a):
    """[kuyruk_no] - kalan bütün birimler hemen biter; kalan sürenin başlamış her saati için nakit.

    Kalan süre (BuildingQueueData/get remainingSeconds): sıradakinin kalanı + bekleyenlerin tam süresi.
    İstemci ardından her birim için pop_queue_unit gönderir."""
    h = harita(save, acik_kasaba(save["playerInfo"].get("pid"), save))
    qid = a.metin(0)
    kuyruk, bina = _kuyruk_ve_bina(save, h, qid)
    if not kuyruk:
        print(" ! kuyruk yok:", qid)
        return
    birim = get_item_from_id(int(kuyruk.get("unit", 0))) or {}
    sure = egitim_suresi(birim, bool(bina) and bina[0] == RUH_KARISTIRICI)
    adet, simdi = int(kuyruk.get("amount", 0)), timestamp_now()
    kalan = max(0, int(kuyruk.get("ts", 0)) + sure - simdi + (adet - 1) * sure)
    bedel = math.ceil(kalan / 3600) * HIZLANDIRMA_SAATI
    if int(save["playerInfo"].get("cash", 0)) < bedel:
        print(" ! hizlandirma icin nakit yetmiyor")
        return
    cash_ekle(save, -bedel)
    kuyruk["ts"] = simdi - adet * sure


# Birlik paketleri (1.4.07, UnitPacksManager). Bedel burada düşülür; paketten çıkan birlikleri istemci
# get_up_data.php'nin rastgele sayılarıyla kendisi seçer ve her birini store_add_items ile depoya bildirir.
# Kayıtta privateState.unitPacks = {paket_no: alınan adet} (initPlayerData).
PAKET_INDIRIMI = ((8, 0.85), (2, 0.9))  # NUM_SECOND_DISCOUNT / SECOND_DISCOUNT, NUM_FIRST_ / FIRST_


def paket_bedeli(paket, adet):
    """(kaynak, toplam) - UnitPacksManager/buyPack: adet × fiyat; 8 ve üstünde %15, 2 ve üstünde %10 indirim."""
    fiyat = paket.get("price") or {}
    tur = "g" if fiyat.get("g") is not None else "c" if fiyat.get("c") is not None else None
    if tur is None:
        return None, 0
    toplam = int(float(fiyat[tur]) * adet)
    for sinir, carpan in PAKET_INDIRIMI:
        if adet >= sinir:
            toplam = int(toplam * carpan + 0.5)
            break
    return tur, toplam


@komut("buy_powerups")
def buy_powerups(save, a):
    """[sira] - Ruh Karıştırıcı güçlendirmesi; bedel SOUL_MIXER_POWERUPS_LEVELS[min(sira, son)].cash_cost nakit.

    İstemci nakdi her tıklamada düşer (PopupSoulMixer/onBtnPowerUp@106, sıra min(seviye, son)); karıştırınca
    her güçlendirme için bir komut gönderir (sendPowerUps@49-76: [0], [1], ...), ardından push_queue_unit gelir.
    Güçlendirme kayda yazılmaz: istemci onu bellekte tutar (attrs.soulMixerItem, SoulMixerItem nesnesi)."""
    seviyeler = globals_().get("SOUL_MIXER_POWERUPS_LEVELS") or []
    sira = a.tam(0)
    if not seviyeler or sira < 0:
        print(" ! guclendirme yok:", sira)
        return
    bedel = int(seviyeler[min(sira, len(seviyeler) - 1)].get("cash_cost", 0) or 0)
    if int(save["playerInfo"].get("cash", 0)) < bedel:  # istemci canAfford'la sorar (onBtnPowerUp@77)
        print(" ! guclendirme icin nakit yetmiyor")
        return
    cash_ekle(save, -bedel)


@komut("buy_unit_pack")
def buy_unit_pack(save, a):
    """[paket_no, adet] - açık kasabanın altınıyla ya da nakitle."""
    no, adet = a.tam(0), a.tam(1)
    paket = next((p for p in get_game_config().get("unit_packs", []) if int(p.get("id", -1)) == no), None)
    if paket is None or adet <= 0:
        print(" ! birlik paketi yok:", no)
        return
    ps = save["privateState"]
    alinanlar = ps.get("unitPacks") if isinstance(ps.get("unitPacks"), dict) else {}
    alinan = int(alinanlar.get(str(no), 0) or 0)
    sinir = int(paket.get("max_purchable", 0) or 0)
    if sinir and alinan + adet > sinir:
        print(" ! birlik paketi siniri:", no)
        return
    h = harita(save, acik_kasaba(save["playerInfo"].get("pid"), save))
    tur, toplam = paket_bedeli(paket, adet)
    eldeki = int(save["playerInfo"].get("cash", 0)) if tur == "c" else int(h.get("coins", 0))
    if tur is None or eldeki < toplam:
        print(" ! birlik paketi icin kaynak yetmiyor")
        return
    kaynak_ekle(save, h, tur, -toplam)
    alinanlar[str(no)] = alinan + adet
    ps["unitPacks"] = alinanlar


# Viral teklifler (1.4.07, SpecialDayOfferManager). Arkadaş yardımı yerine yardımcılar nakitle alınır; hepsi
# toplanınca birim verilir. Kayıtta privateState.viralOffers = {no: {"id", "friends": [...], "rewarded"}}.
# 1.4.07'nin config'inde hepsinin starts_at ve duration'ı 0: düğme görünmez (timeLeft 0), komutlar gelmez.


def _viral_teklif(save, no):
    teklif = (get_game_config().get("viral_offers") or {}).get(str(no))
    if not teklif:
        return None, None
    ps = save["privateState"]
    if not isinstance(ps.get("viralOffers"), dict):
        ps["viralOffers"] = {}
    durum = ps["viralOffers"].setdefault(str(no), {"id": no, "friends": [], "rewarded": 0})
    if not isinstance(durum.get("friends"), list):
        durum["friends"] = []
    return teklif, durum


def _viral_ode(save, fiyatlar, sira):
    """Fiyat listesinin sıradaki elemanı nakitle; yoksa ya da nakit yetmezse False."""
    if not 0 <= sira < len(fiyatlar or []) or int(save["playerInfo"].get("cash", 0)) < int(fiyatlar[sira]):
        print(" ! viral teklif alinamadi")
        return False
    cash_ekle(save, -int(fiyatlar[sira]))
    return True


@komut("buy_viral_offer_friend")
def buy_viral_offer_friend(save, a):
    """[teklif_no] - bir yardımcı: buy_cost[alınmış yardımcı sayısı] nakit."""
    teklif, durum = _viral_teklif(save, a.tam(0))
    if teklif and _viral_ode(save, teklif.get("buy_cost"), len(durum["friends"])):
        durum["friends"].append(-1)


@komut("buy_viral_offer_all")
def buy_viral_offer_all(save, a):
    """[teklif_no] - kalan bütün yardımcılar: buy_all_cost[alınmış yardımcı sayısı] nakit."""
    teklif, durum = _viral_teklif(save, a.tam(0))
    if teklif and _viral_ode(save, teklif.get("buy_all_cost"), len(durum["friends"])):
        durum["friends"] += [-1] * max(0, int(teklif.get("num_workers", 0)) - len(durum["friends"]))


@komut("reward_viral_offer")
def reward_viral_offer(save, a):
    """[teklif_no, x, y, yon, kasaba] - ödül verildi işareti. Birimi istemci depoya koyar ve bunu
    store_add_items ile ayrıca bildirir (Base/storeItem); burada birim eklenmez."""
    teklif, durum = _viral_teklif(save, a.tam(0))
    if teklif and len(durum["friends"]) >= int(teklif.get("num_workers", 0)):
        durum["rewarded"] = 1


# Ada Ocağı (1.4.07, CollectGameManager): altı malzeme toplanır, ilerleme ödül eşiklerini geçince ödül seçilir.
# Kayıtta privateState.collectGame = {no: {"id", "counter", "timestamp"}} ve collectGameGivenPrizes = [ödül_id].
# Boru (5, INVITE_ITEM) sayacı tutmaz: miktarı viral teklif 2'nin yardımcı sayısıdır (initIslandPlayerData).
# 1.4.07'nin config'inde collect_game'in starts_at ve duration'ı 0: ada çıkmaz (active false), komutlar gelmez.
ADA_DAVET_MALZEMESI = 5
ADA_VIRAL_TEKLIFI = 2


def _ada_malzemeleri():
    return get_game_config().get("collect_game_items") or {}


def _ada_kaydi(save, no):
    """Malzemenin config tanımı ve kaydı; kayıt yoksa açılır."""
    tanim = _ada_malzemeleri().get(str(no))
    if not tanim:
        return None, None
    ps = save["privateState"]
    if not isinstance(ps.get("collectGame"), dict):
        ps["collectGame"] = {}
    kayit_ = ps["collectGame"].setdefault(str(no), {"id": int(no), "counter": 0, "timestamp": 0})
    return tanim, kayit_


def _ada_miktari(save, no):
    """İstemcinin girişte gösterdiği miktar (initIslandPlayerData)."""
    tanim = _ada_malzemeleri().get(str(no)) or {}
    gerekli = int(tanim.get("required", 0))
    if int(no) == ADA_DAVET_MALZEMESI:
        durum = ((save["privateState"].get("viralOffers") or {}).get(str(ADA_VIRAL_TEKLIFI)) or {})
        return min(len(durum.get("friends") or []), gerekli)
    return int(((save["privateState"].get("collectGame") or {}).get(str(no)) or {}).get("counter", 0))


def _ada_davet_ekle(save, adet):
    """Borunun miktarı: viral teklif 2'ye yardımcı eklenir (en çok gerekli sayı kadar)."""
    teklif, durum = _viral_teklif(save, ADA_VIRAL_TEKLIFI)
    gerekli = int(_ada_malzemeleri().get(str(ADA_DAVET_MALZEMESI), {}).get("required", 0))
    if teklif:
        durum["friends"] += [-1] * max(0, min(adet, gerekli - len(durum["friends"])))


def ada_paket_bedeli(save):
    """Hepsini al bedeli (CollectGameManager/get packCost)."""
    ada = (get_game_config().get("collect_game") or {}).get("1") or {}
    toplam = ilerleme = kalan = 0
    for no, tanim in _ada_malzemeleri().items():
        gerekli, miktar = int(tanim.get("required", 0)), _ada_miktari(save, no)
        hiz = int(tanim.get("speedup_cost", 0))
        tek = int(tanim.get("cost", 0)) or hiz
        son = int(tanim.get("last_cost", 0)) or hiz
        # istemci gerekli == miktar - 1'e bakar; miktar gerekliyi geçmediğinden son bedel her zaman eklenir
        kalan += (gerekli - miktar - 1) * tek + (0 if gerekli == miktar - 1 else son)
        toplam += gerekli
        ilerleme += miktar
    oran = (toplam - ilerleme) / toplam if toplam else 0
    return math.ceil(kalan - kalan * (int(ada.get("discount_price", 0)) / 100) * oran)


@komut("collect_game_add_item")
def collect_game_add_item(save, a):
    """[malzeme_no, odendi] - bir malzeme. Ödendiyse nakit: tek bedel, sonuncusu son bedel
    (CollectGameItem/get currentCost); ödenmediyse toplama anı yazılır."""
    no, odendi = a.tam(0), a.tam(1)
    tanim, kayit_ = _ada_kaydi(save, no)
    if not tanim:
        print(" ! ada malzemesi yok:", no)
        return
    gerekli, miktar = int(tanim.get("required", 0)), _ada_miktari(save, no)
    if miktar >= gerekli:
        return
    if odendi:
        # currentCost'ta packCost'taki gibi speedup_cost'a düşme yok: çekicin (6) bedeli 0, istemci de 0 düşer
        bedel = int(tanim.get("last_cost", 0) if miktar == gerekli - 1 else tanim.get("cost", 0))
        if int(save["playerInfo"].get("cash", 0)) < bedel:
            print(" ! ada malzemesi icin nakit yetmiyor")
            return
        cash_ekle(save, -bedel)
    else:
        kayit_["timestamp"] = timestamp_now()
    if no == ADA_DAVET_MALZEMESI:
        # istemci ödenen boru için ayrıca buy_viral_offer_friend [2] gönderir; teklifin bedeli olmadığından
        # o komut bir şey yapmaz, yardımcı burada eklenir
        _ada_davet_ekle(save, 1)
    else:
        kayit_["counter"] = miktar + 1


@komut("collect_game_update_timestamp")
def collect_game_update_timestamp(save, a):
    """[malzeme_no] - toplama anı (CollectGameManager/collectItem)."""
    tanim, kayit_ = _ada_kaydi(save, a.tam(0))
    if tanim:
        kayit_["timestamp"] = timestamp_now()


@komut("collect_game_speed_up")
def collect_game_speed_up(save, a):
    """[malzeme_no] - bekleme biter: speedup_cost nakit, toplama anı cooldown kadar geriye."""
    tanim, kayit_ = _ada_kaydi(save, a.tam(0))
    if not tanim:
        return
    bedel = int(tanim.get("speedup_cost", 0))
    if int(save["playerInfo"].get("cash", 0)) < bedel:
        print(" ! ada hizlandirmasi icin nakit yetmiyor")
        return
    cash_ekle(save, -bedel)
    kayit_["timestamp"] = timestamp_now() - int(tanim.get("cooldown", 0) or 0)


@komut("collect_game_buy_all")
def collect_game_buy_all(save, a):
    """[1] - kalan bütün malzemeler: ada_paket_bedeli nakit. Ödüller ayrıca collect_game_reward_given ile."""
    bedel = ada_paket_bedeli(save)
    if int(save["playerInfo"].get("cash", 0)) < bedel:
        print(" ! ada paketi icin nakit yetmiyor")
        return
    cash_ekle(save, -bedel)
    for no, tanim in _ada_malzemeleri().items():
        _, kayit_ = _ada_kaydi(save, no)
        if int(no) == ADA_DAVET_MALZEMESI:
            _ada_davet_ekle(save, int(tanim.get("required", 0)))
        else:
            kayit_["counter"] = max(int(kayit_.get("counter", 0)), int(tanim.get("required", 0)))


@komut("collect_game_reward_given")
def collect_game_reward_given(save, a):
    """[ödül_id] - ödül verildi. Birimi istemci depoya koyar, store_add_items ile bildirir (giveReward)."""
    odul = a.tam(0)
    oduller = ((get_game_config().get("collect_game") or {}).get("1") or {}).get("rewards") or {}
    gecerli = {int(r[0]) for r in (oduller.values() if isinstance(oduller, dict) else oduller) if r}
    ps = save["privateState"]
    if not isinstance(ps.get("collectGameGivenPrizes"), list):
        ps["collectGameGivenPrizes"] = []
    if odul in gecerli and odul not in ps["collectGameGivenPrizes"]:
        ps["collectGameGivenPrizes"].append(odul)


@komut("add_unit_warehouse")
def add_unit_warehouse(save, a):
    """[x, y, kasaba, birim_id]"""
    h = harita(save, a.tam(2))
    birim_id = a.tam(3)
    birim = esya_bul(h, a.tam(0), a.tam(1), birim_id)
    if not birim:  # DNT-20: haritada olmayan birim depoya girmez (tekrarlanan komut çoğaltmasın)
        return
    h["items"].remove(birim)
    h.setdefault("warehousedUnits", []).append(birim_id)


@komut("place_warehoused_item")
def place_warehoused_item(save, a):
    """[birim_id, x, y, yon, kasaba]"""
    h = harita(save, a.tam(4))
    birim_id = a.tam(0)
    depodaki = h.setdefault("warehousedUnits", [])
    if birim_id not in depodaki:  # DNT-20: depoda olmayan birim haritaya konmaz (place_gift'in sayaç denetimi gibi)
        return
    depodaki.remove(birim_id)
    esya_ekle(h, birim_id, a.tam(1), a.tam(2), a.tam(3))


@komut("reset_warehouse")
def reset_warehouse(save, a):
    """[kasaba] - birim deposu kaldırılınca içindekiler depoya gider."""
    h = harita(save, a.tam(0))
    for birim_id in h.get("warehousedUnits", []):
        depo_ekle(save, int(birim_id))
    h["warehousedUnits"] = []


@komut("admin_add_animal")
def admin_add_animal(save, a):
    """[alt_kategori, adet]"""
    alt = a.metin(0)
    hayvanlar = save["privateState"].setdefault("arrayAnimals", {})
    hayvanlar[alt] = int(hayvanlar.get(alt, 0)) + a.tam(1)
    print("Hayvan eklendi:", (get_item_from_subcat_functional(alt) or {}).get("name"))


KAHRAMAN_SUNAGI = 150  # Constants.ID_BUILDING_HEROES_ALTAR


@komut("buy_cash")
def buy_cash(save, a):
    """[birim_id, x, y, yon, kasaba] - cash ile kahraman (cost_unit_cash), PopupHeroes/onBuyItem.

    İstemci bedeli ve xp'yi her durumda uygular. Kasabada sunak varsa kahramanı yanına koyar; yoksa depoya koyar,
    bunu ayrıca store_add_items ile bildirir ve buy_cash'i yine gönderir (koordinatı pencerenin konumu). Bu yüzden
    sunak yoksa haritaya eklenmez: eklenirse kahraman hem depoda hem haritada olur."""
    birim_id = a.tam(0)
    birim = get_item_from_id(birim_id) or {}
    h = harita(save, a.tam(4))
    cash_ekle(save, -int(birim.get("cost_unit_cash", 0) or 0))
    h["xp"] = int(h.get("xp", 0)) + int(birim.get("xp", 0) or 0)
    if any(e[0] == KAHRAMAN_SUNAGI for e in h["items"]):
        esya_ekle(h, birim_id, a.tam(1), a.tam(2), a.tam(3))


ULU_KILISE, YUVARLAK_MASA, MUTTEFIK_PAZARI = 470, 389, (266, 352)  # Constants.ID_BUILDING_WONDER_SOCIAL, _ROUND_TABLE, _MARKET_ALLIES
MASA_KAHRAMANLARI = (533, 534, 535, 550)  # Xena, Arthur, Ranger, Merlin
RESOURCES_MARKET_PER_ALLY = 125  # Config


@komut("increase_population")
def increase_population(save, a):
    """[kasaba] - nüfus sınırı bir adım (POPULATION_INCREASE) artar; en çok POPULATION_INCREASE_QTY kez (PopupRecruitmentPopulation/
    createFotos @122-140). Her artış dört dost ister, harcananlar Ulu Kilise'den düşer; yoksa aynı dört dostla beş kez artıyordu (GOD-16)."""
    h = harita(save, a.tam(0))
    h["increasedPopulation"] = min(int(globals_().get("POPULATION_INCREASE_QTY", 5)), int(h.get("increasedPopulation", 0) or 0) + 1)
    for e in h["items"]:
        if int(e[0]) == ULU_KILISE and len(e) > 7 and isinstance(e[7], dict) and isinstance(e[7].get("si"), list):
            e[7]["si"] = e[7]["si"][4:]  # NUM_PHOTOS
            break


# ---------------------------------------------------------------------------
# Seviye, görevler, eğitim
# ---------------------------------------------------------------------------

@komut("complete_tutorial")
def complete_tutorial(save, a):
    """[adim] - istemci gelen adımı completed_tutorial'a yazar (Base/completarTutorial @105). Her adımda
    (TutorialMain/nextStep @457) ve sonda 15 ile (endTutorial @97) gelir; açılışta 0 değilse eğitim bitmiş sayılır
    (Base/tutorialCheck @36). DNT-46: eski istemcinin "31. adım" kuralı 15 adımlı 1.4.07 eğitimini hiç bitirmiyordu."""
    if a.tam(0) > 0:
        save["playerInfo"]["completed_tutorial"] = a.tam(0)


def _odul_seviyesi(save):
    """Ödülü verilmiş en yüksek seviye (privateState.odul_seviyesi); ilk okumada kayıttaki seviyeyle başlar."""
    ps = save.setdefault("privateState", {})
    if not isinstance(ps.get("odul_seviyesi"), int):
        try:
            ps["odul_seviyesi"] = max(1, min(int(save["maps"][0].get("level", 1)), en_yuksek_seviye()))
        except (TypeError, ValueError, OverflowError):
            ps["odul_seviyesi"] = 1
    return ps["odul_seviyesi"]


def seviye_manasi(seviye):
    """MagicManager/onLevelUp: bu seviyeye çıkana verilen mana. İstemci yalnız ekranda ekler, komut göndermez (GOD-28)."""
    g = globals_()
    return int(g["MANA_REWARD_PER_LEVEL"]) if seviye >= int(g["START_LEVEL_MANA_REWARD"]) else 0


@komut("rt_level_up")
def rt_level_up(save, a):
    """[seviye]"""
    seviye = max(1, min(a.tam(0), en_yuksek_seviye()))
    h = save["maps"][0]
    odulu_verilen = _odul_seviyesi(save)
    h["level"] = seviye
    # SNK-01: istemci yeni seviyenin ödülünü (arLevelList[iLevel - 1]) PopupLevel'de kendisi ekler, komut göndermez.
    # Ödülü verilmiş en yüksek seviye ayrı tutulur (#45 incelemesi): seviyeyi önce başka bir yol yükseltse de
    # ödül verilir; aynı ya da daha düşük seviyeden yeniden çıkılırsa ikinci kez verilmez.
    seviyeler = get_game_config()["levels"]
    for s in range(odulu_verilen + 1, seviye + 1):
        odul = seviyeler[s - 1]
        kaynak_ekle(save, h, odul.get("reward_type"), int(odul.get("reward_amount") or 0))
        kaynak_ekle(save, h, "m", seviye_manasi(s))
    save["privateState"]["odul_seviyesi"] = max(odulu_verilen, seviye)
    # XP en az seviyenin alt eşiği (OYN-14: eskiden bir sonraki seviyenin eşiğiydi, yeniden açılışta +1 seviye)
    tavan = int(get_game_config()["levels"][-1]["exp_required"])
    h["xp"] = max(get_xp_from_level(seviye), min(int(h.get("xp", 0)), tavan))


@komut("rt_publish_score")
def rt_publish_score(save, a):
    """[xp] - aralık dışı değerler (bilinen 2 milyar XP hatası) yok sayılır."""
    xp = a.tam(0, -1)
    if not 0 <= xp <= int(get_game_config()["levels"][-1]["exp_required"]):
        print(f" ! publish_score: mantiksiz XP ({xp}), yok sayildi")
        return
    h = save["maps"][0]
    _odul_seviyesi(save)  # seviye burada yükselirse ödülü sonraki rt_level_up verir
    h["xp"] = xp
    try:
        simdiki = int(h.get("level", 1))
    except (TypeError, ValueError, OverflowError):
        simdiki = 1
    # KYT-05 ile aynı kural: XP seviyeyi yalnızca yükseltir (istemci PlayerStatus/checkForLevelUp)
    h["level"] = min(max(simdiki, get_level_from_xp(xp)), en_yuksek_seviye())


@komut("complete_mission")
def complete_mission(save, a):
    """[gorev_id, cash_ile_atla(1|0)]"""
    if a.tam(1):
        cash_ekle(save, -int(globals_().get("PRICE_COMPLETE_GOAL", 2)))
    listeye_ekle(save["privateState"], "completedMissions", a.tam(0))


@komut("reward_mission")
def reward_mission(save, a):
    """[kasaba, gorev_id] - ödül hedefin 'reward' altını. 1.4.07 hedefleri `goals`'tan okur (GEC-02)."""
    gorev_id = a.tam(1)
    ps = save["privateState"]
    if gorev_id in ps.get("rewardedMissions", []):
        return
    config = get_game_config()
    from oyun import bayram_hedefleri
    if bayram_hedefleri.bayram_kimligi_mi(gorev_id):  # GEC-07: bayram hedefi config'te değil, takvimden türer
        miktar = bayram_hedefleri.odul(gorev_id)
    else:
        gorev = next((g for g in config.get("goals", config["missions"]) if int(g["id"]) == gorev_id), {})
        miktar = int(gorev.get("reward", 0) or 0)
    kaynak_ekle(save, harita(save, a.tam(0)), "g", miktar)
    listeye_ekle(ps, "rewardedMissions", gorev_id)


@komut("reset_completed_missions")
def reset_completed_missions(save, a):
    save["privateState"]["completedMissions"] = []
    save["privateState"]["rewardedMissions"] = []


@komut("set_strategy")
def set_strategy(save, a):
    """[strateji]"""
    save["privateState"]["strategy"] = a.tam(0)


@komut("set_help_map")
def set_help_map(save, a):
    """[yardim_turu] - görülen yardım pencereleri listesi."""
    yardim = save["privateState"].get("helpMap")
    if not isinstance(yardim, list):
        yardim = save["privateState"]["helpMap"] = []
    if a.ham(0) not in yardim:
        yardim.append(a.ham(0))


@komut("set_info_showed")
def set_info_showed(save, a):
    """[indeks, deger]"""
    liste = save["privateState"].get("infoShowed")
    if not isinstance(liste, list):
        liste = save["privateState"]["infoShowed"] = []
    i = a.tam(0)
    if 0 <= i < 1000:
        liste.extend([0] * (i + 1 - len(liste)))
        liste[i] = a.ham(1)


@komut("clear_message")
def clear_message(save, a):
    save["privateState"]["message"] = None


@komut("reset_world_change")
def reset_world_change(save, a):
    save["privateState"]["worldChange"] = 0


@komut("set_fake_neighbors")
def set_fake_neighbors(save, a):
    """[id, id, id] ('0' = boş)"""
    save["privateState"]["fakeNeighbors"] = [x for x in a.liste if str(x) != "0"]


@komut("cross_promotion_finished")
def cross_promotion_finished(save, a):
    """[promosyon_id]"""
    listeye_ekle(save["privateState"], "crossPromotionsFinished", a.ham(0))


# ---------------------------------------------------------------------------
# Bonuslar ve ödüller (miktarları istemci seçer)
# ---------------------------------------------------------------------------

@komut("win_bonus")
def win_bonus(save, a):
    """[altin, kasaba, kahraman_id, gun, cash] - günlük bonus."""
    h = harita(save, a.tam(1))
    kaynak_ekle(save, h, "g", a.tam(0))
    cash_ekle(save, a.tam(4))
    if a.tam(2):
        depo_ekle(save, a.tam(2))
    ps = save["privateState"]
    ps["bonusNextId"] = a.tam(3) + 1
    ps["timestampLastBonus"] = timestamp_now()


def _tur_deger_odulu(save, h, tur, deger):
    if tur == "u":
        depo_ekle(save, int(deger))
    elif tur in ("g", "c", "w", "f", "s", "m"):
        kaynak_ekle(save, h, tur, int(deger))


@komut("weekly_reward")
def weekly_reward(save, a):
    """[tur('u','g','c'...), deger] - pazartesi bonusu.

    İstemci alındığını privateState.timeStampMondayBonus'tan okur (Base/loadPlayerInfoSuccess@1730,
    isSameDay(..., lastServerTimestamp)); başka adla yazılırsa yenileyince aynı gün yeniden sunulur (KMT-07)."""
    _tur_deger_odulu(save, save["maps"][0], a.metin(0), a.tam(1))
    save["privateState"]["timeStampMondayBonus"] = timestamp_now()


@komut("comeback_reward")
def comeback_reward(save, a):
    """[tur, deger, gun] - geri dönüş bonusu."""
    _tur_deger_odulu(save, save["maps"][0], a.metin(0), a.tam(1))
    listeye_ekle(save["privateState"], "comebackBonusCollected", a.tam(2))


HARITA_GOREVI_SAYISI = 30  # Config.NUM_QUESTS


@komut("collect_treasure")
def collect_treasure(save, a):
    """[altın, xp, sıradaki görev, yiyecek, taş, kasaba] - kendi adasındaki hikâye görevi bitti. QuestsInMap$/finalizeQuest
    @356-465: istemci altın ve xp'yi, yiyeceği (yerel1) ve taşı (yerel2) ekler, currentQuestId'yi (id + 1) % NUM_QUESTS
    yapar, timestampLastTreasure = sunucu zamanı (@91-120). Açılışta ikisini map.idCurrentTreasure ve
    map.timestampLastTreasure'dan okur (Base/loadPlayerInfoSuccess @614-641, TownManager$/onEndLoadTown @65-105).
    DNT-50: sunucu görev numarasını, zamanı, yiyeceği ve taşı yazmıyordu; F5'te hikâye ilk göreve dönüyordu."""
    h = harita(save, a.tam(5))
    kaynak_ekle(save, h, "g", a.tam(0))
    h["xp"] = int(h.get("xp", 0)) + max(0, a.tam(1))
    kaynak_ekle(save, h, "f", max(0, a.tam(3)))
    kaynak_ekle(save, h, "s", max(0, a.tam(4)))
    if 0 <= a.tam(2, -1) < HARITA_GOREVI_SAYISI:
        h["idCurrentTreasure"] = a.tam(2)
    # Ödülsüz çağrı MapInitializer$/setCorrectQuest @227-274'ten gelir: yalnızca görev numarasını düzeltir, istemci
    # zamana dokunmaz (#80 incelemesi). finalizeQuest'te altın seviyeye göre en az 250'dir (@123-283).
    if a.tam(0) > 0 or a.tam(1) > 0 or a.tam(3) > 0 or a.tam(4) > 0:
        h["timestampLastTreasure"] = timestamp_now()


@komut("apply_rewards_ranking")
def apply_rewards_ranking(save, a):
    """[seviye, cash, json{esya_id: adet}] - ada sıralama ödülü."""
    ps = save["privateState"]
    if a.tam(0) in ps.get("rankingRewarded", []):
        return
    listeye_ekle(ps, "rankingRewarded", a.tam(0))
    cash_ekle(save, a.tam(1))
    for esya_id, adet in (a.json(2, {}) or {}).items():
        depo_ekle(save, int(esya_id), int(adet))


@komut("buy_offer_pack")
def buy_offer_pack(save, a):
    """[kasaba, paket_id, (secilen_esya)]"""
    paket = next((p for p in get_game_config().get("offer_packs", [])
                  if str(p.get("id")) == a.metin(1)), None)
    if paket is None:
        return
    h = harita(save, a.tam(0))
    cash_ekle(save, -int(paket.get("cost_cash", 0) or 0))
    for alan, tur in (("gold", "g"), ("wood", "w"), ("stone", "s"), ("food", "f"), ("mana", "m")):
        kaynak_ekle(save, h, tur, int(paket.get(alan, 0) or 0))
    h["xp"] = int(h.get("xp", 0)) + int(paket.get("xp", 0) or 0)
    secim = a.tam(2, 0) if len(a) > 2 else 0
    for oge in paket.get("items", []) or []:
        if isinstance(oge, (list, tuple)):  # seçmeli grup: oyuncunun seçtiği
            if secim and secim in [int(x) for x in oge]:
                depo_ekle(save, secim)
        elif int(oge) > 0:
            depo_ekle(save, int(oge))


@komut("buy_super_offer_pack")
def buy_super_offer_pack(save, a):
    """[kasaba, paket_id, "id,id,...", cash] - paketin kaynakları da verilir (PromotionPacks$/buySuperPack@70-200; xp verilmez)."""
    paket = next((p for p in get_game_config().get("offer_packs", []) if str(p.get("id")) == a.metin(1)), {})
    for alan, tur in (("gold", "g"), ("wood", "w"), ("stone", "s"), ("food", "f"), ("mana", "m")):
        kaynak_ekle(save, harita(save, a.tam(0)), tur, int(paket.get(alan, 0) or 0))
    for parca in a.metin(2).split(","):
        if parca.strip().isdigit():
            depo_ekle(save, int(parca))
    cash_ekle(save, -max(0, a.tam(3)))


# İlk alım teklifi (PopupFirstBuy, KYT-02). Teklif penceresi ilk açıldığında firstPurchaseTimestamp konur;
# POPUP_FIRST_PURCHASE_OFFER_TIME saniye içinde bir kez alınır. Alınınca damga 1 olur: istemcinin
# FirstOfferButton/isActive'i bunu süresi geçmiş sayar, düğme bir daha çıkmaz.
ILK_ALIM_ALINDI = 1
SAAT_PAYI = 300  # sn; istemcinin saati sunucununkinden biraz geride olabilir


@komut("set_first_purchase_timestamp")
def set_first_purchase_timestamp(save, a):
    """[] teklif penceresi ilk açılınca; [damga] geliştirici panelinden (AdminPanel/setFP)."""
    ps = save["privateState"]
    if len(a):
        ps["firstPurchaseTimestamp"] = max(0, a.tam(0))
    elif not ps.get("firstPurchaseTimestamp"):
        ps["firstPurchaseTimestamp"] = timestamp_now()


@komut("buy_first_purchase")
def buy_first_purchase(save, a):
    """[] - PopupFirstBuy/onBuy: POPUP_FIRST_PURCHASE_OFFER_COST nakit düşer, ..._REWARD verilir.

    Kaynaklar açık kasabaya, birimler depoya gider (istemci storeItem ile depoya koyar)."""
    ps = save["privateState"]
    g = globals_()
    damga = int(ps.get("firstPurchaseTimestamp", 0) or 0)
    sure = int(g.get("POPUP_FIRST_PURCHASE_OFFER_TIME", 86400))
    bedel = int(g.get("POPUP_FIRST_PURCHASE_OFFER_COST", 0))
    if damga <= ILK_ALIM_ALINDI or timestamp_now() - damga > sure + SAAT_PAYI:
        print(" ! ilk alim teklifi acik degil")
        return
    if int(save["playerInfo"].get("cash", 0)) < bedel:
        print(" ! ilk alim teklifi icin nakit yetmiyor")
        return
    cash_ekle(save, -bedel)
    odul = g.get("POPUP_FIRST_PURCHASE_OFFER_REWARD") or {}
    h = harita(save, acik_kasaba(save["playerInfo"].get("pid"), save))
    for tur in ("g", "c", "w", "f", "s", "m"):
        if odul.get(tur):
            kaynak_ekle(save, h, tur, odul[tur])
    if odul.get("exp"):
        h["xp"] = int(h.get("xp", 0)) + int(odul["exp"])
    for birim in odul.get("units") or []:
        depo_ekle(save, int(birim))
    ps["firstPurchaseTimestamp"] = ILK_ALIM_ALINDI


# ---------------------------------------------------------------------------
# Görevler (quest), hazineler, hayatta kalma, ağır kuşatma
# ---------------------------------------------------------------------------

@komut("end_quest")
def end_quest(save, a):
    """[json] - görev sonucu."""
    _yer(save, True)
    veri = a.json(0, {}) or {}
    h = harita(save, int(veri.get("map", 0)))
    kaynaklar = veri.get("resources", {})
    kaynak_ekle(save, h, "g", int(kaynaklar.get("g", 0)))
    h["xp"] = int(h.get("xp", 0)) + int(kaynaklar.get("x", 0))
    ps = save["privateState"]
    # DNT-44: unlockedQuestIndex görev numarası değil, globals.ISLE_ORDER'da açık son adanın sırasıdır
    # (PopupQuestsManager/<kurucu> @1207-1232: ada kilitli = isLevelLocked || sıra > unlockedQuestIndex; istemci değeri
    # kendisi artırmaz, PlayerStatus/Init kayıttan okur). Quest*/sendResults kazanılan adadan sonra sıradakini açtırmak
    # için set_unlocked_index 1 yollar; koleksiyon görevleri (QuestCollectable1-5) 0 yollar. Önce quest_id + 1
    # (ör. 100000004) yazılıyordu: ilk zaferden sonra seviyesi yeten bütün adalar sırasız açılıyordu.
    # QuestBossDragon2/sendResults anahtarı 'set_unlocked_index:' (iki noktalı) yazar; ikisi de okunur, yoksa o adadan
    # sonraki ada hiç açılmazdı.
    bayrak = veri.get("set_unlocked_index", veri.get("set_unlocked_index:", 0))
    if int(veri.get("win", 0) or 0) == 1 and int(bayrak or 0) == 1:
        sira = [str(g) for g in (globals_().get("ISLE_ORDER") or [])]
        gorev = str(veri.get("quest_id", ""))
        if gorev in sira:
            ps["unlockedQuestIndex"] = max(sira.index(gorev) + 1, int(ps.get("unlockedQuestIndex", 0) or 0))
    # DNT-66: adada kazanılan en yüksek zorluk (1-3 yıldız). İstemci yalnızca kayıttan okur, kendisi yazmaz:
    # PlayerStatus/Init privateState.questsRank'i alır; PopupLoadingQuest/<kurucu> @1674-1755 zorluğu
    # max(1, rank) yapar, rank 1-2 ise rank + 1'i açar (3 yıldız tavan); PopupQuestFinished ilk kez kazanılan zorlukta
    # HONOR_POINT_QUEST_FIRST_TIME verir (rank yok ya da rank < difficulty). Quest*/sendResults 'difficulty'yi yollar.
    gorev = str(veri.get("quest_id", ""))
    if int(veri.get("win", 0) or 0) == 1 and gorev:
        try:
            zorluk = int(veri.get("difficulty", 0) or 0)
        except (TypeError, ValueError):
            zorluk = 0
        if 1 <= zorluk <= 3:
            sirala = ps.get("questsRank")
            if not isinstance(sirala, dict):
                sirala = ps["questsRank"] = {}
            try:
                onceki = int(sirala.get(gorev, 0) or 0)
            except (TypeError, ValueError):
                onceki = 0
            sirala[gorev] = max(onceki, zorluk)
    for esya_id, adet in (veri.get("item_rewards") or {}).items() if isinstance(veri.get("item_rewards"), dict) else []:
        depo_ekle(save, int(esya_id), int(adet))


@komut("set_quest_var")
def set_quest_var(save, a):
    """[kasaba, degisken, json]. Durum o kasabanın o anki hikâye görevine aittir (CustomQuestNew/saveQuestStatus); görev
    numarası yanına yazılır, görev değişince oyun/istemci.py eski_gorev_durumunu_sil boşaltır (DNT-72)."""
    h = harita(save, a.tam(0))
    if h.get("currentQuestVarsGorev") != h.get("idCurrentTreasure", 0):
        h["currentQuestVars"] = {}
        h["currentQuestVarsGorev"] = h.get("idCurrentTreasure", 0)
    h.setdefault("currentQuestVars", {})[a.metin(1)] = a.json(2)


@komut("start_survival")
def start_survival(save, a):
    """Bir can harcanır. PopupSurvival/refreshLifes: 3 can; harcanan can SURVIVAL_HOURS_LIVE_REGENERATE saatte
    yenilenir, sonra survivalVidasExtra."""
    _yer(save, False)
    ps = save["privateState"]
    simdi = timestamp_now()
    sure = int(globals_().get("SURVIVAL_HOURS_LIVE_REGENERATE", 3)) * 3600
    canlar = [t for t in ps.get("survivalVidaTimeStamp", []) if int(t) + sure > simdi]
    if len(canlar) < 3:
        canlar.append(simdi)
    elif int(ps.get("survivalVidasExtra", 0)) > 0:
        ps["survivalVidasExtra"] = int(ps["survivalVidasExtra"]) - 1
    ps["survivalVidaTimeStamp"] = canlar


@komut("end_survival")
def end_survival(save, a):
    """[harita_id, sure, json{esya_id: adet}]"""
    _yer(save, True)
    for esya_id, adet in (a.json(2, {}) or {}).items():
        depo_ekle(save, int(esya_id), int(adet))
    haritalar = save["privateState"].setdefault("survivalMaps", {})
    kayit = haritalar.setdefault(a.metin(0), {"ts": 0, "tp": 0})
    kayit["ts"] = timestamp_now()
    kayit["tp"] = max(int(kayit.get("tp", 0)), a.tam(1))


@komut("add_survival_vida_extra")
def add_survival_vida_extra(save, a):
    """[cash]"""
    cash_ekle(save, -max(0, a.tam(0)))
    ps = save["privateState"]
    ps["survivalVidasExtra"] = int(ps.get("survivalVidasExtra", 0)) + 1


@komut("buy_survival_map")
def buy_survival_map(save, a):
    """[harita_id, cash]"""
    cash_ekle(save, -max(0, a.tam(1)))
    save["privateState"].setdefault("survivalMaps", {})[a.metin(0)] = {"ts": 0, "tp": 0}


@komut("start_heavy_siege")
def start_heavy_siege(save, a):
    save["privateState"]["timeStampHeavySiegeAttack"] = timestamp_now()


@komut("reset_heavy_siege")
def reset_heavy_siege(save, a):
    """[cash_ile(1|0), odul_esya_id|0]"""
    ps = save["privateState"]
    ps["timeStampHeavySiegeAttack"] = 0
    ps["timeStampHeavySiegePeriod"] = timestamp_now()
    if a.tam(0):
        cash_ekle(save, -int(globals_().get("HEAVY_SIEGE_COST_CASH", 20)))
    if a.tam(1) > 0:
        depo_ekle(save, a.tam(1))


@komut("tournament_substract_resources")
def tournament_substract_resources(save, a):
    """[tur('g'|'c'), miktar, turnuva_turu, bayrak]"""
    kaynak_ekle(save, save["maps"][0], a.metin(0), -a.tam(1))


@komut("tournament_refund_resources")
def tournament_refund_resources(save, a):
    """[tur, miktar]"""
    kaynak_ekle(save, save["maps"][0], a.metin(0), a.tam(1))


# ---------------------------------------------------------------------------
# Büyü, mana, iksir, mezarlık
# ---------------------------------------------------------------------------

@komut("buy_mana_new")
def buy_mana_new(save, a):
    """[kasaba, cash_ile(1|0)]"""
    g = globals_()
    if a.tam(1):
        cash_ekle(save, -int(g.get("COST_MANA_CASH", 1)))
    else:
        kaynak_ekle(save, harita(save, a.tam(0)), "g", -int(g.get("COST_MANA_GOLD", 20000)))
    kaynak_ekle(save, None, "m", int(g.get("MANA_PER_PURCHASE", 5)))


@komut("buy_magic")
def buy_magic(save, a):
    """[buyu_id, kasaba, cash_ile(1|0)]"""
    buyu = next((m for m in get_game_config().get("magics", []) if int(m["id"]) == a.tam(0)), None)
    if buyu is None:
        return
    if a.tam(2):
        cash_ekle(save, -int(buyu.get("cash", 0)))
    else:
        kaynak_ekle(save, harita(save, a.tam(1)), "g", -int(buyu.get("gold", 0)))
    buyuler = save["privateState"].get("magics")
    if not isinstance(buyuler, dict):
        buyuler = save["privateState"]["magics"] = {}
    buyuler.setdefault(str(buyu["id"]), 0)
    # SelectedMagic/updateMagicEntry: istemci öğrenilen büyünün manasını bir kez verir (adjustStatByType(manaCost, COST_MANA)) ve
    # bunu ayrı komutla bildirmez; sunucu yazmadığı için yeniden girince mana kayboluyordu (GOD-16)
    kaynak_ekle(save, None, "m", int(buyu.get("mana", 0)))


@komut("use_magic")
def use_magic(save, a):
    """[buyu_id]"""
    buyu = next((m for m in get_game_config().get("magics", []) if int(m["id"]) == a.tam(0)), None)
    if buyu:
        kaynak_ekle(save, None, "m", -int(buyu.get("mana", 0)))


@komut("graveyard_buy_potions")
def graveyard_buy_potions(save, a):
    iksir = globals_()["GRAVEYARD_POTIONS"]
    cash_ekle(save, -int(iksir["price"]["c"]))
    ps = save["privateState"]
    ps["potion"] = int(ps.get("potion", 0)) + int(iksir["amount"])


@komut("buy_graveyard_capacity")
def buy_graveyard_capacity(save, a):
    """[] - PopupBuyGraveyardCapacity/onBuy: GRAVEYARD_CAPACITY bedeli nakitle, kapasite amount kadar artar
    (GRAVEYARD_MAX_CAPACITY'yi geçmez)."""
    g = globals_()
    kapasite = g.get("GRAVEYARD_CAPACITY") or {}
    bedel = int((kapasite.get("price") or {}).get("c", 0) or 0)
    if int(save["playerInfo"].get("cash", 0)) < bedel:
        print(" ! mezarlik kapasitesi icin nakit yetmiyor")
        return
    cash_ekle(save, -bedel)
    ps = save["privateState"]
    simdi = int(ps.get("graveyardCapacity", 0) or 0)
    ps["graveyardCapacity"] = min(int(g.get("GRAVEYARD_MAX_CAPACITY", simdi + int(kapasite.get("amount", 0)))),
                                  simdi + int(kapasite.get("amount", 0) or 0))


@komut("reset_potions_received")
def reset_potions_received(save, a):
    """[] - PopupGraveyard/onFrameConstructed: arkadaştan gelen iksirlerin bildirimi gösterildi."""
    save["privateState"]["potionsReceived"] = 0


# Constants (1.4.07): ID_UNIT_RANGER 535, XENA 533, ARTHUR 534, MERLIN 550, VALKIRIA 554, WALLACE 555, THOR 556,
# HIGHELF 557; IsoFightingElement/checkPutToGraveyard@181-295 bunları kahraman mezarlığına (deadHeroes) ayırır.
KAHRAMANLAR = frozenset((533, 534, 535, 550, 554, 555, 556, 557))
SELL_REASON_KILL = "KILL"  # Constants.SELL_REASON_KILL
RESURRECT_MULTIPLIER = 500  # Config.RESURRECT_MULTIPLIER; PopupResurrectHeroes/onBuyItem@90-101


def mezarliga_ekle(save, birim_id, adet=1, listeye=None):
    """Mezarlık iki alandır (Base/processAttacks@1728-2010, Base/loadGraveyardState@51-155):
    privateState.deadHeroes = {"birim_id": adet} (yüklemede kahramanlar Main.deadHeroes'a, diğerleri Main.deadUnits'e
    bölünür) ve privateState.resurrectableUnits = [birim_id, ...] (mezarlık penceresinin listesi; PopupGraveyard/
    refreshItems Base.resurrectableUnits'i gösterir). Önce ikincisi hiç yazılmıyordu: yeniden yüklemede mezarlık boştu.
    Kahramanlar listeye girmez (checkPutToGraveyard false döner, addUnitToResurrectableUnits çağrılmaz, kill@870-894).
    Liste GRAVEYARD_MAX_CAPACITY ile sınırlı: pencere fazlasını göstermez (PopupGraveyard/init@86-93)."""
    adet = max(0, int(adet))
    if adet == 0:
        return
    ps = save["privateState"]
    mezarlik = ps.get("deadHeroes")
    if not isinstance(mezarlik, dict):
        mezarlik = ps["deadHeroes"] = {}
    mezarlik[str(birim_id)] = int(mezarlik.get(str(birim_id), 0) or 0) + adet
    if listeye is None:
        listeye = int(birim_id) not in KAHRAMANLAR
    if listeye:
        liste = ps.get("resurrectableUnits")
        if not isinstance(liste, list):
            liste = ps["resurrectableUnits"] = []
        sinir = int(globals_().get("GRAVEYARD_MAX_CAPACITY", 10000) or 10000)
        liste.extend([int(birim_id)] * max(0, min(adet, sinir - len(liste))))


@komut("put_graveyard")
def put_graveyard(save, a):
    """[birim_id] - ölen anka yumurtası (PhoenixEggDelegate/onPhoenixEggDie@132-145: addToDeadUnits ve bu komut;
    addUnitToResurrectableUnits'in tek çağıranı IsoFightingElement/kill olduğundan listeye girmez)."""
    mezarliga_ekle(save, a.tam(0), listeye=False)


@komut("resurrect_hero")
def resurrect_hero(save, a):
    """[birim_id, x, y, kasaba, (iksir_ile '1')]. İki pencereden gelir:
    - PopupGraveyard/onBuyItem@149-395: 5 argüman, son '1'; istemci iPotions'tan birimin config 'potion'unu düşer
      (önce sunucu her zaman 1 düşüyordu) ve resurrectUnit@123-138 listeden ilk eşleşeni çıkarır.
    - PopupResurrectHeroes/onBuyItem@90-302: 4 argüman; bedel cost_unit_cash × RESURRECT_MULTIPLIER altın (canAfford,
      adjustStatByType; önce sunucu hiç düşmüyordu). Yetmezse komut uygulanmaz (KAR-18)."""
    birim_id = a.tam(0)
    ps = save["privateState"]
    birim = get_item_from_id(birim_id) or {}
    h = harita(save, a.tam(3))  # altın kasaba başınadır; kahraman da bu kasabaya konur (#51 incelemesi)
    if a.metin(4) == "1":
        bakiyeden_dus(ps, "potion", max(0, int(birim.get("potion", 1) or 0)))
        liste = ps.get("resurrectableUnits")
        if isinstance(liste, list) and birim_id in liste:
            liste.remove(birim_id)
    else:
        kaynak_ekle(save, h, "g", -int(birim.get("cost_unit_cash", 0) or 0) * RESURRECT_MULTIPLIER)
    mezarlik = ps.get("deadHeroes")
    if isinstance(mezarlik, dict) and str(birim_id) in mezarlik:
        mezarlik[str(birim_id)] = int(mezarlik[str(birim_id)]) - 1
        if mezarlik[str(birim_id)] <= 0:
            del mezarlik[str(birim_id)]
    esya_ekle(h, birim_id, a.tam(1), a.tam(2))


# ---------------------------------------------------------------------------
# Ejderha / canavar yuvası, binici, tapınak
# ---------------------------------------------------------------------------

def _yuva_etkinlestir(save, a, aktif_alan, sayac_alan, yuva):
    """PopupInactiveNest/goBuy: bedel globals.ACTIVATE_<DRAGON|MONSTER>_NEST_<CASH|GOLD>'dan (istemci ekranda düşer,
    komut yalnızca ödeme türünü taşır)."""
    g = globals_()
    if a.metin(0) == "c":
        cash_ekle(save, -int(g.get(f"ACTIVATE_{yuva}_NEST_CASH", NEST_PRICE_CASH)))
    elif a.metin(0) == "g":
        kaynak_ekle(save, save["maps"][0], "g", -int(g.get(f"ACTIVATE_{yuva}_NEST_GOLD", NEST_PRICE_GOLD)))
    save["privateState"][aktif_alan] = 1
    save["privateState"][sayac_alan] = -1


@komut("activate_dragon")
def activate_dragon(save, a):
    """['c'|'g']"""
    _yuva_etkinlestir(save, a, "dragonNestActive", "timeStampTakeCare", "DRAGON")


@komut("activate_monster")
def activate_monster(save, a):
    """['c'|'g']"""
    _yuva_etkinlestir(save, a, "monsterNestActive", "timeStampTakeCareMonster", "MONSTER")


@komut("desactivate_dragon")
def desactivate_dragon(save, a):
    ps = save["privateState"]
    ps.update(dragonNestActive=0, stepNumber=0, dragonNumber=0, timeStampTakeCare=-1)


@komut("desactivate_monster")
def desactivate_monster(save, a):
    ps = save["privateState"]
    ps.update(monsterNestActive=0, stepMonsterNumber=0, monsterNumber=0, timeStampTakeCareMonster=-1)


@komut("next_step")
def next_step(save, a):
    """[cash] - ejderha bakım adımı (cash ile hızlandırıldıysa bedeli)."""
    cash_ekle(save, -max(0, a.tam(0)))
    ps = save["privateState"]
    ps["stepNumber"] = int(ps.get("stepNumber", 0)) + 1
    ps["timeStampTakeCare"] = timestamp_now()


@komut("next_monster_step")
def next_monster_step(save, a):
    """[cash]"""
    cash_ekle(save, -max(0, a.tam(0)))
    ps = save["privateState"]
    ps["stepMonsterNumber"] = int(ps.get("stepMonsterNumber", 0)) + 1
    ps["timeStampTakeCareMonster"] = timestamp_now()


@komut("next_dragon")
def next_dragon(save, a):
    ps = save["privateState"]
    ps.update(stepNumber=0, dragonNumber=int(ps.get("dragonNumber", 0)) + 1, timeStampTakeCare=-1)


@komut("next_monster")
def next_monster(save, a):
    ps = save["privateState"]
    ps.update(stepMonsterNumber=0, monsterNumber=int(ps.get("monsterNumber", 0)) + 1,
              timeStampTakeCareMonster=-1)


@komut("buy_step_cash")
def buy_step_cash(save, a):
    """[cash]"""
    cash_ekle(save, -max(0, a.tam(0)))
    save["privateState"]["timeStampTakeCare"] = -1


@komut("buy_monster_step_cash")
def buy_monster_step_cash(save, a):
    """[cash]"""
    cash_ekle(save, -max(0, a.tam(0)))
    save["privateState"]["timeStampTakeCareMonster"] = -1


@komut("finish_dragon_help")
def finish_dragon_help(save, a):
    save["privateState"]["dragonSocialHelp"] = []


@komut("rider_buy_step_cash")
def rider_buy_step_cash(save, a):
    """[cash]"""
    cash_ekle(save, -max(0, a.tam(0)))
    save["privateState"]["riderTimeStamp"] = -1


@komut("rider_next_step")
def rider_next_step(save, a):
    ps = save["privateState"]
    ps["riderStepNumber"] = int(ps.get("riderStepNumber", 0)) + 1
    ps["riderTimeStamp"] = timestamp_now()


@komut("rider_select")
def rider_select(save, a):
    """[binici_no] - 0 sıfırlar. İstemci her seçimde adımı ve zamanı 0 yapar (PopupDragonRiders/onRiderFieldClick
    @38-61, PopupDragonRiderTraining/onTrainClick @115-139). DNT-47: yeni binicide eski adım kalıyordu."""
    ps = save["privateState"]
    ps.update(riderNumber=a.tam(0) if a.tam(0) in (1, 2, 3) else 0, riderStepNumber=0, riderTimeStamp=0)


@komut("next_temple_step")
def next_temple_step(save, a):
    """[json adim_verisi, adim] - kaynak isteyen adımlarda kaynak düşülür."""
    veri = a.json(0, {}) or {}
    for tur, miktar in veri.items() if isinstance(veri, dict) else []:
        if tur in ("g", "w", "f", "s", "c", "m"):
            kaynak_ekle(save, save["maps"][0], tur, -int(miktar))
    ps = save["privateState"]
    ps.setdefault("templeStep", []).append(a.tam(1))
    ps["timeStampTemple"] = timestamp_now()


@komut("buy_temple_step_cash")
def buy_temple_step_cash(save, a):
    """[cash]"""
    cash_ekle(save, -max(0, a.tam(0)))
    save["privateState"]["timeStampTemple"] = 0


@komut("reset_temple")
def reset_temple(save, a):
    save["privateState"].update(timeStampTemple=0, templeStep=[])


# ---------------------------------------------------------------------------
# Dart oyunu
# ---------------------------------------------------------------------------

@komut("darts_reset")
def darts_reset(save, a):
    """[tohum]"""
    simdi = timestamp_now()
    save["privateState"].update(timeStampDartsReset=simdi, timeStampDartsNewFree=simdi,
                                dartsBalloonsShot=[], dartsRandomSeed=a.tam(0),
                                dartsHasFree=True, dartsGotExtra=False)


@komut("darts_new_free")
def darts_new_free(save, a):
    save["privateState"].update(timeStampDartsNewFree=timestamp_now(), dartsHasFree=True)


@komut("darts_shoot_balloon")
def darts_shoot_balloon(save, a):
    """[balon, ucretli(1|0), ekstra(1|0)] - ödüller store_add_items ile gelir."""
    ps = save["privateState"]
    ps.setdefault("dartsBalloonsShot", []).append(a.tam(0))
    ps["dartsHasFree"] = False
    if a.tam(1):
        cash_ekle(save, -int(globals_().get("DART_COST_CASH", 20)))
    if a.tam(2):
        ps["dartsGotExtra"] = True


# ---------------------------------------------------------------------------
# Zaman Makinesi (bina 1463, PopupSelectTime)
# ---------------------------------------------------------------------------

def _zaman_paketi(no):
    """globals.TIME_MACHINE[no] = {hours, price} (PopupSelectTime/bindData: düğmenin packetID'si sıradır)."""
    paketler = globals_().get("TIME_MACHINE") or []
    return paketler[no] if 0 <= no < len(paketler) else None


def _paket_sayaci(save, no):
    """privateState.countTimePacket[no]: elde kalan paket (PlayerStatus/Init@484 okur; eksik sıra 0 sayılır)."""
    ps = save["privateState"]
    if not isinstance(ps.get("countTimePacket"), list):
        ps["countTimePacket"] = []
    sayac = ps["countTimePacket"]
    while len(sayac) <= no:
        sayac.append(0)
    return sayac


@komut("buy_time_packet")
def buy_time_packet(save, a):
    """[paket] - PopupSelectTime/onBuy: canAfford(price) ise price nakit düşer, countTimePacket[paket] + 1."""
    no = a.tam(0, -1)
    paket = _zaman_paketi(no)
    if paket is None:
        print(" ! zaman paketi yok:", no)
        return
    bedel = int(paket.get("price", 0))
    if int(save["playerInfo"].get("cash", 0)) < bedel:
        print(" ! zaman paketi icin nakit yetmiyor")
        return
    cash_ekle(save, -bedel)
    sayac = _paket_sayaci(save, no)
    sayac[no] = int(sayac[no] or 0) + 1


# Zamanı ileri alınan alanlar. İstemci time_ff'te kendisi hiçbir zamanı kaydırmaz; komutu gönderip haritayı
# sunucudan yeniden yükler (PopupSelectTime/onUse@272 reloadMap). Hangi zamanların ilerleyeceğini oyunun kendi
# metni söyler (0-language_en: "Advances the time of all you buildings, missions and PVP"; yardım: kaynaklar,
# PvP, bölümler, görevler, günlük bonus, Ejderha Yuvası, Binici Akademisi). Kalkan ve ilk alım teklifi ilerlemez.
# Saldırı kayıtlarının (attacksSent) zamanı kaydırılmaz: savaş geçmişinde tarih olarak gösterilir (gunluk.py);
# PvP hakkı tsAttacksReset ile hızlanır (#38 incelemesi).
ZAMAN_ALANLARI_OYUNCU = (
    "timestampLastBonus", "timeStampTakeCare", "timeStampTakeCareMonster", "riderTimeStamp",
    "timeStampHeavySiegePeriod", "timeStampHeavySiegeAttack", "timeStampDartsReset", "timeStampDartsNewFree",
    "kompuLastTimeStamp",
)
ZAMAN_ALANLARI_HARITA = ("timestampLastTreasure", "timestampLastTrade")
GERCEK_ZAMAN = 1_000_000_000  # bundan küçük değer zaman değil işarettir (0, -1, 1): kaydırılmaz


def zamani_ilerlet(save, saniye):
    """Kayıttaki bütün zaman damgalarını `saniye` geri çeker: oyuncu için o kadar zaman geçmiş olur."""
    def kaydir(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < GERCEK_ZAMAN:
            return v
        return type(v)(v - saniye)

    ps = save["privateState"]
    for k in ZAMAN_ALANLARI_OYUNCU:
        if k in ps:
            ps[k] = kaydir(ps[k])
    for kuyruk in (ps.get("barracksQueues") or {}).values():
        if isinstance(kuyruk, dict) and "ts" in kuyruk:
            kuyruk["ts"] = kaydir(kuyruk["ts"])
    for oyun in (ps.get("collectGame") or {}).values():
        if isinstance(oyun, dict) and "timestamp" in oyun:
            oyun["timestamp"] = kaydir(oyun["timestamp"])
    # Saldırı hakkı (pvp.saldiri_hakki_var, istemci Base/processAttacks): tsAttacksReset'e kadarki saldırılar
    # sayılmaz. `saniye` geçmiş olsaydı 6 saatlik pencereden çıkacak saldırılar artık sayılmaz.
    simdi = timestamp_now()
    sifirlama = min(simdi, simdi - pvp.SALDIRI_PERIYODU + saniye)
    try:
        eski = int(ps.get("tsAttacksReset") or 0)
    except (TypeError, ValueError):
        eski = 0
    ps["tsAttacksReset"] = max(eski, sifirlama)
    for h in save.get("maps") or []:
        for k in ZAMAN_ALANLARI_HARITA:
            if k in h:
                h[k] = kaydir(h[k])
        if isinstance(h.get("lastQuestTimes"), list):
            h["lastQuestTimes"] = [kaydir(t) for t in h["lastQuestTimes"]]
        for esya in h.get("items") or []:
            if isinstance(esya, list) and len(esya) > 4:
                esya[4] = kaydir(esya[4])


@komut("time_ff")
def time_ff(save, a):
    """[paket] - PopupSelectTime/onUse: elde paket varsa (amountInStock > 0) bir azalır, zaman hours * 3600 sn
    ilerler."""
    no = a.tam(0, -1)
    paket = _zaman_paketi(no)
    if paket is None:
        print(" ! zaman paketi yok:", no)
        return
    sayac = _paket_sayaci(save, no)
    if int(sayac[no] or 0) <= 0:
        print(" ! zaman paketi elde yok:", no)
        return
    sayac[no] = int(sayac[no]) - 1
    zamani_ilerlet(save, int(round(float(paket.get("hours", 0)) * 3600)))


# ---------------------------------------------------------------------------
# Koleksiyonlar
# ---------------------------------------------------------------------------

@komut("unit_collections_completed")
def unit_collections_completed(save, a):
    """[kategori_id] - istemci +1 cash verir."""
    ps = save["privateState"]
    if a.metin(0) in [str(x) for x in ps.get("unitCollectionsCompleted", [])]:
        return
    ps.setdefault("unitCollectionsCompleted", []).append(a.metin(0))
    cash_ekle(save, 1)


def _koleksiyon(save, c):
    """privateState.collections[c] = [tamamlandı, p1..p5]; liste c'ye kadar uzar, bozuk kayıt düzelir."""
    koleksiyonlar = save["privateState"].get("collections")
    if not isinstance(koleksiyonlar, list):
        koleksiyonlar = save["privateState"]["collections"] = []
    while len(koleksiyonlar) <= c:
        koleksiyonlar.append([0, 0, 0, 0, 0, 0])
    if not isinstance(koleksiyonlar[c], list) or len(koleksiyonlar[c]) < 6:
        koleksiyonlar[c] = [0, 0, 0, 0, 0, 0]
    return koleksiyonlar[c]


@komut("add_collectable")
def add_collectable(save, a):
    """[koleksiyon, parca(1-5)] - privateState.collections[c] = [tamam, p1..p5]."""
    c, parca = a.tam(0), a.tam(1)
    if not (0 <= c < 1000 and 1 <= parca <= 5):
        return
    _koleksiyon(save, c)[parca] += 1


# Koleksiyon ödülleri: CollectableManager.arCollections[c][0] (1.4.07 istemcisi, sınıf kurucusu; c = 1..23,
# arCollections[0] adlar listesidir). Değerler Constants.ID_* sabitleridir (ID_DECO_PYRAMID = 176 ...).
KOLEKSIYON_ODULU = {
    1: 176, 2: 177, 3: 178, 4: 179, 5: 180, 6: 551, 7: 546, 8: 544, 9: 552, 10: 553, 11: 206, 12: 207,
    13: 208, 14: 209, 15: 124, 16: 561, 17: 562, 18: 563, 19: 564, 20: 565, 21: 875, 22: 853, 23: 1410,
}


TEKIL_KOLEKSIYONLAR = (21, 22)  # CollectableManager.arUniqueCollections (sınıf kurucusu @1973-1982)
SUS_ALT_KATEGORISI = 411  # Constants.SUBCATFUNC_BUILDING_DECO


def _takas_olur(save, c, odul):
    """Parçalarla takas (popupCollections/onExchange) istemcide yalnızca şu iki denetim geçerse gider; sunucu aynısını
    uygular, tekrarlanan ya da bozuk komut ödülü ikinci kez vermesin (DNT-20'nin koleksiyon karşılığı):
    - CollectableManager$/checkCollectionComplete: beş parçanın her biri > 0; tekil koleksiyonun ödülü depodaysa olmaz.
    - CollectableManager$/checkCanComplete: tekil koleksiyonda yalnızca depoya bakar; öteki ödül süsse olur, birim ya da
      binaysa depoda, birimse kasabada ya da bir binanın içinde tek bir tanesi bile varsa olmaz (AVISO_UNIDAD_UNICA)."""
    parcalar = _koleksiyon(save, c)
    if any(int(p or 0) <= 0 for p in parcalar[1:6]):
        return False
    gifts = save["privateState"].get("gifts")
    depoda = gifts[odul] if isinstance(gifts, list) and len(gifts) > odul else 0
    if c in TEKIL_KOLEKSIYONLAR:  # checkCanComplete @59-106: yalnızca depoya bakıp döner; kasabadaki ejderha engel değil
        return depoda < 1
    esya = get_item_from_id(odul) or {}
    if int(esya.get("subcat_functional") or 0) == SUS_ALT_KATEGORISI:
        return True
    if esya.get("type") not in ("u", "b"):
        return False
    if depoda >= 1:
        return False
    if esya.get("type") != "u":
        # Süs olmayan bina (yalnızca 1410 Bahamut Kalbi): istemci kasabada arPlayerIsoFightingElements'e bakar; binanın
        # orada olup olmadığı doğrulanmadı. Sunucu istemciden katı olursa ekranda verilen ödül kayda yazılmaz; yalnızca
        # depo denetlenir.
        return True
    # IsoEngine/countPlayerElementsById: kasabadaki birimler ve kapasiteli binaların içindekiler (vUnitsContained).
    h = harita(save, acik_kasaba(save["playerInfo"].get("pid"), save))
    return not any(e[0] == odul or (len(e) > 6 and isinstance(e[6], list) and odul in e[6]) for e in h["items"])


@komut("finish_collection")
def finish_collection(save, a):
    """[koleksiyon, (cash_ile=1, cash)] - parçalarla (popupCollections/onExchange) ya da cash ile (onBuy).

    İki yol da CollectableManager$/getReward'ı çağırır: ödül Base.storeItem(ref, false, false) ile depoya
    konur (üçüncü argüman false: komut gönderilmez, KMT-05), arCollected[c][0] = true olur (yüklemede
    collections[c][0] == 1'den kurulur, Base/processAttacks) ve sıfırdan büyük her parça bir azalır."""
    c = a.tam(0)
    odul = KOLEKSIYON_ODULU.get(c)
    if odul is None:
        return
    if a.tam(1) == 1:  # popupCollections/onBuy: yalnızca nakit yeterliliği (canAfford) denetlenir
        cash_ekle(save, -max(0, a.tam(2)))
    elif not _takas_olur(save, c, odul):
        print(f" ! finish_collection {c}: istemcinin takas kosulu saglanmiyor, uygulanmadi")
        return
    parcalar = _koleksiyon(save, c)
    parcalar[0] = 1
    for i in range(1, 6):
        parcalar[i] = max(0, parcalar[i] - 1)
    depo_ekle(save, odul)
    listeye_ekle(save["privateState"], "collectionsCompleted", c)


# ---------------------------------------------------------------------------
# Komşular ve sosyal binalar
# ---------------------------------------------------------------------------

def _komsuya_yardim_kaydet(save, komsu_id):
    """Aynı komşuya 24 saatte bir yardım: privateState.neighborAssists["u"+pid]."""
    yardimlar = save["privateState"].get("neighborAssists")
    if not isinstance(yardimlar, dict):
        yardimlar = save["privateState"]["neighborAssists"] = {}
    yardimlar["u" + str(komsu_id)] = timestamp_now()


@komut("assist_neighbor")
def assist_neighbor(save, a):
    """[komsu_id, yardim_turu, kasaba]"""
    g = globals_()
    h = harita(save, a.tam(2))
    kaynak_ekle(save, h, "g", int(g.get("ASSIST_REWARD_GOLD", 10)))
    h["xp"] = int(h.get("xp", 0)) + int(g.get("ASSIST_REWARD_XP", 3))
    _komsuya_yardim_kaydet(save, a.metin(0))


@komut("assist_neighbor_new")
def assist_neighbor_new(save, a):
    """[komsu_id, 0, json [[x, y, id], ...]] - tıklanan her bina için ödül."""
    g = globals_()
    tiklananlar = [t for t in (a.json(2, []) or []) if isinstance(t, list) and len(t) >= 3][:5]
    h = save["maps"][0]
    kaynak_ekle(save, h, "g", int(g.get("ASSIST_REWARD_GOLD", 10)) * len(tiklananlar))
    h["xp"] = int(h.get("xp", 0)) + int(g.get("ASSIST_REWARD_XP", 3)) * len(tiklananlar)
    _komsuya_yardim_kaydet(save, a.metin(0))
    komsu_id = a.metin(0)
    komsu = neighbor_session(komsu_id)
    if komsu is None or komsu is save or not tiklananlar:
        return
    alinan = komsu["maps"][0].get("receivedAssists")
    if not isinstance(alinan, dict):
        alinan = komsu["maps"][0]["receivedAssists"] = {}
    alinan.setdefault("u" + str(save["playerInfo"]["pid"]), []).extend(tiklananlar)
    if komsu_id in all_saves_userid():
        save_session(komsu_id)


@komut("assist_receive")
def assist_receive(save, a):
    """[kasaba, bina_id] - yardım arabası: binanın üretiminin 1/4'ü + 10 XP."""
    h = harita(save, a.tam(0))
    bina = get_item_from_id(a.tam(1)) or {}
    tur = bina.get("collect_type")
    if tur in ("g", "w", "f", "s"):
        kaynak_ekle(save, h, tur, int(bina.get("collect", 0) or 0) // 4)
    h["xp"] = int(h.get("xp", 0)) + 10


@komut("clean_received_assists")
def clean_received_assists(save, a):
    """[arkadas_id, kasaba]"""
    alinan = harita(save, a.tam(1)).get("receivedAssists")
    if isinstance(alinan, dict):
        alinan.pop("u" + a.metin(0), None)
        alinan.pop(a.metin(0), None)


@komut("buy_si_help")
def buy_si_help(save, a):
    """[x, y, kasaba, id, (bedava=1)] - sosyal binaya bir işçi."""
    esya_id = a.tam(3)
    esya = esya_bul(harita(save, a.tam(2)), a.tam(0), a.tam(1), esya_id)
    if not a.tam(4):
        bilgi = next((s for s in get_game_config().get("social_items", [])
                      if int(s["id"]) == esya_id), {})
        cash_ekle(save, -int(bilgi.get("worker_cost", 0) or 0))
    if esya:
        ozellik = ozellikler(esya)
        if not isinstance(ozellik.get("si"), list):
            ozellik["si"] = []
        ozellik["si"].append(0)


@komut("finish_si")
def finish_si(save, a):
    """[x, y, kasaba, id, (altın, tecrübe, birim)] - sosyal bina açılır (Zirve binası yeniden kurulur).

    İki yapının ödülünü istemci yalnız ekranda ekliyordu, kayda yazılmıyordu (GOD-16): müttefik pazarı dost başına 125 kaynak
    (IsoElement/collect @252-328: 125 * (si.length + 1)), yuvarlak masa dört dostta 1000 altın, altıda ayrıca 100 tecrübe, sekizde
    ayrıca bir kahraman (PopupSocialFeeds/onOpenBuilding)."""
    h = harita(save, a.tam(2))
    esya = esya_bul(h, a.tam(0), a.tam(1), a.tam(3))
    if esya:
        ozellik = ozellikler(esya)
        n = len(ozellik["si"]) if isinstance(ozellik.get("si"), list) else 0
        gun_gecti = timestamp_now() - int(esya[4] or 0) >= 86400  # ikisinin de config activation'ı; istemci o zaman açar
        if a.tam(3) in MUTTEFIK_PAZARI and gun_gecti and h.get("resourceAlliesMarket") in KAYNAK_ALANI:
            kaynak_ekle(save, h, h["resourceAlliesMarket"], RESOURCES_MARKET_PER_ALLY * (n + 1))
        elif a.tam(3) == YUVARLAK_MASA and gun_gecti and n >= 4:
            kaynak_ekle(save, h, "g", 1000)
            if n >= 6:
                h["xp"] = int(h.get("xp", 0)) + 100
            if n >= 8 and a.tam(6) in MASA_KAHRAMANLARI:
                depo_ekle(save, a.tam(6))
        if a.tam(3) == YUVARLAK_MASA:
            ozellik["si"], ozellik["sif"] = [], {}
        elif a.tam(3) in (234, 361):
            ozellik["si"] = []
        else:
            ozellik.pop("si", None)


@komut("finish_si_recruitment")
def finish_si_recruitment(save, a):
    """[x, y, kasaba, bina(387), odul] - Asker Toplama ödülü (PopupRecruitment/onOpenBuilding).

    Ödül game_config recruitment_prices[id]'dir. İstemci her birimi storeItem(ref, false, false, false) ile
    komutsuz depoya koyar (@213; KMT-05 ile aynı yol), attrs.si'yi si.slice(0, min(len, 4) - num_recruitments)
    yapar (@250-318), ödül id'sini playerRecruitmentPrices'a ekler (@340; yüklemede privateState
    .recruitmentPrices'tan okunur). Bedel yoktur. Alınmış ödül istemcide bir daha sunulmaz (kurucu@361)."""
    ps = save["privateState"]
    odul_id = a.tam(4)
    odul = next((r for r in get_game_config().get("recruitment_prices") or []
                 if int(r.get("id", -1)) == odul_id), None)
    alinanlar = ps.get("recruitmentPrices")
    if odul is None or (isinstance(alinanlar, list) and odul_id in alinanlar):
        print(" ! asker toplama odulu yok ya da alinmis:", odul_id)
        return
    esya = esya_bul(harita(save, a.tam(2)), a.tam(0), a.tam(1), a.tam(3))
    ozellik = ozellikler(esya) if esya else {}
    si = ozellik.get("si") if isinstance(ozellik.get("si"), list) else []
    gerekli = int(odul.get("num_recruitments", 0))
    if esya is None or len(si) < gerekli:  # istemci düğmeyi si.length >= num_recruitments ise açar (createFotos)
        print(" ! asker toplama: bina yok ya da yardim yetmiyor")
        return
    for parca in str(odul.get("units", "")).split(","):
        if parca.strip().isdigit():
            depo_ekle(save, int(parca))
    ozellik["si"] = si[:min(len(si), 4) - gerekli]
    listeye_ekle(ps, "recruitmentPrices", odul_id)


# ---------------------------------------------------------------------------
# Saldırı/casusluk paketleri, depo kapasitesi, PvP bölgesi, mobil depo
# ---------------------------------------------------------------------------

@komut("buy_attacks_pack")
def buy_attacks_pack(save, a):
    cash_ekle(save, -30)
    save["privateState"]["attacksPack"] = 50


@komut("buy_spyings_pack")
def buy_spyings_pack(save, a):
    cash_ekle(save, -15)
    save["privateState"]["spyingsPack"] = 50


@komut("buy_warehouse_capacity_single")
def buy_warehouse_capacity_single(save, a):
    """[kasaba]"""
    cash_ekle(save, -int(globals_().get("WAREHOUSE_CAPACITY_INCREASE_PRICE_SINGLE", 2)))
    h = harita(save, a.tam(0))
    h["warehouseAditionalCapacitySingle"] = int(h.get("warehouseAditionalCapacitySingle", 0) or 0) + 1


@komut("buy_pvp_territory")
def buy_pvp_territory(save, a):
    """[konum]"""
    cash_ekle(save, -int(globals_().get("PVP_BUY_TERRITORY_CASH", 5)))
    h = save["maps"][0]
    if not isinstance(h.get("universAttackWin"), list):
        h["universAttackWin"] = []
    h["universAttackWin"].append(a.ham(0))


def _mobil_depodan_cikar(save, esya_id):
    """Mobil kutudan bir eşya düşer; kutuda yoksa False (tekrarlanan komut eşyayı ya da iadeyi çoğaltmasın, DNT-45;
    depo_cikar ve DNT-20 gibi)."""
    kutu = save["privateState"].get("iphoneBox")
    if isinstance(kutu, list):
        for i, oge in enumerate(kutu):
            if (oge[0] if isinstance(oge, list) else oge) == esya_id:
                del kutu[i]
                return True
    return False


@komut("place_iphone")
def place_iphone(save, a):
    """[id, x, y, yon, kasaba] - mobil depodan haritaya."""
    h = harita(save, a.tam(4))
    if _mobil_depodan_cikar(save, a.tam(0)):
        esya_ekle(h, a.tam(0), a.tam(1), a.tam(2), a.tam(3))


@komut("sell_iphone_item")
def sell_iphone_item(save, a):
    """[id, kasaba]"""
    h = harita(save, a.tam(1))  # önce: kasaba argümanı her durumda okunur (test_arguman_sirasi)
    if _mobil_depodan_cikar(save, a.tam(0)):
        satis_iadesi(save, h, a.tam(0))


# ---------------------------------------------------------------------------
# Takımlar, PvP
# ---------------------------------------------------------------------------

@komut("set_attack_team")
def set_attack_team(save, a):
    """[mod('tournament'|'quest'), json takim]"""
    takimlar = save["privateState"].get("teams")
    if not isinstance(takimlar, dict):
        takimlar = save["privateState"]["teams"] = {}
    takimlar[a.metin(0)] = a.json(1, [])


@komut("modify_position_univers")
def modify_position_univers(save, a):
    """[eski_yuva, yeni_yuva] - oyuncunun dünya haritasındaki yuvası. İstemci (ExplorationsManager/
    evalUserPositionNotConquered @286-376) oyuncunun yuvasını (yerel6) ilk, geçtiği yuvayı (yerel5) ikinci gönderir.
    DNT-48: sunucu ilk argümanı yeni yuva sanıyordu."""
    from oyun import ada
    ada.yuva_degistir(save, a.tam(0), a.tam(1))


@komut("attack_player")
def attack_player(save, a):
    _yer(save, False)
    pvp.saldiri_baslat(save, a.liste)


@komut("end_attack")
def end_attack(save, a):
    pvp.saldiri_bitir(save, a.liste)
    _yer(save, True)



@komut("end_attack_new")
def end_attack_new(save, a):
    """[g, f, w, s, saldırılan, ad, seviye, zaman, kazanan, gönüllü, intikam, kalkan, yüzde*100, xp] - PVPManager/sendEnd."""
    pvp.yeni_sonuc(save, a.liste)
    _yer(save, True)


# --- 1.4.07'nin yeni PvP'si (GEC-05; kaynakları oyun/pvp_yeni.py'de) ---

@komut("get_enemy_new")
def get_enemy_new(save, a):
    """[arama_bedeli, aramaSayisi] - PVPManager/searchEnemy; rakip pvp/enemy ucundan gelir."""
    pvp_yeni.arama(save, a, kaynak_ekle)


@komut("begin_attack_new")
def begin_attack_new(save, a):
    """[zaman] - PVPManager/loadMap; saldıranın kalkanı kalkar."""
    _yer(save, False)
    pvp_yeni.saldiri_basladi(save, a)


@komut("reset_shield")
def reset_shield(save, a):
    """[] - ShieldManager/disableShield, _checkCoolDown."""
    pvp_yeni.kalkan_sifirla(save, a)


@komut("buy_shield")
def buy_shield(save, a):
    """[kalkan_id] - ShieldManager/buyShield."""
    pvp_yeni.kalkan_al(save, a, kaynak_ekle)


@komut("reply_attack")
def reply_attack(save, a):
    """[attackTime] - PVPManager/loadMap (intikam): günlükteki o saldırı intikam alınmış sayılır
    (AttackLogItem kaydın 'reply' alanını okur)."""
    gunluk = save["privateState"].get("PVPattacksReceived")
    if isinstance(gunluk, dict) and isinstance(gunluk.get(str(a.tam(0))), dict):
        gunluk[str(a.tam(0))]["reply"] = 1


@komut("clean_attack_log")
def clean_attack_log(save, a):
    """[] - yalnızca AdminPanel/cleanAttackLog gönderir: yeni saldırı günlüğü boşalır."""
    save["privateState"]["PVPattacksReceived"] = {}


@komut("end_tournament_match")
def end_tournament_match(save, a):
    """[kazandi(1|0)] - TournamentManager$/shutMatch; sonucu aynı yöntemin çağırdığı
    tournaments/finish_tournament_match.php işler (turnuva.mac_bitir). Komut kayda bir şey yazmaz."""


@komut("clean_attacks")
def clean_attacks(save, a):
    """[] - savunma raporları görüldü: geçmiş kalır, yalnızca işaret kalkar."""
    for rapor in save["privateState"].get("attacksReceived") or []:
        if isinstance(rapor, dict):
            rapor.pop("viewPending", None)
