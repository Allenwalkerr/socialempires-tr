# Köy ekranı ve sonraki adımlar: sahibinin isteği (2 Ocak 2027)

Sözleri, olduğu gibi:

> Ordu bölümünü şu düzeltmeyle onaylıyorum: yapılar rafta belirgin biçimde büyüsün, üstlerindeki boş tahta azalsın. Trol rafının düzelmiş görüntüsünü de at.
> Sonra şu sırayla git, her adımda görüntü atıp onayımı bekle:
> 1. **Köy ekranı:** Gönderdiğim son tasarım.
> 2. **Dükkânın diğer bölümleri:** Ordu'nun düzeniyle.
> 3. **Eski pencereler:** Menü, Pazar, Kampanyalar, Birlik Paketleri ve Birlik takımları önce, kalanlar sonra. Yenilerin tomar başlığı, çerçevesi ve düğmeleri kullanılsın, resimlerin arkasındaki beyaz kareler kalksın.
> 4. **Boş durumlar:** Söyleyecek tek cümle varsa büyük pencere değil, resimli küçük pencere aç. Ne zaman açılacağını veya ne yapılacağını yaz. Ruh Kazanı'nda birlikler pencerenin içinden seçilebilsin, özgün oyunda nasıl çalıştığına bak.
>
> Ayrıca: Hava Durumu'nda 'Bozkır' kodda NIEVE, yani kar. Özgün Türkçe metinden gelmiyorsa 'Karlı' yap, diğer adları da resimleriyle karşılaştır. Hasar/Güç, XP/tecrübe, birlik/birim için tek söz seç, her yerde onu kullan. Yalnızca boş gördüğün pencereleri dolu veriyle de aç ve dene. Pencere açıkken 7-9 FPS görünüyor. Nedenini ölç. Arkadaki köy her karede yeniden çiziliyorsa durdur. Gerçek tablette denemek için APK hazırla. Oyun kurallarına, fiyatlara ve kayıtlara dokunma.

Aynı günün sonraki isteği pencerelerin sırasını değiştirdi: `docs/gorev/PENCERE_SAHNELERI.md` (önce yalnız 1. grup).

## Köy ekranının tasarımı (resimden)

- Kutu yok. Üstte koyu geçiş: solda yıldız içinde seviye, ad ve altında ince XP çizgisi; sağda altın, odun, taş, erzak, ince çizgi, nakit, nüfus.
- Sağda Ödül, Görevler (sayı), Depo (sayı); altta pazar yapısı ve ahşap "Dükkân" düğmesi.
- Yapı seçilince solda altta büyük resmi, adı, altın renkli durumu ve simgeler. Birlik seçilince canı, saldırı, savunma, menzil, hız. Seçilen haritada ışıklı çizgiyle çevrili.
- Seçili bir şey yoksa altta bir şey yok.

Resimde yeri olmayanlar: **Menü** yıldıza ya da ada dokununca açılır; **Ordu** (ekrandaki askerlerin hepsini seçer) bir birlik seçiliyken değerlerin sağındadır; **FPS** gizlidir, Menü'den açılır.
