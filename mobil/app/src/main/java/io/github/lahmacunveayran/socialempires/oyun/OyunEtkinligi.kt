package io.github.lahmacunveayran.socialempires.oyun

import android.os.Bundle
import android.util.Log
import android.view.Gravity
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.addCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.ui.platform.ComposeView
import androidx.lifecycle.lifecycleScope
import io.github.lahmacunveayran.socialempires.Api
import io.github.lahmacunveayran.socialempires.ArayuzBoyu
import io.github.lahmacunveayran.socialempires.Ayarlar
import io.github.lahmacunveayran.socialempires.ETIKET
import io.github.lahmacunveayran.socialempires.Giris
import io.github.lahmacunveayran.socialempires.KADEMELER
import io.github.lahmacunveayran.socialempires.OtomatikKademe
import io.github.lahmacunveayran.socialempires.Sinama
import io.github.lahmacunveayran.socialempires.arayuz.Manzara
import io.github.lahmacunveayran.socialempires.motor.Motor
import io.github.lahmacunveayran.socialempires.motor.MotorDinleyici
import io.github.lahmacunveayran.socialempires.tamEkran
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.File
import java.io.IOException

/** Oyun ekranı: motorun yüzeyi, üstünde yükleme perdesi ve oyun menüsü. */
class OyunEtkinligi : ComponentActivity(), MotorDinleyici {
    private lateinit var ayarlar: Ayarlar
    private lateinit var motor: Motor
    private lateinit var yuzey: OyunYuzeyi
    private lateinit var otomatik: OtomatikKademe
    private val durum = OyunDurumu()
    private var manzara: ComposeView? = null
    private var kaydedilecek: ByteArray? = null
    private val yedekYeri = registerForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { adres ->
        val icerik = kaydedilecek
        kaydedilecek = null
        if (adres != null && icerik != null) lifecycleScope.launch {
            val tamam = withContext(Dispatchers.IO) {
                runCatching { contentResolver.openOutputStream(adres)!!.use { it.write(icerik) } }.isSuccess
            }
            bildir(if (tamam) "Yedek kaydedildi." else "Yedek kaydedilemedi.")
        }
    }

    override fun onCreate(kayitli: Bundle?) {
        super.onCreate(kayitli)
        val giris = giris
        if (giris == null) { // Android süreci kapatıp yalnızca bu ekranı geri getirdi: oyun baştan seçilir
            finish()
            return
        }
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        tamEkran()
        ayarlar = Ayarlar(this)
        otomatik = OtomatikKademe(ayarlar.kademe)
        val kademe = KADEMELER[ayarlar.kademe]
        motor = Motor(this, giris.swf, giris.parametreler, Api.motorCerezi, File(filesDir, "motor").apply { mkdirs() }.path,
            ayarlar.vulkan, kademe.kalite, ayarlar.ses / 100f)
        yuzey = OyunYuzeyi(this, motor).apply {
            arayuz = ArayuzBoyu.entries[ayarlar.arayuz]
            oran = kademe.oran
            egitim = giris.egitim
        }
        durum.giris = giris
        durum.hizGoster = ayarlar.hizGoster
        val kok = FrameLayout(this)
        if (giris.egitim) {
            manzara = ComposeView(this).apply { setContent { Manzara(true) } }
            kok.addView(manzara)
        }
        // Ekran eğitimin ortasında yeniden kurulduysa oyun eğitimi baştan başlatmaz (Base/tutorialCheck @36)
        if (giris.egitim) lifecycleScope.launch {
            if (runCatching { Api.egitimAdimi() }.getOrDefault(0) > 0 && !durum.yuklendi) egitimsiz()
        }
        kok.addView(yuzey, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT, Gravity.CENTER))
        kok.addView(ComposeView(this).apply { setContent { OyunUstu(durum, ayarlar, islemler) } })
        setContentView(kok)
        onBackPressedDispatcher.addCallback(this) { durum.geri() }
        if (Sinama.acik(this)) Sinama.oyun(this, yuzey, durum, islemler::kademe)
    }

    private val islemler = object : OyunIslemleri {
        override fun kademe(sira: Int) {
            ayarlar.kademe = sira
            KADEMELER[sira].let {
                motor.kalite(it.kalite)
                yuzey.oran = it.oran
            }
        }

        override fun otomatik(acik: Boolean) {
            ayarlar.otomatik = acik
            if (acik) otomatik = OtomatikKademe(ayarlar.kademe)
        }

        override fun arayuz(boy: ArayuzBoyu) {
            ayarlar.arayuz = boy.ordinal
            yuzey.arayuz = boy
        }

        override fun ses(yuzde: Int) {
            ayarlar.ses = yuzde
            motor.ses(yuzde / 100f)
        }

        override fun yedekAl() {
            lifecycleScope.launch {
                try {
                    kaydedilecek = Api.bayt("/kayit/indir")
                    yedekYeri.launch("${durum.giris?.imparatorluk?.ad ?: "imparatorluk"}.seyedek.json")
                } catch (hata: IOException) {
                    bildir(hata.message ?: "Yedek alınamadı.")
                }
            }
        }

        override fun cik() = finish()
        override fun yenidenAc() = recreate()
        override fun bildir(yazi: String) = this@OyunEtkinligi.bildir(yazi)
    }

    private fun bildir(yazi: String) = Toast.makeText(this, yazi, Toast.LENGTH_LONG).show()

    // --- Motor (kendi iş parçacığından)

    override fun oyunCagrisi(ad: String, degerler: String) = runOnUiThread {
        val d = try {
            JSONArray(degerler)
        } catch (_: JSONException) {
            JSONArray()
        }
        when (ad) {
            // Base/UpdateGame3: harita kuruldu. Oyun menülerini ancak tam ekran olayında kenarlara dizer.
            "flashLoaded" -> {
                Log.i(ETIKET, "Oyun acildi")
                durum.yuklendi = true
                goruntuyuDenetle()
                if (yuzey.egitim) egitimiBekle() else motor.tamEkran(true)
            }
            "showPopupSEHelpSocialItem" -> botYardimi(JSONObject().put("tur", "sosyal").put("tx", d.optInt(0))
                .put("ty", d.optInt(1)).put("town", d.optInt(2)).put("id", d.optInt(3)))
            "showPopupSEHelpOffer" -> botYardimi(JSONObject().put("tur", "teklif").put("no", d.optInt(0)))
            "gotoBuy" -> durum.ac(Sayfa.HAZINE)
            "toggleFullscreen" -> durum.ac(Sayfa.MENU)
            else -> Log.d(ETIKET, "Oyun cagrisi: $ad")
        }
    }

    /** Oyun açıldı ama ekran boşsa öteki çizim sürücüsüyle yeniden açılır; oyuncunun ayar araması gerekmez. */
    private fun goruntuyuDenetle() = lifecycleScope.launch {
        if (ayarlar.surucuDegisti) return@launch
        repeat(3) {
            delay(2500)
            if (!yuzey.bos()) return@launch
        }
        ayarlar.surucuDegisti = true
        ayarlar.vulkan = !ayarlar.vulkan
        Log.w(ETIKET, "Goruntu bos, surucu degisti: vulkan=${ayarlar.vulkan}")
        recreate()
    }

    private fun egitimiBekle() = lifecycleScope.launch {
        while (runCatching { Api.egitimAdimi() }.getOrDefault(0) < EGITIM_SONU) delay(3000)
        Log.i(ETIKET, "Egitim bitti")
        egitimsiz()
        motor.tamEkran(true)
    }

    private fun egitimsiz() {
        yuzey.egitim = false
        manzara?.let { (it.parent as ViewGroup).removeView(it) }
        manzara = null
    }

    /** Oyunun "arkadaşından iste" düğmeleri: sunucu bir bot yazar, oyun yeni yardımcıyı okur. */
    private fun botYardimi(istek: JSONObject) {
        lifecycleScope.launch {
            try {
                Api.json("/yardim/bot", istek)
                motor.geriCagri("forceReloadInfo")
            } catch (hata: IOException) {
                bildir(hata.message ?: "Yardım gelmedi.")
            }
        }
    }

    override fun motorDurumu(tur: String, veri: String) = runOnUiThread {
        when (tur) {
            "olcum" -> olcum(JSONObject(veri))
            "cizici" -> Log.i(ETIKET, "Cizici: $veri")
            "hata" -> {
                Log.e(ETIKET, "Motor hatasi: $veri")
                durum.hata = veri
            }
            else -> Log.i(ETIKET, "$tur: $veri")
        }
    }

    private fun olcum(o: JSONObject) {
        val hiz = o.getDouble("hiz")
        durum.hiz = hiz
        durum.olcum = "$o"
        if (!ayarlar.otomatik || !durum.yuklendi || durum.sayfa != null) return
        otomatik.olcum(hiz, o.getDouble("hedef"))?.let {
            Log.i(ETIKET, "Goruntu kademesi: ${KADEMELER[it].ad} (hiz $hiz)")
            islemler.kademe(it)
            goruntuyuDenetle() // sürücü bir kademede çizip ötekinde boş bırakabiliyor
        }
    }

    override fun klavye(acik: Boolean) = runOnUiThread { yuzey.klavye(acik) }

    // --- Yaşam döngüsü

    override fun onStart() {
        super.onStart()
        if (::motor.isInitialized) motor.duraklat(false)
    }

    override fun onStop() {
        super.onStop()
        if (::motor.isInitialized) motor.duraklat(true)
    }

    override fun onWindowFocusChanged(odakta: Boolean) {
        super.onWindowFocusChanged(odakta)
        if (odakta) tamEkran()
    }

    override fun onDestroy() {
        if (::motor.isInitialized) motor.kapat()
        super.onDestroy()
    }

    companion object {
        /** TutorialMain/endTutorial @97: eğitim bitince completarTutorial(15). */
        private const val EGITIM_SONU = 15

        /** Ana ekranın hazırladığı giriş; oyuncunun arkadaş listesi büyük olduğu için Intent'e konmaz. */
        var giris: Giris? = null
    }
}
