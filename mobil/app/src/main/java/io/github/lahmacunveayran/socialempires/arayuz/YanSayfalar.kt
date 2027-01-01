package io.github.lahmacunveayran.socialempires.arayuz

import androidx.activity.compose.BackHandler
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
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.lahmacunveayran.socialempires.Api
import io.github.lahmacunveayran.socialempires.ArayuzBoyu
import io.github.lahmacunveayran.socialempires.Ayarlar
import io.github.lahmacunveayran.socialempires.R
import io.github.lahmacunveayran.socialempires.nesneler
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.io.IOException

/** Ana ekranın üstüne açılan pencereler. */
enum class YanSayfa(val baslik: String) { CEVRIMDISI("İnternetsiz Oyna"), TASIMA("Wi-Fi ile Taşı"), AYARLAR("Ayarlar") }

@Composable
fun YanPencere(sayfa: YanSayfa, degisti: () -> Unit, kapat: () -> Unit) {
    BackHandler(onBack = kapat)
    Box(Modifier.fillMaxSize().imePadding()) {
        Box(Modifier.fillMaxSize().background(Color(0x99000000)).clickable(remember { MutableInteractionSource() }, null, onClick = kapat))
        SayfaPenceresi(sayfa.baslik, kapat, Modifier.align(Alignment.Center).fillMaxHeight(0.96f).widthIn(max = 760.dp).fillMaxWidth(0.88f)) {
            when (sayfa) {
                YanSayfa.CEVRIMDISI -> Cevrimdisi()
                YanSayfa.TASIMA -> Tasima(degisti)
                YanSayfa.AYARLAR -> CihazAyarlari()
            }
        }
    }
}

/** Geri alınamayacak işlerden önce sorulan soru. */
@Composable
fun Soru(baslik: String, yazi: String, evet: String, vazgec: () -> Unit, tamam: () -> Unit) {
    BackHandler(onBack = vazgec)
    Box(Modifier.fillMaxSize().background(Color(0x99000000)).clickable(remember { MutableInteractionSource() }, null, onClick = vazgec)) {
        Pencere(Modifier.align(Alignment.Center).widthIn(max = 520.dp).clickable(remember { MutableInteractionSource() }, null) { }) {
            Column(verticalArrangement = Arrangement.spacedBy(14.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                OyunYazisi(baslik, boy = 22.sp)
                Yazi(yazi, hiza = TextAlign.Center)
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Dugme("Vazgeç", ikincil = true, tikla = vazgec)
                    Dugme(evet, tikla = tamam)
                }
            }
        }
    }
}

/** Oyun hiç açılamıyorsa da değiştirilebilsin diye ana ekranda. Ötekiler (ses, hız...) oyunun menüsündedir. */
@Composable
private fun CihazAyarlari() {
    val baglam = LocalContext.current
    val ayarlar = remember { Ayarlar(baglam) }
    var arayuz by remember { mutableStateOf(ArayuzBoyu.entries[ayarlar.arayuz]) }
    Secim("Düğme ve yazı boyu", "Küçüldükçe haritanın daha çoğu görünür.", ArayuzBoyu.entries.map { it.ad to it }, arayuz) {
        arayuz = it
        ayarlar.arayuz = it.ordinal
    }
    var vulkan by remember { mutableStateOf(ayarlar.vulkan) }
    Secim("Çizim sürücüsü", "Oyun açılmıyor ya da görüntü bozuksa ötekini dene.", SURUCULER, vulkan) {
        vulkan = it
        ayarlar.vulkan = it
    }
    Yazi("Uygulamayı kaldırmadan önce oyunun menüsünden yedek al: kaldırınca bu cihazdaki kayıtlar da silinir.",
        boy = 13.sp, renk = Renk.muhur, kalin = true)
}

val SURUCULER = listOf("Vulkan" to true, "OpenGL" to false)

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun <T> Secim(baslik: String, aciklama: String?, secenekler: List<Pair<String, T>>, secili: T, sec: (T) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Yazi(baslik, kalin = true)
        if (aciklama != null) Yazi(aciklama, boy = 13.sp, renk = Renk.soluk)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            secenekler.forEach { (ad, deger) -> Dugme(ad, ikincil = deger != secili, boy = 15.sp) { sec(deger) } }
        }
    }
}

private fun mb(bayt: Long) = "${sayi(bayt / 1_000_000)} MB"

/** oyun/onindirme.py: paketler ve sunucunun hata adları. */
private val PAKETLER = listOf(
    Triple("temel", "Temel paket", "Oyun, müzik ve mağazadaki bütün bina ve birimler. İnternetsiz oynamaya yeter."),
    Triple("tam", "Tam paket", "Temel paketin üstüne ödül, dev düşman ve komşu binalarının çizimleri."),
)

@Composable
private fun Cevrimdisi() {
    var o by remember { mutableStateOf<JSONObject?>(null) }
    var ileti by remember { mutableStateOf<String?>(null) }
    val kapsam = rememberCoroutineScope()
    fun gonder(yol: String, paket: String = "") = kapsam.launch {
        ileti = null
        try {
            o = Api.form(yol, "paket" to paket)
        } catch (hata: IOException) {
            ileti = when (hata.message) {
                "yer" -> "Cihazda yeterli boş yer yok."
                "suruyor" -> "Bir indirme zaten sürüyor."
                else -> hata.message
            }
        }
    }
    LaunchedEffect(Unit) {
        while (true) {
            try {
                o = Api.json("/cevrimdisi/durum")
            } catch (_: IOException) {
            }
            delay(1500)
        }
    }
    Yazi("Oyunun resimleri ve sesleri bir kerede iner; sonra internet olmadan oynanır. Wi-Fi'da indirmen önerilir. " +
        "Yarıda kalırsa kaldığı yerden sürer.")
    val d = o ?: return Yazi("Bakılıyor…", renk = Renk.soluk)
    val iniyor = d.getBoolean("calisiyor")
    if (iniyor) EkranAcikKalsin()
    for ((ad, baslik, aciklama) in PAKETLER) {
        val p = d.getJSONObject("paketler").getJSONObject(ad)
        val bitti = p.getInt("inen_dosya") >= p.getInt("dosya")
        val bayt = p.getLong("bayt")
        Kutu {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Yazi("$baslik (${mb(bayt)})", kalin = true, boy = 17.sp)
                    Yazi(aciklama, boy = 13.sp, renk = Renk.soluk)
                }
                if (iniyor && d.optString("paket") == ad) Dugme("Durdur", ikincil = true) { gonder("/cevrimdisi/durdur") }
                else if (!bitti) Dugme("İndir", etkin = !iniyor) { gonder("/cevrimdisi/baslat", ad) }
            }
            Cubuk(if (bitti || bayt == 0L) 1f else p.getLong("inen_bayt").toFloat() / bayt, Modifier.fillMaxWidth(),
                if (bitti) "İndi" else "${mb(p.getLong("inen_bayt"))} / ${mb(bayt)}")
        }
    }
    val basarisiz = d.optInt("basarisiz")
    (ileti ?: when {
        iniyor -> "İniyor… Bu sırada oynayabilirsin."
        !d.isNull("hata") -> "İndirme durdu: ${d.getString("hata")}"
        basarisiz > 0 -> "${sayi(basarisiz)} dosya inemedi. İnternetini denetleyip yeniden dene."
        else -> null
    })?.let { Yazi(it, renk = Renk.muhur, kalin = true) }
}

/** Ekran kararınca Android uygulamayı uyutur ve indirme durur. */
@Composable
private fun EkranAcikKalsin() {
    val gorunum = LocalView.current
    DisposableEffect(gorunum) {
        gorunum.keepScreenOn = true
        onDispose { gorunum.keepScreenOn = false }
    }
}

@Composable
private fun Tasima(degisti: () -> Unit) {
    var alan by remember { mutableStateOf(false) }
    Yazi("İmparatorluğunu bir cihazdan ötekine taşır. İki cihaz da aynı Wi-Fi'da olmalı.")
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Dugme("Bu cihazdan gönder", Modifier.weight(1f), ikincil = alan, boy = 15.sp) { alan = false }
        Dugme("Bu cihaza al", Modifier.weight(1f), ikincil = !alan, boy = 15.sp) { alan = true }
    }
    if (alan) Al(degisti) else Gonder()
}

@Composable
private fun Gonder() {
    var o by remember { mutableStateOf<JSONObject?>(null) }
    var hata by remember { mutableStateOf<String?>(null) }
    val kapsam = rememberCoroutineScope()
    fun iste(yol: String) = kapsam.launch {
        try {
            o = Api.form(yol)
            hata = null
        } catch (h: IOException) {
            hata = h.message
        }
    }
    LaunchedEffect(Unit) {
        while (true) {
            try {
                o = Api.json("/tasima/gonder")
            } catch (_: IOException) {
            }
            delay(2000)
        }
    }
    val d = o
    if (d != null && d.getBoolean("acik")) {
        EkranAcikKalsin()
        Kutu {
            Yazi("Öteki cihazda \"Bu cihaza al\" bölümüne bunları yaz:")
            if (d.isNull("adres") || d.getString("adres").startsWith("127.")) Yazi("Wi-Fi adresi bulunamadı. Cihaz Wi-Fi'a bağlı mı?", renk = Renk.muhur, kalin = true)
            else OyunYazisi("Adres: ${d.getString("adres")}", boy = 24.sp)
            OyunYazisi("Kod: ${d.optString("kod")}", boy = 24.sp)
            val kalan = d.getInt("kalan")
            Yazi("Kalan süre: ${kalan / 60}:${"%02d".format(kalan % 60)} · Gönderilen: ${d.getInt("gonderilen")}", renk = Renk.soluk)
        }
        Dugme("Göndermeyi Kapat", ikincil = true) { iste("/tasima/gonder/durdur") }
    } else {
        Dugme("Göndermeyi Başlat") { iste("/tasima/gonder") }
    }
    hata?.let { Yazi(it, renk = Renk.muhur, kalin = true) }
}

@Composable
private fun Al(degisti: () -> Unit) {
    var adres by remember { mutableStateOf("192.168.1.") }
    var kod by remember { mutableStateOf("") }
    var liste by remember { mutableStateOf<List<JSONObject>?>(null) }
    var ileti by remember { mutableStateOf<String?>(null) }
    var mesgul by remember { mutableStateOf(false) }
    var onay by remember { mutableStateOf<String?>(null) }
    val kapsam = rememberCoroutineScope()
    fun dene(is_: suspend () -> Unit) = kapsam.launch {
        mesgul = true
        ileti = null
        try {
            is_()
        } catch (hata: IOException) {
            ileti = hata.message
        } finally {
            mesgul = false
        }
    }
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.Bottom) {
        YaziAlani("Adres", adres, Modifier.weight(1.4f), KeyboardType.Decimal) { adres = it.replace(',', '.').take(15) }
        YaziAlani("Kod", kod, Modifier.weight(1f), KeyboardType.Number) { kod = it.filter(Char::isDigit).take(6) }
        Dugme("Bul", etkin = !mesgul && kod.length == 6) {
            dene { liste = Api.form("/tasima/liste", "adres" to adres, "kod" to kod).getJSONArray("imparatorluklar").nesneler() }
        }
    }
    ileti?.let { Yazi(it, renk = Renk.muhur, kalin = true) }
    liste?.forEach { k ->
        val uid = k.getString("userid")
        val burada = k.optJSONObject("burada")
        Kutu {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Yazi(k.optString("name"), kalin = true, boy = 17.sp, satir = 1)
                    Yazi("${k.optInt("level")}. seviye · ${sayi(k.optLong("xp"))} XP", boy = 13.sp, renk = Renk.soluk)
                    if (burada != null) Yazi("Bu cihazda da var (${burada.optInt("level")}. seviye); alırsan onun yerine geçer.",
                        boy = 13.sp, renk = Renk.muhur)
                }
                val sor = burada != null && onay != uid
                Dugme(if (sor) "Al" else if (burada != null) "Evet, yerine geçsin" else "Al", etkin = !mesgul, boy = 15.sp) {
                    if (sor) onay = uid else dene {
                        Api.form("/tasima/al", "adres" to adres, "kod" to kod, "uid" to uid)
                        onay = null
                        ileti = "${k.optString("name")} bu cihaza alındı."
                        degisti()
                    }
                }
            }
        }
    }
}

@Composable
private fun Kutu(icerik: @Composable () -> Unit) = Column(
    Modifier.fillMaxWidth().dokuzParca(R.drawable.beyaz_hap, 9, 10.dp).padding(horizontal = 14.dp, vertical = 10.dp),
    Arrangement.spacedBy(6.dp),
) { icerik() }

@Composable
private fun YaziAlani(ad: String, deger: String, modifier: Modifier, tur: KeyboardType, degis: (String) -> Unit) = Column(modifier) {
    Yazi(ad, kalin = true)
    BasicTextField(
        deger, degis, Modifier.fillMaxWidth().dokuzParca(R.drawable.beyaz_hap, 9, 8.dp).padding(horizontal = 12.dp, vertical = 11.dp),
        singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = tur),
        textStyle = TextStyle(color = Renk.murekkep, fontSize = 18.sp, fontFamily = Metin, fontWeight = FontWeight.Bold),
    )
}
