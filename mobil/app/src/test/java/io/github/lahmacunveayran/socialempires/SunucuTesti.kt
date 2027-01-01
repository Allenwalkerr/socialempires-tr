package io.github.lahmacunveayran.socialempires

import org.junit.Assert.assertEquals
import org.junit.Test

class SunucuTesti {
    /** RFC 4231, 2. örnek. Sunucunun aynı hesabı yaptığı: tests/test_denetim.py test_hazir_yaniti_jetonu_kanitlar */
    @Test fun yanitHmacSha256() = assertEquals(
        "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843",
        Sunucu.beklenenYanit("Jefe", "what do ya want for nothing?"),
    )
}
