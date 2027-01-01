package io.github.lahmacunveayran.socialempires.arayuz

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.displayCutout
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.lahmacunveayran.socialempires.Api
import io.github.lahmacunveayran.socialempires.BuildConfig
import io.github.lahmacunveayran.socialempires.Imparatorluk
import io.github.lahmacunveayran.socialempires.R
import io.github.lahmacunveayran.socialempires.Sunucu
import java.io.IOException


/** 1234567 -> 1.234.567. Cihazın dil verisine bağlı değil: Türkçesi eksik Android görüntüsünde NumberFormat uygulamayı kapatıyordu. */
fun sayi(n: Number): String = n.toLong().toString().replace(Regex("(?<=\\d)(?=(\\d{3})+$)"), ".")

/** Eğitim sürerken oyun kendi oranında, ortada durur; iki yanında loş köy görünür. */
@Composable
fun EgitimCevresi() = Box(Modifier.fillMaxSize()) {
    Image(painterResource(R.drawable.koy), null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
    Box(Modifier.fillMaxSize().background(Color(0x8C1A0E02)))
}

@Composable
fun AnaEkran(
    durum: Sunucu.Durum, tazele: Int, mesgul: Boolean,
    gir: (String) -> Unit, koy: (String) -> Unit, yeni: () -> Unit, yedekten: () -> Unit, yenidenDene: () -> Unit,
    yanSayfa: YanSayfa?, yanAc: (YanSayfa?) -> Unit, degisti: () -> Unit,
) = Olcekli {
    val hazir = durum == Sunucu.Durum.Hazir
    var liste by remember { mutableStateOf<List<Imparatorluk>?>(null) }
    var hata by remember { mutableStateOf<String?>(null) }
    var secili by rememberSaveable { mutableStateOf<String?>(null) }
    LaunchedEffect(hazir, tazele) {
        if (hazir) try {
            liste = Api.imparatorluklar()
            hata = null
        } catch (h: IOException) {
            hata = h.message
        }
    }
    val o = liste?.let { l -> l.firstOrNull { it.uid == secili } ?: l.firstOrNull() }
    Box(Modifier.fillMaxSize()) {
        CanliKoy(yaklas = mesgul)
        UcanEjderha(R.drawable.ates_ejderhasi, boyOrani = 0.56f)
        Golgele()
        Box(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.displayCutout).padding(horizontal = 24.dp, vertical = 14.dp)) {
            Arthur(
                when {
                    durum is Sunucu.Durum.Hata || hata != null -> "Bir terslik var, ama hallederiz."
                    liste == null -> "Diyar hazırlanıyor…"
                    o == null -> "Hoş geldin! Gel, ilk köyünü birlikte kuralım."
                    else -> "Hoş geldin! ${o.ad} seni bekliyor."
                },
                Modifier.align(Alignment.BottomEnd).fillMaxHeight(0.96f).fillMaxWidth(0.37f).yerineOtur(3),
            )
            Column(Modifier.fillMaxHeight().fillMaxWidth(0.62f)) {
                Image(painterResource(R.drawable.logo), "Social Empires",
                    Modifier.weight(1f).fillMaxWidth().padding(bottom = 6.dp).widthIn(max = 560.dp).yerineOtur(0, yukaridan = true),
                    alignment = Alignment.Center)
                Pencere(Modifier.fillMaxWidth().yerineOtur(1), PaddingValues(start = 30.dp, end = 34.dp, top = 26.dp, bottom = 28.dp)) {
                    Column(Modifier.fillMaxWidth(), Arrangement.spacedBy(10.dp), Alignment.CenterHorizontally) {
                        when {
                            durum is Sunucu.Durum.Hata -> Bilgi("Oyun açılamadı. ${durum.ayrinti}", "Yeniden Dene", yenidenDene)
                            hata != null -> Bilgi(hata!!, "Yeniden Dene", yenidenDene)
                            liste == null -> Bilgi("Kapılar açılıyor…")
                            o == null -> Bilgi("Burada bir imparatorluk yükselecek.", "İmparatorluğunu Kur", yeni, !mesgul)
                            else -> {
                                Secili(o, !mesgul) { gir(o.uid) }
                                if (liste!!.size > 1) Otekiler(liste!!, o.uid) { secili = it }
                            }
                        }
                    }
                }
                Spacer(Modifier.height(56.dp))
            }
            Row(Modifier.align(Alignment.BottomStart).fillMaxWidth().yerineOtur(2), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
                if (o != null) Dugme("Godot", ikincil = true, etkin = hazir && !mesgul, boy = 15.sp) { koy(o.uid) }
                if (o != null) Dugme("Yeni Köy", ikincil = true, etkin = hazir && !mesgul, boy = 15.sp, tikla = yeni)
                Dugme("Yedek Yükle", ikincil = true, etkin = hazir && !mesgul, boy = 15.sp, tikla = yedekten)
                Dugme("Cihaza Taşı", ikincil = true, etkin = hazir && !mesgul, boy = 15.sp) { yanAc(YanSayfa.TASIMA) }
                Dugme("İnternetsiz", ikincil = true, etkin = hazir && !mesgul, boy = 15.sp) { yanAc(YanSayfa.CEVRIMDISI) }
                Dugme("Ayarlar", ikincil = true, etkin = !mesgul, boy = 15.sp) { yanAc(YanSayfa.AYARLAR) }
            }
            OyunYazisi(BuildConfig.VERSION_NAME, Modifier.align(Alignment.TopEnd), boy = 10.sp)
        }
        if (yanSayfa != null) YanPencere(yanSayfa, degisti) { yanAc(null) }
    }
}

@Composable
private fun ColumnScope.Bilgi(yazi: String, dugme: String? = null, tikla: () -> Unit = {}, etkin: Boolean = true) {
    Yazi(yazi, boy = 17.sp, kalin = true, hiza = TextAlign.Center, satir = 6)
    if (dugme != null) Dugme(dugme, Modifier.fillMaxWidth(0.8f).heightIn60(), etkin = etkin, boy = 22.sp, tikla = tikla)
}

private fun Modifier.heightIn60() = height(60.dp)

@Composable
private fun Secili(o: Imparatorluk, etkin: Boolean, gir: () -> Unit) {
    Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
        OyunResmi(o.resim, Modifier.size(68.dp).dokuzParca(R.drawable.altin_cerceve, 11, 9.dp).padding(7.dp), ContentScale.Crop)
        Column(Modifier.weight(1f), Arrangement.spacedBy(3.dp)) {
            OyunYazisi(o.ad, boy = 22.sp)
            Yazi(listOf(o.rutbe, "${o.seviye}. seviye").filter { it.isNotEmpty() }.joinToString(" · "), boy = 14.sp, renk = Renk.muhur, kalin = true, satir = 1)
            Cubuk(o.oran, Modifier.fillMaxWidth(), "${sayi(o.xp)} / ${sayi(o.sonrakiXp)}", "${o.seviye}")
        }
        Dugme("OYNA", Modifier.width(138.dp).height(66.dp), etkin = etkin, boy = 28.sp, tikla = gir)
    }
}

@Composable
private fun Otekiler(liste: List<Imparatorluk>, secili: String, sec: (String) -> Unit) {
    LazyRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally)) {
        items(liste, key = { it.uid }) { o ->
            val bu = o.uid == secili
            OyunResmi(o.resim, Modifier.size(50.dp).graphicsLayer { alpha = if (bu) 1f else 0.65f }
                .semantics { contentDescription = o.ad }
                .clickable(remember { MutableInteractionSource() }, null, role = Role.Button) { sec(o.uid) }
                .dokuzParca(if (bu) R.drawable.altin_cerceve else R.drawable.bronz_cerceve, 11, 6.dp).padding(5.dp), ContentScale.Crop)
        }
    }
}
