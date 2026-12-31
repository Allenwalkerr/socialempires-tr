package io.github.lahmacunveayran.socialempires.arayuz

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import androidx.annotation.DrawableRes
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
 * Arayüzün parçaları. Görsellerin hepsi oyunun kendi resimleridir (templates/img/oyun ve oyun varlıkları), yeniden
 * çizilmez; pencere ve düğmeler oyunun resimlerinden dokuz parçaya bölünerek boyutlanır.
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
fun Modifier.dokuzParca(@DrawableRes resim: Int, dilim: Int, kenar: Dp): Modifier {
    val r = ImageBitmap.imageResource(resim)
    val k = with(LocalDensity.current) { kenar.toPx().roundToInt() }
    return drawBehind {
        val en = size.width.roundToInt()
        val boy = size.height.roundToInt()
        val kx = minOf(k, en / 2)
        val ky = minOf(k, boy / 2)
        val sx = intArrayOf(0, dilim, r.width - dilim, r.width)
        val sy = intArrayOf(0, dilim, r.height - dilim, r.height)
        val hx = intArrayOf(0, kx, en - kx, en)
        val hy = intArrayOf(0, ky, boy - ky, boy)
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

/** Oyunun altın düğmesi; dokunma alanı en az 48 dp. */
@Composable
fun Dugme(
    yazi: String, modifier: Modifier = Modifier, ikincil: Boolean = false, etkin: Boolean = true, boy: TextUnit = 17.sp,
    tikla: () -> Unit,
) {
    val etkilesim = remember { MutableInteractionSource() }
    val basili by etkilesim.collectIsPressedAsState()
    val zemin = if (ikincil) R.drawable.kahve_dugme else R.drawable.altin_kutu
    Box(
        modifier.scale(if (basili) 0.96f else 1f).alpha(if (etkin) 1f else 0.5f).heightIn(min = 48.dp)
            .clickable(etkilesim, null, enabled = etkin, role = Role.Button, onClick = tikla)
            .dokuzParca(zemin, if (ikincil) 12 else 10, 12.dp).padding(horizontal = 18.dp, vertical = 8.dp),
        contentAlignment = Alignment.Center,
    ) { OyunYazisi(yazi, boy = boy, cizgi = Color(0xFF7A4A0A), hiza = TextAlign.Center) }
}

/** Oyunun açılır penceresi: ahşap kenar, parşömen iç. */
@Composable
fun Pencere(
    modifier: Modifier = Modifier, ic: PaddingValues = PaddingValues(26.dp), icerik: @Composable () -> Unit,
) = Box(modifier.dokuzParca(R.drawable.pencere, 18, 20.dp).padding(ic)) { icerik() }

/** Oyunun ilerleme çubuğu. */
@Composable
fun Cubuk(oran: Float, modifier: Modifier = Modifier, yazi: String? = null) {
    Box(modifier.heightIn(min = 22.dp).dokuzParca(R.drawable.cubuk_bos, 13, 10.dp), contentAlignment = Alignment.CenterStart) {
        Box(Modifier.fillMaxWidth(oran.coerceIn(0.05f, 1f)).matchParentHeight2().dokuzParca(R.drawable.cubuk_dolu, 13, 10.dp))
        if (yazi != null) OyunYazisi(yazi, Modifier.align(Alignment.Center), boy = 12.sp)
    }
}

private fun Modifier.matchParentHeight2() = heightIn(min = 22.dp)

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
