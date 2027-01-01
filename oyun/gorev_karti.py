"""Godot görev kartının kısa yazısı ve köy kesiti. Görevin kuralı ve ödülü burada değildir (oyun/hedefler.py).

Özgün açıklamalar fare içindir ve uzundur ("tıkla", "fare tekerleği", "SPACE tuşu"); kartta bir satırlık, dokunmaya göre yazı durur.
Yazı görevin türünden çıkar: 206 görevin her biri için ayrı metin tutulmaz. Kesit: görevin istediği yapı ya da birliğin çizimi
(oyun/sahne.py); hangi eşya olduğu görevin `params` alanındadır.
"""

import functools
import json
import os

from oyun import hedefler
from oyun.yokken import DOGAL_KAYNAKLAR
from oyun.yollar import CONFIG_DIR

KONAK, TARLA = "135", "122"  # SUBCATFUNC_BUILDING_TOWNHALL, SUBCATFUNC_BUILDING_FARM

NASIL = {
    "built_id": "Dükkândan al, köyüne yerleştir.",
    "built_subcatfunc": "Dükkândan al, köyüne yerleştir.",
    "subcatfunc_count": "Konağa dokun, sonra Eğit'e bas.",
    "contained_subcatfunc": "Önce birliğe, sonra yapıya dokun.",
    "contained_id": "Önce birliğe, sonra yapıya dokun.",
    "collected_subcatfunc": "Üstünde simge çıkınca dokun.",
    "collected_id": "Üstünde simge çıkınca dokun.",
    "zoom": "İki parmağını açıp kapat.",
    "dragons_nest_feed": "Ejderha Yuvasını aç, bakımını yap.",
    "select_time_subcatfunc": "Yapıya dokun, süreyi seç.",
    "select_time_id": "Yapıya dokun, süreyi seç.",
    "pop_unit_subcatfunc": "Yapıya dokun, içindekini çıkar.",
    "double_click": "Bir birliğe iki kez hızlı dokun.",
    "killed_enemy": "Birliklerini seç, düşmana dokun.",
    "captured_subcatfunc": "Köylüyü seç, hayvana dokun.",
    "rename_empire": "İmparatorluğunun adını sen seç.",
    "move_subcatfunc_building": "Yapıya dokun, Taşı'ya bas.",
    "buy_unit_pack": "Menüden Birlik takımları'nı aç.",
    "soulmixer_mix_unit": "Kazana iki birlik koy, güçlüsünü al.",
    "attack_player": "Dünya haritasından bir rakip seç.",
    "assaults_won": "Dünya haritasından bir rakip seç.",
    "use_selection_tool": "Birliklerinin çevresini çiz.",
    "help_friend_id": "Bir komşu imparatorluğu ziyaret et.",
    "recruit_market_friend": "Pazara dokun, dost çağır.",
    "player_stats_modified": "Dilediğin şeye harca.",
    "complete_social_subcat": "Dostlar tamamlanınca Aç'a bas.",
    "complete_social_id": "Yapıyı kur, dostlarını çağır.",
    "popup_opened_collections": "Menüden Koleksiyonlar'ı aç.",
    "popup_opened_quests": "Limana dokun, haritayı aç.",
    "population": "Ev kur, yeni birlik eğit.",
    "market_trade": "Pazara dokun, alışverişini yap.",
    "store_subcatfuncs": "Süse dokun, Depola'ya bas.",
    "own_big_tiles": "Köyün kenarındaki satılık araziye dokun.",
    "complete_quest": "Limandan yelken aç, adayı bitir.",
    "repair_building": "Köylüyü seç, yanan yapıya dokun.",
    "assist_neighbour_buildings": "Komşunu ziyaret et, yapılarına dokun.",
    "train_ids_in_id": "Önce atı, sonra askeri ahıra koy.",
    "kill_tower_with_scorpion": "Akreplerini düşman kulesine gönder.",
    "sacrifice_unit": "Birliği seç, Kurban Sunağı'na dokun.",
    "convert_unit": "Keşişi seç, düşmana dokun.",
    "heal_units_with_healing_spring": "Yaralıyı Şifa Pınarı'na gönder.",
}
BASLIK = {"zoom": "Yakınlaş, uzaklaş", "double_click": "İki kez dokunarak seç", "help_friend_id": "Komşun seni bekliyor!"}  # fareye ya da istemci yazısına bağlı başlıklar
# Türün kendisi eşya söylemiyorsa: işlev numarası (Constants.SUBCATFUNC_*) ya da eşya numarası
ISLEVLI = {"population": "111", "market_trade": "132", "recruit_market_friend": "132", "attack_player": "311", "assaults_won": "311"}
NOLU = {"sacrifice_unit": "225", "repair_building": "500", "player_stats_modified": "1", "own_big_tiles": "500", "zoom": "26",
        "rename_empire": "26", "help_friend_id": "26", "assist_neighbour_buildings": "26",
        "use_selection_tool": "509", "double_click": "509", "killed_enemy": "525", "dragons_nest_feed": "1233", "soulmixer_mix_unit": "1529",
        "popup_opened_quests": "224", "kill_tower_with_scorpion": "520", "convert_unit": "569", "heal_units_with_healing_spring": "197"}


def yazi(h, binalar):
    """(başlık, tek satırlık nasıl yapılır)."""
    tur, p, _ = hedefler.istenen(h)
    nasil = NASIL.get(tur)
    if tur == "trained_id":
        yapi = binalar.get(str(p.get("building_id")))
        nasil = f"{yapi['name']}: dokun, Eğit'e bas." if yapi else "Yapıya dokun, Eğit'e bas."
    elif tur == "collected_id" and binalar.get(str((p.get("ids") or [0])[0]), {}).get("subcat_functional") in DOGAL_KAYNAKLAR or \
            tur == "collected_subcatfunc" and str(p.get("id")) in DOGAL_KAYNAKLAR:
        nasil = "Köylüyü seç, sonra ona dokun."
    elif tur == "contained_subcatfunc" and str(p.get("building_subcat")) == TARLA:
        nasil = "Önce köylüye, sonra tarlaya dokun."
    elif p.get("name") == "popups.PopupAttackLog":
        nasil = "Menüden akın defterini aç."
    return BASLIK.get(tur, h["title"]), nasil or h["description"]


def _islevli(islev, binalar):
    """Bu işi gören, dükkânda en erken açılan eşya."""
    L = [i for i in binalar.values() if str(i.get("subcat_functional")) == str(islev) and i["type"] in "bu"]
    return min(L, key=lambda i: (str(i.get("in_store")) != "1", int(i.get("min_level") or 0), int(i["id"])))["id"] if L else None


@functools.lru_cache(maxsize=1)
def _adalar():
    with open(os.path.join(CONFIG_DIR, "adalar.json"), encoding="utf-8") as d:
        return json.load(d)


def kesit(h, binalar):
    """Kartın resmi: "yapı", "yapı-birlik" ya da "yapı i iç kare" eşya numaraları (sahne.kesit); eşyası olmayan görevde ""."""
    tur, p, _ = hedefler.istenen(h)
    kimlik = [str(x) for x in (p.get("ids") if isinstance(p.get("ids"), list) and p["ids"] else [p.get("id")]) if x is not None]
    nolar = []
    if tur == "trained_id":
        nolar = [str(p.get("building_id")), *kimlik[:1]]
    elif tur == "contained_id":
        nolar = [*kimlik[:1], _islevli(p.get("unit_subcat"), binalar)]
    elif tur == "contained_subcatfunc":
        nolar = [_islevli(p.get("building_subcat"), binalar), _islevli(p.get("unit_subcat"), binalar)]
        if str(p.get("building_subcat")) == TARLA:
            return nolar[0] + "i10"  # oyunun "köylü tarlada" çizimi (godot.ic_kare: erkek 2-21, kadın 22-43)
    elif tur == "subcatfunc_count":
        nolar = [_islevli(KONAK, binalar), _islevli(p.get("id"), binalar)]
    elif tur == "complete_quest":
        nolar = [str(_adalar().get(str(p.get("id")), {}).get("yapi", ""))]
    elif tur in ISLEVLI:
        nolar = [_islevli(ISLEVLI[tur], binalar)]
    elif tur in NOLU:
        nolar = [NOLU[tur]]
    elif tur in ("built_id", "collected_id", "select_time_id", "complete_social_id", "train_ids_in_id", "help_friend_id"):
        nolar = [str(p["id"])] if tur == "train_ids_in_id" else kimlik[:1]
    elif tur == "collected_subcatfunc" and str(p.get("id")) == TARLA:
        return _islevli(TARLA, binalar) + "i30"
    elif p.get("id") is not None or kimlik:
        nolar = [_islevli((kimlik or [p.get("id")])[0], binalar)]
    return "-".join(nolar) if nolar and all(n in binalar for n in nolar) else ""
