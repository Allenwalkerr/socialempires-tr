// Emülatördeki gerçek WebView'u sürer: yeni imparatorluk, "Krallığa Gir", Ruffle oyunu yükler mi?
// sinama.sh uygulamayı "sinama" bayrağıyla açar (WebView hata ayıklaması); Playwright'ın Android arayüzü adb
// üzerinden uygulamanın WebView'una bağlanır (genel CDP bağlantısı WebView'da çalışmıyor).
//
// Kullanım: node android/sinama_oyun.js <paket> [ekran.png]
// Çıkış kodu 0: oyun yüklendi (Ruffle "loadeddata", yükleme perdesi kalktı), oyun sunucuya açılışının bittiğini
// bildirdi ("track_game_status: 129b-init"), sayfa hatası yok ve oyun gerçekten çizilmiş (DNT-88): oyunun
// tuvali de gerçek ekrandaki alanı da tek renk değil. Aşamalar oyunun mantığından gelir; ekran bomboş yeşilken de "tamam" diyorlardı.
// Sonra öteki kaliteler de açılıp aynı ölçüyle denetlenir. Görüntüler ekran.png ve ekran-<kalite>.png.

const fs = require("fs");
const { _android: android } = require("playwright-core");

const PAKET = process.argv[2];
const EKRAN = process.argv[3] || "oyun.png";
const ADRES = "http://127.0.0.1:5050";
const sinirli = (soz, ms) => Promise.race([soz, new Promise((_, ret) => setTimeout(() => ret(new Error("süre doldu")), ms))]);
const sure = () => `${((Date.now() - BASLANGIC) / 1000).toFixed(1)} sn`;
const BASLANGIC = Date.now();
// [çizici, kalite]; ilki uygulamanın kendi seçimi (oyun.js). "webgl": oyun.js WEBGL_ISARETI
const DENEMELER = [["", "high"], ["webgl", "high"], ["webgl", "medium"], ["webgl", "low"], ["wgpu-webgl", "low"]];
const EN_AZ_RENK = 300; // ölçüldü (çalışma 53120452090): çizilen oyun 1128-1199 renk, oyun gizliyken en çok 44
const hatalar = [];
const konsol = [];
function konsoluYaz() {
  console.log("--- konsol (son 25) ---");
  konsol.slice(-25).forEach((k) => console.log(k));
  if (hatalar.length) console.log(`--- sayfa hataları ---\n${hatalar.join("\n")}`);
}

// Oyunun alanındaki farklı renk sayısı (kanal başına 4 bit) ve en yaygın rengin payı, iki yerden:
// "tuval": Ruffle'ın çizdiği (WebGL tuvali yalnızca kare içinde okunur; 20 karenin en dolusu),
// "ekran": uygulamanın penceresinden gerçekten ekrana çizilen (MainActivity.SinamaEkrani, PixelCopy).
// Playwright'ın ekran görüntüsü kullanılmaz: Android WebView'da oyunun tuvalini içermiyor, oyun gerçek ekranda
// çizilmişken sayfanın yeşil arka planını görüp "boş" diyordu (S-106).
// ekranMi kapalıysa yalnızca tuval ölçülür.
async function cizimOlc(sayfa, dosya, ekranMi = true) {
  const o = await sinirli(sayfa.evaluate(async (ekranMi) => {
    const say = (c, g, y) => {
      const p = c.getImageData(0, 0, g, y).data, m = new Map();
      for (let i = 0; i < p.length; i += 4) {
        const r = ((p[i] >> 4) << 8) | ((p[i + 1] >> 4) << 4) | (p[i + 2] >> 4);
        m.set(r, (m.get(r) || 0) + 1);
      }
      return { renk: m.size, enYaygin: Math.round((Math.max(...m.values()) * 400) / p.length) };
    };
    const yeni = (g, y) => {
      const t = document.createElement("canvas");
      t.width = g; t.height = y;
      return t.getContext("2d", { willReadFrequently: true });
    };
    const oyuncu = document.querySelector("ruffle-player");
    const tuval = oyuncu && oyuncu.shadowRoot && oyuncu.shadowRoot.querySelector("canvas");
    let icerik = { renk: 0, enYaygin: 100 }, resimTuval = null;
    if (tuval) {
      const c = yeni(tuval.width, tuval.height);
      for (let i = 0; i < 20; i++) {
        await new Promise((r) => requestAnimationFrame(r));
        c.drawImage(tuval, 0, 0);
        const s = say(c, tuval.width, tuval.height);
        if (s.renk > icerik.renk) { icerik = s; if (!ekranMi) resimTuval = c.canvas.toDataURL().split(",")[1]; }
      }
    }
    if (!ekranMi) return { tuval: icerik, ekran: null, png: resimTuval };
    const k = document.getElementById("oyun-kutusu").getBoundingClientRect(), d = devicePixelRatio;
    const png = window.SinamaEkrani.cek(...[k.left + 2, k.top, k.right - 2, k.bottom].map((n) => Math.round(n * d))); // kenar manzarası girmesin
    if (png.startsWith("HATA")) throw new Error(png);
    const ham = Uint8Array.from(atob(png), (h) => h.charCodeAt(0));
    const resim = await createImageBitmap(new Blob([ham], { type: "image/png" }));
    const e = yeni(resim.width, resim.height);
    e.drawImage(resim, 0, 0);
    return { tuval: icerik, ekran: say(e, resim.width, resim.height), png };
  }, ekranMi), 120000);
  if (o.png) fs.writeFileSync(dosya, Buffer.from(o.png, "base64"));
  return o;
}

(async () => {
  const [cihaz] = await android.devices({ omitDriverInstall: true });
  if (!cihaz) throw new Error("adb cihazı bulunamadı");
  console.log(`Cihaz: ${cihaz.model()} (${cihaz.serial()})`);
  // Uygulama sunucu hazır olunca kendi giriş sayfasını yükler; WebView bu sırada sayfa hedefini değiştirebilir
  // (eski hedef kapanır). Uygulamanın sayfası yüklenene dek beklenir, kapanan sayfada yeniden bağlanılır.
  let sayfa = null;
  for (let i = 0; i < 60; i++) {
    const webview = await cihaz.webView({ pkg: PAKET }, { timeout: 60000 });
    sayfa = await webview.page();
    if (!sayfa.isClosed() && sayfa.url().startsWith(ADRES)) break;
    await new Promise((r) => setTimeout(r, 1000));
  }
  await sayfa.waitForLoadState("load", { timeout: 60000 });
  sayfa.on("pageerror", (h) => hatalar.push(h.message));
  sayfa.on("console", (m) => konsol.push(`${m.type()}: ${m.text()}`.slice(0, 300)));

  console.log(`WebView: ${await sayfa.evaluate(() => navigator.userAgent)}`);
  await sayfa.goto(`${ADRES}/new.html`, { timeout: 120000 });
  await sayfa.waitForSelector("#kralliga-gir", { timeout: 60000 });
  // Pencere boyutu ve görünürlük: uygulama arka plana düşerse ya da WebView küçülürse burada görünür
  const boyut = () => sayfa.evaluate(() => `pencere ${innerWidth}×${innerHeight}, ${document.visibilityState}`).catch((h) => h.message);
  console.log(`[${sure()}] Oyun sayfası açık: ${sayfa.url()} ${await boyut()}`);

  // Dar ekranda düğme bazen görünür alanın dışında kalıyor; tıklama olayı doğrudan gönderilir
  await sayfa.locator("#kralliga-gir").dispatchEvent("click");
  await sayfa.waitForSelector("ruffle-player", { state: "attached", timeout: 60000 });
  console.log(`[${sure()}] Ruffle oluşturuldu`);
  // İlk açılışta oyun varlıkları (~60 MB) GitHub'dan iner
  await sayfa.waitForSelector("#yukleme[hidden]", { state: "attached", timeout: 420000 });
  console.log(`[${sure()}] Oyun yüklendi (yükleme perdesi kalktı) ${await boyut()}`);
  await sayfa.waitForTimeout(20000);

  const durum = await sayfa.evaluate(() => {
    const oyuncu = document.querySelector("ruffle-player");
    const meta = oyuncu && oyuncu.metadata;
    return {
      swf: meta ? `${meta.width}×${meta.height}, SWF ${meta.swfVersion}` : null,
      cerceve: (() => { const k = document.getElementById("oyun-kutusu").getBoundingClientRect();
        return `${Math.round(k.width)}×${Math.round(k.height)}`; })(),
      pencere: `${innerWidth}×${innerHeight}`,
      // Uygulamada oyun modu (tam ekran) açık gelir: oyun pencerenin genişliğini ya da yüksekliğini doldurur
      oyunModu: document.body.classList.contains("oyun-modu"),
      dolu: (() => { const k = document.getElementById("oyun-kutusu").getBoundingClientRect();
        return Math.abs(k.width - innerWidth) <= 2 || Math.abs(k.height - innerHeight) <= 2; })(),
    };
  });
  console.log(`[${sure()}] ${JSON.stringify(durum)}`);
  if (!durum.swf) throw new Error("Ruffle SWF bilgisini vermedi");
  if (!durum.oyunModu || !durum.dolu) throw new Error("Oyun tam ekran açılmadı (oyun modu)");

  // Oyunun kendisi sunucuya aşamalarını bildirir (oyun/istemci.py track_game_status)
  let asamalar = [];
  for (let i = 0; i < 60; i++) {
    // Emülatör açılışını yeni bitirirken bir sistem ekranı uygulamayı arka plana itebilir; arka planda oyun durur
    // (pauseTimers). Bu cihazın değil emülatörün gürültüsü: uygulama yeniden öne getirilir ve günlüğe yazılır.
    if ((await boyut()).includes("hidden")) {
      console.log(`[${sure()}] Uygulama arka planda (${await boyut()}); öne getiriliyor`);
      await cihaz.shell(`am start -n ${PAKET}/.MainActivity`);
    }
    const kayit = (await cihaz.shell("logcat -d -s python.stdout:V")).toString();
    asamalar = [...new Set(kayit.match(/track_game_status: \S+/g) || [])];
    if (asamalar.some((a) => a.endsWith("129b-init"))) break;
    await sayfa.waitForTimeout(2000);
  }
  console.log(`--- oyunun bildirdiği aşamalar ---\n${asamalar.join("\n")}`);
  konsoluYaz();
  if (!asamalar.some((a) => a.endsWith("129b-init"))) throw new Error("Oyun açılışını bitirmedi (129b-init yok)");
  if (hatalar.length) throw new Error(`${hatalar.length} sayfa hatası`);
  console.log(`[${sure()}] Ekran kartı: ${await sayfa.evaluate(() => { const g = document.createElement("canvas").getContext("webgl2");
    return g ? [g.getParameter(g.MAX_VERTEX_UNIFORM_VECTORS), g.getParameter(g.MAX_SAMPLES), g.getParameter(g.VERSION)].join(", ") : "webgl2 yok"; })}`);

  const bos = [];
  for (const [cizici, kalite] of DENEMELER) {
    const ad = [cizici, kalite].filter(Boolean).join("-"), ilk = cizici === DENEMELER[0][0];
    if (!ilk) {
      konsol.length = 0;
      await sayfa.evaluate(([c, k]) => {
        localStorage.setItem("ruffle-kalite", k);
        if (c === "webgl") sessionStorage.setItem("ruffle-webgl", "1"); else sessionStorage.removeItem("ruffle-webgl");
      }, [cizici, kalite]);
      await sayfa.reload({ timeout: 120000 });
      await sayfa.locator("#kralliga-gir").dispatchEvent("click");
      await sayfa.waitForSelector("#yukleme[hidden]", { state: "attached", timeout: 420000 });
      await sayfa.waitForTimeout(45000);
    }
    // İlk ayarda (yüksek kalite, wgpu) yalnızca tuval, öteki dördünde gerçek ekran da ölçülür: pencere ilk ayarda
    // kopyalanırken emülatör bağlantısı 4 denemenin 2'sinde koptu (çalışma 53120452090). Nedeni kopyalama mı, kanıtlanmadı.
    const o = await cizimOlc(sayfa, ilk ? EKRAN : EKRAN.replace(/\.png$/, `-${ad}.png`), !ilk);
    const gl = konsol.filter((k) => k.includes("GL_INVALID_FRAMEBUFFER_OPERATION")).length;
    const kullanilan = (konsol.join(" ").match(/Used renderer: ([\w-]+)/) || [])[1];
    console.log(`[${sure()}] Çizim, ${ad} (${kullanilan}): tuval ${o.tuval.renk} renk (en yaygın %${o.tuval.enYaygin}), ekran ${o.ekran ? `${o.ekran.renk} renk (en yaygın %${o.ekran.enYaygin})` : "ÖLÇÜLMEDİ"}, çerçeve hatası ${gl}`);
    if (Math.min(o.tuval.renk, o.ekran ? o.ekran.renk : Infinity) < EN_AZ_RENK) bos.push(ad);
  }
  // Ölçümün kendisi: oyun gizlenince ekran boş sayılmalı. Sayılmıyorsa yukarıdaki sonuçların değeri yoktur.
  await sayfa.evaluate(() => { document.querySelector("ruffle-player").style.visibility = "hidden"; });
  await sayfa.waitForTimeout(3000);
  const kor = await cizimOlc(sayfa, EKRAN.replace(/\.png$/, "-bos-deneme.png"));
  console.log(`[${sure()}] Ölçümün kendisi, oyun gizliyken: ekran ${kor.ekran.renk} renk`);
  if (kor.ekran.renk >= EN_AZ_RENK) throw new Error("Çizim ölçümü boş ekranı ayırt edemiyor");
  if (bos.length) throw new Error(`Oyun çizilmedi (boş alan): ${bos.join(", ")}`);
  console.log(`[${sure()}] Tamam: oyun Android WebView'da açıldı ve çizildi.`);
  await sinirli(cihaz.close(), 10000).catch(() => {});
  process.exit(0);
})().catch((h) => { konsoluYaz(); console.error(`HATA: ${h.message}`); process.exit(1); });
