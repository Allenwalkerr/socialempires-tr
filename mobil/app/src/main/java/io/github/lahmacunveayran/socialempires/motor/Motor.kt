package io.github.lahmacunveayran.socialempires.motor

import android.view.Surface

/** Açık bir oyun. Bütün çağrılar arayüz iş parçacığından yapılır; `kapat`tan sonrakiler yok sayılır. */
class Motor(
    dinleyici: MotorDinleyici, adres: String, parametreler: List<Pair<String, String>>, cerez: String,
    kayitKlasoru: String, vulkan: Boolean, kalite: String, ses: Float,
) {
    private var kol = MotorJni.kur(
        dinleyici, adres, parametreler.flatMap { listOf(it.first, it.second) }.toTypedArray(), cerez, kayitKlasoru,
        vulkan, kalite, ses,
    )

    private var yuzeyVar = false

    private inline fun acikken(yap: (Long) -> Unit) {
        if (kol != 0L) yap(kol)
    }

    /** `tam`: oyun menülerini bu boyun kenarlarına dizer (oyun yüklendikten sonra anlamlıdır). */
    fun yuzey(yuzey: Surface, en: Int, boy: Int, olcek: Double, tam: Boolean) =
        acikken {
            yuzeyVar = true
            MotorJni.yuzey(it, yuzey, en, boy, olcek, tam)
        }

    /** Motor çizmeyi bırakana dek bekler (en çok 3 sn). İki kez beklenmez: yüklenirken çıkınca ekran 6 sn donuyordu. */
    fun yuzeyYok() = acikken {
        if (yuzeyVar) MotorJni.yuzeyYok(it)
        yuzeyVar = false
    }

    fun bas(x: Double, y: Double) = acikken { MotorJni.dokunus(it, 0, x, y) }
    fun kaldir(x: Double, y: Double) = acikken { MotorJni.dokunus(it, 1, x, y) }
    fun tasi(x: Double, y: Double) = acikken { MotorJni.dokunus(it, 2, x, y) }
    fun tekerlek(x: Double, y: Double, adim: Double) = acikken { MotorJni.tekerlek(it, x, y, adim) }
    fun metin(yazi: String) = acikken { MotorJni.metin(it, yazi) }
    fun sil() = acikken { MotorJni.denetim(it, 0) }
    fun satir() = acikken { MotorJni.denetim(it, 1) }
    fun duraklat(dur: Boolean) = acikken { MotorJni.duraklat(it, dur) }
    fun kalite(ad: String) = acikken { MotorJni.kalite(it, ad) }
    fun ses(duzey: Float) = acikken { MotorJni.ses(it, duzey) }
    fun geriCagri(ad: String, degerler: String = "[]") = acikken { MotorJni.geriCagri(it, ad, degerler) }

    fun kapat() {
        // Ekran yüzeyi bu çağrıdan hemen sonra yok olabilir; `kol` sıfırlanınca surfaceDestroyed motora ulaşmaz.
        // Motorun çizmeyi bıraktığı burada beklenir.
        yuzeyYok()
        acikken { MotorJni.birak(it) }
        kol = 0
    }
}
