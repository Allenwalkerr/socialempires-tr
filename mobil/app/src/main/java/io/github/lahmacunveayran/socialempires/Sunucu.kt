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
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import kotlin.concurrent.thread

/** Oyunun Python sunucusu (oyun/sunucu.py), uygulamanın içinde ve yalnızca bu uygulamaya açık. */
object Sunucu {
    /** Eski uygulama 5050'yi, Wi-Fi ile taşıma 5051'i kullanır; ikisi de aynı anda açık olabilir. */
    private const val KAPI = 5052
    const val ADRES = "http://127.0.0.1:$KAPI"
    private const val HAZIR_SURESI_MS = 240_000L

    /** Yalnızca bu süreç bilir; aynı cihazdaki öteki uygulamalar kayıtlara ulaşamaz (sunucu.py `_uygulama_jetonu`). */
    val jeton: String = rastgele()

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
        if (calisiyor) { // sunucu hâlâ açılıyor ama süre dolmuştu: yeniden beklenir (DAG-21)
            if (_durum.value is Durum.Hata) bekle()
            return
        }
        calisiyor = true
        bekle() // sunucudan önce: hemen çıkan hata "açılıyor"un altında kalmasın
        val uygulama = baglam.applicationContext
        thread(name = "oyun-sunucusu", isDaemon = true) {
            val hata = try {
                if (!Python.isStarted() && yarimiSil(File(uygulama.filesDir, "chaquopy")))
                    uygulama.getSharedPreferences("chaquopy", Context.MODE_PRIVATE).edit().clear().commit()
                if (!Python.isStarted()) Python.start(AndroidPlatform(uygulama))
                val taban = File(uygulama.filesDir, "socialempires").path
                Python.getInstance().getModule("mobil_giris").callAttr("baslat", taban, jeton, KAPI)
                "Sunucu kapandı."
            } catch (h: Throwable) {
                Log.e(ETIKET, "Sunucu acilamadi", h)
                h.message ?: h.toString()
            }
            synchronized(this) {
                calisiyor = false
                _durum.value = Durum.Hata(hata)
            }
        }
    }

    private fun bekle() {
        _durum.value = Durum.Aciliyor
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

    /**
     * İlk açılış sürerken cihaz kapanırsa Python'un dosyaları 0 bayt kalır; Chaquopy onları çıkarılmış sayar ve uygulama bir
     * daha açılamaz (DAG-20). Yalnızca uygulamayla gelen dosyalar silinir, Chaquopy yeniden çıkarır.
     */
    internal fun yarimiSil(python: File): Boolean =
        python.walk().any { it.isFile && it.length() == 0L && it.extension in setOf("imy", "so", "pem") } && python.deleteRecursively()

    private fun rastgele() = ByteArray(24).also { SecureRandom().nextBytes(it) }.onaltilik()

    /** Sunucunun `soru`ya vermesi gereken yanıt; yalnızca jetonu bilen hesaplar (oyun/sunucu.py saglik_hazir). */
    internal fun beklenenYanit(jeton: String, soru: String): String =
        Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(jeton.toByteArray(), "HmacSHA256")) }
            .doFinal(soru.toByteArray()).onaltilik()

    private fun ByteArray.onaltilik() = joinToString("") { "%02x".format(it) }

    private fun hazirMi(): Boolean = try {
        val soru = rastgele()
        val baglanti = URL("$ADRES/saglik/hazir?s=$soru").openConnection() as HttpURLConnection
        baglanti.connectTimeout = 1000
        baglanti.readTimeout = 2000
        try {
            baglanti.responseCode == 200 &&
                baglanti.inputStream.use { it.bufferedReader().readText() } == beklenenYanit(jeton, soru)
        } finally {
            baglanti.disconnect()
        }
    } catch (_: IOException) {
        false
    }
}
