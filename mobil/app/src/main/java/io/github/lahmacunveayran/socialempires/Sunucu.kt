package io.github.lahmacunveayran.socialempires

import android.content.Context
import android.util.Log
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.SecureRandom
import kotlin.concurrent.thread

/** Oyunun Python sunucusu (oyun/sunucu.py), uygulamanın içinde ve yalnızca bu uygulamaya açık. */
object Sunucu {
    /** Eski uygulama 5050'yi, Wi-Fi ile taşıma 5051'i kullanır; ikisi de aynı anda açık olabilir. */
    private const val KAPI = 5052
    const val ADRES = "http://127.0.0.1:$KAPI"
    private const val HAZIR_SURESI_MS = 240_000L

    /** Yalnızca bu süreç bilir; aynı cihazdaki öteki uygulamalar kayıtlara ulaşamaz (sunucu.py `_uygulama_jetonu`). */
    val jeton: String = ByteArray(24).also { SecureRandom().nextBytes(it) }.joinToString("") { "%02x".format(it) }

    sealed interface Durum {
        data object Aciliyor : Durum
        data object Hazir : Durum
        data class Hata(val ayrinti: String) : Durum
    }

    private val _durum = MutableStateFlow<Durum>(Durum.Aciliyor)
    val durum: StateFlow<Durum> = _durum
    private var calisiyor = false

    @Synchronized
    fun baslat(baglam: Context) {
        if (calisiyor) return
        calisiyor = true
        _durum.value = Durum.Aciliyor
        val uygulama = baglam.applicationContext
        thread(name = "oyun-sunucusu", isDaemon = true) {
            val hata = try {
                if (!Python.isStarted()) Python.start(AndroidPlatform(uygulama))
                val taban = File(uygulama.filesDir, "socialempires").path
                Python.getInstance().getModule("mobil_giris").callAttr("baslat", taban, jeton, KAPI)
                "Sunucu kapandı."
            } catch (h: Throwable) {
                Log.e(ETIKET, "Sunucu acilamadi", h)
                h.message ?: h.toString()
            }
            synchronized(this) { calisiyor = false }
            _durum.value = Durum.Hata(hata)
        }
        thread(name = "oyun-bekleme", isDaemon = true) {
            val son = System.currentTimeMillis() + HAZIR_SURESI_MS
            while (_durum.value == Durum.Aciliyor) {
                if (hazirMi()) {
                    _durum.compareAndSet(Durum.Aciliyor, Durum.Hazir)
                } else if (System.currentTimeMillis() > son) {
                    _durum.compareAndSet(Durum.Aciliyor, Durum.Hata("Sunucu 4 dakikada hazır olmadı."))
                } else {
                    Thread.sleep(250)
                }
            }
        }
    }

    private fun hazirMi(): Boolean = try {
        val baglanti = URL("$ADRES/saglik/hazir").openConnection() as HttpURLConnection
        baglanti.connectTimeout = 1000
        baglanti.readTimeout = 2000
        try {
            baglanti.responseCode == 200
        } finally {
            baglanti.disconnect()
        }
    } catch (_: IOException) {
        false
    }
}
