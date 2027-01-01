package io.github.lahmacunveayran.socialempires

import io.github.lahmacunveayran.socialempires.arayuz.sayi
import org.junit.Assert.assertEquals
import org.junit.Test

/** Beklenenler Türkçe yazım kuralından: binlikler noktayla ayrılır. */
class SayiTesti {
    @Test fun binlikler() {
        for ((n, yazi) in mapOf(0L to "0", 999L to "999", 1000L to "1.000", 123456L to "123.456", 1234567L to "1.234.567", -1000L to "-1.000", -999L to "-999"))
            assertEquals(yazi, sayi(n))
    }
}
