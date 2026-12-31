package io.github.lahmacunveayran.socialempires.motor

import android.view.Surface

/** mobil/motor/src/lib.rs ile bire bir. */
internal object MotorJni {
    init {
        System.loadLibrary("se_motor")
    }

    @JvmStatic external fun kur(
        dinleyici: MotorDinleyici, adres: String, parametreler: Array<String>, cerez: String, kayitKlasoru: String,
        vulkan: Boolean, kalite: String, ses: Float,
    ): Long
    @JvmStatic external fun birak(kol: Long)
    @JvmStatic external fun yuzey(kol: Long, yuzey: Surface, en: Int, boy: Int, olcek: Double)
    @JvmStatic external fun yuzeyYok(kol: Long)
    @JvmStatic external fun dokunus(kol: Long, tur: Int, x: Double, y: Double)
    @JvmStatic external fun tekerlek(kol: Long, x: Double, y: Double, adim: Double)
    @JvmStatic external fun metin(kol: Long, yazi: String)
    @JvmStatic external fun denetim(kol: Long, tur: Int)
    @JvmStatic external fun duraklat(kol: Long, dur: Boolean)
    @JvmStatic external fun kalite(kol: Long, ad: String)
    @JvmStatic external fun ses(kol: Long, duzey: Float)
    @JvmStatic external fun tamEkran(kol: Long, acik: Boolean)
    @JvmStatic external fun geriCagri(kol: Long, ad: String, degerler: String)
}

/** Motorun iş parçacığından çağrılır. */
interface MotorDinleyici {
    fun oyunCagrisi(ad: String, degerler: String)
    fun motorDurumu(tur: String, veri: String)
    fun klavye(acik: Boolean)
}
