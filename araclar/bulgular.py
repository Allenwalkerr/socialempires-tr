"""Görev kitabının bulgu kaydı: açık işler docs/gorev/BULGULAR.json'da, kapananlar BULGULAR-ARSIV.json'da durur.

    python araclar/bulgular.py                açık işler, satır başına bir madde (oturum başında okunur)
    python araclar/bulgular.py DNT-95 KAR-08  maddelerin tamamı
    python araclar/bulgular.py --ara yedek    iki dosyada arama
    python araclar/bulgular.py --arsivle      kapanan maddeleri arşive, yeniden açılanları geri taşır
"""

import json
import os
import re
import sys

KITAP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "gorev")
ACIK = os.path.join(KITAP, "BULGULAR.json")
ARSIV = os.path.join(KITAP, "BULGULAR-ARSIV.json")
KAPALI = ("duzeltildi", "curutuldu", "karar_verildi")
ONEM = {"Yüksek": 0, "Orta": 1, "Düşük": 2}


def oku(yol):
    with open(yol, encoding="utf-8") as f:
        return json.load(f)


def yaz(yol, veri):
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
        f.write("\n")


def hepsi():
    return oku(ACIK)["maddeler"] + oku(ARSIV)["maddeler"]


def liste():
    veri = oku(ACIK)
    d = veri["devam_noktasi"]
    satirlar = [f"Devam: {d['madde']} ({d['faz']}). {d['sonraki_adim']}", ""]
    for m in sorted(veri["maddeler"], key=lambda m: (ONEM[m["onem"]], m["durum"], m["id"])):
        baslik = m["baslik"] if len(m["baslik"]) <= 110 else m["baslik"][:109] + "…"
        satirlar.append(f"{m['id']} {m['onem']} {m['durum']} {m['pr'] or '-'}: {baslik}")
    return "\n".join(satirlar)


def ayir(acik, arsiv):
    """Maddeleri duruma göre iki dosyaya dağıtır; sırayı korur, hiçbir maddeyi düşürmez."""
    tumu = arsiv["maddeler"] + acik["maddeler"]
    acik["maddeler"] = [m for m in tumu if m["durum"] not in KAPALI]
    arsiv["maddeler"] = [m for m in tumu if m["durum"] in KAPALI]


def main(argv):
    if not argv:
        print(liste())
    elif argv[0] == "--arsivle":
        acik, arsiv = oku(ACIK), oku(ARSIV)
        ayir(acik, arsiv)
        yaz(ARSIV, arsiv)  # önce arşiv: yarıda kalırsa madde iki yerde olur, kaybolmaz; test_gorev.py yakalar
        yaz(ACIK, acik)
        print(f"açık {len(acik['maddeler'])}, arşiv {len(arsiv['maddeler'])}")
    elif argv[0] == "--ara" and len(argv) > 1:
        desen = re.compile(" ".join(argv[1:]), re.I)
        for m in hepsi():
            if desen.search(json.dumps(m, ensure_ascii=False)):
                print(f"{m['id']} {m['durum']} {m['pr'] or '-'}: {m['baslik']}")
    else:
        print(json.dumps([m for m in hepsi() if m["id"] in argv], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows konsolu cp1254 (S-26)
    main(sys.argv[1:])
