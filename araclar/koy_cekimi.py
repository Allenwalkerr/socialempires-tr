"""Ana ekranın arkasındaki canlı köy filmi (mobil/app/src/main/res/raw/koy.mp4) nasıl çekildi.

Film çizilmedi: oyunun kendi binaları ve birlikleriyle bir köy dizildi, oyun onu gerçekten açtı, motor (mobil/masaustu)
menüler gizliyken kare kare kaydetti.

1. python araclar/koy_cekimi.py kur <eğitimi bitmiş kayıt.save.json> <kayıt klasörü>   köyü kurar (yeni kimlikle)
2. SE_KAYIT_DIZINI=<kayıt klasörü> python araclar/koy_cekimi.py sun                    menüsüz sunucu
3. mobil/masaustu ile 1920×1200'de açılır, köy oturunca `kayit <boru> 480 30` (ham RGBA) ffmpeg'e verilir.
4. Döngü: birbirine en çok benzeyen iki kare aranır (231 ve 465; farkları ardışık iki karenin farkından küçük), arası
   kesilir: ffmpeg -vf trim=start_frame=231:end_frame=465 -c:v libx264 -crf 23 -pix_fmt yuv420p -movflags +faststart
İlk kare koy.webp'dir (film açılana kadar ve film oynamazsa görünür).
"""

import json
import os
import random
import runpy
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
KIMLIK = "aaaaaaaa-0000-4000-8000-000000000004"
X0, Y0, B = 42, 42, 26  # surun üst köşesi ve kenar uzunluğu


def oku(*yol):
    with open(os.path.join(KOK, *yol), encoding="utf-8") as f:
        return json.load(f)


def dizilis(g):
    """[[bina, x, y, yön, zaman, 0]]: sur, kale, binalar, tarlalar, ordu, ejderhalar ve orman."""
    R = random.Random(7)
    esya, dolu = [], {}

    def koy(i, u, v, yon=0):
        o = g[i]
        w, h = (1, 1) if o["type"] == "u" else (int(o["width"]), int(o["height"]))
        kareler = [(u + a, v + b) for a in range(w) for b in range(h)]
        if any(k in dolu for k in kareler) or not (0 <= X0 + u < 100 and 0 <= Y0 + v < 100):
            return
        if o["type"] != "u":
            dolu.update(dict.fromkeys(kareler, i))
        esya.append([i, X0 + u, Y0 + v, yon, int(time.time()), 0])

    # sur
    for n in range(B):
        for (u,v) in((n,0),(0,n)):
            if (u,v) in dolu: continue
            if n in(6,13,20,25,0): koy(32,u,v)
            else: koy(195,u,v)
    yol = set()
    L=[(469,8,6),(470,2,11),(343,2,4),(53,10,1),(197,12,15),(189,17,10),(140,7,17),(389,16,16),(60,22,8),(178,3,22),(61,22,13),
    (137,20,17),(136,13,21),(7,2,18),(7,17,24),(370,24,18),(179,11,19),(24,8,23),(46,25,13),
    (139,22,3),(223,16,3),(266,9,26),(262,17,5),(256,28,8),(228,26,4),(47,20,21),(10,4,29)]
    for i,u,v in L: koy(i,u,v)
    T=[200,8,9,377,201,10]
    for a in range(3):
        for b in range(3): koy(T[(a*2+b)%6],13+a*2,30+b*2,b)
    for a in range(3):
        for b in range(3): koy(T[(a+b*2+1)%6],2+b*2,26+a*2,a+1)
    for n in range(4):
        koy([4,3,1503,4][n],22+n*2,24); koy([3,1503,4,3][n],22+n*2,27); koy([4,3,4,1503][n],22+n*2,30)
    for n in range(5): koy([3,1503,4,3,4][n],29,11+n*2)
    for k in [(9,13),(10,13),(11,13),(12,13),(9,14),(10,14),(11,14),(14,13),(14,14),(15,13)]: yol.add(k)
    for n in range(6): koy(514,10+n%3,13+n//3); koy(539,16+n%3,14+n//3)
    for n in range(4): koy(655,14+n%2,11+n//2)
    for (i,u,v) in [(714,15,7),(684,7,14),(713,20,6),(603,23,22),(603,20,24),(560,12,12),(500,15,19),(501,14,19),(500,14,18),(501,11,22),(502,8,21),(534,10,16),(500,12,25),(504,8,30),(505,9,31),(504,10,30),(501,20,26),(500,21,26),(502,21,16),(501,5,25),(618,13,12)]: koy(i,u,v)
    # orman ve çiçek
    bos=lambda u,v:(u,v) not in dolu
    AG=[19,20,21,108,19,20,21,108,20]; RENK=[100,101,103,104,105,106]
    for s in range(-22,58):
        for d in range(-28,29):
            if (s+d)%2: continue
            u,v=(s+d)//2,(s-d)//2
            if not bos(u,v) or (u,v) in yol: continue
            r=R.random()
            if 0<u<32 and 0<v<32:
                if r<.13: koy(R.choice([62,63,65,66]),u,v)
                elif r<.15: koy(R.choice(RENK),u,v)
            elif r<.95:
                kume=(((u+50)//5)*7+((v+50)//5)*13)%9
                koy(R.choice([RENK[kume%6],RENK[(kume+1)%6]]) if kume<4 and R.random()<.85 else R.choice(AG),u,v)
    return esya


def kur(kaynak, klasor):
    ayar = oku("config", "game_config_4399.json")
    with open(kaynak, encoding="utf-8") as f:
        t = json.load(f)
    p = t["playerInfo"]
    p.update(pid=KIMLIK, name="Koy", map_names=["Koy"], map_sizes=[0])
    m = oku("villages", "Arthur32.json")["maps"][0]
    simdi = int(time.time())
    m.update(items=dizilis({int(x["id"]): x for x in ayar["items"]}), expansions=list(range(1, 26)), timestamp=simdi,
             timestampLastTreasure=simdi)
    t["maps"] = [m]
    bitmis = [int(x["id"]) for x in ayar["missions"]]  # görev penceresi çıkmasın
    t["privateState"].update(completedMissions=bitmis, rewardedMissions=bitmis[:])
    with open(os.path.join(klasor, KIMLIK + ".save.json"), "w", encoding="utf-8") as f:
        json.dump(t, f)
    print(KIMLIK, len(m["items"]))


def sun():
    """Sunucu; oyun tam ekrana geçince arayüzünü gizler (Gui.visible = false)."""
    from oyun import swf_yama as s
    gizle = s._GUI + b"\x27\x61\x22"
    s.DIZILIM_YAMALARI = tuple((boy, ozet, yer, ek + gizle if boy == 396 else ek, n)
                               for boy, ozet, yer, ek, n in s.DIZILIM_YAMALARI)
    s.YAMA_SURUMU += b"cekim"
    os.chdir(KOK)
    sys.argv = ["server.py"]
    runpy.run_path("server.py", run_name="__main__")


if __name__ == "__main__":
    kur(*sys.argv[2:4]) if sys.argv[1] == "kur" else sun()
