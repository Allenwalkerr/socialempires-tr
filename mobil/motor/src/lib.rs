//! Oyun motoru. Kotlin tarafındaki karşılığı: mobil/app/src/main/java/.../motor/Motor.kt
//!
//! Motor kendi iş parçacığında döner: kare zamanlarını kendisi tutar, dokunuş ve yüzey olaylarını bir komut kuyruğundan
//! alır. Android arayüzü hiçbir zaman oyunu beklemez; tek istisna yüzey kapanırken çizimin durmasıdır (`YuzeyYok`).

mod kopru;
mod sahne;
mod ses;

use std::any::Any;
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::rc::Rc;
use std::sync::mpsc::{Receiver, Sender, SyncSender, channel, sync_channel};
use std::sync::{Arc, Mutex, MutexGuard, Once};
use std::time::{Duration, Instant};

use jni::JNIEnv;
use jni::objects::{JClass, JObject, JObjectArray, JString};
use jni::sys::{jboolean, jdouble, jfloat, jint, jlong};
use ndk::native_window::NativeWindow;
use ruffle_common::duration::FloatDuration;
use ruffle_core::backend::navigator::SocketMode;
use ruffle_core::config::Letterbox;
use ruffle_core::events::{MouseButton, MouseWheelDelta, PlayerEvent, TextControlCode};
use ruffle_core::{Player, PlayerBuilder};
use ruffle_frontend_utils::backends::navigator::ExternalNavigatorBackend;
use ruffle_frontend_utils::backends::storage::DiskStorageBackend;
use ruffle_frontend_utils::content::{ContentDescriptor, PlayingContent};
use ruffle_render::backend::RenderBackend;
use ruffle_render::quality::StageQuality;
use ruffle_render_wgpu::backend::WgpuRenderBackend;
use ruffle_render_wgpu::target::SwapChainTarget;
use url::Url;
use wgpu::rwh::{AndroidDisplayHandle, HasWindowHandle, RawDisplayHandle};

use kopru::{Arayuz, Baglantilar, Kopru, Sirala, jsondan};
use sahne::Sahne;
use ses::Ses;

type Cizici = WgpuRenderBackend<SwapChainTarget>;

/// Oyun açılışta ~5 MB'lık yapılandırmayı tek betikte işler; yavaş tablette kısa sınır oyunu durdurur (DAG-08).
const BETIK_SINIRI: Duration = Duration::from_secs(60);
const OLCUM_ARALIGI: Duration = Duration::from_secs(2);

pub enum Komut {
    Yuzey { pencere: NativeWindow, en: u32, boy: u32, olcek: f64, tam: bool },
    YuzeyYok(SyncSender<()>),
    Dokunus { tur: i32, x: f64, y: f64 },
    Tekerlek { x: f64, y: f64, adim: f64 },
    Metin(String),
    Sil,
    Satir,
    Duraklat(bool),
    Kalite(String),
    Ses(f32),
    GeriCagri { ad: String, degerler: String },
    Baglanti(String),
    Gorev(async_task::Runnable),
    Kapat,
}

struct Ayar {
    adres: String,
    parametreler: Vec<(String, String)>,
    cerez: String,
    kayit_klasoru: String,
    vulkan: bool,
    kalite: String,
    ses: f32,
}

struct Motor {
    ayar: Ayar,
    kopru: Kopru,
    gonder: Sender<Komut>,
    oyuncu: Option<Arc<Mutex<Player>>>,
    /// Çizicinin bağlı olduğu pencere. Yüzey kapanınca da tutulur; yenisi gelince ya da motor kapanınca bırakılır.
    yuzey: Option<NativeWindow>,
    yuzey_acik: bool,
    sahne: Sahne,
    duraklatildi: bool,
}

fn kilitle(oyuncu: &Arc<Mutex<Player>>) -> MutexGuard<'_, Player> {
    oyuncu.lock().unwrap_or_else(|zehirli| zehirli.into_inner())
}

fn hedef(pencere: &NativeWindow) -> Result<wgpu::SurfaceTargetUnsafe, String> {
    Ok(wgpu::SurfaceTargetUnsafe::RawHandle {
        raw_display_handle: Some(RawDisplayHandle::Android(AndroidDisplayHandle::new())),
        raw_window_handle: pencere.window_handle().map_err(|h| h.to_string())?.as_raw(),
    })
}

impl Motor {
    fn cizici_kur(&self, pencere: &NativeWindow, boyut: (u32, u32)) -> Result<Cizici, String> {
        // Seçilen sürücü açılmazsa öteki denenir: eski tabletlerde Vulkan, bazı yenilerde OpenGL sorunlu olabiliyor
        let sira = if self.ayar.vulkan {
            [wgpu::Backends::VULKAN, wgpu::Backends::GL]
        } else {
            [wgpu::Backends::GL, wgpu::Backends::VULKAN]
        };
        let mut hatalar = String::new();
        for surucu in sira {
            // SAFETY: pencere `self.yuzey`de tutulur ve çizici bırakılana ya da yüzeyi yenilenene kadar yaşar
            let sonuc = unsafe {
                Cizici::for_window_unsafe(hedef(pencere)?, boyut, surucu, wgpu::PowerPreference::HighPerformance, None)
            };
            match sonuc {
                Ok(cizici) => {
                    // wgpu'da yakalanmayan hata süreci durdurur. Android yüzeyi çizim sürerken geri alabilir; o kare
                    // atlanır, yeni yüzey gelince sürer. Öteki hatalar eskisi gibi "Oyun durdu" penceresini açar.
                    cizici.device().on_uncaptured_error(Arc::new(|hata: wgpu::Error| {
                        let ileti = hata.to_string();
                        if ileti.contains("In Surface::") {
                            log::warn!("Yuzey kayip: {ileti}");
                        } else {
                            panic!("wgpu: {ileti}");
                        }
                    }));
                    return Ok(cizici);
                }
                Err(hata) => {
                    log::warn!("Cizici {surucu:?} acilamadi: {hata}");
                    hatalar.push_str(&format!("{surucu:?}: {hata}\n"));
                }
            }
        }
        Err(hatalar)
    }

    fn yuzey_geldi(&mut self, pencere: NativeWindow, en: u32, boy: u32, olcek: f64, tam: bool) -> Result<(), String> {
        if en == 0 || boy == 0 {
            return Ok(());
        }
        if let Some(oyuncu) = &self.oyuncu {
            let mut oyuncu = kilitle(oyuncu);
            // Aynı pencerenin yalnızca boyu değiştiyse yüzey yeniden kurulmaz: bir pencereye ikinci yüzey bağlanamaz
            if self.yuzey.as_ref().is_some_and(|eski| eski.ptr() == pencere.ptr()) {
                self.sahne.ayarla(&mut oyuncu, en, boy, olcek, tam);
                oyuncu.set_is_playing(!self.duraklatildi);
                self.yuzey_acik = true;
                return Ok(());
            }
            let cizici = <dyn Any>::downcast_mut::<Cizici>(oyuncu.renderer_mut()).ok_or("beklenmeyen çizici")?;
            // SAFETY: yukarıdaki gibi; eski yüzey bu çağrıda bırakılır, eski pencere ondan sonra
            unsafe { cizici.recreate_surface_unsafe(hedef(&pencere)?, (en, boy)) }.map_err(|h| h.to_string())?;
            self.sahne.ayarla(&mut oyuncu, en, boy, olcek, tam);
            oyuncu.set_is_playing(!self.duraklatildi);
            drop(oyuncu);
            self.yuzey = Some(pencere);
            self.yuzey_acik = true;
            return Ok(());
        }

        let cizici = self.cizici_kur(&pencere, (en, boy))?;
        self.yuzey = Some(pencere);
        self.yuzey_acik = true;
        let bilgi = cizici.debug_info().to_string();
        log::info!("Cizici: {bilgi}");
        self.kopru.durum("cizici", &bilgi);

        let adres = Url::parse(&self.ayar.adres).map_err(|h| h.to_string())?;
        let ag = ExternalNavigatorBackend::new(
            adres.clone(),
            None,
            Some(self.ayar.cerez.clone()),
            Sirala(self.gonder.clone()),
            None,
            false,
            Default::default(),
            SocketMode::Deny,
            Rc::new(PlayingContent::DirectFile(ContentDescriptor::new_remote(adres.clone()))),
            Baglantilar(self.gonder.clone()),
        );
        let kalite: StageQuality = self.ayar.kalite.parse().unwrap_or(StageQuality::High);
        let oyuncu = PlayerBuilder::new()
            .with_renderer(cizici)
            .with_audio(Ses::yeni())
            .with_storage(Box::new(DiskStorageBackend::new(self.ayar.kayit_klasoru.clone().into())))
            .with_navigator(ag)
            .with_ui(Arayuz::yeni(self.kopru.clone()))
            .with_external_interface(Box::new(self.kopru.clone()))
            .with_max_execution_duration(BETIK_SINIRI)
            .with_letterbox(Letterbox::Off)
            .with_quality(kalite)
            .with_viewport_dimensions(en, boy, olcek)
            .with_autoplay(true)
            .build();
        {
            let mut o = kilitle(&oyuncu);
            sahne::zemin(&mut o);
            self.sahne.ayarla(&mut o, en, boy, olcek, tam);
            o.set_volume(self.ayar.ses);
            o.fetch_root_movie(adres.to_string(), std::mem::take(&mut self.ayar.parametreler), Box::new(|_| {}));
            o.set_is_playing(!self.duraklatildi);
        }
        self.oyuncu = Some(oyuncu);
        Ok(())
    }

    fn olay(&self, olaylar: impl IntoIterator<Item = PlayerEvent>) {
        if let Some(oyuncu) = &self.oyuncu {
            let mut oyuncu = kilitle(oyuncu);
            for olay in olaylar {
                oyuncu.handle_event(olay);
            }
        }
    }

    fn uygula(&mut self, komut: Komut) -> Result<bool, String> {
        match komut {
            Komut::Yuzey { pencere, en, boy, olcek, tam } => self.yuzey_geldi(pencere, en, boy, olcek, tam)?,
            Komut::YuzeyYok(bitti) => {
                if let Some(oyuncu) = &self.oyuncu {
                    kilitle(oyuncu).set_is_playing(false);
                }
                self.yuzey_acik = false;
                let _ = bitti.send(());
            }
            Komut::Dokunus { tur, x, y } => {
                // Dokunmatikte imleç yoktur: oyun üstüne gelinen düğmeyi bilsin diye önce hareket gönderilir
                let hareket = PlayerEvent::MouseMove { x, y };
                let button = MouseButton::Left;
                match tur {
                    0 => self.olay([hareket, PlayerEvent::MouseDown { x, y, button, index: None }]),
                    1 => self.olay([hareket, PlayerEvent::MouseUp { x, y, button }]),
                    _ => self.olay([hareket]),
                }
            }
            Komut::Tekerlek { x, y, adim } => self.olay([
                PlayerEvent::MouseMove { x, y },
                PlayerEvent::MouseWheel { delta: MouseWheelDelta::Lines(adim) },
            ]),
            Komut::Metin(metin) => self.olay(metin.chars().map(|codepoint| PlayerEvent::TextInput { codepoint })),
            Komut::Sil => self.olay([PlayerEvent::TextControl { code: TextControlCode::Backspace }]),
            Komut::Satir => self.olay([PlayerEvent::TextControl { code: TextControlCode::Enter }]),
            Komut::Duraklat(dur) => {
                self.duraklatildi = dur;
                if let Some(oyuncu) = &self.oyuncu {
                    let mut oyuncu = kilitle(oyuncu);
                    oyuncu.set_is_playing(!dur && self.yuzey_acik);
                    if dur {
                        oyuncu.flush_shared_objects();
                    }
                }
            }
            Komut::Kalite(ad) => {
                if let (Some(oyuncu), Ok(kalite)) = (&self.oyuncu, ad.parse()) {
                    kilitle(oyuncu).set_quality(kalite);
                }
            }
            Komut::Ses(duzey) => {
                self.ayar.ses = duzey;
                if let Some(oyuncu) = &self.oyuncu {
                    kilitle(oyuncu).set_volume(duzey);
                }
            }
            Komut::GeriCagri { ad, degerler } => {
                if let Some(oyuncu) = &self.oyuncu {
                    let liste = match serde_json::from_str(&degerler) {
                        Ok(serde_json::Value::Array(l)) => l,
                        _ => Vec::new(),
                    };
                    kilitle(oyuncu).call_internal_interface(&ad, liste.into_iter().map(jsondan));
                }
            }
            Komut::Baglanti(adres) => self.kopru.durum("baglanti", &adres),
            Komut::Gorev(gorev) => {
                gorev.run();
            }
            Komut::Kapat => return Ok(false),
        }
        Ok(true)
    }

    fn don(&mut self, al: Receiver<Komut>) -> Result<(), String> {
        let mut son = Instant::now();
        let mut olcum = Olcum::default();
        loop {
            let calisiyor = !self.duraklatildi && self.yuzey_acik && self.oyuncu.is_some();
            let bekle = match (&self.oyuncu, calisiyor) {
                (Some(oyuncu), true) => kilitle(oyuncu).time_til_next_frame(),
                _ => Duration::from_millis(500),
            };
            let mut siradaki = al.recv_timeout(bekle).ok();
            while let Some(komut) = siradaki {
                if !self.uygula(komut)? {
                    return Ok(());
                }
                siradaki = al.try_recv().ok();
            }
            let simdi = Instant::now();
            let gecen = simdi - son;
            son = simdi;
            if self.duraklatildi || !self.yuzey_acik {
                olcum = Olcum::default();
                continue;
            }
            let Some(oyuncu) = &self.oyuncu else { continue };
            let mut oyuncu = kilitle(oyuncu);
            oyuncu.tick(FloatDuration::from_secs(gecen.as_secs_f64()));
            let islem = simdi.elapsed();
            if oyuncu.needs_render() {
                let cizim = Instant::now();
                oyuncu.render();
                olcum.kare(islem, cizim.elapsed());
            }
            if let Some(ses) = <dyn Any>::downcast_mut::<Ses>(oyuncu.audio_mut()) {
                ses.yokla();
            }
            let hedef = oyuncu.frame_rate();
            drop(oyuncu);
            if let Some(satir) = olcum.bitti(hedef) {
                self.kopru.durum("olcum", &satir);
            }
        }
    }
}

/// İki saniyede bir kare hızı: uygulama yavaş tablette çizim boyunu kendisi düşürebilsin.
struct Olcum {
    bas: Instant,
    kare: u32,
    islem: Duration,
    cizim: Duration,
}

impl Default for Olcum {
    fn default() -> Self {
        Self { bas: Instant::now(), kare: 0, islem: Duration::ZERO, cizim: Duration::ZERO }
    }
}

impl Olcum {
    fn kare(&mut self, islem: Duration, cizim: Duration) {
        self.kare += 1;
        self.islem += islem;
        self.cizim += cizim;
    }

    /// {"hiz": çizilen kare/sn, "hedef": oyunun kendi hızı, "islem"/"cizim": kare başına ms}
    fn bitti(&mut self, hedef: f64) -> Option<String> {
        let gecen = self.bas.elapsed();
        if gecen < OLCUM_ARALIGI {
            return None;
        }
        let kare = self.kare.max(1) as f64;
        let satir = serde_json::json!({
            "hiz": (self.kare as f64 / gecen.as_secs_f64() * 10.0).round() / 10.0,
            "hedef": hedef,
            "islem": (self.islem.as_secs_f64() * 1e4 / kare).round() / 10.0,
            "cizim": (self.cizim.as_secs_f64() * 1e4 / kare).round() / 10.0,
        });
        *self = Self::default();
        Some(satir.to_string())
    }
}

fn gunluk_ac() {
    static BIR_KEZ: Once = Once::new();
    BIR_KEZ.call_once(|| {
        android_logger::init_once(
            android_logger::Config::default()
                .with_max_level(log::LevelFilter::Info)
                .with_tag("SEMotor")
                .with_filter(android_logger::FilterBuilder::new().parse("warn,se_motor=info").build()),
        );
        std::panic::set_hook(Box::new(|bilgi| {
            log::error!("Motor coktu: {bilgi}\n{:?}", backtrace::Backtrace::new());
        }));
    });
}

fn calistir(mut motor: Motor, al: Receiver<Komut>) {
    let kopru = motor.kopru.clone();
    let sonuc = catch_unwind(AssertUnwindSafe(|| {
        // Ağ istekleri (reqwest) bir tokio çalışma ortamı ister; oyunun kendisi bu iş parçacığında kalır
        let ortam = tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .enable_all()
            .build()
            .map_err(|h| h.to_string())?;
        let _icinde = ortam.enter();
        let sonuc = motor.don(al);
        if let Some(oyuncu) = motor.oyuncu.take() {
            kilitle(&oyuncu).flush_shared_objects();
            let iz = Arc::downgrade(&oyuncu);
            drop(oyuncu);
            kopru::bekleyenleri_birak();
            if iz.strong_count() > 0 {
                log::error!("Motor bellekte kaldi: {}", iz.strong_count()); // mobil/sinama.sh bunu arar
            }
        }
        sonuc
    }));
    match sonuc {
        Ok(Ok(())) => {}
        Ok(Err(hata)) => kopru.durum("hata", &hata),
        Err(cokme) => {
            let ileti = cokme
                .downcast_ref::<String>()
                .cloned()
                .or_else(|| cokme.downcast_ref::<&str>().map(|s| s.to_string()))
                .unwrap_or_else(|| "bilinmeyen hata".into());
            kopru.durum("hata", &ileti);
            // Çöken oyun da bellekte kalmasın (yüzlerce MB); yarım kalmış nesneyi bırakmak yine çökebilir
            let _ = catch_unwind(AssertUnwindSafe(|| {
                motor.oyuncu = None;
                kopru::bekleyenleri_birak();
            }));
        }
    }
}

// --- Kotlin'in çağırdığı işlevler (Motor.kt). `kol`, `kur`un döndürdüğü ve `birak`a kadar geçerli olan işaretçidir.

fn metin(env: &mut JNIEnv, s: &JString) -> String {
    env.get_string(s).map(Into::into).unwrap_or_default()
}

/// SAFETY: `kol`, `kur`dan gelmiş ve henüz `birak`ılmamış olmalı (Motor.kt bunu sağlar).
unsafe fn gonder(kol: jlong, komut: Komut) {
    if let Some(sira) = unsafe { (kol as *const Sender<Komut>).as_ref() } {
        let _ = sira.send(komut);
    }
}

macro_rules! disa {
    ($(fn $ad:ident($($arg:ident: $tur:ty),*) $(-> $don:ty)? |$env:ident| $govde:block)*) => {$(
        #[unsafe(no_mangle)]
        #[allow(unused_mut, unused_variables)]
        pub extern "system" fn $ad<'l>(mut $env: JNIEnv<'l>, _sinif: JClass<'l>, $($arg: $tur),*) $(-> $don)? $govde
    )*};
}

disa! {
    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_kur(
        dinleyici: JObject<'l>, adres: JString<'l>, parametreler: JObjectArray<'l>, cerez: JString<'l>,
        kayit_klasoru: JString<'l>, vulkan: jboolean, kalite: JString<'l>, ses: jfloat
    ) -> jlong |env| {
        gunluk_ac();
        let kur = |env: &mut JNIEnv<'l>| -> jni::errors::Result<jlong> {
            let mut liste = Vec::new();
            for i in 0..env.get_array_length(&parametreler)? {
                let oge: JString = env.get_object_array_element(&parametreler, i)?.into();
                liste.push(metin(env, &oge));
            }
            let parametreler = liste.chunks_exact(2).map(|c| (c[0].clone(), c[1].clone())).collect();
            let kopru = Kopru::yeni(env.get_java_vm()?, env.new_global_ref(&dinleyici)?);
            let ayar = Ayar {
                adres: metin(env, &adres),
                parametreler,
                cerez: metin(env, &cerez),
                kayit_klasoru: metin(env, &kayit_klasoru),
                vulkan: vulkan != 0,
                kalite: metin(env, &kalite),
                ses,
            };
            let (gonder, al) = channel();
            let sira = gonder.clone();
            let is = move || {
                let motor = Motor { ayar, kopru, gonder: sira, oyuncu: None, yuzey: None, yuzey_acik: false, sahne: Sahne::default(),
                    duraklatildi: false };
                calistir(motor, al);
            };
            std::thread::Builder::new()
                .name("oyun-motoru".into())
                // AVM2 derin özyineleme yapar; Android'in 1 MB'lık varsayılan yığını yetmez
                .stack_size(16 * 1024 * 1024)
                .spawn(is)
                .map_err(|_| jni::errors::Error::JniCall(jni::errors::JniError::ThreadDetached))?;
            Ok(Box::into_raw(Box::new(gonder)) as jlong)
        };
        kur(&mut env).unwrap_or_else(|hata| {
            log::error!("Motor kurulamadi: {hata}");
            0
        })
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_birak(kol: jlong) |env| {
        if kol != 0 {
            // SAFETY: Motor.kt kolu bir kez bırakır ve sonra sıfırlar
            let sira = unsafe { Box::from_raw(kol as *mut Sender<Komut>) };
            let _ = sira.send(Komut::Kapat);
        }
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_yuzey(
        kol: jlong, yuzey: JObject<'l>, en: jint, boy: jint, olcek: jdouble, tam: jboolean
    ) |env| {
        // SAFETY: yuzey geçerli bir android.view.Surface
        let pencere = unsafe { NativeWindow::from_surface(env.get_raw(), yuzey.as_raw()) };
        if let Some(pencere) = pencere {
            let komut = Komut::Yuzey { pencere, en: en.max(0) as u32, boy: boy.max(0) as u32, olcek, tam: tam != 0 };
            unsafe { gonder(kol, komut) };
        }
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_yuzeyYok(kol: jlong) |env| {
        // Android bu çağrı dönünce yüzeyi yok eder; motor o ana dek çizmeyi bırakmış olmalı
        let (bitti, bekle) = sync_channel(1);
        unsafe { gonder(kol, Komut::YuzeyYok(bitti)) };
        let _ = bekle.recv_timeout(Duration::from_secs(3));
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_dokunus(
        kol: jlong, tur: jint, x: jdouble, y: jdouble
    ) |env| { unsafe { gonder(kol, Komut::Dokunus { tur, x, y }) } }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_tekerlek(
        kol: jlong, x: jdouble, y: jdouble, adim: jdouble
    ) |env| { unsafe { gonder(kol, Komut::Tekerlek { x, y, adim }) } }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_metin(kol: jlong, yazi: JString<'l>) |env| {
        let yazi = metin(&mut env, &yazi);
        unsafe { gonder(kol, Komut::Metin(yazi)) }
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_denetim(kol: jlong, tur: jint) |env| {
        unsafe { gonder(kol, if tur == 0 { Komut::Sil } else { Komut::Satir }) }
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_duraklat(kol: jlong, dur: jboolean) |env| {
        unsafe { gonder(kol, Komut::Duraklat(dur != 0)) }
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_kalite(kol: jlong, ad: JString<'l>) |env| {
        let ad = metin(&mut env, &ad);
        unsafe { gonder(kol, Komut::Kalite(ad)) }
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_ses(kol: jlong, duzey: jfloat) |env| {
        unsafe { gonder(kol, Komut::Ses(duzey.clamp(0.0, 1.0))) }
    }

    fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_geriCagri(
        kol: jlong, ad: JString<'l>, degerler: JString<'l>
    ) |env| {
        let (ad, degerler) = (metin(&mut env, &ad), metin(&mut env, &degerler));
        unsafe { gonder(kol, Komut::GeriCagri { ad, degerler }) }
    }
}
