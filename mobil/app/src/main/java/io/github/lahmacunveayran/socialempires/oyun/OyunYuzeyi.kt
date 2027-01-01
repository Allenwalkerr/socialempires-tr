package io.github.lahmacunveayran.socialempires.oyun

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.PixelCopy
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.inputmethod.BaseInputConnection
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputConnection
import android.view.inputmethod.InputMethodManager
import androidx.core.view.doOnNextLayout
import io.github.lahmacunveayran.socialempires.ArayuzBoyu
import io.github.lahmacunveayran.socialempires.motor.Motor
import io.github.lahmacunveayran.socialempires.tekRenk
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume
import kotlin.math.abs
import kotlin.math.hypot

/** Motorun çizdiği yüzey: parmak hareketlerini oyunun faresine, ekran klavyesini oyunun yazı alanına çevirir. */
@SuppressLint("ViewConstructor")
class OyunYuzeyi(baglam: Context, private val motor: Motor) : SurfaceView(baglam), SurfaceHolder.Callback {
    var arayuz = ArayuzBoyu.BUYUK
        set(deger) {
            field = deger
            yuzeyiBildir()
        }

    /** Çizim boyunun ekrana oranı; küçük çizilen görüntüyü ekran kartı bedavaya büyütür. */
    var oran = 1f
        set(deger) {
            if (field == deger) return
            field = deger
            boyuUygula()
        }

    /** Eğitimin karartması ve okları 760×600'e göre çizildi: bitene dek oyun kendi oranında durur. */
    var egitim = false
        set(deger) {
            if (field == deger) return
            field = deger
            requestLayout()
            // Ekran zaten 760×600 oranındaysa yüzey boyu değişmez ve surfaceChanged gelmez; oyun yine de dizilmeli
            doOnNextLayout { yuzeyiBildir() }
        }

    /** Oyun açıldı (flashLoaded): menülerini ekranın kenarlarına dizebilir. Daha önce istenirse oyun kurulumda bozar. */
    var acildi = false
        set(deger) {
            if (field == deger) return
            field = deger
            yuzeyiBildir()
        }

    private var acik = false
    private var cizimEni = 0
    private var cizimBoyu = 0

    init {
        holder.addCallback(this)
        isFocusable = true
        isFocusableInTouchMode = true
    }

    private fun boyuUygula() {
        if (width == 0 || height == 0) return
        if (oran >= 1f) holder.setSizeFromLayout()
        else holder.setFixedSize((width * oran).toInt(), (height * oran).toInt())
    }

    override fun onMeasure(enOlcusu: Int, boyOlcusu: Int) {
        val en = MeasureSpec.getSize(enOlcusu)
        val boy = MeasureSpec.getSize(boyOlcusu)
        if (egitim) ArayuzBoyu.ozgunBoyut(en, boy).let { (e, b) -> setMeasuredDimension(e, b) }
        else setMeasuredDimension(en, boy)
    }

    override fun onSizeChanged(en: Int, boy: Int, eskiEn: Int, eskiBoy: Int) {
        super.onSizeChanged(en, boy, eskiEn, eskiBoy)
        // Yerleşim sürerken yüzey boyu değiştirilemez
        post { boyuUygula() }
    }

    override fun surfaceCreated(tutucu: SurfaceHolder) = Unit

    override fun surfaceChanged(tutucu: SurfaceHolder, bicim: Int, en: Int, boy: Int) {
        acik = true
        cizimEni = en
        cizimBoyu = boy
        yuzeyiBildir()
    }

    override fun surfaceDestroyed(tutucu: SurfaceHolder) {
        acik = false
        motor.yuzeyYok()
    }

    private fun yuzeyiBildir() {
        if (acik && cizimEni > 0 && cizimBoyu > 0) {
            motor.yuzey(holder.surface, cizimEni, cizimBoyu,
                ArayuzBoyu.olcek(cizimEni, cizimBoyu, if (egitim) ArayuzBoyu.BUYUK else arayuz), acildi && !egitim)
        }
    }

    /** Çizilen görüntü tek renkse oyun aslında görünmüyordur (bazı cihazlarda ekran sürücüsü sessizce boş çizer). */
    suspend fun bos(): Boolean {
        if (!acik || !holder.surface.isValid) return false
        val resim = Bitmap.createBitmap(64, 40, Bitmap.Config.ARGB_8888)
        val sonuc = suspendCancellableCoroutine { devam ->
            PixelCopy.request(this, resim, { devam.resume(it) }, handler ?: Handler(Looper.getMainLooper()))
        }
        if (sonuc != PixelCopy.SUCCESS) return false
        val noktalar = IntArray(64 * 40).also { resim.getPixels(it, 0, 64, 0, 0, 64, 40) }
        return tekRenk(noktalar)
    }

    // --- Dokunma: tek parmak fare, iki parmak tekerlek (oyun tekerlekle yakınlaşır)

    private var basili = false
    private var basX = 0f
    private var basY = 0f
    private var sonX = 0f
    private var sonY = 0f
    private var aralik = 0f

    private fun cx(x: Float) = (x * cizimEni / width.coerceAtLeast(1)).toDouble()
    private fun cy(y: Float) = (y * cizimBoyu / height.coerceAtLeast(1)).toDouble()

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(olay: MotionEvent): Boolean {
        when (olay.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                requestFocus()
                basX = olay.x
                basY = olay.y
                sonX = olay.x
                sonY = olay.y
                basili = true
                aralik = 0f
                motor.bas(cx(olay.x), cy(olay.y))
            }
            MotionEvent.ACTION_POINTER_DOWN -> if (olay.pointerCount == 2) {
                aralik = araligi(olay)
                // Oyun bırakılan parmağı tıklama saymasın: tıklamayı sürüklemeye çeviren küçük bir gidiş geliş
                if (basili && abs(sonX - basX) < SURUKLEME && abs(sonY - basY) < SURUKLEME) {
                    motor.tasi(cx(sonX + SURUKLEME), cy(sonY))
                    motor.tasi(cx(sonX), cy(sonY))
                }
            }
            MotionEvent.ACTION_MOVE -> if (olay.pointerCount == 1 && aralik == 0f) {
                sonX = olay.x
                sonY = olay.y
                motor.tasi(cx(olay.x), cy(olay.y))
            } else if (olay.pointerCount == 2 && aralik > 0f) {
                val simdi = araligi(olay)
                val buyume = simdi / aralik
                if (buyume > ADIM || buyume < 1 / ADIM) {
                    aralik = simdi
                    val x = (olay.getX(0) + olay.getX(1)) / 2
                    val y = (olay.getY(0) + olay.getY(1)) / 2
                    motor.tekerlek(cx(x), cy(y), if (buyume > 1) 1.0 else -1.0)
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> if (basili) {
                basili = false
                // İki parmaktan sonra bırakma, parmağın sürüklendiği son yerde sayılır
                if (aralik == 0f) motor.kaldir(cx(olay.x), cy(olay.y)) else motor.kaldir(cx(sonX), cy(sonY))
            }
        }
        return true
    }

    private fun araligi(o: MotionEvent) = hypot(o.getX(0) - o.getX(1), o.getY(0) - o.getY(1)).coerceAtLeast(1f)

    override fun onGenericMotionEvent(olay: MotionEvent): Boolean {
        when (olay.actionMasked) {
            MotionEvent.ACTION_HOVER_MOVE -> motor.tasi(cx(olay.x), cy(olay.y))
            MotionEvent.ACTION_SCROLL ->
                motor.tekerlek(cx(olay.x), cy(olay.y), olay.getAxisValue(MotionEvent.AXIS_VSCROLL).toDouble())
            else -> return super.onGenericMotionEvent(olay)
        }
        return true
    }

    // --- Klavye

    private var yaziyor = false

    fun klavye(acilsin: Boolean) {
        yaziyor = acilsin
        val ime = context.getSystemService(InputMethodManager::class.java)
        if (acilsin) {
            requestFocus()
            ime.restartInput(this)
            ime.showSoftInput(this, 0)
        } else {
            ime.hideSoftInputFromWindow(windowToken, 0)
        }
    }

    override fun onCheckIsTextEditor() = yaziyor

    override fun onCreateInputConnection(bilgi: EditorInfo): InputConnection {
        // Öneri ve otomatik düzeltme kapalı: oyunun yazı alanı yalnızca harf ve silme anlar
        bilgi.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS or
            InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
        bilgi.imeOptions = EditorInfo.IME_FLAG_NO_EXTRACT_UI or EditorInfo.IME_ACTION_DONE
        return Baglanti()
    }

    private inner class Baglanti : BaseInputConnection(this@OyunYuzeyi, false) {
        private var taslak = ""

        private fun degistir(yeni: String) {
            val ortak = taslak.commonPrefixWith(yeni).length
            repeat(taslak.length - ortak) { motor.sil() }
            if (yeni.length > ortak) motor.metin(yeni.substring(ortak))
            taslak = yeni
        }

        override fun setComposingText(yazi: CharSequence, imlec: Int): Boolean {
            degistir(yazi.toString())
            return true
        }

        override fun commitText(yazi: CharSequence, imlec: Int): Boolean {
            degistir(yazi.toString())
            taslak = ""
            return true
        }

        override fun finishComposingText(): Boolean {
            taslak = ""
            return true
        }

        override fun deleteSurroundingText(once: Int, sonra: Int): Boolean {
            repeat(once) { motor.sil() }
            return true
        }

        override fun performEditorAction(eylem: Int): Boolean {
            motor.satir()
            klavye(false)
            return true
        }
    }

    override fun onKeyDown(tus: Int, olay: KeyEvent): Boolean {
        when {
            tus == KeyEvent.KEYCODE_DEL -> motor.sil()
            tus == KeyEvent.KEYCODE_ENTER -> motor.satir()
            olay.unicodeChar > 0 && !olay.isCtrlPressed -> motor.metin(String(Character.toChars(olay.unicodeChar)))
            else -> return super.onKeyDown(tus, olay)
        }
        return true
    }

    private companion object {
        const val ADIM = 1.12f
        const val SURUKLEME = 24f
    }
}
