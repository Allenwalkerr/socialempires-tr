package io.github.lahmacunveayran.socialempires

/** Görüntü kademesi: kenar yumuşatma ve çizim boyu (ekran, küçük çizilen görüntüyü kendisi büyütür). */
data class Kademe(val ad: String, val kalite: String, val oran: Float)

val KADEMELER = listOf(
    Kademe("En iyi", "high", 1f),
    Kademe("İyi", "medium", 1f),
    Kademe("Dengeli", "medium", 0.75f),
    Kademe("Hızlı", "low", 0.75f),
    Kademe("En hızlı", "low", 0.5f),
)

/** Haritası çizilmiş oyunda yüzlerce renk olur; boş yüzey baştan sona tek renktir. */
fun tekRenk(noktalar: IntArray): Boolean = noktalar.isNotEmpty() && noktalar.all { it == noktalar[0] }

/**
 * Görüntü kademesini cihaza göre bulur. Oyun kendi hızının [YETERLI] katının altında kalırsa bir kademe iner; inmek
 * hızı artırmadıysa sorun çizimde değildir, geri çıkar ve durur (görüntü boşuna bozulmasın).
 */
class OtomatikKademe(var kademe: Int, private val bitti: Boolean = false) {
    private var yavas = 0
    private var atla = ISINMA
    private var oncekiHiz = 0.0
    private var durdu = bitti

    /** Yeni kademe ya da null (değişmez). Ölçümler iki saniyede bir gelir. */
    fun olcum(hiz: Double, hedef: Double): Int? {
        if (durdu || hedef <= 0) return null
        if (atla > 0) {
            atla--
            return null
        }
        if (oncekiHiz > 0) {
            val artti = hiz >= oncekiHiz * ARTIS
            oncekiHiz = 0.0
            if (!artti) {
                durdu = true
                kademe--
                return kademe
            }
        }
        yavas = if (hiz < hedef * YETERLI) yavas + 1 else 0
        if (yavas < ARDISIK || kademe >= KADEMELER.lastIndex) return null
        yavas = 0
        atla = 1
        oncekiHiz = hiz
        kademe++
        return kademe
    }

    private companion object {
        const val YETERLI = 0.75
        const val ARTIS = 1.08
        const val ARDISIK = 4
        const val ISINMA = 5 // açılıştaki yüklemeler ölçüm sayılmaz
    }
}
