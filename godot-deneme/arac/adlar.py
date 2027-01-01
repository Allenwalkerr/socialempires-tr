"""adlar.py > adlar.json: eşya no -> [çizim, Türkçe ad, en, boy, tür, hız]; oyunun kendi ayarından."""
import contextlib
import json
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, KOK)
os.chdir(KOK)
with contextlib.redirect_stdout(sys.stderr):
    from oyun import config
    ayar = config.get_client_game_config("tr")
print(json.dumps({x["id"]: [x["img_name"], x["name"], int(x["width"]), int(x["height"]), x["type"],
                            int(x["velocity"] or 0)] for x in ayar["items"]}, ensure_ascii=False))
