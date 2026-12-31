// Oyun sayfası: çerçeve ölçeği, "Krallığa Gir" düğmesi, yükleme ekranı,
// Diyar Haberleri şeridi ve Şeref Kürsüsü.
(function () {
  "use strict";
  var AYAR = window.OYUN_AYARI;
  var HAREKETSIZ = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var SAYI = new Intl.NumberFormat("tr-TR");

  function el(etiket, sinif, metin) {
    var e = document.createElement(etiket);
    if (sinif) e.className = sinif;
    if (metin !== undefined) e.textContent = metin;
    return e;
  }

  // Sayan sayı (NumberTicker): `ilk`ten (yoksa 0'dan) hedefe yavaşlayarak sayar.
  function say(e, hedef, sure, ilk) {
    hedef = Number(hedef) || 0; ilk = Number(ilk) || 0;
    if (HAREKETSIZ) { e.textContent = SAYI.format(hedef); return; }
    var bas = performance.now(); sure = sure || 1400;
    (function adim(t) {
      var k = Math.min(1, (t - bas) / sure);
      e.textContent = SAYI.format(Math.round(ilk + (hedef - ilk) * (1 - Math.pow(2, -10 * k))));
      if (k < 1) requestAnimationFrame(adim); else e.textContent = SAYI.format(hedef);
    })(bas);
  }
  document.querySelectorAll("[data-say]").forEach(function (e) { say(e, e.dataset.say); });
  var xpDolum = document.querySelector(".xp-dolum");
  if (xpDolum) requestAnimationFrame(function () { xpDolum.style.width = xpDolum.dataset.oran + "%"; });

  // OYN-12: oyunda seviye atlayınca ya da XP kazanınca başlık da yenilensin (sunucu: /oyuncu/baslik)
  function baslikYenile() {
    fetch("/oyuncu/baslik", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (v) {
        if (!v) return;
        var seviye = document.getElementById("baslik-seviye"), simdi = document.getElementById("baslik-xp-simdi");
        // eski değerden yeniye sayar (0'dan değil: #65 incelemesi, sayı her yenilemede sıfıra düşüyordu)
        [[seviye, v.seviye], [simdi, v.xp.simdi]].forEach(function (c) {
          if (c[0] && String(c[1]) !== c[0].dataset.say) {
            var eski = c[0].dataset.say; c[0].dataset.say = c[1]; say(c[0], c[1], 0, eski);
          }
        });
        var son = document.getElementById("baslik-xp-son");
        if (son) son.textContent = SAYI.format(v.xp.son);
        var cubuk = document.getElementById("baslik-xp");
        if (cubuk) cubuk.title = "Sonraki seviyeye " + (v.xp.son - v.xp.simdi) + " XP";
        if (xpDolum) xpDolum.style.width = v.xp.oran + "%";
        var rutbe = document.getElementById("baslik-rutbe");
        if (rutbe) { rutbe.textContent = v.rutbe || ""; rutbe.hidden = !v.rutbe; }
      })
      .catch(function () {});
  }
  setInterval(gorunurken(baslikYenile), 30000);

  // "3 dk önce"
  var GORELI = new Intl.RelativeTimeFormat("tr", { numeric: "auto" });
  function once(zaman) {
    var fark = Math.round(zaman - Date.now() / 1000);
    if (fark > -45) return "az önce";
    if (fark > -3600) return GORELI.format(Math.round(fark / 60), "minute");
    if (fark > -86400) return GORELI.format(Math.round(fark / 3600), "hour");
    return GORELI.format(Math.round(fark / 86400), "day");
  }


  // --- Çerçeve ölçeği: oyun EXACT_FIT ile kutuya esner, oran tam 760:600 kalmalı.
  var kutu = document.getElementById("oyun-kutusu");
  // Paneller görünmüyorken (oyun modu ya da sekme arka planda) yoklama ve sayaçlar çalışmaz: tablette Ruffle ve
  // cihazdaki sunucuyla yarışmasın. Görünür olunca hemen tazelenir (oyunModu, visibilitychange).
  function panellerGizli() { return document.hidden || document.body.classList.contains("oyun-modu"); }
  function gorunurken(f) { return function () { if (!panellerGizli()) f(); }; }

  // Paralaks yalnızca transform ile; prefers-reduced-motion açıkken CSS kapatır.
  window.addEventListener("scroll", function () {
    document.documentElement.style.setProperty("--kaydirma", String(window.scrollY));
  }, { passive: true });

  // --- Yükleme ekranı: Arthur'un nasihatleri
  var NASIHATLER = [
    "Konağını büyüt; yeni binaların kapısı ondan açılır.",
    "Köylülerin boş durmasın: odun, taş ve yiyecek imparatorluğun damarıdır.",
    "Kulelerini köyün kenarına diz; akıncılar önce onlara çarpar.",
    "Bir rakibe saldırmadan önce ordusunun gücüne bak, Arthur'dan öğüt.",
    "Büyücünün İksirleri her ay yenilenir; ejderhayı kaçırma.",
    "Okçu Ocağı'nda yetişen okçular uzaktan vurur, kılıççıların arkasında dursun.",
    "Kardeşlik Loncası, arkadaş isteyen binaların işçisini gönderir.",
    "Kalkanın varken kimse sana akın edemez; sen saldırınca kalkan düşer.",
  ];
  var yukleme = document.getElementById("yukleme");
  var dolum = yukleme.querySelector(".dolum");
  var asama = yukleme.querySelector(".asama");
  var nasihat = yukleme.querySelector(".nasihat");
  var nasihatSayaci = null;
  function ilerle(yuzde, metin) {
    dolum.style.width = yuzde + "%";
    asama.textContent = metin;
  }
  function nasihatDegistir() {
    nasihat.textContent = "Arthur: " + NASIHATLER[Math.floor(Math.random() * NASIHATLER.length)];
  }

  // --- Krallığa Gir: Ruffle oyuncusu ancak tıklanınca kurulur. Tıklama bir
  // kullanıcı hareketi olduğu için tarayıcı sesi de açar; Ruffle'ın kendi
  // turuncu "oynat" düğmesi ve ses örtüsü hiç görünmez.
  var perde = document.getElementById("giris-perdesi");
  var dugme = document.getElementById("kralliga-gir");
  dugme.addEventListener("click", function () {
    perde.hidden = true;
    yukleme.hidden = false;
    nasihatDegistir();
    nasihatSayaci = setInterval(nasihatDegistir, 6000);
    ilerle(15, "Ruffle hazırlanıyor...");
    if (window.RufflePlayer && window.RufflePlayer.newest) return oyunuBaslat();
    var betik = document.createElement("script");
    betik.src = AYAR.ruffle;
    betik.onload = oyunuBaslat;
    betik.onerror = function () { ilerle(15, "Ruffle yüklenemedi. Sayfayı yenileyin."); };
    document.head.appendChild(betik);
  });

  // Ruffle'ın varsayılan çizicisi (wgpu-webgl) köşe gölgelendiricisinde 256'dan fazla uniform ister. Birçok telefon ve
  // tablet GPU'su (ve Android emülatörü) en fazla 256 verir; o zaman Ruffle "unreachable" ile çöker ve oyun açılmaz.
  // Böyle GPU'larda Ruffle'ın kendi WebGL çizicisi seçilir (DAG-07).
  // Ruffle çalışırken çökerse ("unreachable") çizici değiştirilmez; sayfa bir kez WebGL çizicisiyle yeniden açılır.
  var WEBGL_ISARETI = "ruffle-webgl";
  function webglIsaretli() {
    try { return sessionStorage.getItem(WEBGL_ISARETI) === "1"; } catch (e) { return false; }
  }
  window.addEventListener("error", function (e) {
    if (!/unreachable/.test(String(e.message)) || webglIsaretli() || !document.querySelector("ruffle-player")) return;
    try { sessionStorage.setItem(WEBGL_ISARETI, "1"); } catch (h) { return; }
    location.reload();
  });

  function kisitliGpu() {
    if (webglIsaretli()) return true;
    try {
      var tuval = document.createElement("canvas");
      var gl = tuval.getContext("webgl2") || tuval.getContext("webgl");
      return !gl || gl.getParameter(gl.MAX_VERTEX_UNIFORM_VECTORS) <= 256;
    } catch (e) {
      return true;
    }
  }

  // Oyun fare tekerleğiyle yakınlaşır. Dokunmatik ekranda iki parmağı açıp kapamak tekerleğe çevrilir: olay,
  // parmakların ortasındaki Ruffle tuvaline (açık gölge DOM) gönderilir. Her %12'lik açılma bir tekerlek adımıdır.
  // İkinci parmağın işaretçi olayları Ruffle'a hiç ulaşmaz; yoksa Flash'a ikinci bir fare tıklaması gider.
  // Dokunuştan hemen önce aynı noktaya bir "pointermove" gönderilir: Ruffle bazı Android sürümlerinde dokunuşu
  // imlecin bir önceki konumunda tıklama sayıyor (ruffle-rs/ruffle#23184).
  var ADIM = 1.12;
  function dokunmayiDuzelt(oyuncu) {
    ["pointerdown", "pointermove", "pointerup", "pointercancel"].forEach(function (tur) {
      kutu.addEventListener(tur, function (e) {
        if (e.pointerType !== "touch") return;
        if (!e.isPrimary) { e.stopPropagation(); return; }
        if (tur !== "pointerdown" || !oyuncu.shadowRoot) return;
        var hedef = oyuncu.shadowRoot.elementFromPoint(e.clientX, e.clientY);
        if (hedef) hedef.dispatchEvent(new PointerEvent("pointermove", {
          pointerId: e.pointerId, pointerType: "touch", isPrimary: true, clientX: e.clientX, clientY: e.clientY,
          bubbles: true, composed: true,
        }));
      }, true);
    });
  }
  function ikiParmaklaYakinlastir(oyuncu) {
    dokunmayiDuzelt(oyuncu);
    var onceki = null;
    function aralik(t) { return Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY); }
    kutu.addEventListener("touchstart", function (e) {
      onceki = e.touches.length === 2 ? aralik(e.touches) : null;
    }, { passive: true });
    kutu.addEventListener("touchmove", function (e) {
      if (e.touches.length !== 2 || !onceki) return;
      var simdi = aralik(e.touches);
      var oran = simdi / onceki;
      if (oran < ADIM && oran > 1 / ADIM) return;
      onceki = simdi;
      var x = (e.touches[0].clientX + e.touches[1].clientX) / 2;
      var y = (e.touches[0].clientY + e.touches[1].clientY) / 2;
      var hedef = (oyuncu.shadowRoot && oyuncu.shadowRoot.elementFromPoint(x, y)) || oyuncu;
      hedef.dispatchEvent(new WheelEvent("wheel", {
        deltaY: oran > 1 ? -120 : 120, deltaMode: 0, clientX: x, clientY: y,
        bubbles: true, cancelable: true, composed: true,
      }));
    }, { passive: true });
    kutu.addEventListener("touchend", function (e) { if (e.touches.length < 2) onceki = null; }, { passive: true });
  }

  var KALITE_ANAHTARI = "ruffle-kalite";
  var KALITELER = ["low", "medium", "high", "best"];
  function kaliteSecimi() {
    var k = null;
    try { k = localStorage.getItem(KALITE_ANAHTARI); } catch (e) {}
    return KALITELER.indexOf(k) >= 0 ? k : "high";
  }
  // Görüntü: "doldur" oyunu ilk dokunuşta oyunun kendi tam ekranına alır (Android'de varsayılan), "sigdir" 760:600
  // oranını korur
  var GORUNUM_ANAHTARI = "oyun-gorunum";
  function gorunumSecimi() {
    var g = null;
    try { g = localStorage.getItem(GORUNUM_ANAHTARI); } catch (e) {}
    if (g === "doldur" || g === "sigdir") return g;
    return /SocialEmpiresTR-Android/.test(navigator.userAgent) ? "doldur" : "sigdir";
  }
  // Ekran oyunun kendi boyutundan (760×600) küçükse (telefon) doldurmak menüleri keserdi: oran korunur
  // Oyunun kendi tam ekranı (DNT-70). Ruffle tam ekran olayını oyun kutusu büyümeden gönderir; oyun menülerini o anki
  // sahne boyuna göre dizer (StateNormal/setFullScreen, Base/getStageDimensions; swf_yama.tam_ekran_boyu). Kutu önce
  // ekran boyuna getirilir, tam ekran kısa bir an sonra istenir (kullanıcı dokunuşunun geçici izni ~5 sn sürer).
  // Çıkışta (fullscreenchange) eski boy geri gelir.
  // İstek reddedilirse (tarayıcı izni, iframe) fullscreenchange gelmez: kutu ekran boyunda kalmasın (#85 incelemesi).
  function kutuBoyunuSifirla() {
    var o = document.querySelector("ruffle-player");
    if (o && o.style) { o.style.width = ""; o.style.height = ""; }
  }
  function oyunTamEkrani(oyuncu) {
    var ekran = window.screen || {};
    if (ekran.width && ekran.height) {
      oyuncu.style.width = ekran.width + "px";
      oyuncu.style.height = ekran.height + "px";
    }
    setTimeout(function () { oyuncu.enterFullscreen(); }, 150);
    setTimeout(function () { if (document.fullscreenElement !== oyuncu) kutuBoyunuSifirla(); }, 1500);
  }
  // Ekran oyunun kendi boyundan (760×600) küçükse oyunun tam ekranı menüleri keser: sayfanın tam ekranı kullanılır
  function oyunTamEkraniSigarMi() {
    var ekran = window.screen || {};
    return ekran.width >= 760 && ekran.height >= 600;
  }
  function doldurulsunMu() {
    return gorunumSecimi() === "doldur" && window.innerWidth >= 760 && window.innerHeight >= 600;
  }
  var gorunumKutusu = document.getElementById("gorunum");
  gorunumKutusu.value = gorunumSecimi();
  document.body.classList.toggle("ekran-doldur", doldurulsunMu());
  gorunumKutusu.addEventListener("change", function () {
    try { localStorage.setItem(GORUNUM_ANAHTARI, gorunumKutusu.value); } catch (e) {}
    if (document.querySelector("ruffle-player")) {
      if (confirm("Görüntü değişikliği için oyun yeniden açılsın mı?")) location.reload();
    } else {
      document.body.classList.toggle("ekran-doldur", doldurulsunMu());
    }
  });
  var kaliteKutusu = document.getElementById("kalite");
  kaliteKutusu.value = kaliteSecimi();
  kaliteKutusu.addEventListener("change", function () {
    try { localStorage.setItem(KALITE_ANAHTARI, kaliteKutusu.value); } catch (e) {}
    // Ruffle kaliteyi oyuncu kurulurken alır: oyun açıksa yeniden açılır
    if (document.querySelector("ruffle-player") && confirm("Kalite değişikliği için oyun yeniden açılsın mı?")) location.reload();
  });

  // Oyun hızı (ONR-01): sunucunun ayarıdır; istemci süreleri açılışta okuduğu için seçimden sonra sayfa yeniden yüklenir
  var hizKutusu = document.getElementById("hiz");
  if (hizKutusu) {
    var oncekiHiz = hizKutusu.value;
    hizKutusu.addEventListener("change", function () {
      if (!confirm("Oyun hızı " + hizKutusu.options[hizKutusu.selectedIndex].text + " olsun mu? Oyun yeniden açılır.")) {
        hizKutusu.value = oncekiHiz;
        return;
      }
      fetch("/ayar/hiz", { method: "POST", headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ olcek: Number(hizKutusu.value) }) })
        .then(function (y) { if (!y.ok) throw new Error(y.status); location.reload(); })
        .catch(function () { alert("Hız değiştirilemedi."); hizKutusu.value = oncekiHiz; });
    });
  }

  function oyunuBaslat() {
    window.RufflePlayer = window.RufflePlayer || {};
    window.RufflePlayer.config = {
      autoplay: "on",
      unmuteOverlay: "hidden",
      splashScreen: false,
      contextMenu: "rightClickOnly", // dokunmatikte uzun basma menü açmasın
      allowScriptAccess: true,       // oyun ExternalInterface kullanıyor
      // DNT-70: oyunun kendi tam ekranı (dişli menüsü, GuiManager/toggleFullscreen: stage.displayState = FULL_SCREEN).
      // Ruffle'da varsayılan kapalı (0.7.1 allowFullscreen:!1); kapalıyken düğme sessizce hiçbir şey yapmaz. Gerçek
      // Flash'ta sayfa allowFullScreen="true" ile açılırdı (acidcaos/socialemperors templates/play.html). Yalnızca tam ekran
      // olayında oyun NO_SCALE'e geçip menüleri kenarlara dizer (StateNormal/setFullScreen@51); arayüz gerilmez.
      allowFullscreen: true,
      backgroundColor: "#669C2C",
      letterbox: "off",
      logLevel: "warn",
      // Oyun açılışta ~5 MB'lık yapılandırmayı tek seferde işler; Ruffle'ın 15 sn'lik betik sınırı yavaş
      // tablette (ve emülatörde) aşılıp oyun "too long to execute" ile durdu (DAG-08).
      maxExecutionDuration: 60,
    };
    if (kisitliGpu()) window.RufflePlayer.config.preferredRenderer = "webgl";
    // Ruffle telefonda/tablette kendiliğinden "düşük" kaliteye geçer; görüntü yumuşatılmaz, dokunulan yerlerde
    // çizim kırıntıları kalabilir. Varsayılan masaüstündeki gibi yüksek; oyuncu başlıktan seçer (KALITE_ANAHTARI).
    window.RufflePlayer.config.quality = kaliteSecimi();
    var ruffle = window.RufflePlayer.newest();
    var oyuncu = ruffle.createPlayer();
    if (document.body.classList.contains("ekran-doldur")) {
      // Doldur: oyunun kendi tam ekranı. Oyun menülerini yalnızca tam ekran olayında yerleştirir (1.4.07:
      // StateNormal/onFullScreenChange → setFullScreen; Base/getStageDimensions tam ekran dışında 760×600 sabitini
      // verir); sahneyi noScale ile büyütmek menüleri 760×600'lük köşede bırakıyordu (sahibinin bildirimi 12.11.2026).
      // Tarayıcı tam ekranı yalnızca kullanıcı dokunuşuyla açar: oyuna ilk dokunuşta bir kez. Esc ile çıkılınca oyun
      // setNormalScreen ile menüleri kendisi geri dizer.
      var tamEkranaGec = function () {
        oyuncu.removeEventListener("pointerup", tamEkranaGec, true);
        if (document.fullscreenElement !== oyuncu && typeof oyuncu.enterFullscreen === "function") oyunTamEkrani(oyuncu);
      };
      oyuncu.addEventListener("pointerup", tamEkranaGec, true);
    }
    etkinOyuncu = oyuncu;
    kutu.appendChild(oyuncu);
    ikiParmaklaYakinlastir(oyuncu);
    ilerle(35, "Yükleyici indiriliyor...");
    oyuncu.addEventListener("loadedmetadata", function () { ilerle(60, "Oyun dosyası indiriliyor..."); });
    oyuncu.addEventListener("loadeddata", function () {
      ilerle(100, "Diyar kuruluyor...");
      setTimeout(function () {
        yukleme.hidden = true;
        clearInterval(nasihatSayaci);
        oyuncu.focus(); // ilk tıklama odağa harcanmasın
      }, 2500);
    });
    oyuncu.load({ url: AYAR.swf, parameters: AYAR.parametreler });
  }

  // --- Bot yardımı (KAR-26, KAR-27, KAR-29). Oyunun "arkadaşından iste" düğmeleri ExternalInterface.call ile bu iki
  // genel işlevi çağırır (Ruffle: window.<ad>); asıl oyunda Facebook açılırdı. Sunucu bir bot yazar (günde bir),
  // ardından oyunun forceReloadInfo geri çağrısı (Base/init addCallback) yeni yardımcıyı okutur.
  var etkinOyuncu = null;
  function botYardimi(veri) {
    fetch("/yardim/bot", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(veri) })
      .then(function (r) { return r.json().then(function (v) { return { ok: r.ok, v: v }; }); })
      .then(function (s) {
        if (s.ok) {
          if (etkinOyuncu && typeof etkinOyuncu.forceReloadInfo === "function") etkinOyuncu.forceReloadInfo();
        } else {
          alert(s.v.hata || "Yardım gelmedi.");
        }
      })
      .catch(function () { alert("Yardım gelmedi."); });
  }
  // Çağrı: (tx, ty, kasaba, bina, yardımcılar, ad).
  // Asker Toplama (PopupRecruitment) ve dost isteyen öteki binalar (pazar, değirmen...: PopupSocialBuilding/onFindFriend)
  // aynı çağrıyı yapar; hangi binanın kaç dost aldığına sunucu bakar (oyun/bot_yardim.py)
  window.showPopupSEHelpSocialItem = function (tx, ty, kasaba, bina) {
    botYardimi({ tur: "sosyal", tx: Number(tx), ty: Number(ty), town: Number(kasaba), id: Number(bina) });
  };
  // Viral teklifler ve Ada Ocağı'nın boru malzemesi: (teklif no)
  window.showPopupSEHelpOffer = function (no) { botYardimi({ tur: "teklif", no: Number(no) }); };

  // "Add Cash", "+" ve "Daha Fazla Nakit" düğmeleri (Base/gotoCash@41-49: ExternalInterface.call("gotoBuy", false)). Asıl
  // oyunda ödeme sayfası açılırdı; burada nakdin nereden kazanıldığı oyundan çıkmadan gösterilir (DNT-80).
  window.gotoBuy = function () {
    var pencere = document.getElementById("hazine-penceresi");
    if (!pencere.open) pencere.showModal(); // açıkken showModal hata verir
  };

  // --- Diyar Haberleri: 15 saniyede bir yoklama; en fazla 5 saniyede bir satır.
  var liste = document.getElementById("haberler");
  var ozet = document.getElementById("haber-ozeti");
  var durdurDugmesi = document.getElementById("haber-durdur");
  var sonId = 0, kuyruk = [], durdu = false, ilkYukleme = true;
  var EN_COK_SATIR = 30;

  function saat(zaman) {
    var t = new Date(zaman * 1000);
    return t.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Istanbul" });
  }
  // Simgeler oyunun kendi armalarıdır (images_new/b_*.png).
  var ARMA = AYAR.varlik + "images_new/";
  var HABER_SIMGELERI = { savas: "b_4.png", seviye: "b_14.png", ekonomi: "b_5.png", lonca: "b_1.png", dunya: "b_9.png",
                          ittifak: "b_8.png" };
  var HABER_TURLERI = { savas: "Savaş", seviye: "Seviye", ekonomi: "Ordu", lonca: "Lonca", dunya: "Dünya", ittifak: "İttifak" };
  function satirEkle(olay, yeni) {
    var bos = liste.querySelector(".bos-haber");
    if (bos) bos.remove();
    var li = el("li", "haber" + (yeni ? " yeni" : ""));
    li.dataset.tur = olay.tur;
    var govde = el("div");
    var ust = el("div", "ust");
    var zaman = el("time", "", once(olay.zaman));
    zaman.dateTime = new Date(olay.zaman * 1000).toISOString();
    zaman.dataset.zaman = olay.zaman;
    ust.append(el("span", "tur", HABER_TURLERI[olay.tur] || "Haber"), zaman);
    govde.append(ust, el("p", "", olay.metin));
    var ikon = el("img", "ikon");
    ikon.src = ARMA + (HABER_SIMGELERI[olay.tur] || "b_7.png");
    ikon.alt = "";
    li.append(ikon, govde);
    liste.insertBefore(li, liste.firstChild);
    while (liste.children.length > EN_COK_SATIR) liste.removeChild(liste.lastChild);
    ozet.textContent = "Son haber: " + olay.metin;
  }
  setInterval(gorunurken(function () {
    liste.querySelectorAll("time[data-zaman]").forEach(function (t) { t.textContent = once(Number(t.dataset.zaman)); });
  }), 30000);
  var yoklaniyor = false;
  function yokla() {
    if (yoklaniyor) return; // yavaş yanıt bir sonrakiyle çakışıp aynı haberi iki kez kuyruğa koymasın
    yoklaniyor = true;
    fetch("/dunya/olaylar?sonra=" + sonId, { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (v) {
        sonId = v.son; // sunucu yeniden başladıysa numarayı o sıfırlar
        if (ilkYukleme) {
          v.olaylar.slice(-8).forEach(function (o) { satirEkle(o, false); });
          ilkYukleme = false;
        } else {
          kuyruk = kuyruk.concat(v.olaylar);
        }
      })
      .catch(function () {})
      .then(function () { yoklaniyor = false; });
  }
  setInterval(gorunurken(function () {
    if (!durdu && kuyruk.length) satirEkle(kuyruk.shift(), true);
  }), 5000);
  durdurDugmesi.addEventListener("click", function () {
    durdu = !durdu;
    durdurDugmesi.textContent = durdu ? "Sürdür" : "Durdur";
    durdurDugmesi.setAttribute("aria-pressed", String(durdu));
  });
  yokla();
  setInterval(gorunurken(yokla), 15000);

  // --- Şeref Kürsüsü: ilk üç podyumda, kalanlar kabartma satırlarda.
  var kursu = document.getElementById("kursu");
  function portre(o) {
    var img = el("img"); img.src = o.resim || "/img/profile/1025.png"; img.alt = ""; img.loading = "lazy";
    return img;
  }
  function levhaSatiri(o, i, deger) {
    var li = el("li", o.ben ? "ben" : "");
    li.style.setProperty("--i", i);
    var ad = el("span", "ad", o.ad);
    if (o.rutbe) ad.appendChild(el("small", "", o.rutbe));
    li.append(el("span", "no", o.sira), portre(o), ad, deger);
    return li;
  }
  function kalkan(ust, sayi) {
    var k = el("span", "kalkan-rozet yazi-altin");
    k.append(el("small", "", ust), document.createTextNode(sayi));
    return k;
  }
  function kursuYukle() {
    fetch("/dunya/kursu", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (v) {
        kursu.textContent = "";
        var podyum = el("div", "podyum");
        [1, 0, 2].forEach(function (i) {
          var o = v.ilk[i];
          if (!o) return;
          var b = el("div", "basamak b" + (i + 1));
          var p = el("div", "portre");
          p.appendChild(portre(o));
          if (i === 0) {
            var tac = el("img", "tac");
            tac.src = ARMA + "weekly_tournament_bot3.png";
            tac.alt = "";
            p.appendChild(tac);
          }
          var blok = el("div", "blok");
          blok.append(el("span", "no yazi-oyun", i + 1), el("span", "ad", o.ad), el("span", "sv", "sv. " + o.seviye));
          b.append(p, blok, el("span", "rt", o.rutbe));
          podyum.appendChild(b);
        });
        var levha = el("ol", "levha");
        v.ilk.slice(3).forEach(function (o, i) { levha.appendChild(levhaSatiri(o, i, kalkan("sv", o.seviye))); });
        if (v.ben && !v.ilk.some(function (o) { return o.ben; })) {
          levha.appendChild(el("li", "ayrac", "• • •"));
          levha.appendChild(levhaSatiri(Object.assign({}, v.ben, { ben: true }), 8, kalkan("sv", v.ben.seviye)));
        }
        kursu.append(podyum, levha);
      })
      .catch(function () {});
  }
  kursuYukle();
  setInterval(gorunurken(kursuYukle), 60000);

  // --- Haftalık turnuva: ilk 10 hafta bitince ödül alır.
  var hafta = document.getElementById("hafta");
  var haftaBilgi = document.getElementById("hafta-bilgi");
  var reyting = document.getElementById("reyting");
  var haftaSonu = null;
  function haftaYukle() {
    fetch("/dunya/hafta", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (v) {
        hafta.textContent = "";
        v.ilk.forEach(function (o, i) {
          var puan = el("span", "puan yazi-altin");
          say(puan, Math.round(o.puan), 1000 + i * 80);
          hafta.appendChild(levhaSatiri(o, i, puan));
        });
        reyting.innerHTML = "Reyting <b>" + SAYI.format(v.reyting) + "</b>";
        var bitis = new Date(v.hafta + "T00:00:00+03:00");
        bitis.setDate(bitis.getDate() + 7);
        haftaSonu = bitis;
        haftaBilgi.textContent = (v.ben ? "Bu hafta " + v.ben.sira + ". sıradasın. " : "") +
          "Hafta " + bitis.toLocaleDateString("tr-TR", { day: "numeric", month: "long", timeZone: "Europe/Istanbul" }) +
          " 00.00'da kapanır; ilk 10 ödül alır.";
      })
      .catch(function () {});
  }

  // Dönen rakamlar (SplitFlap): değişen her rakam ikiye bölünüp döner.
  var geriSayim = document.getElementById("geri-sayim");
  var flaplar = {};
  function flapKur(birim, etiket) {
    var kutu = el("div", "birim");
    var dizi = el("div", "flaplar");
    flaplar[birim] = [0, 1].map(function () {
      var f = el("span", "flap");
      f.innerHTML = "<span class='u'><i>0</i></span><span class='a'><i>0</i></span>";
      f.dataset.deger = "0";
      dizi.appendChild(f);
      return f;
    });
    kutu.append(dizi, el("small", "", etiket));
    geriSayim.appendChild(kutu);
  }
  [["g", "gün"], ["s", "saat"], ["d", "dk"], ["n", "sn"]].forEach(function (b) { flapKur(b[0], b[1]); });
  function flapYaz(f, yeni) {
    var eski = f.dataset.deger;
    if (eski === yeni) return;
    f.dataset.deger = yeni;
    if (HAREKETSIZ) { f.innerHTML = "<span class='u'><i>" + yeni + "</i></span><span class='a'><i>" + yeni + "</i></span>"; return; }
    f.innerHTML = "<span class='u'><i>" + yeni + "</i></span><span class='a'><i>" + eski + "</i></span>" +
      "<span class='ku'><i>" + eski + "</i></span><span class='ka'><i>" + yeni + "</i></span>";
    setTimeout(function () {
      if (f.dataset.deger === yeni) f.innerHTML = "<span class='u'><i>" + yeni + "</i></span><span class='a'><i>" + yeni + "</i></span>";
    }, 600);
  }
  function sayac() {
    if (!haftaSonu) return;
    var kalan = Math.max(0, Math.floor((haftaSonu - Date.now()) / 1000));
    var degerler = { g: Math.floor(kalan / 86400), s: Math.floor(kalan % 86400 / 3600), d: Math.floor(kalan % 3600 / 60), n: kalan % 60 };
    Object.keys(degerler).forEach(function (b) {
      var metin = String(Math.min(99, degerler[b])).padStart(2, "0");
      flapYaz(flaplar[b][0], metin[0]);
      flapYaz(flaplar[b][1], metin[1]);
    });
  }
  haftaYukle();
  setInterval(gorunurken(haftaYukle), 60000);
  setInterval(gorunurken(sayac), 1000);
  function panelleriTazele() { yokla(); kursuYukle(); haftaYukle(); sayac(); baslikYenile(); }  // OYN-12: oyun modundan çıkınca başlık da hemen
  document.addEventListener("visibilitychange", function () { if (!panellerGizli()) panelleriTazele(); });

  // --- Etkinlik takvimi
  var etkinlik = document.getElementById("etkinlik");
  fetch("/dunya/takvim", { cache: "no-store" })
    .then(function (r) { return r.json(); })
    .then(function (v) {
      var tarih = function (s) { return new Date(s + "T12:00:00+03:00").toLocaleDateString("tr-TR", { day: "numeric", month: "long", timeZone: "Europe/Istanbul" }); };
      var aktif = v.etkinlikler.filter(function (e) { return e.aktif; });
      var yakin = v.etkinlikler.filter(function (e) { return !e.aktif; })[0];
      var olay = function (e, icerik) {
        var resim = e.resim ? "<img class='simge' src='" + e.resim + "' alt='' onerror='this.remove()'>" : "";
        return "<div class='olay'>" + resim + icerik + "</div>";
      };
      var parcalar = aktif.map(function (e) {
        return olay(e, "<b class='yazi-oyun'>" + e.ad + "</b>" + e.setler.join(", ") +
          " setleri mağazada.<small>" + tarih(e.son_gun) + " gün sonuna dek</small>");
      });
      if (yakin) parcalar.push(olay(yakin, "Sıradaki şenlik: " + yakin.ad + "<small>" + tarih(yakin.baslangic) + "</small>"));
      // KAR-34: özel teklifler (Ada Ocağı, ejderha teklifleri) takvimli ve seviyeye bağlı
      var teklifler = v.teklifler || [];
      teklifler.filter(function (t) { return t.aktif; }).forEach(function (t) {
        parcalar.push(olay(t, "<b class='yazi-oyun'>" + t.ad + "</b>" + t.seviye + ". seviyeden açık." +
          "<small>" + tarih(t.son_gun) + " gün sonuna dek</small>"));
      });
      var siradaki = teklifler.filter(function (t) { return !t.aktif; })[0];
      if (siradaki) parcalar.push(olay(siradaki, "Sıradaki teklif: " + siradaki.ad + " (" + siradaki.seviye +
        ". seviyeden)<small>" + tarih(siradaki.baslangic) + "</small>"));
      if (parcalar.length) etkinlik.innerHTML = parcalar.join("");
      else etkinlik.remove();
    })
    .catch(function () { etkinlik.remove(); });

  // --- Kayıt yedeği: başka bilgisayardan alınan yedeği yükle
  document.getElementById("yedek-dosyasi").addEventListener("change", function (e) {
    var dosya = e.target.files[0];
    if (!dosya) return;
    if (!confirm("Yedek yüklenecek ve şimdiki kayıt .bak dosyasına alınacak. Sürdürülsün mü?")) return;
    var form = new FormData();
    form.append("dosya", dosya);
    fetch("/kayit/yukle", { method: "POST", body: form })
      .then(function (r) { return r.json(); })
      .then(function (v) {
        if (v.durum === "ok") location.reload();
        else alert(v.hata || "Yedek yüklenemedi.");
      })
      .catch(function () { alert("Yedek yüklenemedi."); });
  });

  // --- Oyun modu (tam ekran): oyun ekranın tamamını alır, başlık ve paneller gizlenir.
  // Android uygulamasında (kullanıcı ajanında "SocialEmpiresTR-Android") varsayılan açıktır; seçim hatırlanır.
  // Tarayıcıda ayrıca gerçek tam ekran istenir; Esc ile çıkılınca oyun modu da kapanır.
  var UYGULAMA = /SocialEmpiresTR-Android/.test(navigator.userAgent);
  var MOD_ANAHTARI = "oyun-modu";
  var tamCik = document.getElementById("tam-cik");
  var sayfaTamEkranda = false;
  function oyunModu(acik, kaydet, sayfaTamEkraniIsteme) {
    document.body.classList.toggle("oyun-modu", acik);
    if (!acik) kutuBoyunuSifirla();
    tamCik.hidden = !acik;
    if (!acik) panelleriTazele();
    var oyuncu = document.querySelector("ruffle-player");
    if (oyuncu) oyuncu.focus(); // basılan düğme gizlendi; odak oyuna dönsün
    if (kaydet) {
      try { localStorage.setItem(MOD_ANAHTARI, acik ? "1" : "0"); } catch (e) {}
    }
    if (UYGULAMA || sayfaTamEkraniIsteme || !document.documentElement.requestFullscreen) return;
    if (acik && !document.fullscreenElement) document.documentElement.requestFullscreen().catch(function () {});
    else if (!acik && document.fullscreenElement === document.documentElement) document.exitFullscreen().catch(function () {});
  }
  function tamEkranAc() {
    // Doldur: düğmeye basış kullanıcı dokunuşudur; yalnızca oyunun kendi tam ekranı istenir (menüler kenarlara
    // dizilir). Sayfanın tam ekranı da istenseydi ilk istek dokunuşu tüketir, ikincisi reddedilebilirdi (Fullscreen
    // belirtimi: başarılı istek kullanıcı etkinleşmesini tüketir; #81 incelemesi).
    // DNT-70: her iki görünümde de oyunun kendi tam ekranı (eski videodaki gibi arayüz gerilmez, harita genişler).
    // Sayfanın tam ekranı tam ekran olayını tetiklemez, oyun EXACT_FIT'te kalıp arayüzü ekranla birlikte gerer.
    var oyuncu = document.querySelector("ruffle-player");
    var oyununki = !!(oyuncu && typeof oyuncu.enterFullscreen === "function" &&
                      (document.body.classList.contains("ekran-doldur") || oyunTamEkraniSigarMi()));
    oyunModu(true, true, oyununki);
    if (oyununki) oyunTamEkrani(oyuncu);
  }
  document.getElementById("tam-ekran").addEventListener("click", tamEkranAc);
  // Oyunun dişli menüsündeki tam ekran düğmesi (swf_yama.tam_ekran_dugmesi): ExternalInterface.call("toggleFullscreen").
  // Ruffle'da ActionScript'in açtığı tam ekranda oyuna olay gelmiyor; sayfanın yolu kullanılır. Çağrı oyuncunun tıklama
  // olayı içinde gelir, kullanıcı etkinleşmesi geçerlidir.
  window.toggleFullscreen = function () {
    if (document.fullscreenElement) document.exitFullscreen().catch(function () {});
    else tamEkranAc();
  };
  document.addEventListener("fullscreenerror", kutuBoyunuSifirla);
  tamCik.addEventListener("click", function () { oyunModu(false, true); });
  // Oyunun kendi tam ekranı (Ruffle, oyun kutusundaki öğe) sayfanın tam ekranından çıkış sayılmaz;
  // yalnızca tam ekran bütünüyle bitince (Esc) oyun modu kapanır.
  document.addEventListener("fullscreenchange", function () {
    if (!document.fullscreenElement) {
      kutuBoyunuSifirla();  // oyunTamEkrani'nin verdiği boy
      if (sayfaTamEkranda && document.body.classList.contains("oyun-modu")) oyunModu(false, true);
      sayfaTamEkranda = false;
    } else if (document.fullscreenElement === document.documentElement ||
               (document.body.classList.contains("oyun-modu") && document.fullscreenElement === document.querySelector("ruffle-player"))) {
      sayfaTamEkranda = true;  // Esc ile tam ekran bitince oyun modu da kapanır
    }
  });
  if (UYGULAMA) {
    var kayitli = null;
    try { kayitli = localStorage.getItem(MOD_ANAHTARI); } catch (e) {}
    if (kayitli !== "0") oyunModu(true, false);
  }
})();
