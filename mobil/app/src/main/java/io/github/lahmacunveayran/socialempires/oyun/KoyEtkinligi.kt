package io.github.lahmacunveayran.socialempires.oyun

import android.app.Service
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.os.Binder
import android.os.IBinder
import io.github.lahmacunveayran.socialempires.Api
import io.github.lahmacunveayran.socialempires.Sunucu
import io.github.lahmacunveayran.socialempires.Uygulama
import io.github.lahmacunveayran.socialempires.tamEkran
import org.godotengine.godot.GodotActivity

/**
 * Köy, Godot ile çizilir (docs/YOL_HARITASI_GODOT.md, G1). Ayrı süreçte çalışır: Godot bir süreçte yalnızca bir kez
 * açılabilir; kapanınca süreç biter, sunucu ana süreçte sürer.
 */
class KoyEtkinligi : GodotActivity() {
    private val bag = object : ServiceConnection {
        override fun onServiceConnected(ad: ComponentName?, bag: IBinder?) = Unit
        override fun onServiceDisconnected(ad: ComponentName?) = finish() // ana süreç kapandı: sunucu da yok
    }

    override fun onCreate(durum: android.os.Bundle?) {
        bindService(Intent(this, KoyBagi::class.java), bag, Context.BIND_AUTO_CREATE or Context.BIND_IMPORTANT)
        super.onCreate(durum)
        tamEkran()
    }

    override fun onWindowFocusChanged(odakta: Boolean) {
        super.onWindowFocusChanged(odakta)
        if (odakta) tamEkran()
    }

    override fun onDestroy() {
        runCatching { unbindService(bag) }
        super.onDestroy()
    }

    override fun getCommandLine(): MutableList<String> = mutableListOf(
        "--main-pack", "res://koy.pck", "--",
        "sunucu=${intent.getStringExtra(SUNUCU)}", "cerez=${intent.getStringExtra(CEREZ)}",
    )

    companion object {
        private const val SUNUCU = "sunucu"
        private const val CEREZ = "cerez"

        fun ac(baglam: Context) = baglam.startActivity(
            Intent(baglam, KoyEtkinligi::class.java).putExtra(SUNUCU, Sunucu.ADRES).putExtra(CEREZ, Api.cerez),
        )
    }
}

/** Köy ekrandayken ana süreci (Python sunucusu) ayakta ve uygulamayı "önde" tutar. */
class KoyBagi : Service() {
    override fun onCreate() = (application as Uygulama).onaGeldi()
    override fun onBind(istek: Intent?): IBinder = Binder()
    override fun onDestroy() = (application as Uygulama).arkayaGecti()
}
