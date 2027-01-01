package io.github.lahmacunveayran.socialempires.oyun

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.lahmacunveayran.socialempires.Api
import io.github.lahmacunveayran.socialempires.ArayuzBoyu
import io.github.lahmacunveayran.socialempires.Ayarlar
import io.github.lahmacunveayran.socialempires.Giris
import io.github.lahmacunveayran.socialempires.KADEMELER
import io.github.lahmacunveayran.socialempires.R
import io.github.lahmacunveayran.socialempires.arayuz.Arthur
import io.github.lahmacunveayran.socialempires.arayuz.Cubuk
import io.github.lahmacunveayran.socialempires.arayuz.Dugme
import io.github.lahmacunveayran.socialempires.arayuz.EgitimCevresi
import io.github.lahmacunveayran.socialempires.arayuz.Kart
import io.github.lahmacunveayran.socialempires.arayuz.Olcekli
import io.github.lahmacunveayran.socialempires.arayuz.OyunResmi
import io.github.lahmacunveayran.socialempires.arayuz.OyunYazisi
import io.github.lahmacunveayran.socialempires.arayuz.Pencere
import io.github.lahmacunveayran.socialempires.arayuz.Renk
import io.github.lahmacunveayran.socialempires.arayuz.SURUCULER
import io.github.lahmacunveayran.socialempires.arayuz.SayfaPenceresi
import io.github.lahmacunveayran.socialempires.arayuz.Secim
import io.github.lahmacunveayran.socialempires.arayuz.Tomar
import io.github.lahmacunveayran.socialempires.arayuz.VARLIK
import io.github.lahmacunveayran.socialempires.arayuz.Yazi
import io.github.lahmacunveayran.socialempires.arayuz.dokuzParca
import io.github.lahmacunveayran.socialempires.arayuz.sayi
import io.github.lahmacunveayran.socialempires.nesneler
import kotlinx.coroutines.delay
import org.json.JSONObject
import java.io.IOException
import kotlin.math.roundToInt

enum class Sayfa(val baslik: String) {
    MENU("Menü"), YOKKEN("Sen Yokken"), HABERLER("Diyar Haberleri"), KURSU("Şeref Kürsüsü"),
    TURNUVA("Haftalık Turnuva"), AYARLAR("Ayarlar"), HAZINE("Hazine"),
}

class OyunDurumu {
    var giris: Giris? = null
    var yuklendi by mutableStateOf(false)
    var hata by mutableStateOf<String?>(null)
    var sayfa by mutableStateOf<Sayfa?>(null)
    var hiz by mutableDoubleStateOf(0.0)
    var hizGoster by mutableStateOf(false)
    var olcum = ""

    fun ac(s: Sayfa) {
        sayfa = s
    }

    /** Geri tuşu: oyunda menüyü açar, alt sayfada menüye döner, menüde kapatır. */
    fun geri() {
        sayfa = when (sayfa) {
            null -> Sayfa.MENU
            Sayfa.MENU, Sayfa.HAZINE -> null
            else -> Sayfa.MENU
        }
    }
}

interface OyunIslemleri {
    fun kademe(sira: Int)
    fun otomatik(acik: Boolean)
    fun arayuz(boy: ArayuzBoyu)
    fun ses(yuzde: Int)
    fun yedekAl()
    fun cik()
    fun yenidenAc()
    fun bildir(yazi: String)
}

@Composable
fun OyunUstu(durum: OyunDurumu, ayarlar: Ayarlar, islemler: OyunIslemleri) = Olcekli {
    Box(Modifier.fillMaxSize()) {
        AnimatedVisibility(!durum.yuklendi && durum.hata == null, exit = fadeOut(tween(700))) { YuklemePerdesi(durum) }
        if (durum.hizGoster && durum.yuklendi) {
            OyunYazisi("${durum.hiz.roundToInt()} kare/sn", Modifier.align(Alignment.BottomCenter).padding(4.dp), boy = 13.sp)
        }
        durum.sayfa?.let { MenuPenceresi(it, durum, ayarlar, islemler) }
        durum.hata?.let { hata ->
            Karartma { }
            Pencere(Modifier.align(Alignment.Center).widthIn(max = 620.dp)) {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    OyunYazisi("Oyun durdu", boy = 24.sp)
                    Yazi("Oyun yaptıklarını anında kaydeder; yeniden açınca kaldığın yerden sürer.", hiza = TextAlign.Center)
                    Yazi(hata, boy = 12.sp, renk = Renk.soluk, satir = 4)
                    Dugme("Yeniden Aç", Modifier.fillMaxWidth(0.7f), boy = 20.sp, tikla = islemler::yenidenAc)
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Dugme("Öteki sürücüyle aç", ikincil = true, boy = 15.sp) {
                            ayarlar.vulkan = !ayarlar.vulkan
                            islemler.yenidenAc()
                        }
                        Dugme("Çık", ikincil = true, boy = 15.sp, tikla = islemler::cik)
                    }
                }
            }
        }
    }
}

@Composable
private fun Karartma(kapat: () -> Unit) = Box(
    Modifier.fillMaxSize().background(Color(0x99000000)).clickable(remember { MutableInteractionSource() }, null, onClick = kapat),
)

private val NASIHATLER = listOf(
    "Haritayı parmağınla sürükle; yakınlaşmak için iki parmağını aç.",
    "Menüyü açmak için geri tuşuna bas ya da ekranın kenarından kaydır.",
    "Uygulamayı kapatsan da diyar yaşamaya devam eder.",
    "Yazılar küçük geliyorsa Ayarlar'dan arayüz boyunu büyüt.",
    "Arada bir Menü'den yedek almayı unutma.",
)

/** Yüklenirken dönen tablolar: oyunun kendi görev ve olay resimleri. */
private val TABLOLAR = listOf(
    R.drawable.tablo_ejderha, R.drawable.tablo_hazine, R.drawable.tablo_buyuculer, R.drawable.tablo_iblis,
    R.drawable.tablo_gemi, R.drawable.tablo_viking, R.drawable.tablo_agac, R.drawable.tablo_gecitler,
    R.drawable.tablo_kralice, R.drawable.tablo_yeti, R.drawable.tablo_pagoda, R.drawable.tablo_savunma,
)

@Composable
private fun YuklemePerdesi(durum: OyunDurumu) {
    var saniye by remember { mutableIntStateOf(0) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(1000)
            saniye++
        }
    }
    val ilk = remember { TABLOLAR.indices.random() }
    val doluluk by animateFloatAsState(1f - 1f / (1f + saniye / 12f), tween(1000, easing = LinearEasing), label = "cubuk")
    Box(Modifier.fillMaxSize().clickable(remember { MutableInteractionSource() }, null) { }) {
        EgitimCevresi()
        Row(Modifier.fillMaxSize().padding(horizontal = 28.dp, vertical = 16.dp), Arrangement.spacedBy(8.dp), Alignment.Bottom) {
            Column(Modifier.weight(0.7f).fillMaxHeight(), Arrangement.spacedBy(8.dp, Alignment.CenterVertically), Alignment.CenterHorizontally) {
                Box(Modifier.weight(1f, fill = false).fillMaxWidth(), Alignment.Center) { Box(Modifier.aspectRatio(1.72f, matchHeightConstraintsFirst = true)) {
                    Pencere(Modifier.fillMaxSize().padding(top = 16.dp), PaddingValues(start = 17.dp, end = 21.dp, top = 17.dp, bottom = 19.dp)) {
                        Crossfade((ilk + saniye / 7) % TABLOLAR.size, Modifier.fillMaxSize().clipToBounds(), tween(900), label = "tablo") { Tablo(TABLOLAR[it]) }
                    }
                    Tomar(durum.giris?.imparatorluk?.ad ?: "", Modifier.align(Alignment.TopCenter).widthIn(min = 240.dp))
                } }
                // Süre bilinmez; çubuk yavaşlayarak ilerler ve harita kurulunca perde kalkar
                Cubuk(doluluk, Modifier.fillMaxWidth(0.9f), "Diyarına varılıyor…")
            }
            Arthur(NASIHATLER[(saniye / 7) % NASIHATLER.size], Modifier.weight(0.3f).fillMaxHeight())
        }
    }
}

/** Tablonun içinde ağır ağır gezinen bakış. */
@Composable
private fun Tablo(resim: Int) {
    val yol = remember { Animatable(0f) }
    LaunchedEffect(Unit) { yol.animateTo(1f, tween(9000, easing = LinearEasing)) }
    Image(painterResource(resim), null, Modifier.fillMaxSize().graphicsLayer {
        val o = 1.04f + 0.12f * yol.value
        scaleX = o
        scaleY = o
        translationX = size.width * 0.03f * (1 - 2 * yol.value)
    }, contentScale = ContentScale.Crop)
}

@Composable
private fun MenuPenceresi(sayfa: Sayfa, durum: OyunDurumu, ayarlar: Ayarlar, islemler: OyunIslemleri) {
    Box(Modifier.fillMaxSize()) {
        Karartma { durum.sayfa = null }
        SayfaPenceresi(
            sayfa.baslik, { durum.sayfa = null },
            Modifier.align(Alignment.Center).fillMaxHeight(0.96f).widthIn(max = 820.dp).fillMaxWidth(0.88f),
            if (sayfa == Sayfa.MENU || sayfa == Sayfa.HAZINE) null else durum::geri,
        ) {
            when (sayfa) {
                Sayfa.MENU -> Menu(durum, islemler)
                Sayfa.YOKKEN -> Yokken(durum.giris?.yokken)
                Sayfa.HABERLER -> Haberler()
                Sayfa.KURSU -> Kursu()
                Sayfa.TURNUVA -> Turnuva()
                Sayfa.AYARLAR -> AyarSayfasi(durum, ayarlar, islemler)
                Sayfa.HAZINE -> Hazine()
            }
        }
    }
}

@Composable
private fun Menu(durum: OyunDurumu, islemler: OyunIslemleri) {
    val kartlar = buildList<Triple<Int, String, () -> Unit>> {
        if (durum.giris?.yokken != null) add(Triple(R.drawable.tablo_ordu, Sayfa.YOKKEN.baslik) { durum.ac(Sayfa.YOKKEN) })
        add(Triple(R.drawable.tablo_muttefik, "Haberler") { durum.ac(Sayfa.HABERLER) })
        add(Triple(R.drawable.tablo_savunma, "Şeref Kürsüsü") { durum.ac(Sayfa.KURSU) })
        add(Triple(R.drawable.tablo_kupa, "Turnuva") { durum.ac(Sayfa.TURNUVA) })
        add(Triple(R.drawable.tablo_hazine, "Hazine") { durum.ac(Sayfa.HAZINE) })
        add(Triple(R.drawable.tablo_buyuculer, "Ayarlar") { durum.ac(Sayfa.AYARLAR) })
        add(Triple(R.drawable.tablo_sandik, "Yedek Al", islemler::yedekAl))
        add(Triple(R.drawable.tablo_gemi, "Ana Ekran", islemler::cik))
    }
    kartlar.chunked(4).forEach { sira ->
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(10.dp)) {
            sira.forEach { (tablo, ad, ac) -> Kart(tablo, ad, Modifier.weight(1f), ac) }
            repeat(4 - sira.size) { Spacer(Modifier.weight(1f)) }
        }
    }
}

@Composable
private fun Satir(resim: String, icerik: @Composable RowScope.() -> Unit) = Row(
    Modifier.fillMaxWidth().dokuzParca(R.drawable.beyaz_hap, 9, 8.dp).padding(horizontal = 10.dp, vertical = 7.dp),
    Arrangement.spacedBy(10.dp), Alignment.CenterVertically,
) {
    OyunResmi(resim, Modifier.size(40.dp), ContentScale.Crop)
    icerik()
}

private const val ARTHUR = VARLIK + "images_new/thumbrey.jpg"
private const val KALKAN = VARLIK + "externalized/popup_elements/popup_pvp/red_shield.png"

@Composable
private fun Yokken(o: JSONObject?) {
    if (o == null) return Yazi("Sen yokken diyarda kayda değer bir şey olmadı.")
    Yazi("Ayrı kaldığın süre: ${o.optString("sure")}", kalin = true)
    if (o.optInt("akin") > 0) Satir(KALKAN) {
        Yazi("${o.optInt("akin")} akına uğradın, ${o.optInt("puskurtulen")} tanesini püskürttün." +
            (if (o.optInt("kayip") > 0) " Kaybedilen: ${sayi(o.optInt("kayip"))} altın." else "") +
            (if (o.optInt("savunma_odulu") > 0) " Savunma ödülü: ${sayi(o.optInt("savunma_odulu"))} altın." else ""))
    }
    o.optJSONArray("akinlar").nesneler().forEach { a ->
        Satir(KALKAN) { Yazi("${a.optString("tarih")} · ${a.optString("rakip")}: ${if (a.optBoolean("zafer")) "püskürtüldü" else "yağmaladı"}") }
    }
    for ((alan, baslik) in listOf("egitim" to "Eğitimi bitti", "uretim" to "Üretimi hazır")) {
        o.optJSONArray(alan).nesneler().forEach { e ->
            val resim = e.optString("resim")
            Satir(if (resim.isEmpty()) ARTHUR else "${VARLIK}buildingthumbs/$resim.jpg") {
                Yazi("$baslik: ${e.optInt("adet")} ${e.optString("ad")}")
            }
        }
    }
    o.optJSONArray("haberler").nesneler().forEach { h -> Satir(ARTHUR) { Yazi("${h.optString("saat")} · ${h.optString("metin")}") } }
}

/** Sunucudan okunan sayfa: gelene kadar kısa bilgi, olmazsa nedeni. */
@Composable
private fun Okunan(yol: String, yenile: Long? = null, icerik: @Composable (JSONObject) -> Unit) {
    var veri by remember { mutableStateOf<JSONObject?>(null) }
    var hata by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(yol) {
        do {
            try {
                veri = Api.json(yol)
                hata = null
            } catch (h: IOException) {
                hata = h.message
            }
            delay(yenile ?: 0)
        } while (yenile != null)
    }
    val v = veri
    if (v != null) icerik(v) else Yazi(hata ?: "Ulaklar yolda…")
}

@Composable
private fun Haberler() = Okunan("/dunya/olaylar?sonra=0", 15_000) { o ->
    val olaylar = o.getJSONArray("olaylar").nesneler().takeLast(40).asReversed()
    if (olaylar.isEmpty()) Yazi("Diyarda henüz haber yok.")
    olaylar.forEach { h ->
        val resim = h.optString("resim")
        Satir(if (resim.startsWith("/")) resim else ARTHUR) { Yazi(h.optString("metin")) }
    }
}

@Composable
private fun Siralama(satirlar: List<JSONObject>, deger: (JSONObject) -> String) = satirlar.forEachIndexed { i, o ->
    Satir(o.optString("resim")) {
        OyunYazisi("${o.optInt("sira", i + 1)}", Modifier.width(30.dp), renk = Renk.altin)
        Yazi(o.optString("ad"), Modifier.weight(1f), kalin = o.optBoolean("ben"), renk = if (o.optBoolean("ben")) Renk.muhur else Renk.murekkep, satir = 1)
        Yazi(deger(o), kalin = true)
    }
}

@Composable
private fun Kursu() = Okunan("/dunya/kursu") { o ->
    val ilk = o.getJSONArray("ilk").nesneler()
    val ben = o.optJSONObject("ben")
    Siralama(if (ben == null || ilk.any { it.optBoolean("ben") }) ilk else ilk + ben.put("ben", true)) { "${it.optInt("seviye")}. seviye" }
}

@Composable
private fun Turnuva() = Okunan("/dunya/hafta") { o ->
    Yazi("Reytingin: ${sayi(o.optInt("reyting"))}. Hafta sonunda ilk 10 ödül alır.")
    val ilk = o.getJSONArray("ilk").nesneler()
    val ben = o.optJSONObject("ben")
    Siralama(if (ben == null || ilk.any { it.optString("id") == ben.optString("id") }) ilk else ilk + ben) { sayi(it.optInt("puan")) }
}

@Composable
private fun Hazine() {
    Yazi("Gerçek parayla satış yok. Nakit oyunun içinde kazanılır:")
    Satir("/img/cash.png") { Yazi("Günlük ödül: her gün girdiğinde ödül penceresi açılır; bazı günler nakit verir.") }
    Satir(ARTHUR) { Yazi("Görevler: Arthur'un hedeflerini tamamlayıp ödülünü al.") }
    Satir(KALKAN) { Yazi("Turnuvalar ve fetihler: rakiplerini yenerek ganimet topla.") }
}

@Composable
private fun AyarSayfasi(durum: OyunDurumu, ayarlar: Ayarlar, islemler: OyunIslemleri) {
    var kademe by remember { mutableIntStateOf(if (ayarlar.otomatik) -1 else ayarlar.kademe) }
    Secim("Görüntü", if (kademe < 0) "Otomatik: oyun akıcı kalsın diye kendisi ayarlar. Şu an: ${KADEMELER[ayarlar.kademe].ad}" else null,
        listOf("Otomatik" to -1) + KADEMELER.mapIndexed { i, k -> k.ad to i }, kademe) {
        kademe = it
        islemler.otomatik(it < 0)
        if (it >= 0) islemler.kademe(it)
    }
    var arayuz by remember { mutableStateOf(ArayuzBoyu.entries[ayarlar.arayuz]) }
    Secim("Düğme ve yazı boyu", "Küçüldükçe haritanın daha çoğu görünür.", ArayuzBoyu.entries.map { it.ad to it }, arayuz) {
        arayuz = it
        islemler.arayuz(it)
    }
    var ses by remember { mutableIntStateOf((ayarlar.ses / 25f).roundToInt() * 25) }
    Secim("Ses", null, listOf("Kapalı" to 0, "%25" to 25, "%50" to 50, "%75" to 75, "%100" to 100), ses) {
        ses = it
        islemler.ses(it)
    }
    val giris = durum.giris
    if (giris != null && giris.hizDegisir) {
        HizSecimi(giris, islemler)
    }
    var goster by remember { mutableStateOf(durum.hizGoster) }
    Secim("Kare hızını göster", null, listOf("Kapalı" to false, "Açık" to true), goster) {
        goster = it
        ayarlar.hizGoster = it
        durum.hizGoster = it
    }
    var vulkan by remember { mutableStateOf(ayarlar.vulkan) }
    Secim("Çizim sürücüsü", "Görüntü bozuksa ötekini dene; oyun yeniden açılır.", SURUCULER, vulkan) {
        if (it != vulkan) {
            vulkan = it
            ayarlar.vulkan = it
            islemler.yenidenAc()
        }
    }
}

@Composable
private fun HizSecimi(giris: Giris, islemler: OyunIslemleri) {
    var secilen by remember { mutableStateOf<Double?>(null) }
    LaunchedEffect(secilen) {
        val hiz = secilen ?: return@LaunchedEffect
        try {
            Api.json("/ayar/hiz", JSONObject().put("olcek", if (hiz % 1.0 == 0.0) hiz.toInt() else hiz))
            // Oyun süreleri açılışta okur
            OyunEtkinligi.giris = Api.gir(giris.imparatorluk.uid)
            islemler.yenidenAc()
        } catch (hata: IOException) {
            islemler.bildir(hata.message ?: "Hız değiştirilemedi.")
            secilen = null
        }
    }
    Secim("Oyun hızı", "Üretim, eğitim ve bekleme süreleri. Oyun yeniden açılır.",
        giris.hizlar.map { "${if (it % 1.0 == 0.0) it.toInt() else it}×" to it }, secilen ?: giris.hiz) { if (it != giris.hiz) secilen = it }
}
