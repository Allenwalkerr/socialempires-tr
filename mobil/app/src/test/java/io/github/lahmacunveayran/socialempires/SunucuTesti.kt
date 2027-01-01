package io.github.lahmacunveayran.socialempires

import android.content.ContextWrapper
import kotlinx.coroutines.flow.MutableStateFlow
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class SunucuTesti {
    /** RFC 4231, 2. örnek. Sunucunun aynı hesabı yaptığı: tests/test_denetim.py test_hazir_yaniti_jetonu_kanitlar */
    @Test fun yanitHmacSha256() = assertEquals(
        "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843",
        Sunucu.beklenenYanit("Jefe", "what do ya want for nothing?"),
    )

    @get:Rule val klasor = TemporaryFolder()

    /** DAG-20: emülatör ilk açılışta kapanınca .imy, .so ve .pem dosyaları 0 bayt kalmıştı. */
    @Test fun yarimKalanPythonSilinir() {
        val python = klasor.newFolder("chaquopy")
        assertFalse(Sunucu.yarimiSil(python.resolve("yok")))
        python.resolve("x86_64").mkdir()
        python.resolve("stdlib-common.imy").writeText("dolu")
        python.resolve("x86_64/__init__.py").writeText("") // boş olması doğal
        assertFalse(Sunucu.yarimiSil(python))
        assertTrue(python.resolve("stdlib-common.imy").exists())
        python.resolve("x86_64/zlib.cpython-311.so").writeText("")
        assertTrue(Sunucu.yarimiSil(python))
        assertFalse(python.exists())
    }

    /** DAG-21: yavaş cihazda süre dolunca "Yeniden Dene" hiçbir şey yapmıyordu, çünkü sunucu hâlâ açılıyordu. */
    @Test fun sureDoluncaYenidenDeneBekler() {
        fun alan(ad: String) = Sunucu::class.java.getDeclaredField(ad).apply { isAccessible = true }
        @Suppress("UNCHECKED_CAST") val durum = alan("_durum").get(Sunucu) as MutableStateFlow<Sunucu.Durum>
        alan("calisiyor").setBoolean(Sunucu, true)
        durum.value = Sunucu.Durum.Hata("süre doldu")
        Sunucu.baslat(ContextWrapper(null))
        assertEquals(Sunucu.Durum.Aciliyor, Sunucu.durum.value)
        durum.value = Sunucu.Durum.Hata("bekleyen iş parçacığı dursun")
        alan("calisiyor").setBoolean(Sunucu, false)
    }
}
