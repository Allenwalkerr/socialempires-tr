package io.github.lahmacunveayran.socialempires

import android.app.Activity
import android.graphics.Bitmap
import android.os.Debug
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import android.util.Log
import android.view.MotionEvent
import android.view.PixelCopy
import androidx.activity.ComponentActivity
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import io.github.lahmacunveayran.socialempires.arayuz.YanSayfa
import io.github.lahmacunveayran.socialempires.oyun.OyunDurumu
import io.github.lahmacunveayran.socialempires.oyun.OyunEtkinligi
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
    private var ikinciTur = false
    private var acKapa = 5
    private const val YUKLENIRKEN = 3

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
        if (ikinciTur) return@launch ikinci(e, yuzey, durum)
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
        // Eğitimin ilk "İleri" düğmesi: oyun dokunuşu alırsa adımı sunucuya yazar
        dokun(yuzey, 0.705f, 0.25f)
        // Sabit süre yetmez: yavaş emülatörde kayıt 4,3 saniyede geldi (çalışma 53005301092)
        var adim = 0
        for (i in 1..20) {
            delay(1000)
            adim = runCatching { Api.egitimAdimi() }.getOrDefault(-1)
            if (adim > 0) break
        }
        Log.i(ETIKET, "SINAMA dokunus adim=$adim")
        yuzeyiCek(e, yuzey, "6-dokunus")
        // Eğitim oyun açıkken biter ve ekran o anda büyür: ilk sürümde tam burada bozuluyordu (DNT-95)
        (e as OyunEtkinligi).oyunCagrisi("TUTORIAL_COMPLETED", "[]")
        delay(8000)
        yuzeyiCek(e, yuzey, "6-gecis") // pencere kopyası oyun yüzeyini içermez, bembeyaz çıkıyordu
        Log.i(ETIKET, "SINAMA gecis yuzey=${yuzey.width}x${yuzey.height} pencere=${e.window.decorView.width}x${e.window.decorView.height}")
        ikinciTur = true
        OyunEtkinligi.giris = Api.gir(OyunEtkinligi.giris!!.imparatorluk.uid)
        e.recreate()
    }

    /** Eğitim bittikten sonraki hali: tam ekran, sürüklenen harita. */
    private suspend fun ikinci(e: ComponentActivity, yuzey: OyunYuzeyi, durum: OyunDurumu) {
        if (acKapa == YUKLENIRKEN) { // oyuncu yükleme bitmeden çıkarsa
            acKapa--
            delay(2500)
            Log.i(ETIKET, "SINAMA yuklenirken kapat-ac yuklendi=${durum.yuklendi}")
            return e.recreate()
        }
        while (!durum.yuklendi && durum.hata == null) delay(500)
        // Çizim sürerken kapatıp açma: yüzeyin motordan önce yok olması zamanlamaya bağlıdır, tek deneme yetmez
        if (acKapa-- > 0) {
            delay(1500L + 137 * acKapa)
            Log.i(ETIKET, "SINAMA kapat-ac $acKapa bellek=${Debug.getPss() / 1024}MB ${durum.hata ?: ""}")
            return e.recreate()
        }
        delay(12000)
        yuzeyiCek(e, yuzey, "7-tamekran")
        dokun(yuzey, 0.5f, 0.6f, 0.3f, 0.4f)
        delay(4000)
        yuzeyiCek(e, yuzey, "8-surukleme")
        Log.i(ETIKET, "SINAMA bitti ${durum.hata ?: ""}")
        // mobil/sinama.sh ana ekrana çıkıp döner
        e.lifecycle.currentStateFlow.first { !it.isAtLeast(Lifecycle.State.STARTED) }
        e.lifecycle.currentStateFlow.first { it == Lifecycle.State.RESUMED }
        delay(5000)
        yuzeyiCek(e, yuzey, "9-donus")
        Log.i(ETIKET, "SINAMA donus tamam ${durum.hata ?: ""}")
    }

    private suspend fun dokun(y: OyunYuzeyi, x1: Float, y1: Float, x2: Float = x1, y2: Float = y1) {
        val bas = SystemClock.uptimeMillis()
        fun olay(tur: Int, x: Float, yy: Float) =
            y.dispatchTouchEvent(MotionEvent.obtain(bas, SystemClock.uptimeMillis(), tur, x * y.width, yy * y.height, 0))
        olay(MotionEvent.ACTION_DOWN, x1, y1)
        for (i in 1..5) {
            delay(250) // yavaş emülatörde her adım ayrı kareye düşsün
            olay(MotionEvent.ACTION_MOVE, x1 + (x2 - x1) * i / 5, y1 + (y2 - y1) * i / 5)
        }
        delay(250)
        olay(MotionEvent.ACTION_UP, x2, y2)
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
        Log.i(ETIKET, "SINAMA ekran $ad sonuc=$sonuc renk=${renkler.size} kenar=${enBosKenar(resim)} ${resim.width}x${resim.height}")
    }

    /**
     * Ekranın kenarındaki 20 parçadan en az renklisindeki renk sayısı. Çimen dokuludur; düz renk parça, oyunun orayı
     * çizmediğini gösterir (DNT-98: kaydırılana kadar boş kalan kenarlar).
     */
    private fun enBosKenar(r: Bitmap): Int {
        val en = r.width / 6
        val boy = r.height / 6
        return (0 until 36).filter { it / 6 in listOf(0, 5) || it % 6 in listOf(0, 5) }.minOf { k ->
            val noktalar = IntArray(en * boy)
            r.getPixels(noktalar, 0, en, k % 6 * en, k / 6 * boy, en, boy)
            noktalar.toHashSet().size
        }
    }
}
