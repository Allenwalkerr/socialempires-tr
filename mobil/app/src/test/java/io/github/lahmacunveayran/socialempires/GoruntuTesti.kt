package io.github.lahmacunveayran.socialempires

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GoruntuTesti {
    @Test fun `bos ekran taninir`() {
        assertTrue(tekRenk(IntArray(100) { 7 }))
        assertFalse(tekRenk(IntArray(100) { if (it == 99) 8 else 7 }))
        assertFalse(tekRenk(IntArray(0)))
    }

    /** Eğitimde sahne tam 760×600 olmalı; karartma ve oklar o boya göre çizilmiş (FondoNegroTutorialMC 760×600). */
    @Test fun `egitimde sahne ozgun boyda`() {
        for ((en, boy) in listOf(1280 to 800, 2400 to 1080, 800 to 1280)) {
            val (e, b) = ArayuzBoyu.ozgunBoyut(en, boy)
            assertTrue(e <= en && b <= boy && (e == en || b == boy))
            val olcek = ArayuzBoyu.olcek(e, b, ArayuzBoyu.BUYUK)
            assertEquals(760.0, e / olcek, 1.5)
            assertEquals(600.0, b / olcek, 1.5)
        }
    }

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

    /** Geçici yavaşlıkta (ısınma, arka planda indirme) inen kalite, cihaz rahatlayınca geri gelir. */
    @Test fun rahatlayincaYenidenYukselir() = assertEquals(0, yerlesir(30.0, 30.0, 30.0, 30.0, 30.0, bas = 3))

    @Test fun yetmeyenKademeIkinciKezDenenmez() {
        val o = OtomatikKademe(1)
        val hizlar = doubleArrayOf(12.0, 30.0, 30.0, 30.0, 30.0)
        val gecisler = (1..500).mapNotNull { o.olcum(hizlar[o.kademe], 30.0) }
        assertEquals(listOf(0, 1), gecisler)
    }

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
