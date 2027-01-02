"""Görevler (1.4.07 GoalsManager): hangileri etkin, ne kadarı yapıldı (docs/YOL_HARITASI_GODOT.md, G5).

İstemcide her görev bir olayı sayar (GoalConstructBuilding/onBuild, GoalKillEnemy/onKill...) ve sayı her açılışta sıfırlanırdı. Godot
köyünde olaylar zaten sunucuya komut olarak gelir; sayım burada yapılır ve kayıtta kalır (privateState.godot_hedef).
"""

import json

from oyun import hedef_seviye

EN_COK_ETKIN = 15  # GoalsManager.MAX_ACTIVE_GOALS
TEK_SEFERLIK = ("complete_quest",)  # GoalCompleteQuest: ammount'a bakmaz, _steps = 1


def _tam(x, yoksa=0):
    try:
        return int(x)
    except (TypeError, ValueError):
        return yoksa


def etkin(kayit, harita, ayar):
    """GoalsManager/checkAllGoals: ödülü alınmamış ilk 15 görev, sırasıyla."""
    alinan = {_tam(i) for i in kayit["privateState"].get("rewardedMissions") or []}
    L = [h for h in hedef_seviye.seviyeye_gore(ayar.get("goals", []), _tam(harita.get("level"), 1))
         if h.get("types") != "none" and _tam(h["id"]) not in alinan]
    return sorted(L, key=lambda h: _tam(h.get("orders")))[:EN_COK_ETKIN]


def istenen(h):
    """(tür, koşullar, kaç kez)."""
    try:
        p = json.loads(h.get("params") or "{}")
    except ValueError:
        p = {}
    p = p if isinstance(p, dict) else {}
    return h.get("types"), p, 1 if h.get("types") in TEK_SEFERLIK else max(1, abs(_tam(p.get("ammount"), 1)))


def yapilan(kayit, h):
    return _tam((kayit["privateState"].get("godot_hedef") or {}).get(str(h["id"])))


def bitti(kayit, h):
    return _tam(h["id"]) in kayit["privateState"].get("completedMissions", []) or yapilan(kayit, h) >= istenen(h)[2]


def olaylar(cmd, a, binalar):
    """Komutun görev olayları: [(tür, alanlar, adet)]. Alanlar: no (yapı ya da birim), islev, bina, bina_islev..."""
    def islev(no):
        return _tam(binalar.get(str(no), {}).get("subcat_functional"), -1)

    def al(i, yoksa=None):
        return a[i] if len(a) > i else yoksa

    if cmd == "buy" and al(7) == "b" and _tam(al(0)) not in (80, 81):  # IsoBuilding.SIG_CONSTRUCT_BUILDING (yükseltmede de)
        return [("kur", {"no": _tam(al(0)), "islev": islev(al(0))}, 1)]
    if cmd == "buy" and al(7) == "u" and _tam(al(5)) == 1:  # Talim Ahırı: SIG_UNIT_TRAINED(ahır, atlı)
        return [("egit", {"no": _tam(al(0)), "islev": islev(al(0)), "bina": 227}, 1)]
    if cmd == "pop_queue_unit":  # [kuyruk, x, y, bina]
        birim = _tam(binalar.get(str(al(3)), {}).get("trains"))
        return [("egit", {"no": birim, "islev": islev(birim), "bina": _tam(al(3))}, 1)]
    if cmd == "push_queue_unit" and _tam(al(2)) == 1529:  # PopupSoulMixer/onBtnMix: SIG_UNIT_MIXED
        return [("karistir", {}, 1)]
    if cmd == "collect_new":
        return [("topla", {"no": _tam(al(3)), "islev": islev(al(3))}, 1)]
    if cmd == "push_unit":  # [x, y, birim, bina_x, bina_y, kasaba]; bina eklenir: komut_olaylari
        return [("sok", {"no": _tam(al(2)), "islev": islev(al(2)), "yer": (_tam(al(3)), _tam(al(4)))}, 1)]
    if cmd == "pop_unit" and len(a) > 4:
        return [("cikar", {"no": _tam(al(3)), "yer": (_tam(al(0)), _tam(al(1)))}, 1)]
    if cmd == "kill" and al(4) == "u":  # [x, y, no, kasaba, tür]: yalnız düşman; kendi birliğin "sell ... KILL" ile gider
        return [("dusman", {"no": _tam(al(2)), "islev": islev(al(2))}, 1)]
    if cmd == "expand":  # GoalOwnGrid/onBuyGrid
        return [("arazi", {}, 1)]
    if cmd == "move" and al(7) == "mouseUsed":
        return [("tasi", {"no": _tam(al(2)), "islev": islev(al(2))}, 1)]
    if cmd == "store_item":
        return [("depola", {"no": _tam(al(3)), "islev": islev(al(3))}, 1)]
    if cmd == "activate" and 1 <= _tam(al(4)) <= 4:  # PopupCollect.SIG_TIME_SELECTED: dakika kadar ilerler
        from oyun.komutlar import COLLECT_MINUTES
        return [("sure", {"no": _tam(al(3)), "islev": islev(al(3))}, COLLECT_MINUTES[_tam(al(4)) - 1])]
    if cmd == "trade_resource_b":  # [kasaba, kaynak, satış, miktar]
        return [("pazar", {"kaynak": al(1), "satis": _tam(al(2))}, abs(_tam(al(3))))]
    if cmd in ("finish_si", "buy_unit_pack", "pop_sell", "begin_attack_new", "name_map", "assist_neighbor_new", "next_step", "set_resource_allies"):
        return [(cmd, {"no": _tam(al(3) if cmd == "finish_si" else al(0)), "islev": islev(al(3)) if cmd == "finish_si" else -1}, 1)]
    return []


# Olayı haritadaki Godot köyünün kendisi bildirir (komutu olmayanlar): {"cmd": "olay", "args": [ad, no, işlev]}
KOY_OLAYLARI = ("yakala", "buyut", "cift_dokun", "toplu_sec", "pencere", "onar", "iyiles", "donustur", "akrep", "harca", "karistir",
                "ada", "zafer", "saldiri")


def _idler(p):
    i = p.get("ids", p.get("id"))
    return {_tam(x) for x in (i if isinstance(i, list) else [i]) if x is not None}


def sayar(tur, p, olay, o):
    """Görev bu olayı sayar mı (her türün istemcideki sınıfının koşulu)."""
    no, islev = o.get("no"), o.get("islev")
    if tur == "built_id":
        return olay == "kur" and no in _idler(p)
    if tur == "built_subcatfunc":
        return olay == "kur" and islev == _tam(p.get("id"))
    if tur == "subcatfunc_count":
        return olay == "egit" and islev == _tam(p.get("id"))
    if tur == "trained_id":
        return olay == "egit" and no in _idler(p) and o.get("bina") == _tam(p.get("building_id"))
    if tur == "train_ids_in_id":  # GoalBuildingTrainsUnit: yalnız binaya bakar
        return olay == "egit" and o.get("bina") == _tam(p.get("id"))
    if tur == "contained_id":
        return olay == "sok" and o.get("bina") in _idler(p) and islev == _tam(p.get("unit_subcat"))
    if tur == "contained_subcatfunc":
        return olay == "sok" and o.get("bina_islev") == _tam(p.get("building_subcat")) and islev == _tam(p.get("unit_subcat"))
    if tur == "pop_unit_subcatfunc":
        return olay == "cikar" and o.get("bina_islev") == _tam(p.get("id"))
    if tur == "collected_id":
        return olay == "topla" and no in _idler(p)
    if tur == "collected_subcatfunc":
        return olay == "topla" and islev == _tam(p.get("id"))
    if tur == "killed_enemy":
        return olay == "dusman" and _tam(p.get("id"), -1) in (-1, 0, no)
    if tur == "captured_subcatfunc":
        return olay == "yakala" and islev == _tam(p.get("id"))
    if tur == "move_subcatfunc_building":
        return olay == "tasi" and islev == _tam(p.get("id"))
    if tur == "store_subcatfuncs":
        return olay == "depola" and islev in _idler(p)
    if tur == "select_time_subcatfunc":
        return olay == "sure" and islev == _tam(p.get("id"))
    if tur == "select_time_id":
        return olay == "sure" and no in _idler(p)
    if tur == "market_trade":  # artı: alış, eksi: satış
        return olay == "pazar" and o.get("kaynak") == p.get("cost_type") and (_tam(p.get("ammount")) > 0) == (not o.get("satis"))
    if tur == "complete_social_id":
        return olay == "finish_si" and no in _idler(p)
    if tur == "complete_social_subcat":
        return olay == "finish_si" and islev == _tam(p.get("id"))
    if tur in ("complete_quest", "popup_opened_collections", "popup_opened_quests", "player_stats_modified"):
        if tur == "complete_quest":
            return olay == "ada" and str(no) == str(_tam(p.get("id"))) and _tam(islev) >= _tam(p.get("difficulty"))
        if tur == "player_stats_modified":
            return olay == "harca" and no == p.get("cost_type")
        return olay == "pencere" and no == str(p.get("name", "")).removeprefix("popups.")
    return {"zoom": "buyut", "double_click": "cift_dokun", "use_selection_tool": "toplu_sec", "own_big_tiles": "arazi",
            "attack_player": "saldiri", "assaults_won": "zafer", "rename_empire": "name_map", "buy_unit_pack": "buy_unit_pack",
            "sacrifice_unit": "pop_sell", "repair_building": "onar", "heal_units_with_healing_spring": "iyiles",
            "convert_unit": "donustur", "kill_tower_with_scorpion": "akrep", "soulmixer_mix_unit": "karistir",
            "dragons_nest_feed": "next_step", "assist_neighbour_buildings": "assist_neighbor_new", "recruit_market_friend":
            "set_resource_allies"}.get(tur) == olay


def komut_olaylari(harita, komutlar, binalar):
    """Paketteki komutların olayları; yapıya giren ve çıkanlara yapının numarasını ekler."""
    L = []
    for k in komutlar:
        if not isinstance(k, dict) or not isinstance(k.get("args"), list):
            continue
        a = k["args"]
        if k.get("cmd") == "olay":
            if a and a[0] in KOY_OLAYLARI:
                L.append((a[0], {"no": a[1] if len(a) > 1 else None, "islev": _tam(a[2], -1) if len(a) > 2 else -1}, 1))
            continue
        for ad, o, adet in olaylar(k.get("cmd"), a, binalar):
            if "yer" in o:
                no = next((e[0] for e in harita["items"] if (_tam(e[1]), _tam(e[2])) == o["yer"] and binalar.get(str(e[0]), {}).get("type") == "b"), 0)
                o = dict(o, bina=_tam(no), bina_islev=_tam(binalar.get(str(no), {}).get("subcat_functional"), -1))
            L.append((ad, o, adet))
    return L


def say(kayit, harita, ayar, olaylar_, nufus=0):
    """Olayları etkin görevlere işler. Biten görevlerin adları döner (ödülü oyuncu görevler penceresinden alır)."""
    biten = []
    sayac = kayit["privateState"].get("godot_hedef")
    sayac = sayac if isinstance(sayac, dict) else {}
    for h in etkin(kayit, harita, ayar):
        tur, p, adim = istenen(h)
        n = once = _tam(sayac.get(str(h["id"])))
        if once >= adim or bitti(kayit, h):
            continue
        if tur == "population":
            n = nufus
        else:
            n += sum(adet for ad, o, adet in olaylar_ if sayar(tur, p, ad, o))
        if n != once:
            sayac[str(h["id"])] = min(n, adim)
            kayit["privateState"]["godot_hedef"] = sayac
            if n >= adim:
                biten.append(h["title"])
    return biten


def odul_bekleyen(kayit, harita, ayar):
    return sum(bitti(kayit, h) for h in etkin(kayit, harita, ayar))
