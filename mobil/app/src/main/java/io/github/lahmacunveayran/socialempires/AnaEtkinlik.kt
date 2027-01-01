package io.github.lahmacunveayran.socialempires

import android.Manifest
import android.app.ActivityOptions
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.lifecycleScope
import io.github.lahmacunveayran.socialempires.arayuz.AnaEkran
import io.github.lahmacunveayran.socialempires.arayuz.Olcekli
import io.github.lahmacunveayran.socialempires.arayuz.Soru
import io.github.lahmacunveayran.socialempires.arayuz.YanSayfa
import io.github.lahmacunveayran.socialempires.oyun.KoyEtkinligi
import io.github.lahmacunveayran.socialempires.oyun.OyunEtkinligi
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.IOException

/** Açılış: sunucu hazır olunca imparatorluk seçme ekranı. */
class AnaEtkinlik : ComponentActivity() {
    private var mesgul by mutableStateOf(false)
    private var yanSayfa by mutableStateOf<YanSayfa?>(null)
    private var tazele by mutableIntStateOf(0)

    private var secilenYedek by mutableStateOf<Uri?>(null)

    private val bildirimIzni = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }
    private val yedekSec = registerForActivityResult(ActivityResultContracts.OpenDocument()) { secilenYedek = it }

    override fun onCreate(kayitli: Bundle?) {
        super.onCreate(kayitli)
        // Kurulumdan "Aç" ile başlatılan uygulamada simge, süren oyunun üstüne ikinci bir ana ekran açar (Android'in
        // bilinen davranışı: iki başlatmanın niyeti farklı). Yenisi kapanır, oyun kaldığı yerden görünür.
        if (!isTaskRoot && intent.hasCategory(Intent.CATEGORY_LAUNCHER) && intent.action == Intent.ACTION_MAIN) {
            finish()
            return
        }
        tamEkran()
        setContent {
            val durum by Sunucu.durum.collectAsStateWithLifecycle()
            AnaEkran(
                durum, tazele, mesgul,
                gir = { uid -> oyunaGir { Api.gir(uid) } },
                koy = { uid -> koyeGir(uid) },
                yeni = { oyunaGir { Api.yeni() } },
                yedekten = { yedekSec.launch(arrayOf("*/*")) },
                yenidenDene = { Sunucu.baslat(this) },
                yanSayfa = yanSayfa, yanAc = { yanSayfa = it }, degisti = { tazele++ },
            )
            secilenYedek?.let { adres ->
                Olcekli { Soru("Yedek yüklensin mi?", "Yedekteki imparatorluk bu cihazda da varsa şimdiki hâlinin yerine geçer.",
                    "Yükle", { secilenYedek = null }) {
                    secilenYedek = null
                    yedekYukle(adres)
                } }
            }
        }
        if (Sinama.acik(this)) {
            Sinama.anaEkran(this, { yanSayfa = it }) { oyunaGir { Api.yeni() } }
        } else if (Build.VERSION.SDK_INT >= 33 && kayitli == null && !Bildirimler.izinVar(this)) {
            bildirimIzni.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    override fun onStart() {
        super.onStart()
        mesgul = false
        tazele++ // oyundan dönünce seviye ve XP yenilensin
    }

    override fun onWindowFocusChanged(odakta: Boolean) {
        super.onWindowFocusChanged(odakta)
        if (odakta) tamEkran()
    }

    private fun oyunaGir(al: suspend () -> Giris) {
        if (mesgul) return
        mesgul = true
        lifecycleScope.launch {
            try {
                OyunEtkinligi.giris = al()
                startActivity(Intent(this@AnaEtkinlik, OyunEtkinligi::class.java), ActivityOptions.makeCustomAnimation(
                    this@AnaEtkinlik, android.R.anim.fade_in, android.R.anim.fade_out).toBundle())
            } catch (hata: IOException) {
                Log.w(ETIKET, "Oyuna girilemedi", hata)
                bildir(hata.message ?: "Oyuna girilemedi.")
                mesgul = false
            }
        }
    }

    /** Köyün Godot ile çizilen hâli: şimdilik yalnızca gezilir (docs/YOL_HARITASI_GODOT.md, G1). */
    private fun koyeGir(uid: String) {
        if (mesgul) return
        mesgul = true
        lifecycleScope.launch {
            try {
                Api.gir(uid)
                KoyEtkinligi.ac(this@AnaEtkinlik)
            } catch (hata: IOException) {
                bildir(hata.message ?: "Köye girilemedi.")
            } finally {
                mesgul = false
            }
        }
    }

    private fun yedekYukle(adres: Uri) {
        lifecycleScope.launch {
            try {
                val icerik = withContext(Dispatchers.IO) {
                    contentResolver.openInputStream(adres)?.use { it.readNBytesUyumlu(YEDEK_EN_COK) }
                } ?: throw IOException("Dosya açılamadı.")
                Api.yedekYukle(icerik)
                tazele++
                bildir("Yedek yüklendi.")
            } catch (hata: IOException) {
                bildir(hata.message ?: "Yedek yüklenemedi.")
            }
        }
    }

    private fun bildir(yazi: String) = Toast.makeText(this, yazi, Toast.LENGTH_LONG).show()
}

private const val YEDEK_EN_COK = 32 * 1024 * 1024

private fun java.io.InputStream.readNBytesUyumlu(enCok: Int): ByteArray {
    val cikti = java.io.ByteArrayOutputStream()
    val tampon = ByteArray(64 * 1024)
    while (true) {
        val n = read(tampon)
        if (n < 0) return cikti.toByteArray()
        if (cikti.size() + n > enCok) throw IOException("Dosya çok büyük.")
        cikti.write(tampon, 0, n)
    }
}
