package io.github.lahmacunveayran.socialempires.oyun

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.lahmacunveayran.socialempires.Api
import io.github.lahmacunveayran.socialempires.ArayuzBoyu
import io.github.lahmacunveayran.socialempires.Ayarlar
import io.github.lahmacunveayran.socialempires.Giris
import io.github.lahmacunveayran.socialempires.KADEMELER
import io.github.lahmacunveayran.socialempires.R
import io.github.lahmacunveayran.socialempires.arayuz.Cubuk
import io.github.lahmacunveayran.socialempires.arayuz.Dugme
import io.github.lahmacunveayran.socialempires.arayuz.Manzara
import io.github.lahmacunveayran.socialempires.arayuz.OyunResmi
import io.github.lahmacunveayran.socialempires.arayuz.OyunYazisi
import io.github.lahmacunveayran.socialempires.arayuz.Pencere
import io.github.lahmacunveayran.socialempires.arayuz.Renk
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
fun OyunUstu(durum: OyunDurumu, ayarlar: Ayarlar, islemler: OyunIslemleri) {
    Box(Modifier.fillMaxSize()) {
        AnimatedVisibility(!durum.yuklendi && durum.hata == null, exit = fadeOut()) { YuklemePerdesi(durum) }
        if (durum.hizGoster && durum.yuklendi) {
            OyunYazisi("${durum.hiz.roundToInt()} kare/sn", Modifier.align(Alignment.BottomCenter).padding(4.dp), boy = 13.sp)
        }
        durum.sayfa?.let { MenuPenceresi(it, durum, ayarlar, islemler) }
        durum.hata?.let { hata ->
            Karartma { }
            Pencere(Modifier.align(Alignment.Center).widthIn(max = 520.dp)) {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    OyunYazisi("Oyun durdu", boy = 24.sp)
                    Yazi("İmparatorluğun kayıtlı, bir şey kaybolmadı.", hiza = TextAlign.Center)
                    Yazi(hata, boy = 12.sp, renk = Renk.soluk, satir = 5)
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Dugme("Çık", ikincil = true, tikla = islemler::cik)
                        Dugme("Yeniden Aç", tikla = islemler::yenidenAc)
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

@Composable
private fun YuklemePerdesi(durum: OyunDurumu) {
    var saniye by remember { mutableIntStateOf(0) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(1000)
            saniye++
        }
    }
    Box(Modifier.fillMaxSize().clickable(remember { MutableInteractionSource() }, null) { }) {
        Manzara(true)
        Pencere(Modifier.align(Alignment.Center).widthIn(max = 560.dp).fillMaxWidth(0.7f)) {
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) {
                OyunResmi(VARLIK + "images_new/thumbrey.jpg",
                    Modifier.size(84.dp).dokuzParca(R.drawable.bronz_cerceve, 11, 8.dp).padding(7.dp), ContentScale.Crop)
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OyunYazisi(durum.giris?.imparatorluk?.ad ?: "", boy = 22.sp)
                    // Süre bilinmez; çubuk yavaşlayarak ilerler ve harita kurulunca perde kalkar
                    Cubuk(1f - 1f / (1f + saniye / 12f), Modifier.fillMaxWidth())
                    Yazi(NASIHATLER[(saniye / 6) % NASIHATLER.size], renk = Renk.soluk)
                }
            }
        }
    }
}

@Composable
private fun MenuPenceresi(sayfa: Sayfa, durum: OyunDurumu, ayarlar: Ayarlar, islemler: OyunIslemleri) {
    Box(Modifier.fillMaxSize()) {
        Karartma { durum.sayfa = null }
        Pencere(
            Modifier.align(Alignment.Center).fillMaxHeight(0.94f).widthIn(max = 720.dp).fillMaxWidth(0.86f)
                .clickable(remember { MutableInteractionSource() }, null) { },
            PaddingValues(horizontal = 28.dp, vertical = 22.dp),
        ) {
            Column(Modifier.fillMaxSize()) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    OyunYazisi(sayfa.baslik, Modifier.weight(1f), boy = 24.sp)
                    Dugme(if (sayfa == Sayfa.MENU || sayfa == Sayfa.HAZINE) "Oyuna Dön" else "Geri", ikincil = true) { durum.geri() }
                }
                Spacer(Modifier.height(10.dp))
                Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), Arrangement.spacedBy(10.dp)) {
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
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Menu(durum: OyunDurumu, islemler: OyunIslemleri) {
    val sayfalar = listOf(Sayfa.YOKKEN, Sayfa.HABERLER, Sayfa.KURSU, Sayfa.TURNUVA, Sayfa.HAZINE, Sayfa.AYARLAR)
        .filter { it != Sayfa.YOKKEN || durum.giris?.yokken != null }
    FlowRow(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Arrangement.spacedBy(12.dp), maxItemsInEachRow = 2) {
        sayfalar.forEach { s -> Dugme(s.baslik, Modifier.weight(1f)) { durum.ac(s) } }
        Dugme("Yedek Al", Modifier.weight(1f), tikla = islemler::yedekAl)
        Dugme("Ana Ekrana Dön", Modifier.weight(1f), ikincil = true, tikla = islemler::cik)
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

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun <T> Secim(baslik: String, aciklama: String?, secenekler: List<Pair<String, T>>, secili: T, sec: (T) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Yazi(baslik, kalin = true)
        if (aciklama != null) Yazi(aciklama, boy = 13.sp, renk = Renk.soluk)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            secenekler.forEach { (ad, deger) -> Dugme(ad, ikincil = deger != secili, boy = 15.sp) { sec(deger) } }
        }
    }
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
    var ses by remember { mutableFloatStateOf(ayarlar.ses.toFloat()) }
    Yazi("Ses: %${ses.roundToInt()}", kalin = true)
    Slider(ses, { ses = it; islemler.ses(it.roundToInt()) }, valueRange = 0f..100f, colors = SliderDefaults.colors(
        thumbColor = Renk.muhur, activeTrackColor = Renk.muhur, inactiveTrackColor = Color(0xFFCDB27A)))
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
    Secim("Çizim sürücüsü", "Görüntü bozuksa ötekini dene; oyun yeniden açılır.", listOf("OpenGL" to false, "Vulkan" to true), vulkan) {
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
