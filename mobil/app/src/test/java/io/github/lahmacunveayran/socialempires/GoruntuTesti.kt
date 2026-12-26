package io.github.lahmacunveayran.socialempires

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GoruntuTesti {
    /** Her kademenin verdiği hız belli olan bir cihazda sonunda hangi kademede kalınır? */
    private fun yerlesir(vararg hizlar: Double, bas: Int = 0): Int {
        val o = OtomatikKademe(bas)
        repeat(200) { o.olcum(hizlar[o.kademe], 30.0) }
        return o.kademe
    }

    @Test fun hizliCihazdaEnIyiKalir() = assertEquals(0, yerlesir(30.0, 30.0, 30.0, 30.0, 30.0))

    @Test fun yavasCihazdaYetenIlkKademeyeIner() = assertEquals(2, yerlesir(9.0, 15.0, 24.0, 30.0, 30.0))

    @Test fun cokYavasCihazdaEnHizlidaDurur() = assertEquals(4, yerlesir(3.0, 5.0, 7.0, 9.0, 12.0))

    /** Sorun çizimde değilse (işlemci yavaş) görüntü boşuna bozulmaz. */
    @Test fun faydasizInisGeriAlinir() = assertEquals(0, yerlesir(10.0, 10.2, 10.3, 10.3, 10.4))

    @Test fun tekTukTakilmaKademeDusurmez() {
        val o = OtomatikKademe(0)
        repeat(100) { i -> assertNull(o.olcum(if (i % 3 == 0) 8.0 else 30.0, 30.0)) }
    }

    @Test fun acilistakiYuklemeOlculmez() {
        val o = OtomatikKademe(0)
        repeat(5) { assertNull(o.olcum(1.0, 30.0)) }
        repeat(50) { assertNull(o.olcum(30.0, 30.0)) }
    }

    /** Oyunun pencereleri 760×600 (istemci: Base/getStageDimensions); hiçbir ekranda daha küçük sahne olmamalı. */
    @Test fun sahneOyununPencerelerindenKucukOlmaz() {
        for ((en, boy) in listOf(1280 to 800, 2560 to 1600, 2400 to 1080, 1024 to 768, 1280 to 720, 960 to 540)) {
            for (secim in ArayuzBoyu.entries) {
                val olcek = ArayuzBoyu.olcek(en, boy, secim)
                assertTrue("$en×$boy $secim", en / olcek >= 760 - 1e-6 && boy / olcek >= 600 - 1e-6)
            }
        }
    }
}
