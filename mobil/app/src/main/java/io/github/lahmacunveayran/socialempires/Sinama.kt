package io.github.lahmacunveayran.socialempires

import android.app.Activity
import android.graphics.Bitmap
import android.os.Handler
import android.os.HandlerThread
import android.util.Log
import android.view.PixelCopy
import androidx.activity.ComponentActivity
import androidx.lifecycle.lifecycleScope
import io.github.lahmacunveayran.socialempires.arayuz.YanSayfa
import io.github.lahmacunveayran.socialempires.oyun.OyunDurumu
import io.github.lahmacunveayran.socialempires.oyun.OyunYuzeyi
import io.github.lahmacunveayran.socialempires.oyun.Sayfa
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import java.io.File
import kotlin.coroutines.resume

/**
 * Emülatördeki kabul sınaması (mobil/sinama.sh). Yalnızca hata ayıklama yapısında ve `sinama` ek değeriyle çalışır:
 * yeni imparatorluk kurup girer, ekran görüntülerini ve ölçümleri bırakır. Ekran görüntüsünü uygulamanın kendisi alır;
 * adb screencap emülatörün grafik katmanını düşürüyordu.
 */
object Sinama {
    private var istendi = false

    fun acik(etkinlik: Activity): Boolean {
        if (BuildConfig.DEBUG && etkinlik.intent.getBooleanExtra("sinama", false)) {
            istendi = true
            if (etkinlik.intent.hasExtra("vulkan")) Ayarlar(etkinlik).vulkan = etkinlik.intent.getBooleanExtra("vulkan", true)
        }
        return istendi
    }

    fun anaEkran(e: ComponentActivity, yan: (YanSayfa?) -> Unit, gir: () -> Unit) = e.lifecycleScope.launch {
        Sunucu.durum.first { it == Sunucu.Durum.Hazir }
        delay(6000)
        pencere(e, "1-ana")
        for (sayfa in YanSayfa.entries) {
            yan(sayfa)
            delay(3000)
            pencere(e, "1-${sayfa.name.lowercase()}")
        }
        yan(null)
        gir()
    }

    fun oyun(e: ComponentActivity, yuzey: OyunYuzeyi, durum: OyunDurumu, kademe: (Int) -> Unit) = e.lifecycleScope.launch {
        delay(4000)
        pencere(e, "2-yukleme")
        while (!durum.yuklendi && durum.hata == null) delay(500)
        for (i in 1..4) {
            delay(8000)
            Log.i(ETIKET, "SINAMA olcum ${durum.olcum}")
        }
        yuzeyiCek(e, yuzey, "3-oyun")
        for (k in KADEMELER.indices) {
            kademe(k)
            delay(5000)
            yuzeyiCek(e, yuzey, "kademe-$k")
        }
        durum.ac(Sayfa.MENU)
        delay(1500)
        pencere(e, "4-menu")
        durum.ac(Sayfa.KURSU)
        delay(3000)
        pencere(e, "5-kursu")
        durum.ac(Sayfa.AYARLAR)
        delay(1500)
        pencere(e, "6-ayarlar")
        durum.sayfa = null
        Log.i(ETIKET, "SINAMA bitti ${durum.hata ?: ""}")
    }

    private suspend fun pencere(e: Activity, ad: String) {
        val k = e.window.decorView
        val resim = Bitmap.createBitmap(k.width, k.height, Bitmap.Config.ARGB_8888)
        yaz(e, ad, resim, kopyala { h, s -> PixelCopy.request(e.window, resim, s, h) })
    }

    private suspend fun yuzeyiCek(e: Activity, yuzey: OyunYuzeyi, ad: String) {
        val resim = Bitmap.createBitmap(yuzey.width, yuzey.height, Bitmap.Config.ARGB_8888)
        yaz(e, ad, resim, kopyala { h, s -> PixelCopy.request(yuzey, resim, s, h) })
    }

    private suspend fun kopyala(is_: (Handler, PixelCopy.OnPixelCopyFinishedListener) -> Unit): Int {
        val isci = HandlerThread("ekran").apply { start() }
        return suspendCancellableCoroutine { devam ->
            is_(Handler(isci.looper)) { sonuc ->
                isci.quitSafely()
                devam.resume(sonuc)
            }
        }
    }

    private fun yaz(e: Activity, ad: String, resim: Bitmap, sonuc: Int) {
        val renkler = HashSet<Int>()
        for (x in 0 until resim.width step 8) for (y in 0 until resim.height step 8) renkler.add(resim.getPixel(x, y))
        File(e.filesDir, "sinama").apply { mkdirs() }.resolve("$ad.png").outputStream().use {
            resim.compress(Bitmap.CompressFormat.PNG, 100, it)
        }
        Log.i(ETIKET, "SINAMA ekran $ad sonuc=$sonuc renk=${renkler.size} ${resim.width}x${resim.height}")
    }
}
