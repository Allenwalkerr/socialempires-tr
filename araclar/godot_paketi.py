"""Godot istemcisini (godot/) mobil uygulamaya girecek tek dosyaya çevirir: mobil/app/build/godot/koy.pck

Yazı tipi ve pencere resimleri depodaki yerlerinden godot/varlik/ altına kopyalanır (o klasör depoya girmez). Oyun çizimi
girmez: onları uygulamanın içindeki sunucu indirip çevirir (oyun/godot.py).

Kullanım: python araclar/godot_paketi.py <Godot 4.8 dosyası>
"""

import os
import shutil
import subprocess
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GODOT = os.path.join(KOK, "godot")
VARLIKLAR = {
    "yazi.ttf": ("mobil", "app", "src", "main", "res", "font", "baloo_kalin.ttf"),
    "beyaz-hap.png": ("templates", "img", "oyun", "beyaz-hap.png"),
}
AYAR = """[preset.0]
name="Android"
platform="Android"
runnable=true
export_filter="all_resources"
include_filter=""
exclude_filter="betik/dene.gd"

[preset.0.options]
"""


def hazirla(motor, cikti=os.path.join(KOK, "mobil", "app", "build", "godot", "koy.pck")):
    os.makedirs(os.path.join(GODOT, "varlik"), exist_ok=True)
    for ad, yol in VARLIKLAR.items():
        shutil.copyfile(os.path.join(KOK, *yol), os.path.join(GODOT, "varlik", ad))
    with open(os.path.join(GODOT, "export_presets.cfg"), "w", encoding="utf-8") as d:
        d.write(AYAR)
    os.makedirs(os.path.dirname(cikti), exist_ok=True)
    if os.path.exists(cikti):
        os.remove(cikti)
    for adim in (["--import"], ["--export-pack", "Android", cikti]):
        s = subprocess.run([motor, "--headless", "--path", GODOT, *adim], capture_output=True, text=True, timeout=300)
        if "SCRIPT ERROR" in s.stderr or "Parse Error" in s.stderr:
            raise SystemExit(s.stderr)
    if not os.path.isfile(cikti):  # Godot dışa aktarma hatasında da 0 ile çıkabilir
        raise SystemExit("Paket üretilmedi:\n" + s.stdout + s.stderr)
    return cikti


if __name__ == "__main__":
    yol = hazirla(os.path.abspath(sys.argv[1]))
    print(yol, os.path.getsize(yol))
