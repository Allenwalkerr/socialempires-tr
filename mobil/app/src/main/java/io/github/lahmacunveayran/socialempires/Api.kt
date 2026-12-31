package io.github.lahmacunveayran.socialempires

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** Sunucunun reddettiği istek; `message` oyuncuya gösterilir. */
class ApiHatasi(ileti: String) : IOException(ileti)

data class Imparatorluk(
    val uid: String, val ad: String, val seviye: Int, val rutbe: String, val resim: String,
    val xp: Long, val sonrakiXp: Long, val oran: Float,
) {
    companion object {
        fun oku(o: JSONObject): Imparatorluk {
            val xp = o.getJSONObject("xp")
            return Imparatorluk(
                o.getString("uid"), o.getString("ad"), o.getInt("seviye"), o.optString("rutbe"), o.optString("resim"),
                xp.getLong("simdi"), xp.getLong("son"), (xp.getDouble("oran") / 100).toFloat(),
            )
        }
    }
}

/** Motorun açacağı oyun (oyun/uygulama.py `_gir`). */
data class Giris(
    val imparatorluk: Imparatorluk, val swf: String, val parametreler: List<Pair<String, String>>,
    val yokken: JSONObject?, val hiz: Double, val hizlar: List<Double>, val hizDegisir: Boolean,
    val egitim: Boolean,
) {
    companion object {
        fun oku(o: JSONObject): Giris {
            val p = o.getJSONObject("parametreler")
            val hiz = o.getJSONObject("hiz")
            return Giris(
                Imparatorluk.oku(o.getJSONObject("imparatorluk")), o.getString("swf"),
                p.keys().asSequence().map { it to p.getString(it) }.toList(),
                o.optJSONObject("yokken"), hiz.getDouble("olcek"),
                hiz.getJSONArray("secenekler").liste { getDouble(it) }, hiz.getBoolean("degisir"),
                o.getBoolean("egitim"),
            )
        }
    }
}

inline fun <T> JSONArray.liste(oku: JSONArray.(Int) -> T): List<T> = (0 until length()).map { oku(it) }
fun JSONArray?.nesneler(): List<JSONObject> = this?.liste { getJSONObject(it) }.orEmpty()

/** Uygulamanın içindeki sunucuyla konuşur. Oturum çerezi burada tutulur ve oyuna girerken motora da verilir. */
object Api {
    @Volatile private var oturum: String? = null

    private val cerez: String get() = listOfNotNull("se_uygulama=${Sunucu.jeton}", oturum).joinToString("; ")

    /** Motor tek çerez taşır; Path verilmezse yalnızca SWF'nin klasörüne giderdi ve oyunun komutları reddedilirdi. */
    val motorCerezi: String get() = "$oturum; Path=/"

    suspend fun imparatorluklar(): List<Imparatorluk> =
        json("/uygulama/imparatorluklar").getJSONArray("imparatorluklar").nesneler().map(Imparatorluk::oku)

    suspend fun gir(uid: String): Giris = Giris.oku(json("/uygulama/gir", JSONObject().put("uid", uid)))

    suspend fun yeni(): Giris = Giris.oku(json("/uygulama/yeni", JSONObject()))

    suspend fun egitimAdimi(): Int = json("/uygulama/egitim").getInt("adim")

    suspend fun json(yol: String, govde: JSONObject? = null): JSONObject =
        cevir(istek(yol, govde?.toString()?.toByteArray(), "application/json"))

    suspend fun form(yol: String, vararg alanlar: Pair<String, String>): JSONObject {
        val govde = alanlar.joinToString("&") { (k, v) -> "$k=${URLEncoder.encode(v, "UTF-8")}" }
        return cevir(istek(yol, govde.toByteArray(), "application/x-www-form-urlencoded"))
    }

    suspend fun yedekYukle(icerik: ByteArray): JSONObject {
        val sinir = "----se${Sunucu.jeton.take(16)}"
        val bas = "--$sinir\r\nContent-Disposition: form-data; name=\"dosya\"; filename=\"yedek.json\"\r\n" +
            "Content-Type: application/json\r\n\r\n"
        val govde = bas.toByteArray() + icerik + "\r\n--$sinir--\r\n".toByteArray()
        return cevir(istek("/kayit/yukle", govde, "multipart/form-data; boundary=$sinir"))
    }

    suspend fun bayt(yol: String): ByteArray = istek(yol).second

    private fun cevir(yanit: Pair<Int, ByteArray>): JSONObject = try {
        JSONObject(String(yanit.second))
    } catch (_: JSONException) {
        throw ApiHatasi("Sunucudan beklenmeyen yanıt geldi.")
    }

    private suspend fun istek(yol: String, govde: ByteArray? = null, tur: String? = null): Pair<Int, ByteArray> =
        withContext(Dispatchers.IO) {
            val baglanti = URL(Sunucu.ADRES + yol).openConnection() as HttpURLConnection
            try {
                baglanti.connectTimeout = 5000
                baglanti.readTimeout = 60_000
                baglanti.instanceFollowRedirects = false
                baglanti.setRequestProperty("Cookie", cerez)
                if (govde != null) {
                    baglanti.requestMethod = "POST"
                    baglanti.doOutput = true
                    baglanti.setRequestProperty("Content-Type", tur)
                    baglanti.setFixedLengthStreamingMode(govde.size)
                    baglanti.outputStream.use { it.write(govde) }
                }
                val kod = baglanti.responseCode
                baglanti.headerFields.forEach { (ad, degerler) ->
                    if (ad.equals("Set-Cookie", true)) degerler.map { it.substringBefore(';') }
                        .lastOrNull { it.startsWith("session=") }?.let { oturum = it }
                }
                val veri = (if (kod < 400) baglanti.inputStream else baglanti.errorStream)?.use { it.readBytes() }
                if (kod >= 400) {
                    val ileti = runCatching { JSONObject(String(veri!!)).getString("hata") }.getOrNull()
                    throw ApiHatasi(ileti ?: "İşlem yapılamadı ($kod).")
                }
                kod to (veri ?: ByteArray(0))
            } finally {
                baglanti.disconnect()
            }
        }
}
