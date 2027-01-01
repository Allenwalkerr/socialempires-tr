package io.github.lahmacunveayran.socialempires

import android.app.Activity
import android.app.Application
import android.os.Bundle
import android.util.Log
import com.chaquo.python.Python
import java.io.File
import kotlin.concurrent.thread

/** Süreç boyunca yaşayan parça: sunucuyu açar, uygulama öne gelip arkaya geçtikçe bildirimleri kaldırır ve kurar. */
class Uygulama : Application(), Application.ActivityLifecycleCallbacks {
    private var gorunen = 0

    override fun onCreate() {
        super.onCreate()
        if (koySureci()) return // Godot'un süreci: sunucu ve bildirimler ana süreçtedir
        Bildirimler.hazirla(this)
        registerActivityLifecycleCallbacks(this)
        Sunucu.baslat(this)
    }

    private fun koySureci() = File("/proc/self/cmdline").readText().trimEnd('\u0000').endsWith(":koy")

    override fun onActivityStarted(etkinlik: Activity) = onaGeldi()

    override fun onActivityStopped(etkinlik: Activity) = arkayaGecti()

    fun onaGeldi() {
        if (gorunen++ == 0) {
            Bildirimler.onde = true
            Bildirimler.iptal(this)
        }
    }

    fun arkayaGecti() {
        if (--gorunen == 0) {
            Bildirimler.onde = false
            bildirimleriKur()
        }
    }

    private fun bildirimleriKur() {
        if (Sunucu.durum.value != Sunucu.Durum.Hazir || !Bildirimler.izinVar(this)) return
        thread(name = "bildirim") {
            try {
                Bildirimler.kur(this, Python.getInstance().getModule("mobil_giris").callAttr("bildirimler").toString())
            } catch (hata: Exception) {
                Log.w(ETIKET, "Bildirimler kurulamadi", hata)
            }
        }
    }

    override fun onActivityCreated(etkinlik: Activity, durum: Bundle?) = Unit
    override fun onActivityResumed(etkinlik: Activity) = Unit
    override fun onActivityPaused(etkinlik: Activity) = Unit
    override fun onActivitySaveInstanceState(etkinlik: Activity, durum: Bundle) = Unit
    override fun onActivityDestroyed(etkinlik: Activity) = Unit
}

const val ETIKET = "SocialEmpires"
