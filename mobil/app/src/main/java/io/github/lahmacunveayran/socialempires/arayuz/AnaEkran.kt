package io.github.lahmacunveayran.socialempires.arayuz

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.displayCutout
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.lahmacunveayran.socialempires.Api
import io.github.lahmacunveayran.socialempires.BuildConfig
import io.github.lahmacunveayran.socialempires.Imparatorluk
import io.github.lahmacunveayran.socialempires.R
import io.github.lahmacunveayran.socialempires.Sunucu
import java.io.IOException
import java.text.NumberFormat
import java.util.Locale

private val SAYI = NumberFormat.getIntegerInstance(Locale.forLanguageTag("tr-TR"))

fun sayi(n: Number): String = SAYI.format(n)

/** Oyunun gökyüzü ve seviye atlama penceresindeki çayır, nöbetçilerle. */
@Composable
fun Manzara(sunucuHazir: Boolean) {
    Box(Modifier.fillMaxSize().background(Renk.gok)) {
        Image(painterResource(R.drawable.gokyuzu), null, Modifier.fillMaxSize(), contentScale = ContentScale.FillBounds)
        if (sunucuHazir) {
            OyunResmi(VARLIK + "externalized/PopupLevelUp/background.png", Modifier.fillMaxSize(), ContentScale.Crop)
        }
    }
}

@Composable
fun AnaEkran(
    durum: Sunucu.Durum, tazele: Int, mesgul: Boolean,
    gir: (String) -> Unit, koy: (String) -> Unit, yeni: () -> Unit, yedekten: () -> Unit, yenidenDene: () -> Unit,
    yanSayfa: YanSayfa?, yanAc: (YanSayfa?) -> Unit, degisti: () -> Unit,
) {
    val hazir = durum == Sunucu.Durum.Hazir
    var liste by remember { mutableStateOf<List<Imparatorluk>?>(null) }
    var hata by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(hazir, tazele) {
        if (hazir) try {
            liste = Api.imparatorluklar()
            hata = null
        } catch (h: IOException) {
            hata = h.message
        }
    }
    Box(Modifier.fillMaxSize()) {
        Manzara(hazir)
        Row(
            Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.displayCutout).padding(horizontal = 24.dp, vertical = 16.dp),
            horizontalArrangement = Arrangement.spacedBy(24.dp), verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.weight(0.42f).fillMaxHeight(), Arrangement.Center, Alignment.CenterHorizontally) {
                Image(painterResource(R.drawable.logo), "Social Empires", 
                    Modifier.fillMaxWidth().widthIn(max = 380.dp).weight(1f, fill = false).heightIn(max = 150.dp))
                Spacer(Modifier.height(14.dp))
                Column(Modifier.widthIn(max = 300.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Dugme("Yeni İmparatorluk", Modifier.fillMaxWidth(), etkin = hazir && !mesgul, tikla = yeni)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Dugme("Yedekten Yükle", Modifier.weight(1f), ikincil = true, etkin = hazir && !mesgul, boy = 14.sp, tikla = yedekten)
                        Dugme("Wi-Fi ile Taşı", Modifier.weight(1f), ikincil = true, etkin = hazir, boy = 14.sp) { yanAc(YanSayfa.TASIMA) }
                    }
                    Dugme("İnternetsiz Oyna", Modifier.fillMaxWidth(), ikincil = true, etkin = hazir) { yanAc(YanSayfa.CEVRIMDISI) }
                }
                Spacer(Modifier.height(10.dp))
                OyunYazisi(BuildConfig.VERSION_NAME, boy = 11.sp)
            }
            Pencere(Modifier.weight(0.58f).fillMaxHeight(), PaddingValues(horizontal = 26.dp, vertical = 22.dp)) {
                Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
                    OyunYazisi("İmparatorluğunu Seç", boy = 24.sp)
                    Spacer(Modifier.height(10.dp))
                    val imparatorluklar = liste
                    when {
                        durum is Sunucu.Durum.Hata -> Bilgi("Oyun açılamadı.\n${durum.ayrinti}", "Yeniden Dene", yenidenDene)
                        hata != null -> Bilgi(hata!!, "Yeniden Dene", yenidenDene)
                        imparatorluklar == null -> Bilgi("Diyar hazırlanıyor…")
                        imparatorluklar.isEmpty() -> Bilgi("Henüz bir imparatorluğun yok. Hadi ilkini kuralım!", "Yeni İmparatorluk", yeni)
                        else -> LazyColumn(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            items(imparatorluklar, key = { it.uid }) { ImparatorlukSatiri(it, !mesgul, { koy(it.uid) }) { gir(it.uid) } }
                        }
                    }
                }
            }
        }
        if (yanSayfa != null) YanPencere(yanSayfa, degisti) { yanAc(null) }
    }
}

@Composable
private fun Bilgi(yazi: String, dugme: String? = null, tikla: () -> Unit = {}) {
    Column(Modifier.fillMaxSize(), Arrangement.Center, Alignment.CenterHorizontally) {
        Yazi(yazi, boy = 17.sp, hiza = TextAlign.Center)
        if (dugme != null) {
            Spacer(Modifier.height(16.dp))
            Dugme(dugme, tikla = tikla)
        }
    }
}

@Composable
private fun ImparatorlukSatiri(o: Imparatorluk, etkin: Boolean, koy: () -> Unit, gir: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().dokuzParca(R.drawable.beyaz_hap, 9, 10.dp).padding(horizontal = 12.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically,
    ) {
        OyunResmi(o.resim, Modifier.size(54.dp).dokuzParca(R.drawable.bronz_cerceve, 11, 6.dp).padding(5.dp), ContentScale.Crop)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Yazi(o.ad, kalin = true, boy = 17.sp, satir = 1)
            Yazi(listOf(o.rutbe, "${o.seviye}. seviye").filter { it.isNotEmpty() }.joinToString(" · "), boy = 13.sp, renk = Renk.muhur, satir = 1)
            Cubuk(o.oran, Modifier.fillMaxWidth(), "${sayi(o.xp)} / ${sayi(o.sonrakiXp)} XP")
        }
        Dugme("Yeni Köy", ikincil = true, etkin = etkin, boy = 14.sp, tikla = koy)
        Dugme("Gir", etkin = etkin, tikla = gir)
    }
}
