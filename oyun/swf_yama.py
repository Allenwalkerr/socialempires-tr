# -*- coding: utf-8 -*-
"""Oyun SWF'sindeki sabit arayüz yazılarını Türkçeleştirir.

İstemcideki bazı yazılar (ör. "Cancel", "Next", "Share") config'teki
yerelleştirme metinlerinden değil, SWF içindeki metin alanlarının
(DefineEditText) başlangıç değerlerinden gelir. Bu modül o alanları
`ceviri/arayuz_tr.json` sözlüğüne göre değiştirip yeni bir SWF üretir.

Oyun kodundaki (DoABC) bazı sabit dizeler de ekrana çıkar: yükleme perdesindeki
"Cargando" böyledir (dil İngilizce değilse gösterilir). Bunlar `as3_dizeleri`
sözlüğüyle sabit havuzunda değiştirilir.

Yalnızca eşleşen metin alanları ve dizeler değişir; geri kalan etiketler bayt bayt
korunur. Gömülü yazı tiplerine eksik Türkçe harfler eklenir (swf_font).
Yazı tipine gömülü sabit yazılar (DefineText) çevrilemez.
"""

import hashlib
import html
import json
import os
import re
import struct
import tempfile
import threading
import zlib

from oyun import swf_font
from oyun.yollar import ASSETS_DIR, CEVIRI_DIR
TR_FONTLARI = ("tr_ArialRoundedBold.swf", "tr_ErasBold.swf")
_URETIM_KILIDI = threading.Lock()
YAMA_SURUMU = b"33"  # yama mantığı değişince artırın (önbellek yenilensin)
SOZLUK = os.path.join(CEVIRI_DIR, "arayuz_tr.json")

_ETIKET = re.compile(r"<[^>]+>")


def anahtar(metin: str) -> str:
    """Metin alanının içeriğini sözlük anahtarına çevirir (HTML'siz)."""
    return html.unescape(_ETIKET.sub("", metin)).strip()


def _sozluk():
    with open(SOZLUK, encoding="utf-8") as f:
        return json.load(f)


def _govde(veri: bytes):
    imza = veri[:3]
    if imza == b"FWS":
        return veri[8:]
    if imza == b"CWS":
        return zlib.decompress(veri[8:])
    raise ValueError("desteklenmeyen SWF bicimi: %r" % imza)


def _etiketler(govde: bytes):
    """(kod, içerik_başı, içerik_sonu, başlık_başı) dörtlülerini üretir."""
    nbit = govde[0] >> 3
    p = (5 + nbit * 4 + 7) // 8 + 4  # RECT + kare hızı + kare sayısı
    yield None, 0, p, 0
    while p < len(govde):
        bas = p
        kod_uzunluk = struct.unpack_from("<H", govde, p)[0]
        p += 2
        kod, uzunluk = kod_uzunluk >> 6, kod_uzunluk & 0x3F
        if uzunluk == 0x3F:
            uzunluk = struct.unpack_from("<I", govde, p)[0]
            p += 4
        yield kod, p, p + uzunluk, bas
        p += uzunluk
        if kod == 0:
            break


def _baslik(kod: int, uzunluk: int) -> bytes:
    return struct.pack("<HI", (kod << 6) | 0x3F, uzunluk)


DO_ABC = 82


def _u30_oku(b: bytes, p: int):
    deger = kayma = 0
    while True:
        x = b[p]
        p += 1
        deger |= (x & 0x7F) << kayma
        kayma += 7
        if not x & 0x80:
            return deger, p


def _u30_yaz(n: int) -> bytes:
    cikti = bytearray()
    while True:
        x, n = n & 0x7F, n >> 7
        cikti.append(x | 0x80 if n else x)
        if not n:
            return bytes(cikti)


def abc_dizelerini_degistir(t: bytes, harita: dict):
    """DoABC etiketinin sabit havuzundaki dizeleri değiştirir: (yeni_etiket, değişen_sayısı).

    Havuz sırayla okunur (int, uint, double, dize); dizelerden sonrası olduğu gibi kalır.
    Kod dizelere sıra numarasıyla eriştiği için uzunluk değişmesi bir şeyi kaydırmaz.
    """
    ad_sonu = t.index(b"\0", 4) + 1  # bayraklar (4 bayt) + ad
    abc = t[ad_sonu:]
    p = 4  # küçük ve büyük sürüm
    for boy in (None, None, 8):  # int, uint (değişken uzunluk), double (8 bayt)
        sayi, p = _u30_oku(abc, p)
        for _ in range(max(sayi - 1, 0)):
            if boy:
                p += boy
            else:
                _, p = _u30_oku(abc, p)
    sayi, p = _u30_oku(abc, p)
    havuz_basi, parcalar, degisen = p, [], 0
    for _ in range(max(sayi - 1, 0)):
        uzunluk, bas = _u30_oku(abc, p)
        p = bas + uzunluk
        dize = abc[bas:p].decode("utf-8", "replace")
        if dize in harita:
            yeni = harita[dize].encode("utf-8")
            parcalar.append(_u30_yaz(len(yeni)) + yeni)
            degisen += 1
        else:
            parcalar.append(abc[bas - len(_u30_yaz(uzunluk)):p])
    if not degisen:
        return t, 0
    return t[:ad_sonu] + abc[:havuz_basi] + b"".join(parcalar) + abc[p:], degisen


def _font_konumu(t: bytes):
    """DefineEditText'teki FontID'nin konumu (yoksa None)."""
    nbit = t[2] >> 3
    p = 2 + (5 + nbit * 4 + 7) // 8
    return p + 2 if t[p] & 0x01 else None


def _metin_konumu(t: bytes):
    """DefineEditText içindeki InitialText'in (başlangıç, bitiş, html) konumu."""
    nbit = t[2] >> 3
    p = 2 + (5 + nbit * 4 + 7) // 8
    b1, b2 = t[p], t[p + 1]
    p += 2
    metin_var, renk_var, uzunluk_var, font_var = b1 & 0x80, b1 & 0x04, b1 & 0x02, b1 & 0x01
    font_sinifi_var, yerlesim_var, html_mi = b2 & 0x80, b2 & 0x20, b2 & 0x02
    if not metin_var:
        return None
    if font_var:
        p += 2
    if font_sinifi_var:
        p = t.index(b"\0", p) + 1
    if font_var or font_sinifi_var:
        p += 2
    if renk_var:
        p += 4
    if uzunluk_var:
        p += 2
    if yerlesim_var:
        p += 9
    p = t.index(b"\0", p) + 1  # değişken adı
    son = t.index(b"\0", p)
    return p, son, bool(html_mi)


def _rect_oku(t: bytes, p: int = 2):
    """SWF RECT (Xmin, Xmax, Ymin, Ymax) ve bayt uzunluğu."""
    nbit = t[p] >> 3
    bitler = int.from_bytes(t[p:p + (5 + nbit * 4 + 7) // 8], "big")
    toplam = ((5 + nbit * 4 + 7) // 8) * 8
    degerler = []
    for i in range(4):
        kaydir = toplam - 5 - nbit * (i + 1)
        d = (bitler >> kaydir) & ((1 << nbit) - 1)
        if nbit and d >> (nbit - 1):
            d -= 1 << nbit
        degerler.append(d)
    return degerler, (5 + nbit * 4 + 7) // 8


def _rect_yaz(degerler) -> bytes:
    nbit = max(max(abs(d) for d in degerler).bit_length() + 1, 1)
    bitler = nbit
    for d in degerler:
        bitler = (bitler << nbit) | (d & ((1 << nbit) - 1))
    toplam = 5 + nbit * 4
    dolgu = (-toplam) % 8
    return (bitler << dolgu).to_bytes((toplam + dolgu) // 8, "big")


EN_COK_GENISLEME = 1.6
EN_KUCUK_YAZI = 0.7  # sığmayan yazıda harf boyu en çok bu kata iner


def _gorunen(metin: str) -> str:
    return re.sub(r"<[^>]+>", "", html.unescape(metin)) if "<" in metin else metin


def _alan_bilgisi(t: bytes):
    """DefineEditText'ten (b1, b2, font_id, yukseklik, hiza, sol_bosluk, sag_bosluk, rect_uz, yukseklik_konumu)."""
    _, rect_uz = _rect_oku(t)
    p = 2 + rect_uz
    b1, b2 = t[p], t[p + 1]
    q = p + 2
    font_id = yukseklik = yk = None
    if b1 & 0x01:
        font_id = struct.unpack_from("<H", t, q)[0]
        q += 2
    if b2 & 0x80:
        q = t.index(b"\0", q) + 1
    if b1 & 0x01 or b2 & 0x80:
        yk = q
        yukseklik = struct.unpack_from("<H", t, q)[0]
        q += 2
    if b1 & 0x04:
        q += 4
    if b1 & 0x02:
        q += 2
    hiza = sol = sag = 0
    if b2 & 0x20:
        hiza = t[q]
        sol, sag = struct.unpack_from("<HH", t, q + 1)
    return b1, b2, font_id, yukseklik, hiza, sol, sag, rect_uz, yk


KENAR = 80  # Flash metin alanının iki yanındaki 2'şer piksellik boşluk (twip)


def alani_genislet(t: bytes, metin: str, fontlar) -> bytes:
    """DefineEditText'te çeviri kutuya sığmıyorsa kutuyu hizasına göre gerektiği kadar genişletir (kesik yazı:
    '28 NAKİ', sahibinin bildirimi 12.11.2026). Metnin eni yazı tipinin harf ilerlemelerinden hesaplanır (DefineFont3:
    em 1024 × 20). Satırlar ayrı ayrı ölçülür; sözcük kaydıran alanda (WordWrap) satır kendiliğinden bölündüğü için
    yalnızca en uzun sözcük. Kendiliğinden boyutlanan (AutoSize) alana, yazı tipi ya da harfi bilinmeyen alana
    dokunmaz; genişlik en çok EN_COK_GENISLEME kat olur, yine sığmazsa harf boyu (FontHeight) en çok EN_KUCUK_YAZI katına
    iner. Sığan alan değişmez (gereksiz geniş metin kutusu yanındaki
    düğmenin tıklanmasını kapatabilirdi). %6 + 2 piksellik pay ölçülmüş değil, Ruffle dizgisine karşı güvenlik payıdır."""
    bilgi = _alan_bilgisi(t)
    b1, b2, font_id, yukseklik, hiza, sol, sag, rect_uz, yk = bilgi
    if b2 & 0x40 or font_id is None or not yukseklik:  # AutoSize: kutu zaten metne göre büyür
        return t
    font = fontlar.get(font_id)
    if font is None or not font.duzen:
        return t
    ilerleme = font.duzen[1]
    sira = {k: i for i, k in enumerate(font.kodlar)}
    gorunen = _gorunen(metin).replace("\n", "\r").strip()
    if any(ord(h) not in sira for h in gorunen if not h.isspace()) or not gorunen:
        return t
    bosluk = ilerleme[sira[32]] if 32 in sira else 0

    # HTML alanda (b2 0x02) çizilen boy <font size="..."> etiketinden gelir (piksel; ×20 twip), FontHeight geçersiz
    # kalır: ölçüm etiketteki en büyük boyla yapılır ve harf küçültülmez, yalnızca kutu genişler (#81 incelemesi)
    html_mi = bool(b2 & 0x02)
    boylar = [int(b) * 20 for b in re.findall(r'size="(\d+)"', metin)] if html_mi else []
    olcu_boyu = max(boylar) if boylar else yukseklik

    def olc(parca):
        return sum(ilerleme[sira[ord(h)]] if ord(h) in sira else bosluk for h in parca) * olcu_boyu / 20480

    satirlar = [s.strip() for s in gorunen.split("\r")]
    # Sözcük kaydıran alanda (WordWrap) satır bölünür; kesilen yalnızca kutudan uzun tek sözcüktür
    parcalar = [w for s in satirlar for w in s.split()] if b1 & 0x40 else satirlar
    en = max((olc(p) for p in parcalar), default=0)
    (xmin, xmax, ymin, ymax), _ = _rect_oku(t)
    genislik = xmax - xmin
    # Ruffle'ın dizgisi yazı tipi ilerlemesinden biraz geniş olabilir: %6 ve 2 piksel pay
    ek = int(en * 1.06 + 40 + sol + sag + KENAR - genislik + 0.5)
    sinir = int(genislik * (EN_COK_GENISLEME - 1))
    yeni_yukseklik = yukseklik
    if ek > sinir and html_mi:
        ek = sinir
    elif ek > sinir:
        # En geniş kutuya da sığmıyor: önce harf boyu küçülür (en çok EN_KUCUK_YAZI katına, kutuyu hiç
        # genişletmeden sığacak kadar), kutu kalan kadar genişler (yandaki yazının üstüne az taşsın)
        sigan = genislik - sol - sag - KENAR - 40
        yeni_yukseklik = max(int(yukseklik * sigan / (en * 1.06)), int(yukseklik * EN_KUCUK_YAZI + 0.5))
        en = en * yeni_yukseklik / yukseklik
        ek = min(int(en * 1.06 + 40 + sol + sag + KENAR - genislik + 0.5), sinir)
    if ek <= 0:
        return t
    if hiza == 1:      # sağa dayalı: sola açılır
        xmin -= ek
    elif hiza == 2:    # ortalı: iki yana
        xmin -= ek // 2
        xmax += ek - ek // 2
    else:              # sola dayalı ya da iki yana yaslı: sağa açılır
        xmax += ek
    if yeni_yukseklik != yukseklik:
        t = t[:yk] + struct.pack("<H", yeni_yukseklik) + t[yk + 2:]
    return t[:2] + _rect_yaz((xmin, xmax, ymin, ymax)) + t[2 + rect_uz:]


def _html_degistir(kaynak: str, ceviri: str) -> str:
    """HTML metnin ilk yazı düğümüne çeviriyi koyar, diğerlerini boşaltır."""
    parcalar = re.split(r"(<[^>]+>)", kaynak)
    yeni = html.escape(ceviri, quote=False).replace("\r", "<br>")
    yazildi = False
    for i, parca in enumerate(parcalar):
        if parca.startswith("<") or not parca.strip():
            continue
        parcalar[i] = "" if yazildi else yeni
        yazildi = True
    return "".join(parcalar)


def _turkce_fontlar():
    """assets/fonts/tr_*.swf içindeki yazı tiplerini {ad: (Font3, bölge)} olarak yükler."""
    fontlar = {}
    klasor = os.path.join(ASSETS_DIR, "fonts")
    for ad in TR_FONTLARI:
        yol = os.path.join(klasor, ad)
        if not os.path.exists(yol):
            continue
        with open(yol, "rb") as f:
            govde = _govde(f.read())
        font, bolge = None, None
        for kod, bas, son, _ in _etiketler(govde):
            if kod == swf_font.DEFINE_FONT3:
                font = swf_font.Font3(govde[bas:son])
            elif kod == swf_font.ALIGN_ZONES:
                bolge = govde[bas:son]
        if font:
            fontlar[font.adi()] = (font, bolge)
    return fontlar


def _fontlari_tamamla(govde, etiketler):
    """Gömülü yazı tiplerine eksik Türkçe harfleri ekler.

    Dönüş: {başlık_başı: yeni_etiket_baytları}, glif eşlemeleri ve
    yazı tipleri (önceki/sonraki hâlleriyle, kimliğe göre).
    """
    kaynaklar = _turkce_fontlar()
    bolgeler = {}
    for kod, bas, son, _ in etiketler:
        if kod == swf_font.ALIGN_ZONES:
            bolgeler[struct.unpack_from("<H", govde, bas)[0]] = (bas, son)
    degisim, eslemeler, eski_fontlar, yeni_fontlar = {}, {}, {}, {}
    for kod, bas, son, baslik_bas in etiketler:
        if kod != swf_font.DEFINE_FONT3:
            continue
        font = swf_font.Font3(govde[bas:son])
        eski_fontlar[font.kimlik] = swf_font.Font3(govde[bas:son])
        yeni_fontlar[font.kimlik] = font
        if font.adi() not in kaynaklar:
            continue
        kaynak, kaynak_bolge = kaynaklar[font.adi()]
        b = bolgeler.get(font.kimlik)
        eslem, yeni_bolge = swf_font.harf_ekle(font, kaynak, govde[b[0]:b[1]] if b else None, kaynak_bolge)
        if eslem is None:
            continue
        eslemeler[font.kimlik] = eslem
        t = font.yaz()
        degisim[baslik_bas] = _baslik(kod, len(t)) + t
        if b and yeni_bolge:
            degisim[("bolge", b[0])] = yeni_bolge
    return degisim, eslemeler, eski_fontlar, yeni_fontlar


def _yazi_tipini_uydur(t, metin, fontlar):
    """Alanın yazı tipinde çevirinin bir harfi yoksa (ör. yalnızca 13 harfli
    Arial Narrow sayaç etiketleri), harflerin hepsini içeren bir yazı tipine geçer."""
    konum = _font_konumu(t)
    if konum is None:
        return t
    gerekli = {ord(h) for h in metin if not h.isspace()}
    mevcut = fontlar.get(struct.unpack_from("<H", t, konum)[0])
    if mevcut is None or gerekli <= set(mevcut.kodlar):
        return t
    for kimlik, font in fontlar.items():
        if font.adi() == "Arial Rounded MT Bold" and gerekli <= set(font.kodlar):
            return t[:konum] + struct.pack("<H", kimlik) + t[konum + 2:]
    return t


# DNT-35 (denetim TRA-02): AS3'ün String.toUpperCase'i Türkçe kuralı bilmez ("Değirmen" → "DEĞIRMEN"; Ruffle da
# Unicode'un dile bağsız eşlemesini kullanır). Ekrana çıkan tek yer, koleksiyonu tamamlanan binanın tebrik penceresi:
# PopUpCollectionComplete/<kurucu> bina adını dört kez büyütür: buildingStringName @50, POPUP_EDIFICIO_ENHORABUENA
# metnine giden ad @140, vurgulanacak yeri bulan iki indexOf @198 ve @216 (1.4.07 bayt kodu, araclar/abc_okur.py).
# Dördü birlikte kaldırılır: ad olduğu gibi ("Değirmen") yazılır ve indexOf yine bulur, vurgu bozulmaz. Öteki
# toUpperCase'ler ekrana çıkmaz (düğme durumu adları, karşılaştırmalar, turnuva sonuç kodu) ya da yalnızca ASCII
# çevirisi olan dizeleri büyütür.
#
# Çapa: getlocal_0, getlocal_1, getproperty name (158), callproperty toUpperCase (2767) 0, initproperty
# buildingStringName (10828). Bu dizi 1.4.07 istemcisinde bir kez geçer; çağrılar çapanın toUpperCase'inden +0, +90,
# +148, +166 bayttadır. Bir şey uymazsa hiç dokunulmaz.
BUYUTME = bytes.fromhex("46cf1500")      # callproperty toUpperCase, 0 argüman
BUYUTME_CAPASI = bytes.fromhex("d0d1669e01") + BUYUTME + bytes.fromhex("68cc54")
BUYUTME_ARALARI = (0, 90, 148, 166)
NOP = 0x02  # yığına dokunmaz: alıcı dize yığında kalır, toUpperCase hiç çağrılmamış gibi olur


def buyutmeyi_kaldir(t: bytes):
    """(yeni_etiket, kaldırılan_çağrı_sayısı). Yalnızca çapa tek kez geçiyor ve dört yerin dördü de beklenen çağrıysa."""
    if t.count(BUYUTME_CAPASI) != 1:
        return t, 0
    bas = t.index(BUYUTME_CAPASI) + 5
    yerler = [bas + ara for ara in BUYUTME_ARALARI]
    if any(t[y:y + len(BUYUTME)] != BUYUTME for y in yerler):
        return t, 0
    b = bytearray(t)
    for y in yerler:
        b[y:y + len(BUYUTME)] = bytes([NOP]) * len(BUYUTME)
    return bytes(b), len(yerler)


# Köyden köye geçiş (sahibinin isteği, 12.11.2026: "başka bir farklı köye bakmak için illa my towna dönmem lazım").
# FriendButton/mouseUsed@41-58 (1.4.07 bayt kodu, araclar/abc_okur.py): `if (Base.Main.gameModeCurrent != GameMode.NORMAL)
# return;` Komşu köyde mod NEIGHBOUR olduğundan alttaki arkadaş düğmesi hiçbir şey yapmaz. GameMode: TUTORIAL 0,
# NORMAL 1, NEIGHBOUR 2, ASSAULT 3, CAMPAIGN 4, SURVIVAL 5, TOURNAMENT 6, SPY 7, EDITOR 10. Koşul aynı uzunlukta
# `(uint)(mod - 1) <= 1` olur: yalnızca NORMAL ve NEIGHBOUR geçer (eğitim -1 → 2^32-1, saldırı ve görevler > 1).
# Bayt: getlex GameMode (60 9c01), getproperty NORMAL (66 9b02), ifeq +1 (13 010000) → nop nop (02 02), decrement
# (93), convert_u (74), pushbyte 1 (24 01), ifle +1 (16 010000); atlamanın sonu ve hedefi (returnvoid'in ardı) aynı.
# Çapa öncesi getlex Base (60 01), getproperty Main (66 0c), getproperty gameModeCurrent (66 c201), sonrası returnvoid.
# Tek kez geçmezse dokunulmaz.
KOMSU_KOSULU = bytes.fromhex("6001660c66c201" "609c01669b0213010000" "47")
KOMSU_KOSULU_YENI = bytes.fromhex("6001660c66c201" "0202937424011601000" "0" "47")


def komsudan_komsuya(t: bytes):
    """(yeni_etiket, değişen): FriendButton'ın komşu köyde de çalışması; çapa tek değilse dokunmaz."""
    if t.count(KOMSU_KOSULU) != 1:
        return t, 0
    return t.replace(KOMSU_KOSULU, KOMSU_KOSULU_YENI), 1


# Ağaç, taş ve altın günde bir yenilenir (sahibinin kararı, 12.11.2026: "Günde bir yenilensin").
# 1.4.07 MapInitializer$/Init@462-503 her harita açılışında spawnInit (@25-31: cleanBorderTiles, orta 3×3 büyük karonun
# dışındaki halkayı CLEAN_0 ile satar), spawnInitResources (altın ve taş, NUM_GOLD/STONE_CLUSTERS 3 küme) ve
# spawnRemainingResources (ağaç, NUM_TREE_CLUSTERS 10 küme + NUM_TREE_DISPERSE 100; hayvanlar) çağırır: kesilen ağaç
# ve taş her açılışta yerine gelir, dış halka her açılışta baştan kurulur. Sayılar MapInitializer'ın sabitleri; config'ten
# okunmaz. Bu üç yerin önüne aynı koşul konur (kendi köyünde, mod NORMAL):
#     izin = Base.Items.globals.NUM_TREE_CLUSTERS[townID] && !((Config.BG_SKIN_COLORS.NUM_TREE_CLUSTERS >> townID) & 1)
#     izin yoksa: spawnInitResources ve spawnRemainingResources döner, spawnInit halka temizliğini atlar.
# Komşu, saldırı, görev ve eğitimde (mod NORMAL değil) her şey eskisi gibi.
# - Config bayrağı (oyun/istemci.py kaynak_bayraklari): kasaba başına dizi, o gün yenilenmemiş kasaba 1. Config sayfa
#   açılışında bir kez gelir; kasaba değişince yeniden istenmez (TownManager$/loadTown@22-113), dizi bu yüzden kasaba
#   başına (#82 incelemesi).
# - Oturum işareti: komşudan, akından ya da öteki kasabadan dönüşte harita yeniden kurulur ama config aynı kalır; işaret
#   olmazsa günün ilk oturumunda her dönüşte yine yenilenirdi (#82 incelemesi). globals'a yazılamaz: GameDataManager/get
#   globals → OData/get v her okumada yeni bir nesne kurar. İşaret, oturum boyunca aynı kalan dinamik bir nesnede tutulur:
#   Config.BG_SKIN_COLORS sabit yuvalı bir Array (Config/<sınıf> özellik 5501, Const); renkleri sayı sırasıyla okunur
#   (Base/_parseLoadedInfo@283-292), adlı özellik onlara dokunmaz. spawnRemainingResources (Init@500, üçünün sonuncusu)
#   izinle çalışınca işarete kasabanın bitini koyar: M.NUM_TREE_CLUSTERS |= 1 << townID.
# Bayt (AVM2, araclar/abc_okur.py): getlex Base 60 01, Items 66 6e, globals 66 af01, NUM_TREE_CLUSTERS 66 b462 (çok
# adlı 12596, QName genel ad alanı; Base/loadGameConfigSuccess@542-550 ile aynı yol), Main 66 0c, townID 66 c501 (197),
# [] 66 df0c (MultinameL 1631, MissionPopup/refreshGoals), gameModeCurrent 66 c201, getlex GameMode 60 9c01, NORMAL 66 9b02,
# getlex Config 60 1d (29), BG_SKIN_COLORS 66 fd2a (5501); pushbyte 24, lshift a5, rshift a6, bitand a8, bitor a9,
# setproperty 61; iftrue 11, iffalse 12, ifne 14, jump 10 (s24, komutun sonundan), returnvoid 47. Göreli dallar eklemenin
# önünden arkasına geçmediği için kaymaz (tests/test_swf_yama.py, gerçek istemciyle); istisna tabloları boş. Kod uzunluğu
# (u30) gövdenin kodundan hemen öncedir; çapa uzunluk + kodun başıdır.
_NORMAL_MI = "6001660c66c201609c01669b02"            # Base.Main.gameModeCurrent, GameMode.NORMAL
_BAYRAK = "6001666e66af0166b462" "6001660c66c501" "66df0c"  # globals.NUM_TREE_CLUSTERS[townID]
_ISARET = "601d66fd2a66b462"                         # Config.BG_SKIN_COLORS.NUM_TREE_CLUSTERS
_KASABA = "6001660c66c501"                           # Base.Main.townID
_BIT = _ISARET + _KASABA + "a62401a8"                # (işaret >> townID) & 1
_TUKET = "601d66fd2a" + _ISARET + "2401" + _KASABA + "a5a9" "61b462"  # işaret = işaret | (1 << townID)


# Haritada kamp varken halka temizlenmez (DNT-72): 0926 cleanBorderTiles'ı yalnızca yeni kamp kurulurken çağırır.
# Base.Iso.eTreasureChest (786) kampın sandığıdır, Base.Main.currentQuestProperties.spawned (6494, 16345) yeni tür görevin
# "kuruldu" işaretidir (map.currentQuestVars'tan okunur, PlayerStatus/load@81-85).
_SANDIK = "6001661c669206"
_GOREV_DURUMU = "6001660c66de32"
_KURULDU = "66d97f"


def _kosul(tuket=False, atla=None, kampsiz=False):
    """Koşul baytları. atla None ise izin yokken returnvoid; sayıysa o kadar baytlık çağrının üstünden atlar. kampsiz:
    haritada kamp varsa da izin yok sayılır."""
    parcalar = [("kod", _NORMAL_MI), ("dal", "14", "CALIS")]
    if kampsiz:
        parcalar += [("kod", _SANDIK), ("dal", "11", "YOK"),
                     ("kod", _GOREV_DURUMU + "2a"), ("dal", "12", "DURUMSUZ"), ("kod", "29" + _GOREV_DURUMU + _KURULDU),
                     ("etiket", "DURUMSUZ"), ("dal", "11", "YOK")]
    parcalar += [("kod", _BAYRAK), ("dal", "12", "YOK"), ("kod", _BIT), ("dal", "11", "YOK")]
    if tuket:
        parcalar.append(("kod", _TUKET))
    parcalar += [("dal", "10", "CALIS"), ("etiket", "YOK")]
    parcalar.append(("kod", "47") if atla is None else ("dal_bayt", "10", atla))
    parcalar.append(("etiket", "CALIS"))
    konum, etiketler, p = [], {}, 0
    for parca in parcalar:
        konum.append(p)
        if parca[0] == "etiket":
            etiketler[parca[1]] = p
        else:
            p += len(bytes.fromhex(parca[1])) + (3 if parca[0] in ("dal", "dal_bayt") else 0)
    cikti = b""
    for parca, p in zip(parcalar, konum):
        if parca[0] == "kod":
            cikti += bytes.fromhex(parca[1])
        elif parca[0] == "dal":
            cikti += bytes.fromhex(parca[1]) + struct.pack("<i", etiketler[parca[2]] - (p + 4))[:3]
        elif parca[0] == "dal_bayt":
            cikti += bytes.fromhex(parca[1]) + struct.pack("<i", parca[2])[:3]
    return cikti


KAYNAK_DONUS = _kosul()                    # spawnInitResources
KAYNAK_DONUS_SON = _kosul(tuket=True)      # spawnRemainingResources: izinle çalışınca işaret konur
KAYNAK_ATLA = _kosul(atla=7, kampsiz=True)               # spawnInit: getlex MapInitializer, callpropvoid cleanBorderTiles 0 (7 bayt)
# (ad, eski kod uzunluğu, kodun başı, ekleme yeri, eklenen)
KAYNAK_YAMALARI = (
    ("spawnRemainingResources", 837,
     bytes.fromhex("d0302400100d000094025777766304c6a19205c202d62400d724006304240063055ea80f5d084a08"), 2, KAYNAK_DONUS_SON),
    ("spawnInitResources", 672,
     bytes.fromhex("d0302400100b00003070a174d787a6c3070804d52400d62400d724006304240063055ea80f5d084a"), 2, KAYNAK_DONUS),
    ("spawnInit", 119,
     bytes.fromhex("d030607c100900002090af2630c464a5c52cdda2014f810101608d014fc10600"), 25, KAYNAK_ATLA),
)


def kaynaklari_gunde_bir(t: bytes):
    """(yeni_etiket, değişen): üç gövdeye kaynak koşulu; çapalardan biri tek değilse hiçbirine dokunmaz."""
    capalar = [(_u30_yaz(uzunluk) + bas, uzunluk, bas, yer, ek) for _, uzunluk, bas, yer, ek in KAYNAK_YAMALARI]
    if any(t.count(capa) != 1 for capa, *_ in capalar):
        return t, 0
    for capa, uzunluk, bas, yer, ek in capalar:
        t = t.replace(capa, _u30_yaz(uzunluk + len(ek)) + bas[:yer] + ek + bas[yer:])
    return t, len(capalar)


# Kendi adasındaki hikâye görevleri (prenses, hazine köyü, düşman kampı...; sahibinin bildirimi, 12.11.2026: "prenses
# görevi halen yok"). 0926 istemcisinde MapInitializer$/spawnInit@82-92 setCorrectQuest'ten hemen sonra
# spawnQuestInMap(Base.Main.currentQuestId) çağırır; 1.4.07'nin spawnInit'inde bu satır yok, spawnQuestInMap'i yalnızca
# geliştirici konsolu komutu (AdminPanel 'spawnMapQuest') çağırır: görev kampı hiç kurulmaz. spawnQuestInMap'in kendisi
# iki istemcide aynı (görev numarasına göre spawnPrincessVillage, spawnTreasureVillage...). Çağrı 0926'daki yerine,
# 1.4.07 spawnInit@73'e (setCorrectQuest'in sonucu currentQuestId'ye yazıldıktan sonra, tutorialMode denetiminden önce)
# konur. Bayt: findpropstrict spawnQuestInMap (5d b97e, çok adlı 16185), getlex Base (60 01), getproperty Main (66 0c),
# getproperty currentQuestId (66 da03, 474), callpropvoid spawnQuestInMap 1 (4f b97e 01). Eklemenin önünden arkasına
# geçen dal yok (jump@4→17, jump@39→52; sonrakiler göreli); kaynak yaması (KAYNAK_ATLA @25) uygulanmışsa da çalışır.
GOREV_CAGRISI = bytes.fromhex("5db97e" "6001" "660c" "66da03" "4fb97e01")
_GOREV_KOD = bytes.fromhex(
    "d030607c100900002090af2630c464a5c52cdda2014f810101608d014fc106006001660c608d011009000096a5ac2ab0951cb173"
    "6001660c66da0346cbb101012ad561da03d10801296001660c66c902111a00006001660c66933d120f00006001660c262ad561"
    "cf9801d1080129608d014ff69b010047")
GOREV_YERI = 73

# Kamp sayacı (DNT-68). Sahibi (14.11.2026): "prenses haritaya gelmiş ama sağ altta bu kadar şey kaldı yazmıyor; eskiden
# böyle değildi". 0926 istemcisi sayacı Base/loadMap@642-647'de Base.Gui.setVisibleTimerOgres(true) ile açar ve
# IsoEngine/Update@248-256'da kampta trol varken countdownTimerOgres.setTextOgres(trol sayısı) yazar ('N enemies alive').
# 1.4.07'de ikisi de yok; StateNormal/enter@374-384 bgBar.mcTrolls'u gizler. 1.4.07 countdownTimerOgres'u hiç kurmaz
# (0926 GuiManager/addTimer yok): setVisibleTimerOgres'in ilk satırı countdownTimerOgres.visible olduğu için sayaç boşken
# çağrı TypeError #1009 verir (Ruffle'da denendi: spawnInit'e konunca MapInitializer$/Init yarıda kaldı, her karede
# yeniden kuruldu ve bir açılışta 41 yerine 4592 trol duvarı geldi; S-86). Bu yüzden sayaç spawnInit'te kurulur
# (SAYAC_KURULUMU) ve görünürlük, sayacın boş olmadığı denetlendikten sonra setVisibleTimerOgres ile verilir (SAYAC_YAZISI).
#
# Update'te 1.4.07 @171, @185 ve @235'teki dallar 248'e gider (denetim karesi değilse, trol varsa, trol yoksa
# allTrollsDefeated'dan sonra). Eklenen kod 248'e konur:
#   kendi köyünde değilse (gameModeCurrent != NORMAL) sayaç ve mcTrolls gizlenir (komşu köyde eski sayı kalmasın);
#   yerel 2 (countTrolls; denetim karesi değilse 0) sıfırdan büyükse mcTrolls ve sayaç görünür olur, sayı yazılır;
#   trol yoksa ama sonraki kampa geri sayım sürüyorsa (CountdownTimer._currentCount > 0; DNT-72) sayaç görünür kalır.
# 248'i geçen başka dal ve istisna yok; üç dal eklenen kodun başına gider. En büyük yığın 3 (Update'inki 3).
# Çok adlar (1.4.07): Base 1, Gui 45, bgBar 148, mcTrolls 4259, countdownTimerOgres 5382, visible 34, setTextOgres 21102.


def _derle(parcalar, **dis):
    """Etiketli küçük bayt kodu: dize -> etiket, (işlem kodu, etiket) -> s24 dal, bytes -> olduğu gibi. `dis`: eklenen kodun
    ardındaki etiketler, kodun sonundan bayt uzaklığıyla."""
    yer, uzunluk = {}, 0
    for p in parcalar:
        if isinstance(p, str):
            yer[p] = uzunluk
        else:
            uzunluk += 4 if isinstance(p, tuple) else len(p)
    yer.update({ad: uzunluk + uzaklik for ad, uzaklik in dis.items()})
    cikti, uzunluk = b"", 0
    for p in parcalar:
        if isinstance(p, str):
            continue
        if isinstance(p, tuple):
            uzaklik = yer[p[1]] - (uzunluk + 4)
            p = bytes([p[0]]) + (uzaklik & 0xFFFFFF).to_bytes(3, "little")
        cikti += p
        uzunluk += len(p)
    return cikti


_GUI = bytes.fromhex("6001" "662d")                   # Base.Gui
_SAYAC = _GUI + bytes.fromhex("66862a")               # .countdownTimerOgres


# 1.4.07'de countdownTimerOgres hiç kurulmaz: 0926'daki GuiManager/addTimer@95-236 bu sürümde yok (setVisibleTimerOgres'in
# TypeError'ı da buradan: ilk satırı countdownTimerOgres.visible). spawnInit'te, boşsa, 0926'daki gibi kurulur ve
# bgBar.mcTrolls'a eklenir: new CountdownTimer(Base.Main, Base.Gui, Language.getLiteral(TIMER_CAMPAMENTO_ENEMIGO), "",
# 8388608) (StateAssault/_addCountdown@18-60 countdownAssault'u aynı biçimle kurar). Çok adlar: CountdownTimer 2563,
# Main 12, Language 11, TIMER_CAMPAMENTO_ENEMIGO 15928, getLiteral 19, addChild 46. Yığın 7'ye çıkar (spawnInit 3):
# yöntem gövdesinin max_stack'i de yükseltilir.
SAYAC_KURULUMU = _derle([
    _SAYAC_ONCE := bytes.fromhex("6001" "662d" "66862a"), (0x11, "var"),          # iftrue: zaten kuruluysa atla
    bytes.fromhex("6001662d" "5d8314" "6001660c" "6001662d" "600b600b66b87c" "461301" "2c01" "2dc107" "4a831405"
                  "61862a"),
    bytes.fromhex("6001662d66940166a321" "6001662d66862a" "4f2e01"), "var"])
SAYAC_YIGINI = 7


# Görünürlük oyunun kendi setVisibleTimerOgres'iyle (0926 ile aynı): countdownTimerOgres ve mcTrolls.cara görünür,
# "Haritadaki düşmanlar" balonu (mcTrolls.buf) her zaman gizli, yüz ırka göre kare 1/2. Sayaç SAYAC_KURULUMU ile kurulmadıysa
# (boşsa) çağrılmaz: boşken TypeError #1009 verir (S-86). Sahibi (14.11.2026, ekran görüntüsü): balon görünüyordu, kayıktı.
# 1.4.07 StateNormal/enter@374-384 kabı (bgBar.mcTrolls) gizler, 0926'da bu satır yok: gösterirken kap da açılır.
_GORUNURLUK = bytes.fromhex("4fffb90101")  # callpropvoid setVisibleTimerOgres 1 (23807)
# Görevin tanıtım penceresi (DNT-71) buradan, ekranda başka pencere yokken açılır. 0926 spawnInit@100-140 hemen açar ya da
# Günün Haberleri çıkacaksa checkStartPopup sırasına bırakır (deferredPopupQuestInfo). 1.4.07'de o sıra işlemez: günlük ödül
# (PopupNewDailyBonus) kapanınca checkForNextStartPopup'ı çağırmaz; Ruffle'da pencere bu yüzden hiç açılmadı.
# Çok adlar: PopUp 55, confirmWindow 83, deferredPopupQuestInfo 19535, openPopupQuestInfo 24334.
_MAIN = bytes.fromhex("6001660c")
_ERTELE = bytes.fromhex("61cf9801")                    # setproperty deferredPopupQuestInfo
_BEKLEYEN_PENCERE = [
    _MAIN, bytes.fromhex("66cf9801"), (0x12, "pencere_yok"),
    bytes.fromhex("60016637" "6653"), (0x11, "pencere_yok"),                         # confirmWindow açıksa bekle
    _MAIN, b"\x27", _ERTELE, bytes.fromhex("60016637" "4f8ebe0100"), "pencere_yok"]
_KAP = _GUI + bytes.fromhex("669401" "66a321")         # .bgBar.mcTrolls
# Eğitimde sayaç gizli (DNT-96): CountdownTimer/displayTime@42-80 eğitimde görünürlüğü kapatıp hemen döner, "00:00:00"
# kutusunu (_textBox) sayının kutusundan (defaultTextBox) ayırmaz; her karede yeniden açınca ikisi üst üste yazılıyordu.
#
# Eğitimin gerçek sonu (DNT-95). completed_tutorial 15'te bitmez: TutorialMain/endTutorial@97 15'i yollar, ardından "Hedefler"
# bölümü 31. adıma dek sürer (Base/checkTutorialStep14). Tek kesin son TutorialMain$/chopTree@129'daki tutorialMode = false.
# Main.tutorial yalnızca bu oturumda eğitim başladıysa doludur (Base/tutorialCheck@123): eğitim bitmiş ve ekranda pencere
# yokken bir kez ExternalInterface.call("TUTORIAL_COMPLETED") denir ve alan boşaltılır (eğitimi bitmiş köyde de boştur).
# Uygulama tam ekrana bunu duyunca geçer. Çok adlar: tutorial 273; dize 4766.
_EGITIM_BITTI = [
    _MAIN, bytes.fromhex("669102"), (0x12, "egitim_yok"),
    bytes.fromhex("60016637" "6653"), (0x11, "egitim_yok"),                          # confirmWindow açıksa bekle
    bytes.fromhex("608402" "2c9e25" "4fdd0301"), _MAIN, bytes.fromhex("20" "619102"), "egitim_yok"]
SAYAC_YAZISI = _derle(
    [bytes.fromhex(_NORMAL_MI), (0x14, "gizle"),      # ifne: kendi köyünde değilse gizle
     _MAIN, bytes.fromhex("66c902"), (0x12, "normal"),  # iffalse tutorialMode: eğitim değilse gizleme atlanır
     "gizle", _SAYAC, (0x12, "son"),                           # iffalse: sayaç kurulmamışsa dokunma
     _GUI, b"\x27", _GORUNURLUK, (0x10, "son"),      # Gui.setVisibleTimerOgres(false)
     "normal", *_EGITIM_BITTI, *_BEKLEYEN_PENCERE,
     _SAYAC, (0x12, "son"),                           # sayaç kurulmamışsa bitir
     b"\xd2\x24\x00", (0x17, "goster"),              # getlocal_2, pushbyte 0, ifgt: trol varsa göster
     _SAYAC, bytes.fromhex("66980d" "2400"), (0x0E, "son"),  # _currentCount (1688) > 0 değilse geri sayım yok: bitir
     _KAP, b"\x66\x22", (0x11, "son"),               # geri sayım zaten görünüyorsa her karede yeniden yazma
     "goster", _GUI, b"\x26", _GORUNURLUK,           # Gui.setVisibleTimerOgres(true)
     _KAP, b"\x26\x61\x22",                         # bgBar.mcTrolls.visible = true (StateNormal/enter gizler)
     b"\xd2\x24\x00", (0x0E, "son"),                # yalnızca trol varken
     _SAYAC, b"\xd2", bytes.fromhex("4feea40101"),   # sayac.setTextOgres(trol)
     "son"])
_GUNCELLE_KOD = bytes.fromhex(
    "d03020101100009404c20363040802c203c3026304c304288026d52400d62080cb12d724006304d066a2128263051012"
    "00000962056204238026d5d1d066fa124ff3080132050411e7ffff08050804d066fa122432a42400ab2a120900002960"
    "01660c66f76a762a120b0000296001661c66920620ab962a120e0000296001661c66920666bd022400ab2a121c000010"
    "09000021d3abc0c026d6d7d2296001660c66c201609c01669b02ab12490000d046b54b0073d6d224000d3b0000600166"
    "2d66862a24004feea40101604266a30180cb12d7604266a30120ab2a110b000029604266a3019660b602b31209000060"
    "01660c4fda910100d066fa122446a42400ab2a12200000296001660c66c201609c01669b02100d0000d79204c2030802"
    "28d376c202c1ab12060000d04fbf9d0100d066fa122455a42400141500006001661c608d016001661c66cf0246a76201"
    "61c93dd02a630466fa129163056204620561fa120805080447")
SAYI_YERI = 248


# Kamp bir kez kurulur, bitince sonraki kampa 4 saat (Config.TIMER_OGRES_VILLAGE 14400) sayılır (DNT-72). 0926
# MapInitializer$/Init@892-1148:
#     kalan = Base.Gui.countdownTimerOgres.setTimerOgres();
#     if (kalan == 0 && Iso.eTreasureChest == null && (currentQuestProperties == null || !currentQuestProperties.spawned))
#         spawnInit();                        // yeni kamp, ardından tanıtım penceresi (0926 spawnInit@100-140, DNT-71)
#     else if (kalan == 0) { Quest.setMapQuest(currentQuestId); Quest.prepareInit(); }   // yarım kalan kamp sürer
# 1.4.07 Init@462 spawnInit'i her açılışta çağırır: kamp her F5'te baştan kuruluyor, öldürülen troller geri geliyordu.
# spawnInit'i süre dolunca CountdownTimer/onCompleteOgres@35 da çağırır, bu yüzden kural spawnInit'in içine konur.
# setTimerOgres (20143) kalanı map.timestampLastTreasure'dan hesaplar, sayacı yeniden başlatır ve kalanı döndürür (@21-232).
# Yeni kamptan önce currentQuestProperties boşaltılır (MapInitializer$/loadNextQuest@17-35 gibi): biten görevin "spawned"
# işareti kalırsa CustomQuestNew/checkQuestState yeni görevi kurulmuş ve bitmiş sayardı. Blok 1.4.07'nin kalan
# "showNews ise deferredPopupQuestInfo = true" satırlarını atlar: pencere yalnızca yeni kampta açılır. Yeni kampta @110'a
# (spawnRemainingIdleTrolls: boşta gezen trolleri tamamlar), ötekilerde doğrudan @118'e (returnvoid) gidilir; yoksa her
# açılışta ölen trollerin yerine yenisi gelirdi (Ruffle'da 7 trol kalan köy 25'e çıktı).
# 0926'dan bilerek ayrılan yer: eski tür görevlerde (Quest$/setMapQuest@1067-1190: prenses, hazine köyü...) 0926 sayfa her
# yenilendiğinde kampı bir kez baştan kurardı (olderQuestSpawned); burada kayıttaki kamp sürer, öldürülenler ölü kalır.
# Çok adlar: Quest 66, tutorialMode 329, prepareInit 594, setMapQuest 1226, deferredPopupQuestInfo 19535.
KAMP_KURALI = _derle([
    _SAYAC, bytes.fromhex("46af9d0100" "2400"), (0x14, "son"),                       # kalan != 0: geri sayım sürüyor
    bytes.fromhex(_SANDIK), (0x11, "suruyor"),
    bytes.fromhex(_GOREV_DURUMU), b"\x2a", (0x12, "durumsuz"), b"\x29", bytes.fromhex(_GOREV_DURUMU + _KURULDU),
    "durumsuz", (0x11, "suruyor"),
    _MAIN, b"\x20", bytes.fromhex("61de32"),                                         # currentQuestProperties = null
    GOREV_CAGRISI,
    _MAIN, bytes.fromhex("66c902"), (0x11, "yeni"),                                  # eğitimde pencere yok
    _MAIN, b"\x26", _ERTELE,                                                         # pencereyi IsoEngine/Update açar
    "yeni", (0x10, "BITIS_YENI"),                                                    # @110: boşta gezen troller tamamlanır
    "suruyor", bytes.fromhex("6042" "6001660c66da03" "4fca0901" "6042" "4fd20400"),   # Quest.setMapQuest(id), prepareInit()
    "son", (0x10, "BITIS")], BITIS_YENI=110 - GOREV_YERI, BITIS=118 - GOREV_YERI)


def hikaye_gorevini_kur(t: bytes):
    """(yeni_etiket, değişen): spawnInit'e kamp kuralı ve spawnQuestInMap çağrısı; gövde (yamasız ya da kaynak yamalı) tek değilse dokunmaz."""
    ek = SAYAC_KURULUMU + KAMP_KURALI
    adaylar = [_GOREV_KOD[:25] + KAYNAK_ATLA + _GOREV_KOD[25:], _GOREV_KOD]
    for kod in adaylar:
        capa = _u30_yaz(len(kod)) + kod
        if t.count(capa) == 1:
            i = t.index(capa)
            # gövde başlığı: yöntem, max_stack 3, local_count 2, init_scope, max_scope, kod uzunluğu (hepsi tek bayt)
            if t[i - 4:i - 2] != b"\x03\x02":
                return t, 0
            yer = GOREV_YERI + (len(kod) - len(_GOREV_KOD))
            yeni = _u30_yaz(len(kod) + len(ek)) + kod[:yer] + ek + kod[yer:]
            return t[:i - 4] + bytes([SAYAC_YIGINI]) + t[i - 3:i] + yeni + t[i + len(capa):], 1
    return t, 0


# Hikâye görevinin tanıtım penceresi (DNT-71): "BÖLÜM 1: ...", resim ve görev metni. Pencere sınıfı (PopupQuestInfo2) 1.4.07'de
# duruyor ve openPopupTreasure onu TYPE_END (1) ile açıyor; PopupManager/openPopupQuestInfo'nun gövdesi ise boşaltılmış
# (yalnızca returnvoid). 0926'daki gövde openPopupTreasure ile aynıdır, yalnızca tür TYPE_START (0) olur. Gövde 1.4.07'nin
# kendi openPopupTreasure'ından alınır (karartma atlamaları çıkarılmış hâli).
# Gövde başlığı: yöntem 1412 (840b), max_stack, local_count 1, init_scope 4, max_scope 5.
_PENCERE_BOS = bytes.fromhex("840b" "01010405" "03" "d03047")
_BOY = bytes.fromhex("6001660c464e00")                 # Base.Main.getStage()
PENCERE_KOD = _derle([
    bytes.fromhex("d030" "d06653" "20"), (0x13, "acik_yok"),                          # confirmWindow == null
    bytes.fromhex("60d701" "d06653" "6007" "87" "4f6101"), "acik_yok",                # PopupUtils.closeWindow(açık pencere)
    _GUI, bytes.fromhex("4fb20200"), _GUI, _GUI, bytes.fromhex("4fbe0201"),           # resetWindow(), addGuiCover(Gui)
    bytes.fromhex("d0d066d601" "5de43e"),                                             # popupLayer, new PopupQuestInfo2(
    _BOY, bytes.fromhex("66ba01" "2402a3"), _BOY, bytes.fromhex("66c901" "2402a3"), b"\x24\x00",  # en / 2, boy / 2, TYPE_START)
    bytes.fromhex("4ae43e03" "462e01" "6153" "47")])
_PENCERE_DOLU = bytes.fromhex("840b" "06010405") + _u30_yaz(len(PENCERE_KOD)) + PENCERE_KOD


def gorev_penceresi(t: bytes):
    """(yeni_etiket, değişen): görev tanıtım penceresinin gövdesi (DNT-71); boş gövde tek değilse dokunmaz."""
    if t.count(_PENCERE_BOS) != 1:
        return t, 0
    return t.replace(_PENCERE_BOS, _PENCERE_DOLU), 1


# Tam ekran boyu (DNT-70). Sahibi: tam ekranda menüler eski videodaki gibi değil. Oyun tam ekran olayında NO_SCALE'e geçip
# menüleri Base/getStageDimensions'ın verdiği boya göre dizer (StateNormal/setFullScreen@51-58). getStageDimensions@59-67
# tam ekranda stage.fullScreenWidth/Height okur; Ruffle 0.7.1'de bu iki alıcı taslak ("Encountered stub: Stage.fullScreenWidth
# getter"): menüler ekranın kenarına değil, ortadaki bir kutuya dizildi (Ruffle'da görüldü). NO_SCALE'de stageWidth/Height
# tam ekranın gerçek boyudur: aynı uzunlukta çok adla değiştirilir (fullScreenWidth 18101 → stageWidth 28860,
# fullScreenHeight 17418 → stageHeight 28861; dördü de 4 bayt u30), dallar kaymaz.
_EKRAN_BOYU_KOD = bytes.fromhex(
    "d03020100900002a87aaa5a72321afa280bb0ad5100900002087afc12b74a0b375d0464e0080bb0ad5d166ae0f60961066f213141300002cad01"
    "d166b58d012cb001d1668a88015502482cad01601d66d3582cb001601d669768550248")
EKRAN_BOYU_DEGISIMI = ((bytes.fromhex("d166b58d01"), bytes.fromhex("d166bce101")),   # getlocal_1, getproperty
                       (bytes.fromhex("d1668a8801"), bytes.fromhex("d166bde101")))


def tam_ekran_boyu(t: bytes):
    """(yeni_etiket, değişen): getStageDimensions tam ekranda stageWidth/Height okur (DNT-70); gövde tek değilse dokunmaz."""
    capa = _u30_yaz(len(_EKRAN_BOYU_KOD)) + _EKRAN_BOYU_KOD
    if t.count(capa) != 1:
        return t, 0
    yeni = _EKRAN_BOYU_KOD
    for eski, yerine in EKRAN_BOYU_DEGISIMI:
        assert yeni.count(eski) == 1 and len(eski) == len(yerine)
        yeni = yeni.replace(eski, yerine)
    return t.replace(capa, _u30_yaz(len(yeni)) + yeni), 1


# Tam ekran dizilimi (DNT-95), telefonda görülen iki kusur:
# 1) "Hedefler" (MissionPopup) üst köşeye kaçıyordu: adjustToScreen@52-62 tam ekranda y = boy/2 - boy/2 = 0 verir; Gui o sırada
#    525'ten boy-125'e iner, altı çubuğu 50 yukarıdan başlar (setFullScreen@68-76, @280-285). Olağan dizilimde y 300 olduğuna göre
#    çubukla aynı aralık 300 + 50 = 350'dir. Ek @208'de (initproperty y'den önce): y'yi atar, kaydırma (yerel 2) varsa 350, yoksa 300.
# 2) Açık pencerenin karartması (Gui.buttonCover) eski ekran boyunda kalıyordu: setFullScreen'in sonunda varsa oyunun kendi
#    adjustCover'ı yeniden çağrılır (addGuiCover@140 gibi). Çok adlar: buttonCover 1036, adjustCover 17236.
# 3) Köyün kenarları boş kalıyordu (DNT-98): IsoElement/checkVisible ekranın dışında kalan binayı, ağacı ve çimen parçasını
#    gizler; ekran boyu değişince kimse yeniden sormaz. 760x600'de yüklenenler tam ekranda, harita kaydırılana kadar görünmedi
#    (telefondaki beyaz köşe de gizli kalmış bir çimen parçası). İki dizilimin de çağırdığı Base/centerBuildings'in sonunda,
#    köy kurulmuşsa oyunun kendi setZoom(currentZoom, false)'u çağrılır: ölçek aynı kalır, her parçanın görünürlüğü yenilenir.
_GORUNENLERI_YENILE = _derle([
    *(x for ad in (650, 1457, 192) for x in (b"\xd0\x66" + _u30_yaz(ad), (0x12, "son"))),   # buildingOutline, -Highlight, -Array
    b"\xd0\xd0\x66" + _u30_yaz(220) + b"\x27\x4f" + _u30_yaz(925) + b"\x02", "son"])        # setZoom(currentZoom, false)
DIZILIM_YAMALARI = (
    (106, 3260371481, 105, _GORUNENLERI_YENILE, 4),
    (211, 1945792182, 208, _derle([b"\x29\xd2", (0x12, "olagan"), bytes.fromhex("25de02"), (0x10, "son"),
                                   "olagan", bytes.fromhex("25ac02"), "son"]), 4),
    (396, 3309056744, 395, _derle([_GUI, bytes.fromhex("668c08"), (0x12, "son"), _GUI, _GUI, bytes.fromhex("4fd48601" "01"),
                                   "son"]), 4))


# Ekran boyu değişince uygulama tam ekranı kapatıp açar, oyun yeniden dizilir. Olağan dizilime dönüş (setNormalScreen@69-81)
# Gui.x sıfırsa hiçbir şey yapmadan çıkar; sahne tam 760 genişse (katlanır telefon, bölünmüş ekran) üst menüler her dizilişte
# biraz daha kayar. Koşul "x > 0" yerine "x > -1" olur: @72 pushbyte 0 → -1.
_OLAGAN_DIZILIM = (568, 3183531843, 72)


def tam_ekran_dizilimi(t: bytes):
    """(yeni_etiket, değişen): "Hedefler" ve karartma tam ekranda yerinde, diziliş yinelenebilir (DNT-95)."""
    boy, ozet, yer = _OLAGAN_DIZILIM
    p = _ozetle_bul(t, boy, ozet)
    if p is None:
        return t, 0
    p += len(_u30_yaz(boy)) + yer
    return _ekleri_koy(t[:p] + b"\xff" + t[p + 1:], DIZILIM_YAMALARI)


# Eğitimde bina yeri (DNT-97). Base/mouseUsed@1249-1271 (10. adım, ev) ve @1293-1315 (19. adım, tarla) dokunulan kare tam
# (55,55) ya da (52,44) değilse hiçbir şey yapmadan döner; gölge parmağın yukarısında durduğu için gösterilen yeşil alana
# dokununca ev kurulmuyordu (denendi). Dönmek yerine kare, eğitimin gösterdiği kare yapılır: yerel 1 = y * EI_MAP_WIDTH + x.
_KARE_KURALI = "6207 24%02x ab962a 11070000 29 6208 24%02x ab96 12010000 47"
_KARE = "601d6645 24%02x a2 24%02x a0 73 d5"
EGITIM_KARELERI = ((55, 55), (52, 44))                 # x, y


def egitim_karesi(t: bytes):
    """(yeni_etiket, değişen): eğitimde ev ve tarla, nereye dokunulursa dokunulsun gösterilen yere kurulur (DNT-97)."""
    eskiler = [bytes.fromhex(_KARE_KURALI % k) for k in EGITIM_KARELERI]
    if any(t.count(e) != 1 for e in eskiler):
        return t, 0
    for eski, (x, y) in zip(eskiler, EGITIM_KARELERI):
        t = t.replace(eski, bytes.fromhex(_KARE % (y, x)).ljust(len(eski), b"\x02"))
    return t, 1


# Oyunun kendi tam ekran düğmesi (dişli menüsü; GuiManager/toggleFullscreen@162-215: displayState NORMAL değilse NORMAL,
# değilse FULL_SCREEN). Ruffle 0.7.1'de ActionScript'in açtığı tam ekranda oyuna tam ekran olayı gelmiyor: oyun EXACT_FIT'te
# kalıp arayüzü geriyor (Ruffle'da görüldü, 14.11.2026). Sayfanın açtığı tam ekranda olay geliyor ve menüler doğru diziliyor.
# Bu yüzden iki atama ExternalInterface.call("toggleFullscreen") ile değiştirilir; sayfa (templates/js/oyun.js
# window.toggleFullscreen) tam ekranı kendi yolundan açar ya da kapatır. Bayt: getlex ExternalInterface (60 8402, Base/gotoCash
# @41 ile aynı), pushstring "toggleFullscreen" (2c d14e, dize 10065), callpropvoid call 1 (4f dd03 01); kalan 46 bayt nop
# (02). @178 ve @198'deki iki dal bu bölgenin içinde kalır; @218 returnvoid ve öncesi (bf/bfo simgeleri) değişmez.
_TAM_EKRAN_DUGMESI_KOD = bytes.fromhex(
    "d030600110090000aa23859557a5adb0a0660c66c902762a11210000296001660c66f502600266d80cab2a110e0000296001660c66f50260"
    "0266d30eab2a11160000296001660c100900001cb3a27457acd027a1668905762a12090000296001660c66f80f961201000047d066820666"
    "b762d066820666b76266d5059661d50510090000d2d1c6a928b0a2ab85d066820666fe62d066820666fe6266d5059661d5056001660c464e"
    "0066ae0f609610669b02131400006001660c464e00609610669b0261ae0f101000006001660c464e0060961066f21361ae0f47")
TAM_EKRAN_BOLGESI = (162, 218)
TAM_EKRAN_CAGRISI = bytes.fromhex("608402" "2cd14e" "4fdd0301")


def tam_ekran_dugmesi(t: bytes):
    """(yeni_etiket, değişen): dişli menüsündeki tam ekran düğmesi sayfanın tam ekranını çağırır (DNT-70)."""
    capa = _u30_yaz(len(_TAM_EKRAN_DUGMESI_KOD)) + _TAM_EKRAN_DUGMESI_KOD
    if t.count(capa) != 1:
        return t, 0
    bas, son = TAM_EKRAN_BOLGESI
    yeni = (_TAM_EKRAN_DUGMESI_KOD[:bas] + TAM_EKRAN_CAGRISI + bytes([0x02]) * (son - bas - len(TAM_EKRAN_CAGRISI))
            + _TAM_EKRAN_DUGMESI_KOD[son:])
    return t.replace(capa, _u30_yaz(len(yeni)) + yeni), 1


def kamp_sayaci(t: bytes):
    """(yeni_etiket, değişen): IsoEngine/Update'e kalan trol sayısını sayaca yazan satır (DNT-68); gövde tek değilse
    dokunmaz."""
    capa = _u30_yaz(len(_GUNCELLE_KOD)) + _GUNCELLE_KOD
    if t.count(capa) != 1:
        return t, 0
    yeni = _GUNCELLE_KOD[:SAYI_YERI] + SAYAC_YAZISI + _GUNCELLE_KOD[SAYI_YERI:]
    return t.replace(capa, _u30_yaz(len(yeni)) + yeni), 1


# Dart ve ikinci kasaba menüsü (DNT-73) ile dünya menüsündeki hayatta kalma düğmesi (DNT-78). Düğmeler, resimleri ve
# pencereleri 1.4.07'de duruyor; createButtonsHerramientas onları gizler ya da bağlamaz, çubuğun (bgBar) çiziminde de oyunlar
# düğmesi (gamesButton) x 870'e, menüsü (iconMenuGames) x 837'ye itilmiş (oyun 760 geniş). Düğmeleri bağlayan kod 0926
# GuiManager/createButtonsHerramientas@894-911 ve @1031-1072 (survivalButton), @1201-1292 (iconMenuGames). Oyunlar düğmesi
# eski yerine (726) konamaz: 1.4.07'nin genişleyen BUILD düğmesinin (642…749) üstüne biner (Ruffle'da görüldü). Bunun yerine
# menüsü dünya menüsünün (iconMenuWorld) soluna, onun çocuğu olarak konur; dünya simgesiyle açılır, onunla kapanır.
# Ek, yöntemin son returnvoid'inden (@1455) öncedir; @1421'deki dal ekin başına düşer.
# iconMenuGames'in çocukları (DefineSprite 169, derinlik sırasıyla): 0 zemin, 1 herramientaDarts, 2 herramientaSelectorMundo,
# 3 dartsText, 4 txtSelectorMundo. "herramientaDarts" ve "dartsText" adları 1.4.07'nin ad tablosunda olmadığı için
# getChildAt ile alınırlar. Çok adlar: iconMenuGames 5133, iconMenuWorld 635, survivalButton 25664, survivalText 28390,
# getChildAt 178, addChild 46, addEventListener 20, MouseEvent 16 (CLICK 74, MOUSE_OVER 240, MOUSE_OUT 239), x 23, y 22,
# abrirDarts 25898, abrirSelectorMundo 23912, openPopupSurvival 25666, showTooltipWorld 11324, removeTooltipWorld 10170,
# TextFieldUtil 24, setHTML 26, Language 11, getLiteral 19, ICON_MENU_GAME_DARTS 14266, ICON_MENU_WORLD_SURVIVAL 17350.
def _oku(ad):
    return b"\x66" + _u30_yaz(ad)  # getproperty


def _dinle(nesne, olay, islev):
    """nesne.addEventListener(MouseEvent.olay, this.islev)"""
    return nesne + b"\x60\x10" + _oku(olay) + b"\xd0" + _oku(islev) + b"\x4f\x14\x02"


def _yazi(nesne, ad):
    """TextFieldUtil.setHTML(nesne, Language.getLiteral(Language.ad))"""
    return b"\x60\x18" + nesne + b"\x60\x0b\x60\x0b" + _oku(ad) + b"\x46\x13\x01" + b"\x4f\x1a\x02"


_CUBUK = b"\xd0" + _oku(148)                             # this.bgBar
_OYUN_MENUSU = _CUBUK + _oku(5133)
_DUNYA_MENUSU = _CUBUK + _oku(635)
_HAYATTA_KALMA = _DUNYA_MENUSU + _oku(25664)
_HAYATTA_KALMA_YAZISI = _DUNYA_MENUSU + _oku(28390)
_GORUNUR = b"\x61\x22"                                   # setproperty visible
OYUN_MENUSU_X, OYUN_MENUSU_Y = -70, -71                  # dünya menüsüne göre: solunda, altı çubuğun üstünde


def _cocuk(n):
    return _OYUN_MENUSU + b"\x24" + bytes([n]) + b"\x46" + _u30_yaz(178) + b"\x01"


DUGME_EKI = b"".join((
    _OYUN_MENUSU, b"\x24", bytes([OYUN_MENUSU_X & 255]), b"\x61\x17", _OYUN_MENUSU, b"\x24", bytes([OYUN_MENUSU_Y & 255]), b"\x61\x16",
    _DUNYA_MENUSU, _OYUN_MENUSU, b"\x4f\x2e\x01",         # iconMenuWorld.addChild(iconMenuGames)
    _dinle(_cocuk(1), 74, 25898), _dinle(_cocuk(2), 74, 23912), _yazi(_cocuk(3), 14266),
    _HAYATTA_KALMA, b"\x26", _GORUNUR, _HAYATTA_KALMA_YAZISI, b"\x26", _GORUNUR,
    _dinle(_HAYATTA_KALMA, 74, 25666), _dinle(_HAYATTA_KALMA, 240, 11324), _dinle(_HAYATTA_KALMA, 239, 10170),
    _yazi(_HAYATTA_KALMA_YAZISI, 17350)))
DUGME_EKI_YERI = 1455
# openWorldMenu@61-69 oyun menüsünü gizler (0926'da ayrı menüydü); dünya menüsünün içinde olduğu için sonda yine görünür olur.
OYUN_MENUSU_EKI = _OYUN_MENUSU + b"\x26" + _GORUNUR
OYUN_MENUSU_YERI = 120                                   # SIG_WORLD_BUTTON_CLICKED.dispatch'ten önce; @97 buraya atlar
# Kasaba seçici (PopupRaceSelector) TownManager.hasSecondTown() ile maps.length'e bakar; TownManager.init(maps)'i 0926'da da
# 1.4.07'de de çağıran yok (maps null: "TypeError #1009 … TownManager$/hasSecondTown", Ruffle'da görüldü). Pencere açılmadan
# önce sunucunun yolladığı playerInfo.maps (oyun/oyuncu.py; her kasabanın ırkı, getSecondRace maps[1].r okur) verilir.
# Çok adlar: TownManager 1889, init 228, Player 41, playerInfo 1057, maps 8480.
KASABA_EKI = b"\x60" + _u30_yaz(1889) + b"\x60\x01" + _oku(41) + _oku(1057) + _oku(8480) + b"\x4f" + _u30_yaz(228) + b"\x01"
# (gövde boyu, crc32, ek yeri, ek, gereken max_stack); gövdeler uzun olduğu için tamamı yerine özeti yazılı
DUGME_YAMALARI = ((1456, 823342014, DUGME_EKI_YERI, DUGME_EKI, 6), (131, 535431860, OYUN_MENUSU_YERI, OYUN_MENUSU_EKI, 2),
                  (35, 4043657853, 2, KASABA_EKI, 2))


def _ozetle_bul(t: bytes, boy: int, ozet: int):
    """Boyu ve crc32'si verilen yöntem gövdesinin (uzunluk alanı dahil) başladığı yer; tek değilse None."""
    bas = _u30_yaz(boy) + b"\xd0\x30"  # getlocal_0, pushscope
    yerler, p = [], t.find(bas)
    while p >= 0:
        kod = p + len(bas) - 2
        if zlib.crc32(t[kod:kod + boy]) == ozet:
            yerler.append(p)
        p = t.find(bas, p + 1)
    return yerler[0] if len(yerler) == 1 else None


def _ekleri_koy(t: bytes, tablo):
    """Tablodaki her gövdeye ekini koyar: (yeni_etiket, değişen). Gövdelerden biri beklenen değilse hiçbirine dokunmaz."""
    if any(_ozetle_bul(t, boy, ozet) is None for boy, ozet, *_ in tablo):
        return t, 0
    for boy, ozet, yer, ek, yigin in tablo:
        p = _ozetle_bul(t, boy, ozet)
        kod = p + len(_u30_yaz(boy))
        # gövde başlığı: max_stack, local_count, init_scope_depth, max_scope_depth (hepsi tek bayt)
        baslik = bytes([max(yigin, t[p - 4])]) + t[p - 3:p]
        t = t[:p - 4] + baslik + _u30_yaz(boy + len(ek)) + t[kod:kod + yer] + ek + t[kod + yer:]
    return t, len(tablo)


def gizli_dugmeleri_ac(t: bytes):
    """(yeni_etiket, değişen): dart/ikinci kasaba menüsü ve hayatta kalma düğmesi (DNT-73, DNT-78)."""
    return _ekleri_koy(t, DUGME_YAMALARI)


# Savunma düzeni penceresi (PopUpBattleOptions → set_strategy; DNT-79). 0926'da dünya haritasındaki btnArmy açardı
# (ExplorationsManager/doArmy); 1.4.07 o haritayı kurmuyor. PvP penceresinin alt sırasına (saldırı günlüğü, sıralama) oyunun
# aynı düğmesinden (NewButtonTall + ButtonGenericTall) bir üçüncüsü konur; sığsın diye sıra sola kayar (pencere kökü 0,0
# ortada, sol kenar -368, yeşil "Düşman ara" düğmesi 71'den başlar, düğme 134 geniş). Ek, kurucunun son returnvoid'inden (@360)
# önce; @350'deki dal ekin başına düşer. Tıklamayı istemcide hiç çağrılmayan, herkese açık Base/onDeactivate(Event) karşılar;
# kapanınca PvP penceresi yeniden açılır (PopupPvp/openAttackLog@17-26 da böyle yapar). Pencere kayıttaki düzeni gösterir:
# Base/processAttacks@1700-1713 privateState.strategy'yi Main.defensiveStrategy'ye yazar.
# Çok adlar: NewButtonTall 2393, ButtonGenericTall 768, btnAttackLog 11818, btnRanking 13758, scaleX 137, scaleY 152, Main 12,
# onDeactivate 23653, PopUp 55, openPopupBattleOptions 22545, openPopupPvp 7844, POPUP_OPCIONES_BATALLA_ESTRATEGIA 10112.
SAVUNMA_X = (-284, -145, -6)                             # saldırı günlüğü, sıralama, savunma


def _bul(ad):
    return b"\x60" + _u30_yaz(ad)  # getlex


def _kisa(n):
    return b"\x25" + _u30_yaz(n & 0xFFFFFFFF)  # pushshort


SAVUNMA_EKI = b"".join((
    _bul(11818), _kisa(SAVUNMA_X[0]), b"\x61\x17", _bul(13758), _kisa(SAVUNMA_X[1]), b"\x61\x17",
    b"\x5d", _u30_yaz(768),                                                          # new ButtonGenericTall(
    b"\xd0\x5d", _u30_yaz(2393), b"\x4a", _u30_yaz(2393), b"\x00\x46\x2e\x01",        #   addChild(new NewButtonTall())
    b"\x2a", _kisa(SAVUNMA_X[2]), b"\x61\x17", b"\x2a", _bul(13758), _oku(22), b"\x61\x16",
    b"\x2a", _bul(13758), _oku(137), b"\x61", _u30_yaz(137), b"\x2a", _bul(13758), _oku(152), b"\x61", _u30_yaz(152),
    _dinle(b"\x2a", 74, 23653).replace(b"\xd0" + _oku(23653), b"\x60\x01" + _oku(12) + _oku(23653)),
    b"\x60\x0b\x60\x0b", _oku(10112), b"\x46\x13\x01", b"\x4a", _u30_yaz(768), b"\x02\x29"))  #   Language.getLiteral(…))
SAVUNMA_AC = (b"\x60\x01" + _oku(55)) * 2 + _oku(7844) + b"\x4f" + _u30_yaz(22545) + b"\x01\x47"
SAVUNMA_YAMALARI = ((361, 3049163715, 360, SAVUNMA_EKI, 5), (22, 2342984288, 2, SAVUNMA_AC, 2))


def savunma_dugmesi(t: bytes):
    """(yeni_etiket, değişen): PvP penceresinde savunma düzeni düğmesi (DNT-79)."""
    return _ekleri_koy(t, SAVUNMA_YAMALARI)


# Eğitim bitince "BEDAVA YAVRU EJDER!" penceresi (DNT-77): Base/checkAfterTutorialPopup@20-61 onu Config.POPUP_CHOOSE_YOUR_DRAGON
# doğruysa açar. Değer 0926'da true (Config sınıf kurucusu @1883-1887), 1.4.07'de false (@2002-2006). Çok ad 12134.
_EJDERHA_SECIMI = b"\x5e" + _u30_yaz(12134) + b"%s\x61" + _u30_yaz(12134)


def ejderha_secimini_ac(t: bytes):
    """(yeni_etiket, değişen): POPUP_CHOOSE_YOUR_DRAGON = true; atama tek yerde değilse dokunmaz."""
    if t.count(_EJDERHA_SECIMI % b"\x27") != 1:
        return t, 0
    return t.replace(_EJDERHA_SECIMI % b"\x27", _EJDERHA_SECIMI % b"\x26"), 1


# Harita kurulmadan binalar işlemesin (DNT-88). Base/onTimerProgressiveAdd haritayı karelere bölerek kurar; saniyelik
# onTimerHouseTick bu sırada da binaları işletir (IsoElement/tick). tick@110-156 bunu durdurur, ama eğitimde değil:
#     if (!tutorialMode && gameModeCurrent == NORMAL && !initedContainedUnits) return;
# Eğitimi bitmemiş köy yavaş kurulursa (tablet) ağaç ve taşlar o arada "toplanıp" silinir: bedava seviye, ardından
# setChildIndex RangeError #2006. Kalan binaların mc'si boş kalır; SAYAC_KURULUMU'nun kurduğu CountdownTimer
# (checkForActives) boş mc'de TypeError #1009 verir, MapInitializer$/Init her karede baştan döner ve ekran bomboş kalır.
# 1) "!tutorialMode" (getlex Base, Main, tutorialMode, not: 8 bayt) yerine pushtrue ve nop: kural eğitimde de geçerli.
#    initedContainedUnits'i MapInitializer$/Init@413 eğitimde de kurar.
_ISLEME_KURALI = bytes.fromhex(
    "d066bd0211010000476001660c66c902962a120f0000296001660c66c201609c01669b02ab2a12090000296001660c66b8499612010000"
    "47609406")
_EGITIM_DEGIL = bytes.fromhex("6001660c66c90296")
# 2) checkForActives döngüsü boş mc'yi "etkin sayaç yok" sayar. @67'deki dalın atladığı 14 ölü bayta sığar, dallar kaymaz:
#    öğe = nextvalue; if (!öğe.mc) → @140 (return false).
_ETKIN_SAYAC_KOD = bytes.fromhex(
    "d03020100e00000804c20473a2937063049403940382d5240082d66001660c66c00182d724006304100c0000c204a0c204b192022aacd6b0d382"
    "630510450000096205100e00009203a282630485756204c304080462042382d5d166901566ca17d066f643af2a1210000029d166901566854e"
    "d166901566ca17b01104000010020000264832050411b4ffff080508042748")
_DONGU = (65, 90)                                      # getlocal 5 … setlocal_1
_DONGU_KODU = bytes.fromhex("6205" "6204" "23" "82" "d5" "d1" "669015")
_DONGU_CIKISI = 140


def yarim_haritayi_koru(t: bytes):
    """(yeni_etiket, değişen): harita kurulmadan binalar işlemez, sayaç yarım haritada çökmez (DNT-88)."""
    capa = _u30_yaz(len(_ETKIN_SAYAC_KOD)) + _ETKIN_SAYAC_KOD
    if t.count(_ISLEME_KURALI) != 1 or t.count(capa) != 1:
        return t, 0
    kural = _ISLEME_KURALI.replace(_EGITIM_DEGIL, b"\x26" + b"\x02" * (len(_EGITIM_DEGIL) - 1))
    bas, son = _DONGU
    dal = bas + len(_DONGU_KODU) + 4
    dongu = _DONGU_KODU + b"\x12" + (_DONGU_CIKISI - dal).to_bytes(3, "little") + b"\x02" * (son - dal)
    kod = _ETKIN_SAYAC_KOD[:bas] + dongu + _ETKIN_SAYAC_KOD[son:]
    return t.replace(_ISLEME_KURALI, kural).replace(capa, _u30_yaz(len(kod)) + kod), 1


def turkcelestir(veri: bytes, sozluk=None):
    """SWF baytlarını alır, (yeni_swf_baytları, değişen_alan_sayısı) döndürür."""
    sozluk = _sozluk() if sozluk is None else sozluk
    govde = _govde(veri)
    etiketler = list(_etiketler(govde))
    degisim, eslemeler, eski_fontlar, yeni_fontlar = _fontlari_tamamla(govde, etiketler)
    statik = sozluk.get("statik_yazilar", {})
    as3 = sozluk.get("as3_dizeleri", {})
    sozluk = sozluk.get("metin_alanlari", sozluk)
    cikti = []
    degisen = 0
    for kod, bas, son, baslik_bas in etiketler:
        if kod is None:
            cikti.append(govde[bas:son])
            continue
        if baslik_bas in degisim:
            cikti.append(degisim[baslik_bas])
            continue
        if ("bolge", bas) in degisim:
            t = degisim[("bolge", bas)]
            cikti.append(_baslik(kod, len(t)) + t)
            continue
        if kod == DO_ABC:
            t, sayi = abc_dizelerini_degistir(govde[bas:son], as3) if as3 else (govde[bas:son], 0)
            t, kaldirilan = buyutmeyi_kaldir(t)
            t, komsu = komsudan_komsuya(t)
            t, kaynak = kaynaklari_gunde_bir(t)
            t, gorev = hikaye_gorevini_kur(t)
            t, sayac = kamp_sayaci(t)
            t, pencere = gorev_penceresi(t)
            t, ekran = tam_ekran_boyu(t)
            t, dugme = tam_ekran_dugmesi(t)
            t, gizli = gizli_dugmeleri_ac(t)
            t, ejderha = ejderha_secimini_ac(t)
            t, savunma = savunma_dugmesi(t)
            t, yarim = yarim_haritayi_koru(t)
            t, dizilim = tam_ekran_dizilimi(t)
            t, kare = egitim_karesi(t)
            if sayi or kaldirilan or komsu or kaynak or gorev or sayac or pencere or ekran or dugme or gizli or ejderha or savunma or yarim or dizilim or kare:
                cikti.append(_baslik(kod, len(t)) + t)
                degisen += sayi + kaldirilan + komsu + kaynak + gorev + sayac + pencere + ekran + dugme + gizli + ejderha + savunma + yarim + dizilim + kare
                continue
        if kod in (swf_font.DEFINE_TEXT, swf_font.DEFINE_TEXT2):
            t = govde[bas:son]
            onek, kayitlar = swf_font.metin_kayitlari(t, kod)
            satirlar = swf_font.metni_coz(kayitlar, eski_fontlar)
            ceviri = statik.get("|".join(satirlar)) if satirlar else None
            yeni = swf_font.metni_degistir(kayitlar, eski_fontlar, yeni_fontlar, ceviri.split("|")) if ceviri else None
            if yeni:
                t = swf_font.metin_yaz(onek, yeni)
                degisen += 1
            elif eslemeler:
                t = swf_font.metin_yaz(onek, swf_font.glifleri_esle(kayitlar, eslemeler))
            cikti.append(_baslik(kod, len(t)) + t)
            continue
        if kod == 37:
            t = govde[bas:son]
            konum = _metin_konumu(t)
            if konum:
                m_bas, m_son, html_mi = konum
                metin = t[m_bas:m_son].decode("utf-8", "replace")
                ceviri = sozluk.get(anahtar(metin))
                if ceviri:
                    yeni_metin = _html_degistir(metin, ceviri) if html_mi else ceviri
                    t = t[:m_bas] + yeni_metin.encode("utf-8") + t[m_son:]
                    t = _yazi_tipini_uydur(t, ceviri, yeni_fontlar)
                    t = alani_genislet(t, yeni_metin, yeni_fontlar)
                    cikti.append(_baslik(kod, len(t)) + t)
                    degisen += 1
                    continue
        cikti.append(govde[baslik_bas:son])
    yeni_govde = b"".join(cikti)
    basluk = b"CWS" + veri[3:4] + struct.pack("<I", len(yeni_govde) + 8)
    return basluk + zlib.compress(yeni_govde, 6), degisen


def onbellekli_turkcelestir(kaynak_yol: str, onbellek_klasoru: str) -> str:
    """Yamalanmış SWF'yi önbellekte üretir ve yolunu döndürür.

    Kaynak dosya veya sözlük değişince yeniden üretilir.
    """
    with open(kaynak_yol, "rb") as f:
        veri = f.read()
    ozet = hashlib.sha1(veri + YAMA_SURUMU)
    for yol in [SOZLUK] + [os.path.join(ASSETS_DIR, "fonts", ad) for ad in TR_FONTLARI]:
        if os.path.exists(yol):
            with open(yol, "rb") as f:
                ozet.update(f.read())
    ad = os.path.splitext(os.path.basename(kaynak_yol))[0]
    hedef = os.path.join(onbellek_klasoru, f"{ad}.tr-{ozet.hexdigest()[:12]}.swf")
    with _URETIM_KILIDI:  # aynı anda gelen istekler dosyayı iki kez üretmesin
        if not os.path.exists(hedef):
            os.makedirs(onbellek_klasoru, exist_ok=True)
            yeni, degisen = turkcelestir(veri)
            fd, gecici = tempfile.mkstemp(dir=onbellek_klasoru, suffix=".tmp")
            with os.fdopen(fd, "wb") as f:
                f.write(yeni)
            os.replace(gecici, hedef)
            print(f" [+] {ad}.swf Turkcelestirildi ({degisen} metin alani)")
            _eskileri_sil(onbellek_klasoru, ad, hedef)
    return hedef


def _eskileri_sil(klasor, ad, kalacak):
    """Aynı SWF'nin önceki sözlükle üretilmiş kopyaları (her biri ~4 MB) birikmesin (TRA-06, DNT-38). Yalnızca
    `<ad>.tr-<12 hex>.swf`; başka SWF'lerin kopyalarına dokunulmaz. Silinemeyen (ör. Windows'ta açık) dosya kalır."""
    desen = re.compile(re.escape(ad) + r"\.tr-[0-9a-f]{12}\.swf")
    for dosya in os.listdir(klasor):
        yol = os.path.join(klasor, dosya)
        if desen.fullmatch(dosya) and yol != kalacak:
            try:
                os.remove(yol)
            except OSError as hata:
                print(f" ! Eski Turkce SWF silinemedi ({dosya}): {hata}")
