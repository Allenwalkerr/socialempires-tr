package io.github.lahmacunveayran.socialempires

import android.content.Context
import android.content.SharedPreferences
import androidx.core.content.edit

/** Bu cihazdaki görüntü ve ses seçimleri. Oyunun kendi kayıtları sunucudadır. */
class Ayarlar(baglam: Context) {
    private val kutu: SharedPreferences = baglam.getSharedPreferences("ayarlar", Context.MODE_PRIVATE)

    /** Oyun akıcı kalsın diye görüntü kalitesini uygulama seçer. */
    var otomatik by Alan("otomatik", true)
    var kademe by Alan("kademe", 0)
    var arayuz by Alan("arayuz", ArayuzBoyu.BUYUK.ordinal)
    var vulkan by Alan("vulkan", false)
    var ses by Alan("ses", 100)
    var hizGoster by Alan("hizGoster", false)

    @Suppress("UNCHECKED_CAST")
    private class Alan<T : Any>(val ad: String, val ilk: T) {
        operator fun getValue(a: Ayarlar, p: Any?): T = when (ilk) {
            is Boolean -> a.kutu.getBoolean(ad, ilk)
            is Int -> a.kutu.getInt(ad, ilk)
            else -> error(ad)
        } as T

        operator fun setValue(a: Ayarlar, p: Any?, deger: T) = a.kutu.edit {
            when (deger) {
                is Boolean -> putBoolean(ad, deger)
                is Int -> putInt(ad, deger)
            }
        }
    }
}

/** Oyunun ekranda gördüğü yükseklik: küçüldükçe düğmeler büyür, büyüdükçe haritanın daha çoğu görünür. */
enum class ArayuzBoyu(val ad: String, val boy: Int) {
    BUYUK("Büyük", 600), ORTA("Orta", 720), KUCUK("Küçük", 860);

    companion object {
        /** Oyunun pencereleri 760×600 için yapıldı; daha küçük sahnede kesilirler. */
        private const val EN_AZ_EN = 760

        /** Sahne ölçeği: ekranın piksel sayısı / oyunun gördüğü boy. */
        fun olcek(en: Int, boy: Int, secim: ArayuzBoyu): Double = minOf(boy.toDouble() / secim.boy, en.toDouble() / EN_AZ_EN)
    }
}
