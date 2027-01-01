package io.github.lahmacunveayran.socialempires

import android.graphics.Bitmap
import android.graphics.Canvas
import androidx.activity.ComponentActivity
import androidx.compose.runtime.Composable
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import io.github.lahmacunveayran.socialempires.arayuz.AnaEkran
import io.github.lahmacunveayran.socialempires.arayuz.YanSayfa
import io.github.lahmacunveayran.socialempires.oyun.OyunDurumu
import io.github.lahmacunveayran.socialempires.oyun.OyunIslemleri
import io.github.lahmacunveayran.socialempires.oyun.OyunUstu
import io.github.lahmacunveayran.socialempires.oyun.Sayfa
import org.junit.After
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File
import java.net.InetAddress
import java.net.ServerSocket
import kotlin.concurrent.thread

/**
 * Ekranların gerçek arayüz koduyla, cihaz olmadan çizimi. Boylar: dar telefon, 20:9 telefon, tablet.
 * Resimler mobil/app/build/ekranlar'a yazılır; düğmeler ekranın dışına taşar ya da üst üste binerse test düşer.
 */
@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], application = android.app.Application::class)
class EkranTesti(private val cihaz: String, private val boyut: String) {
    @get:Rule val kural = createAndroidComposeRule<ComponentActivity>()
    private lateinit var sunucu: ServerSocket
    @Volatile private var liste = IMPARATORLUKLAR

    @Before fun baslat() {
        RuntimeEnvironment.setQualifiers("+$boyut")
        sunucu = ServerSocket(5052, 50, InetAddress.getLoopbackAddress())
        thread(isDaemon = true) {
            while (!sunucu.isClosed) try {
                sunucu.accept().use { baglanti ->
                    val satirlar = baglanti.getInputStream().bufferedReader().let { o -> generateSequence { o.readLine() }.takeWhile { it.isNotEmpty() }.toList() }
                    val yol = satirlar.first().split(' ')[1].substringBefore('?')
                    val dosya = File("../../templates$yol")
                    val yanit = if (yol == "/uygulama/imparatorluklar") liste.toByteArray() else dosya.takeIf { it.isFile }?.readBytes()
                    baglanti.getOutputStream().apply {
                        write("HTTP/1.1 ${if (yanit == null) "404 Yok" else "200 OK"}\r\nContent-Length: ${yanit?.size ?: 0}\r\nConnection: close\r\n\r\n".toByteArray())
                        yanit?.let(::write)
                        flush()
                    }
                }
            } catch (_: java.io.IOException) {
            }
        }
    }

    @After fun durdur() = sunucu.close()

    private fun ciz(ad: String, ms: Long = 6000, icerik: @Composable () -> Unit): Bitmap {
        kural.mainClock.autoAdvance = false
        kural.setContent(icerik)
        // Görseller ve sunucu yanıtı başka iş parçacıklarından gelir
        for (i in 1..12) {
            Thread.sleep(60)
            kural.mainClock.advanceTimeBy(ms / 12)
            org.robolectric.shadows.ShadowLooper.idleMainLooper()
        }
        val pencere = kural.activity.window.decorView
        val resim = Bitmap.createBitmap(pencere.width, pencere.height, Bitmap.Config.ARGB_8888)
        pencere.draw(Canvas(resim))
        File("build/ekranlar").apply { mkdirs() }.resolve("$cihaz-$ad.png").outputStream().use { resim.compress(Bitmap.CompressFormat.PNG, 100, it) }
        return resim
    }

    private fun sigar(vararg yazilar: String) {
        val ekran = kural.onRoot().fetchSemanticsNode().boundsInRoot
        val kutular = yazilar.map { it to kural.onNodeWithText(it, useUnmergedTree = true).fetchSemanticsNode().boundsInRoot }
        for ((ad, k) in kutular) {
            assertTrue("$ad ekrana sığmıyor: $k / $ekran", k.left >= ekran.left && k.top >= ekran.top && k.right <= ekran.right && k.bottom <= ekran.bottom)
            assertTrue("$ad görünmüyor", k.width > 20 && k.height > 16)
        }
        for (i in kutular.indices) for (j in 0 until i) {
            val (a, x) = kutular[i]
            val (b, y) = kutular[j]
            assertTrue("$a ile $b üst üste", x.left >= y.right || y.left >= x.right || x.top >= y.bottom || y.top >= x.bottom)
        }
    }

    @Composable
    private fun Ana(durum: Sunucu.Durum, yan: YanSayfa? = null) = AnaEkran(durum, 0, false, {}, {}, {}, {}, {}, yan, {}, {})

    @Test fun anaEkran() {
        val resim = ciz("ana") { Ana(Sunucu.Durum.Hazir) }
        sigar("OYNA", "Ayşe Sultan", "Godot", "Yeni Köy", "Yedek Yükle", "Cihaza Taşı", "İnternetsiz", "Ayarlar")
        if (cihaz == "tablet") { // mobil/sinama.sh 1280×800'de (105, 738)'e dokunur
            val k = kural.onNodeWithText("Godot", useUnmergedTree = true).fetchSemanticsNode().boundsInRoot
            val o = resim.width / 1280f
            assertTrue("sinama.sh'deki yer değişti: $k", k.contains(androidx.compose.ui.geometry.Offset(105 * o, 738 * o)))
        }
    }

    @Test fun ilkKoy() {
        liste = """{"imparatorluklar":[]}"""
        val resim = ciz("ilk-koy") { Ana(Sunucu.Durum.Hazir) }
        sigar("İmparatorluğunu Kur", "Yedek Yükle", "Ayarlar")
        if (cihaz == "tablet") { // mobil/sinama.sh 1280×800'de (400, 590)'a dokunur
            val k = kural.onNodeWithText("İmparatorluğunu Kur", useUnmergedTree = true).fetchSemanticsNode().boundsInRoot
            val o = resim.width / 1280f
            assertTrue("sinama.sh'deki yer değişti: $k", k.contains(androidx.compose.ui.geometry.Offset(400 * o, 590 * o)))
        }
    }

    @Test fun ilkAcilis() {
        ciz("acilis") { Ana(Sunucu.Durum.Hata("bağlantı noktası dolu")) }
        sigar("Yeniden Dene", "Ayarlar")
    }

    @Test fun cihazAyarlari() {
        ciz("cihaz-ayarlari") { Ana(Sunucu.Durum.Hazir, YanSayfa.AYARLAR) }
        sigar("Vulkan", "OpenGL")
    }

    private val islemler = object : OyunIslemleri {
        override fun kademe(sira: Int) = Unit
        override fun otomatik(acik: Boolean) = Unit
        override fun arayuz(boy: ArayuzBoyu) = Unit
        override fun ses(yuzde: Int) = Unit
        override fun yedekAl() = Unit
        override fun cik() = Unit
        override fun yenidenAc() = Unit
        override fun bildir(yazi: String) = Unit
    }

    private fun oyun(ad: String, hazirla: OyunDurumu.() -> Unit) {
        val durum = OyunDurumu().apply {
            giris = Giris(Imparatorluk("u", "Ayşe Sultan", 23, "Kont", "", 1200, 3000, 0.4f), "", emptyList(), null, 1.0, listOf(1.0), false, false)
            hazirla()
        }
        ciz(ad) { OyunUstu(durum, Ayarlar(kural.activity), islemler) }
    }

    @Test fun yukleme() {
        oyun("yukleme") { }
        sigar("Ayşe Sultan", "Diyarına varılıyor…")
    }

    @Test fun menu() {
        oyun("menu") { yuklendi = true; sayfa = Sayfa.MENU }
        sigar("Menü", "Haberler", "Şeref Kürsüsü", "Turnuva", "Hazine", "Yedek Al", "Ana Ekran")
    }

    @Test fun ayarlar() {
        oyun("ayarlar") { yuklendi = true; sayfa = Sayfa.AYARLAR }
        sigar("Geri", "Otomatik", "%100")
    }

    @Test fun durdu() {
        oyun("durdu") { hata = "wgpu: surface lost" }
        sigar("Yeniden Aç", "Öteki sürücüyle aç", "Çık")
    }

    companion object {
        @JvmStatic @ParameterizedRobolectricTestRunner.Parameters(name = "{0}")
        fun cihazlar() = listOf(
            arrayOf("dar", "w640dp-h360dp-land-xhdpi"), arrayOf("telefon", "w873dp-h393dp-land-440dpi"), arrayOf("tablet", "w1280dp-h800dp-land-hdpi"),
        )

        private fun biri(uid: String, ad: String, seviye: Int) = """{"uid":"$uid","ad":"$ad","seviye":$seviye,"rutbe":"Kont","resim":"/img/profile/1025.png",
            "xp":{"simdi":12450,"son":20000,"oran":62.2}}"""
        private val IMPARATORLUKLAR = """{"imparatorluklar":[${biri("a", "Ayşe Sultan", 23)},${biri("b", "Kara Kale", 7)}]}"""
    }
}
