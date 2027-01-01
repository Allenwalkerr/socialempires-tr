package io.github.lahmacunveayran.socialempires.arayuz

import android.content.Context
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.graphics.drawable.Animatable
import android.graphics.drawable.BitmapDrawable
import android.graphics.drawable.Drawable
import android.media.MediaPlayer
import android.os.Build
import android.util.Log
import android.view.Surface
import android.view.TextureView
import android.widget.ImageView
import androidx.annotation.DrawableRes
import androidx.compose.animation.core.Animatable as Deger
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.compose.LifecycleStartEffect
import io.github.lahmacunveayran.socialempires.ETIKET
import io.github.lahmacunveayran.socialempires.R
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import java.io.IOException
import kotlin.math.PI
import kotlin.math.sin

/*
 * Ekranların canlı parçaları. Hepsi oyunun kendi çizimlerinden alınmış kare dizileridir (araclar/mobil_gorselleri.py):
 * arkadaki köy oyunun içinden çekilmiş kısa bir filmdir, ejderha ile Arthur oyunun kendi hareketleriyle oynar.
 */

/** Kareli webp. Android 8'de yalnız ilk karesi görünür (kareli webp Android 9 ile geldi). */
@Composable
fun HareketliResim(@DrawableRes resim: Int, modifier: Modifier = Modifier) {
    val baglam = LocalContext.current
    val cizim by produceState<Drawable?>(null, resim) { value = withContext(Dispatchers.IO) { cizimiOku(baglam, resim) } }
    LifecycleStartEffect(cizim) {
        (cizim as? Animatable)?.start()
        onStopOrDispose { (cizim as? Animatable)?.stop() }
    }
    AndroidView({ ImageView(it).apply { scaleType = ImageView.ScaleType.FIT_CENTER } }, modifier) { it.setImageDrawable(cizim) }
}

private fun cizimiOku(baglam: Context, resim: Int): Drawable? = try {
    if (Build.VERSION.SDK_INT >= 28) ImageDecoder.decodeDrawable(ImageDecoder.createSource(baglam.resources, resim))
    else BitmapDrawable(baglam.resources, BitmapFactory.decodeResource(baglam.resources, resim))
} catch (hata: IOException) {
    Log.w(ETIKET, "Hareketli resim acilamadi", hata)
    null
}

/** Canlı köy: oyundan çekilmiş film döner; film oynayana kadar (ya da hiç oynamazsa) aynı görüntünün ilk karesi durur. */
@Composable
fun CanliKoy(modifier: Modifier = Modifier, yaklas: Boolean = false) {
    val gezinti by rememberInfiniteTransition(label = "gezinti").animateFloat(0f, 1f,
        infiniteRepeatable(tween(26_000, easing = FastOutSlowInEasing), RepeatMode.Reverse), label = "gezinti")
    val yakin by animateFloatAsState(if (yaklas) 1f else 0f, tween(1400, easing = FastOutSlowInEasing), label = "yaklas")
    var oynuyor by remember { mutableStateOf(false) }
    val saydam by animateFloatAsState(if (oynuyor) 1f else 0f, tween(500), label = "film")
    Box(modifier.fillMaxSize().clipToBounds().background(Color(0xFF669C2C))) {
        Box(Modifier.fillMaxSize().graphicsLayer {
            val o = 1.06f + 0.05f * gezinti + 0.5f * yakin
            scaleX = o
            scaleY = o
            translationX = size.width * 0.022f * (1 - 2 * gezinti) * (1 - yakin)
            translationY = size.height * (0.02f * (2 * gezinti - 1) * (1 - yakin) + 0.06f * yakin)
        }) {
            Image(painterResource(R.drawable.koy), null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
            Film(Modifier.fillMaxSize().graphicsLayer { alpha = saydam }) { oynuyor = it }
        }
    }
}

@Composable
private fun Film(modifier: Modifier, durum: (Boolean) -> Unit) {
    val baglam = LocalContext.current
    val oynatici = remember { KoyFilmi(durum) }
    AndroidView({ TextureView(baglam).apply { surfaceTextureListener = oynatici; isOpaque = false; oynatici.ekran = this } },
        modifier, onRelease = { oynatici.birak() })
    LifecycleStartEffect(Unit) {
        oynatici.acik(true)
        onStopOrDispose { oynatici.acik(false) }
    }
}

private class KoyFilmi(private val durum: (Boolean) -> Unit) : TextureView.SurfaceTextureListener {
    var ekran: TextureView? = null
    private var oynatici: MediaPlayer? = null
    private var hazir = false
    private var acik = false

    fun acik(a: Boolean) {
        acik = a
        if (hazir) oynatici?.run { if (a) start() else pause() }
    }

    fun birak() {
        hazir = false
        oynatici?.release()
        oynatici = null
        durum(false)
    }

    override fun onSurfaceTextureAvailable(yuzey: SurfaceTexture, en: Int, boy: Int) {
        val e = ekran ?: return
        try {
            oynatici = MediaPlayer().apply {
                e.resources.openRawResourceFd(R.raw.koy).use { setDataSource(it.fileDescriptor, it.startOffset, it.length) }
                setSurface(Surface(yuzey))
                isLooping = true
                setVolume(0f, 0f)
                setOnPreparedListener {
                    hazir = true
                    kirp(e.width, e.height)
                    if (acik) it.start()
                }
                setOnInfoListener { _, bilgi, _ ->
                    if (bilgi == MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START) {
                        Log.i(ETIKET, "Koy filmi oynuyor")
                        durum(true)
                    }
                    false
                }
                setOnErrorListener { _, ne, ek ->
                    Log.w(ETIKET, "Koy filmi oynamadi: $ne/$ek")
                    birak()
                    true
                }
                prepareAsync()
            }
        } catch (hata: IOException) {
            Log.w(ETIKET, "Koy filmi acilamadi", hata)
            birak()
        }
    }

    /** ContentScale.Crop ile aynı: film ekranı doldurur, taşan kenarı kesilir. */
    private fun kirp(en: Int, boy: Int) {
        val o = oynatici ?: return
        if (en == 0 || boy == 0 || o.videoWidth == 0) return
        val buyut = maxOf(en.toFloat() / o.videoWidth, boy.toFloat() / o.videoHeight)
        ekran?.setTransform(Matrix().apply {
            setScale(o.videoWidth * buyut / en, o.videoHeight * buyut / boy, en / 2f, boy / 2f)
        })
    }

    override fun onSurfaceTextureSizeChanged(yuzey: SurfaceTexture, en: Int, boy: Int) = kirp(en, boy)
    override fun onSurfaceTextureUpdated(yuzey: SurfaceTexture) = Unit
    override fun onSurfaceTextureDestroyed(yuzey: SurfaceTexture): Boolean {
        birak()
        return true
    }
}

/** Ekranı baştan başa geçen ejderha; geçişler arasında gökyüzü bir süre boş kalır. */
@Composable
fun UcanEjderha(@DrawableRes resim: Int, modifier: Modifier = Modifier, sure: Int = 15_000, boyOrani: Float = 0.5f) {
    val yol by rememberInfiniteTransition(label = "ucus").animateFloat(0f, 1f,
        infiniteRepeatable(tween(sure, easing = LinearEasing)), label = "ucus")
    BoxWithConstraints(modifier.fillMaxSize()) {
        val boy = maxHeight * boyOrani
        HareketliResim(resim, Modifier.height(boy).width(boy).graphicsLayer {
            val p = yol * 1.5f // son üçte birinde ekranın dışında
            translationX = -size.width + (maxWidth.toPx() + size.width) * p
            // Sola bakan kanat çırpışıyla aynı yönde, hafifçe alçalarak süzülür
            translationY = maxHeight.toPx() * (-0.10f + 0.28f * p) + size.height * 0.05f * sin(p * 4 * PI).toFloat()
        })
    }
}

/** Ekran açılırken parçalar sırayla yerine oturur. */
fun Modifier.yerineOtur(sira: Int, yukaridan: Boolean = false): Modifier = composed {
    val d = remember { Deger(0f) }
    LaunchedEffect(Unit) {
        delay(120L + 110L * sira)
        d.animateTo(1f, spring(Spring.DampingRatioLowBouncy, Spring.StiffnessLow))
    }
    graphicsLayer {
        alpha = d.value.coerceIn(0f, 1f)
        translationY = (1 - d.value) * 60.dp.toPx() * (if (yukaridan) -1 else 1)
    }
}

/** Yazının altında kalan yeri koyulaştıran geçiş. */
@Composable
fun Golgele(soldan: Float = 0.75f, alttan: Float = 0.6f) {
    Box(Modifier.fillMaxSize().background(Brush.horizontalGradient(
        0f to Color.Black.copy(alpha = soldan), 0.6f to Color.Transparent)))
    Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
        0.55f to Color.Transparent, 1f to Color.Black.copy(alpha = alttan))))
}

/** Kral Arthur, oyunun kendi konuşma balonuyla. */
@Composable
fun Arthur(soz: String, modifier: Modifier = Modifier) = BoxWithConstraints(modifier) {
    val boy = maxHeight * 0.74f
    HareketliResim(R.drawable.arthur, Modifier.width(boy * 0.62f).height(boy)
        .align(Alignment.BottomEnd).offset(y = boy * 0.03f))
    KonusmaBalonu(soz, Modifier.align(Alignment.TopStart)
        .padding(end = minOf(boy * 0.30f, maxWidth * 0.14f)))
}

@Composable
fun KonusmaBalonu(soz: String, modifier: Modifier = Modifier) = Box(
    modifier.parcali(R.drawable.balon, 290, 70, 100, 200, 22.dp).padding(start = 16.dp, end = 22.dp, top = 12.dp, bottom = 42.dp),
) { Yazi(soz, kalin = true, boy = 15.sp) }
