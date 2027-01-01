#!/usr/bin/env bash
# Oyunun eğitimini baştan sona (31 adım) gerçek dokunuşlarla oynar: düzen hatası eğitim bitip oyun tam ekrana geçerken
# çıkıyordu (DNT-95). Komutları `se_masaustu`nun girdisine yazar; son satırlar ekranı telefon boyuna açar ve çeker.
# Kullanım: bash mobil/masaustu/egitim.sh <resim.png> | se_masaustu <giriş.json> ... 1140 900 1.5
# Başarı: araç çıktısında TUTORIAL_COMPLETED tam bir kez görünür ve resimde menüler ekranın kenarlarındadır.
echo "bekle 6000"
while read -r x y ms; do
  echo "dokun $((x * 3 / 2)) $((y * 3 / 2))"; echo "bekle $ms"
done <<'L'
540 152 2000
330 260 2000
260 540 4000
437 350 2000
265 412 2500
137 380 9000
137 380 2500
700 512 2500
163 255 2500
438 427 12000
432 385 2500
206 128 14000
45 455 2500
700 512 2500
450 267 2500
505 427 3500
45 455 2500
408 462 3000
265 220 2500
260 540 4500
187 297 2500
567 150 9000
567 155 4500
45 455 2500
408 462 3000
377 358 2500
250 185 3500
225 145 12000
L
echo "resim ${1%.png}-seviye.png"     # "SEVİYE 2" penceresi; kapatılınca oyun TUTORIAL_COMPLETED der
echo "dokun 1035 103"; echo "bekle 3000"
echo "boyut 2000 900 1.5"
echo "tam 1"
echo "bekle 6000"
echo "resim $1"
