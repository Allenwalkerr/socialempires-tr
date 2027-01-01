package io.github.lahmacunveayran.socialempires.arayuz

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import androidx.annotation.DrawableRes
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.res.painterResource
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.imageResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.material3.Text
import io.github.lahmacunveayran.socialempires.Api
import io.github.lahmacunveayran.socialempires.R
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import java.io.IOException
import kotlin.math.roundToInt

/*
 * Arayüzün parçaları. Görsellerin hepsi oyunun kendi resimleridir (templates/img/oyun, araclar/mobil_gorselleri.py'nin
 * oyunun dosyasından çıkardıkları ve oyun varlıkları), yeniden çizilmez; pencere ve düğmeler oyunun resimlerinden
 * dokuz parçaya bölünerek boyutlanır.
 */

object Renk {
    val murekkep = Color(0xFF3B2412)
    val soluk = Color(0xFF6E5236)
    val muhur = Color(0xFFA3201A)
    val cizgi = Color(0xFF5A2F0C)
    val altin = Color(0xFFFFE066)
    val gok = Color(0xFF18AEE6)
}

val Baslik = FontFamily(Font(R.font.baloo_kalin, FontWeight.Bold))
val Metin = FontFamily(Font(R.font.nunito_orta, FontWeight.Normal), Font(R.font.nunito_kalin, FontWeight.Bold))

/** Dokuz parça: `dilim` resmin köşe boyu (piksel), `kenar` ekrandaki köşe boyu. */
@Composable
fun Modifier.dokuzParca(@DrawableRes resim: Int, dilim: Int, kenar: Dp): Modifier =
    parcali(resim, dilim, dilim, dilim, dilim, kenar * (100f / dilim))

/**
 * Kenarları ayrı dokuz parça. `yuzPiksel`: resmin 100 pikselinin ekrandaki boyu; verilmezse resim boyuna sığdırılır
 * (hap biçimli düğmeler ve tomar: uçlar bozulmaz, yalnız orta uzar).
 */
@Composable
fun Modifier.parcali(@DrawableRes resim: Int, sol: Int, ust: Int, sag: Int, alt: Int, yuzPiksel: Dp? = null): Modifier {
    val r = ImageBitmap.imageResource(resim)
    val sabit = yuzPiksel?.let { with(LocalDensity.current) { it.toPx() / 100 } }
    return drawBehind {
        val o = sabit ?: (size.height / r.height)
        val sx = intArrayOf(0, sol, r.width - sag, r.width)
        val sy = intArrayOf(0, ust, r.height - alt, r.height)
        val hx = kenarlar(size.width, sol * o, sag * o)
        val hy = kenarlar(size.height, ust * o, alt * o)
        for (i in 0..2) for (j in 0..2) {
            val kaynak = IntSize(sx[i + 1] - sx[i], sy[j + 1] - sy[j])
            val hedef = IntSize(hx[i + 1] - hx[i], hy[j + 1] - hy[j])
            if (kaynak.width > 0 && kaynak.height > 0 && hedef.width > 0 && hedef.height > 0) {
                drawImage(r, IntOffset(sx[i], sy[j]), kaynak, IntOffset(hx[i], hy[j]), hedef,
                    filterQuality = FilterQuality.Medium)
            }
        }
    }
}

/** Kenar parçalar alana sığmıyorsa oranları korunarak küçülür. */
internal fun kenarlar(boy: Float, bas: Float, son: Float): IntArray {
    val o = minOf(1f, boy / (bas + son).coerceAtLeast(1f))
    return intArrayOf(0, (bas * o).roundToInt(), (boy - son * o).roundToInt(), boy.roundToInt())
}

/** Oyunun yazısı gibi: kalın koyu dış çizgi, üstünde açık dolgu. */
@Composable
fun OyunYazisi(
    yazi: String, modifier: Modifier = Modifier, boy: TextUnit = 18.sp, renk: Color = Color.White,
    cizgi: Color = Renk.cizgi, satir: Int = 1, hiza: TextAlign = TextAlign.Start,
) {
    val stil = TextStyle(fontFamily = Baslik, fontWeight = FontWeight.Bold, fontSize = boy, lineHeight = boy * 1.15f,
        textAlign = hiza)
    val kalinlik = with(LocalDensity.current) { boy.toPx() * 0.24f }
    Box(modifier) {
        Text(yazi, Modifier.clearAndSetSemantics { }, color = cizgi, maxLines = satir, overflow = TextOverflow.Ellipsis,
            style = stil.copy(drawStyle = Stroke(kalinlik, join = StrokeJoin.Round)))
        Text(yazi, color = renk, maxLines = satir, overflow = TextOverflow.Ellipsis, style = stil)
    }
}

@Composable
fun Yazi(
    yazi: String, modifier: Modifier = Modifier, boy: TextUnit = 15.sp, renk: Color = Renk.murekkep,
    kalin: Boolean = false, satir: Int = Int.MAX_VALUE, hiza: TextAlign? = null,
) = Text(yazi, modifier, renk, fontSize = boy, lineHeight = boy * 1.3f, fontFamily = Metin, textAlign = hiza,
    fontWeight = if (kalin) FontWeight.Bold else FontWeight.Normal, maxLines = satir, overflow = TextOverflow.Ellipsis)

/** Oyunun düğmeleri: asıl iş yeşil, yan işler ahşap. Dokunma alanı en az 48 dp. */
@Composable
fun Dugme(
    yazi: String, modifier: Modifier = Modifier, ikincil: Boolean = false, etkin: Boolean = true, boy: TextUnit = 17.sp,
    tikla: () -> Unit,
) {
    val etkilesim = remember { MutableInteractionSource() }
    val basili by etkilesim.collectIsPressedAsState()
    val buyume by animateFloatAsState(if (basili) 0.93f else 1f, spring(Spring.DampingRatioMediumBouncy), label = "dugme")
    Box(
        modifier.scale(buyume).alpha(if (etkin) 1f else 0.55f).heightIn(min = 48.dp)
            .clickable(etkilesim, null, enabled = etkin, role = Role.Button, onClick = tikla)
            .then(if (ikincil) Modifier.parcali(R.drawable.dugme_ahsap, 110, 0, 110, 0)
                else Modifier.parcali(R.drawable.dugme_yesil, 110, 0, 130, 0))
            .padding(horizontal = 20.dp, vertical = 8.dp),
        contentAlignment = Alignment.Center,
    ) { OyunYazisi(yazi, boy = boy, cizgi = if (ikincil) Color(0xFF3A1504) else Color(0xFF4C5A00), hiza = TextAlign.Center) }
}

/** Oyunun açılır penceresi: ahşap kenar, süslü parşömen iç. */
@Composable
fun Pencere(
    modifier: Modifier = Modifier, ic: PaddingValues = PaddingValues(30.dp), icerik: @Composable () -> Unit,
) = Box(modifier.parcali(R.drawable.buyuk_pencere, 190, 190, 190, 190, 27.dp).padding(ic)) { icerik() }

/** Oyunun tomar başlığı. */
@Composable
fun Tomar(yazi: String, modifier: Modifier = Modifier, boy: TextUnit = 22.sp) = Box(
    modifier.parcali(R.drawable.tomar, 150, 0, 170, 0).padding(start = 46.dp, end = 50.dp, top = 7.dp, bottom = 12.dp),
    contentAlignment = Alignment.Center,
) { OyunYazisi(yazi, boy = boy, hiza = TextAlign.Center) }

/** Tomar başlıklı, kapatma düğmeli büyük pencere: menünün ve yan sayfaların hepsi bunu kullanır. */
@Composable
fun SayfaPenceresi(baslik: String, kapat: () -> Unit, modifier: Modifier = Modifier, geri: (() -> Unit)? = null, icerik: @Composable ColumnScope.() -> Unit) {
    Box(modifier.clickable(remember { MutableInteractionSource() }, null) { }) {
        Pencere(Modifier.fillMaxSize().padding(top = 18.dp), PaddingValues(start = 36.dp, end = 40.dp, top = 38.dp, bottom = 30.dp)) {
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), Arrangement.spacedBy(10.dp), content = icerik)
        }
        Tomar(baslik, Modifier.align(Alignment.TopCenter).widthIn(min = 260.dp))
        if (geri != null) Dugme("Geri", Modifier.align(Alignment.TopStart), ikincil = true, boy = 15.sp, tikla = geri)
        Image(painterResource(R.drawable.kapat), "Kapat", Modifier.align(Alignment.TopEnd).size(48.dp).padding(4.dp)
            .clickable(role = Role.Button, onClick = kapat))
    }
}

/** Oyunun tablolarından biri ve altında adı: menü kartı. */
@Composable
fun Kart(@DrawableRes tablo: Int, yazi: String, modifier: Modifier = Modifier, tikla: () -> Unit) {
    val etkilesim = remember { MutableInteractionSource() }
    val basili by etkilesim.collectIsPressedAsState()
    val buyume by animateFloatAsState(if (basili) 0.95f else 1f, spring(Spring.DampingRatioMediumBouncy), label = "kart")
    Box(modifier.scale(buyume).clickable(etkilesim, null, role = Role.Button, onClick = tikla)) {
        Image(painterResource(tablo), null, Modifier.fillMaxWidth().padding(bottom = 10.dp).aspectRatio(1.4f)
            .dokuzParca(R.drawable.bronz_cerceve, 11, 9.dp).padding(6.dp), contentScale = ContentScale.Crop)
        Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth(0.94f).heightIn(min = 40.dp)
            .parcali(R.drawable.dugme_ahsap, 110, 0, 110, 0).padding(horizontal = 6.dp, vertical = 5.dp),
            contentAlignment = Alignment.Center) { OyunYazisi(yazi, boy = 15.sp, cizgi = Color(0xFF3A1504), hiza = TextAlign.Center) }
    }
}

/** Oyunun tecrübe çubuğu; sağ ucundaki yıldızda oyundaki gibi seviye yazar. */
@Composable
fun Cubuk(oran: Float, modifier: Modifier = Modifier, yazi: String? = null, yildiz: String? = null) {
    Box(modifier.height(38.dp), contentAlignment = Alignment.CenterStart) {
        Box(Modifier.fillMaxWidth().padding(end = 16.dp).height(24.dp).parcali(R.drawable.xp_bos, 40, 0, 40, 0)) {
            Box(Modifier.padding(start = 3.dp, end = 4.dp, top = 3.5.dp, bottom = 4.5.dp).fillMaxWidth(oran.coerceIn(0.05f, 1f)).fillMaxHeight()
                .parcali(R.drawable.xp_dolu, 30, 0, 30, 0))
        }
        if (yazi != null) OyunYazisi(yazi, Modifier.align(Alignment.Center).padding(end = 16.dp), boy = 13.sp)
        Box(Modifier.align(Alignment.CenterEnd).size(38.dp), Alignment.Center) {
            Image(painterResource(R.drawable.yildiz), null, Modifier.fillMaxSize())
            if (yildiz != null) OyunYazisi(yildiz, boy = 13.sp)
        }
    }
}

/**
 * Arayüz ekranla birlikte büyür: ölçüler 800×410'luk telefon içindir, tablette aynı düzen orantılı büyük çizilir.
 * Dar telefonda dokunma alanları küçülmesin diye en az 0,9.
 */
@Composable
fun Olcekli(icerik: @Composable () -> Unit) = BoxWithConstraints(Modifier.fillMaxSize()) {
    val d = LocalDensity.current
    val o = minOf(maxWidth.value / 800, maxHeight.value / 410).coerceIn(0.9f, 1.8f)
    CompositionLocalProvider(LocalDensity provides Density(d.density * o, d.fontScale.coerceAtMost(1.15f)), icerik)
}

private val onbellek = object : LruCache<String, Bitmap>(12 * 1024 * 1024) {
    override fun sizeOf(ad: String, resim: Bitmap) = resim.byteCount
}

/** Sunucudaki bir oyun görseli (/img/..., /default01.../...). İnmemişse yeri boş kalır. */
@Composable
fun OyunResmi(yol: String, modifier: Modifier = Modifier, olcek: ContentScale = ContentScale.Fit, hiza: Alignment = Alignment.Center) {
    val resim by produceState(onbellek.get(yol), yol) {
        // İlk açılışta görsel internetten iner; bağlantı aksarsa birkaç kez daha denenir
        for (bekle in longArrayOf(0, 2000, 5000, 15_000)) {
            if (value != null || !yol.startsWith("/")) return@produceState
            delay(bekle)
            value = withContext(Dispatchers.IO) {
                try {
                    val veri = Api.bayt(yol)
                    BitmapFactory.decodeByteArray(veri, 0, veri.size)?.also { onbellek.put(yol, it) }
                } catch (_: IOException) {
                    null
                }
            }
        }
    }
    val r = resim
    if (r == null) Box(modifier) else Image(r.asImageBitmap(), null, modifier, hiza, olcek)
}

const val VARLIK = "/default01.static.socialpointgames.com/static/socialempires/"
