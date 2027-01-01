//! se_masaustu <giris.json> <çerez> <en> <boy> <ölçek>: oyunu çizip komutları standart girdiden alır, satır satır:
//!   bekle <ms> | dokun <x> <y> | surukle <x1> <y1> <x2> <y2> | boyut <en> <boy> <ölçek> | tam <0|1>
//!   resim <dosya> | kayit <dosya> <kare sayısı> <kare/sn> | cagir <ad> <json dizi> | son
//! x ve y ekran pikselidir. Oyunun uygulamaya yaptığı her çağrı "CAGRI ad [değerler]" diye yazılır.
//! Giriş: sunucunun /uygulama/gir ya da /uygulama/yeni yanıtı (swf, parametreler).

use std::any::Any;
use std::io::{BufRead, Write};
use std::path::Path;
use std::rc::Rc;
use std::sync::mpsc::{Receiver, Sender, channel};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use ruffle_common::duration::FloatDuration;
use ruffle_core::backend::navigator::{OwnedFuture, SocketMode};
use ruffle_core::config::Letterbox;
use ruffle_core::context::UpdateContext;
use ruffle_core::events::{MouseButton, PlayerEvent};
use ruffle_core::external::{ExternalInterfaceProvider, Value};
use ruffle_core::tag_utils::SwfMovieData;
use ruffle_core::{Player, PlayerBuilder};
use ruffle_frontend_utils::backends::navigator::{ExternalNavigatorBackend, FutureSpawner, NavigatorInterface};
use ruffle_frontend_utils::content::{ContentDescriptor, PlayingContent};
use ruffle_render::quality::StageQuality;
use ruffle_render_wgpu::backend::WgpuRenderBackend;
use ruffle_render_wgpu::target::TextureTarget;
use serde_json::Value as Json;
use url::Url;

mod sahne;

type Cizici = WgpuRenderBackend<TextureTarget>;

#[derive(Clone)]
struct Kopru;

impl ExternalInterfaceProvider for Kopru {
    fn call_method(&self, _: &mut UpdateContext<'_>, ad: &str, degerler: &[Value]) -> Value {
        println!("CAGRI {ad} {degerler:?}");
        Value::Undefined
    }
    fn on_callback_available(&self, _: &str) {}
    fn get_id(&self) -> Option<String> {
        None
    }
}

#[derive(Clone)]
struct Baglantilar;

impl NavigatorInterface for Baglantilar {
    fn navigate_to_website(&self, adres: Url) {
        println!("BAGLANTI {adres}");
    }
    async fn open_file(&self, _: &Path) -> std::io::Result<std::fs::File> {
        Err(std::io::ErrorKind::PermissionDenied.into())
    }
    async fn confirm_socket(&self, _: &str, _: u16) -> bool {
        false
    }
}

struct Sirala(Sender<async_task::Runnable>);

impl<E: std::error::Error + 'static> FutureSpawner<E> for Sirala {
    fn spawn(&self, gelecek: OwnedFuture<(), E>) {
        let sira = self.0.clone();
        let is = async move {
            if let Err(hata) = gelecek.await {
                println!("AG {hata}");
            }
        };
        let (calisacak, gorev) = async_task::spawn_local(is, move |r| {
            if let Err(kapali) = sira.send(r) {
                std::mem::forget(kapali);
            }
        });
        gorev.detach();
        calisacak.schedule();
    }
}

struct Oyun {
    oyuncu: Arc<Mutex<Player>>,
    gorevler: Receiver<async_task::Runnable>,
    son: Instant,
    sahne: sahne::Sahne,
    /// en, boy, ölçek, tam ekran
    olcu: (u32, u32, f64, bool),
}

impl Oyun {
    fn don(&mut self, sure: Duration) {
        let bas = Instant::now();
        loop {
            while let Ok(g) = self.gorevler.try_recv() {
                g.run();
            }
            let simdi = Instant::now();
            let gecen = simdi - self.son;
            self.son = simdi;
            let mut o = self.oyuncu.lock().unwrap();
            o.tick(FloatDuration::from_secs(gecen.as_secs_f64()));
            let bekle = o.time_til_next_frame();
            drop(o);
            if bas.elapsed() >= sure {
                return;
            }
            std::thread::sleep(bekle.min(Duration::from_millis(20)));
        }
    }

    fn boyutlandir(&mut self) {
        let (en, boy, olcek, tam) = self.olcu;
        self.sahne.ayarla(&mut self.oyuncu.lock().unwrap(), en, boy, olcek, tam);
    }

    fn olay(&self, olay: PlayerEvent) {
        self.oyuncu.lock().unwrap().handle_event(olay);
    }

    fn komut(&mut self, satir: &str) -> Result<bool, Box<dyn std::error::Error>> {
        let p: Vec<&str> = satir.split_whitespace().collect();
        let s = |i: usize| -> Result<f64, Box<dyn std::error::Error>> { Ok(p.get(i).ok_or("eksik değer")?.parse()?) };
        let button = MouseButton::Left;
        match p.first().copied().unwrap_or("") {
            "" => {}
            "bekle" => self.don(Duration::from_millis(s(1)? as u64)),
            "dokun" => {
                let (x, y) = (s(1)?, s(2)?);
                self.olay(PlayerEvent::MouseMove { x, y });
                self.don(Duration::from_millis(150));
                self.olay(PlayerEvent::MouseDown { x, y, button, index: None });
                self.don(Duration::from_millis(100));
                self.olay(PlayerEvent::MouseUp { x, y, button });
                self.don(Duration::from_millis(300));
            }
            "surukle" => {
                let (x, y, x2, y2) = (s(1)?, s(2)?, s(3)?, s(4)?);
                self.olay(PlayerEvent::MouseMove { x, y });
                self.olay(PlayerEvent::MouseDown { x, y, button, index: None });
                for i in 1..=8 {
                    let t = i as f64 / 8.0;
                    self.olay(PlayerEvent::MouseMove { x: x + (x2 - x) * t, y: y + (y2 - y) * t });
                    self.don(Duration::from_millis(60));
                }
                self.olay(PlayerEvent::MouseUp { x: x2, y: y2, button });
            }
            "boyut" => {
                self.olcu = (s(1)? as u32, s(2)? as u32, s(3)?, self.olcu.3);
                self.boyutlandir();
            }
            "tam" => {
                self.olcu.3 = s(1)? != 0.0;
                self.boyutlandir();
            }
            "cagir" => {
                let liste: Vec<Json> = serde_json::from_str(p.get(2).unwrap_or(&"[]"))?;
                let liste = liste.into_iter().map(|j| match j {
                    Json::Number(n) => Value::Number(n.as_f64().unwrap_or(0.0)),
                    Json::Bool(b) => Value::Bool(b),
                    Json::String(m) => Value::String(m),
                    _ => Value::Null,
                });
                self.oyuncu.lock().unwrap().call_internal_interface(p[1], liste);
            }
            "resim" => {
                let mut o = self.oyuncu.lock().unwrap();
                o.render();
                let c = <dyn Any>::downcast_mut::<Cizici>(o.renderer_mut()).ok_or("çizici")?;
                c.capture_frame().ok_or("kare yok")?.save(p[1])?;
                println!("RESIM {}", p[1]);
            }
            // Saatten bağımsız, kare kare: her karede oyun 1/hız saniye ilerler. Çıktı ham RGBA'dır (ffmpeg'e boru olur).
            "kayit" => {
                let (adet, hiz) = (s(2)? as u32, s(3)?);
                let mut cikti = std::io::BufWriter::new(std::fs::File::create(p[1])?);
                for _ in 0..adet {
                    while let Ok(g) = self.gorevler.try_recv() {
                        g.run();
                    }
                    let mut o = self.oyuncu.lock().unwrap();
                    o.tick(FloatDuration::from_secs(1.0 / hiz));
                    o.render();
                    let c = <dyn Any>::downcast_mut::<Cizici>(o.renderer_mut()).ok_or("çizici")?;
                    cikti.write_all(c.capture_frame().ok_or("kare yok")?.as_raw())?;
                }
                cikti.flush()?;
                self.son = Instant::now();
            }
            // dok <dosya>: görüntü ağacı
            "dok" => std::fs::write(p[1], self.oyuncu.lock().unwrap().deneme_dok())?,
            // ciz <yol 0/3/5> <ölçek> <png>: tek nesneyi saydam çizer; "CIZ x y" resmin sol üstünün nesnedeki yeri
            "ciz" => {
                let (b, x, y, en, boy) = self.oyuncu.lock().unwrap().deneme_ciz(p[1], s(2)?).ok_or("nesne yok")?;
                image::RgbaImage::from_raw(en, boy, b).ok_or("boy")?.save(p[3])?;
                println!("CIZ {x} {y} {en} {boy}");
            }
            // birlik <yol> <kare> <adım>
            "birlik" => println!("BIRLIK {}", self.oyuncu.lock().unwrap().deneme_birlik(p[1], s(2)? as u16, s(3)? as u16)),
            "gizle" => println!("GIZLE {}", self.oyuncu.lock().unwrap().deneme_gizle(p[1])),
            // adim <n>: oyunu tam n kare (1/30 sn) ilerletir
            "adim" => {
                for _ in 0..s(1)? as u32 {
                    self.oyuncu.lock().unwrap().tick(FloatDuration::from_secs(1.0 / 30.0));
                }
                self.son = Instant::now();
            }
            // betik <dosya>: satır satır komut, arada oyun ilerlemez
            "betik" => {
                for satir in std::fs::read_to_string(p[1])?.lines() {
                    if let Err(h) = self.komut(satir) {
                        println!("HATA {satir}: {h}");
                    }
                }
                self.son = Instant::now();
            }
            // kare <yol> <n>: film parçasını o karede durdurur
            "kare" => println!("KARE {}", self.oyuncu.lock().unwrap().deneme_kare(p[1], s(2)? as u16)),
            "son" => return Ok(false),
            ad => println!("BILINMEYEN {ad}"),
        }
        Ok(true)
    }
}

/// Tek bir çizimi (araclar/sahne_kareleri.py'nin hazırladığı küçük SWF) saydam kareler olarak yazar. Saydamlık, aynı
/// karenin siyah ve beyaz zemindeki farkından bulunur: oyunun çizimi olduğu gibi kalır.
fn kareler(a: &[String]) -> Result<(), Box<dyn std::error::Error>> {
    let (en, boy, adet): (u32, u32, u32) = (a[1].parse()?, a[2].parse()?, a[3].parse()?);
    let film = SwfMovieData::from_data(&std::fs::read(&a[0])?, "file:///cizim.swf".into(), None, None)?;
    let oyuncu = PlayerBuilder::new()
        .with_renderer(Cizici::for_offscreen((en, boy), wgpu::Backends::VULKAN, wgpu::PowerPreference::HighPerformance)?)
        .with_movie(film)
        .with_letterbox(Letterbox::Off)
        .with_quality(StageQuality::Best)
        .with_viewport_dimensions(en, boy, 1.0)
        .build();
    let mut o = oyuncu.lock().unwrap();
    o.preload(&mut ruffle_core::limits::ExecutionLimit::none());
    for kare in 0..adet {
        o.run_frame();
        let mut zeminde = |renk: u8| {
            o.set_background_color(Some(ruffle_core::Color { r: renk, g: renk, b: renk, a: 255 }));
            o.render();
            let cizici = <dyn Any>::downcast_mut::<Cizici>(o.renderer_mut()).expect("çizici");
            cizici.capture_frame().expect("kare alınamadı")
        };
        let (kara, ak) = (zeminde(0), zeminde(255));
        let mut cikti = image::RgbaImage::new(en, boy);
        for (n, p) in cikti.pixels_mut().enumerate() {
            let (k, b) = (&kara.as_raw()[n * 4..n * 4 + 3], &ak.as_raw()[n * 4..n * 4 + 3]);
            let fark = (0..3).map(|i| b[i].saturating_sub(k[i]) as u32).max().unwrap_or(0);
            let alfa = 255 - fark;
            let ac = |x: u8| if alfa == 0 { 0 } else { (x as u32 * 255 / alfa).min(255) as u8 };
            *p = image::Rgba([ac(k[0]), ac(k[1]), ac(k[2]), alfa as u8]);
        }
        cikti.save(format!("{}{kare:03}.png", a[4]))?;
    }
    Ok(())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    // RUST_LOG=error ya da RUST_LOG=avm_trace=info: oyunun içindeki hatalar ve izler
    tracing_subscriber::fmt().with_env_filter(tracing_subscriber::EnvFilter::from_default_env()).init();
    let a: Vec<String> = std::env::args().collect();
    if a.get(1).is_some_and(|k| k == "kareler") {
        return kareler(&a[2..]);
    }
    let giris: Json = serde_json::from_str(&std::fs::read_to_string(&a[1])?)?;
    let (en, boy, olcek): (u32, u32, f64) = (a[3].parse()?, a[4].parse()?, a[5].parse()?);
    let parametreler: Vec<(String, String)> = match &giris["parametreler"] {
        Json::Object(o) => o.iter().map(|(k, v)| (k.clone(), v.as_str().map_or(v.to_string(), Into::into))).collect(),
        Json::Array(l) => l.iter().map(|c| (c[0].as_str().unwrap_or("").into(), c[1].as_str().unwrap_or("").into())).collect(),
        _ => Vec::new(),
    };
    let adres = Url::parse(giris["swf"].as_str().ok_or("swf yok")?)?;
    let ortam = tokio::runtime::Builder::new_multi_thread().worker_threads(2).enable_all().build()?;
    let _icinde = ortam.enter();
    let (gonder, gorevler) = channel();
    let ag = ExternalNavigatorBackend::new(
        adres.clone(), None, Some(a[2].clone()), Sirala(gonder), None, false, Default::default(), SocketMode::Deny,
        Rc::new(PlayingContent::DirectFile(ContentDescriptor::new_remote(adres.clone()))), Baglantilar,
    );
    let cizici = Cizici::for_offscreen((en, boy), wgpu::Backends::VULKAN, wgpu::PowerPreference::HighPerformance)?;
    let oyuncu = PlayerBuilder::new()
        .with_renderer(cizici)
        .with_navigator(ag)
        .with_external_interface(Box::new(Kopru))
        .with_max_execution_duration(Duration::from_secs(60))
        .with_letterbox(Letterbox::Off)
        .with_quality(StageQuality::High)
        .with_viewport_dimensions(en, boy, olcek)
        .with_autoplay(true)
        .build();
    {
        let mut o = oyuncu.lock().unwrap();
        sahne::zemin(&mut o);
        o.fetch_root_movie(adres.to_string(), parametreler, Box::new(|_| {}));
        o.set_is_playing(true);
    }
    let mut oyun = Oyun { oyuncu, gorevler, son: Instant::now(), sahne: Default::default(), olcu: (en, boy, olcek, false) };
    oyun.boyutlandir();
    let (satirlar, al) = channel();
    std::thread::spawn(move || {
        for satir in std::io::stdin().lock().lines().map_while(Result::ok) {
            if satirlar.send(satir).is_err() {
                return;
            }
        }
    });
    loop {
        match al.try_recv() {
            Ok(satir) => {
                match oyun.komut(&satir) {
                    Ok(true) => println!("TAMAM {satir}"),
                    Ok(false) => return Ok(()),
                    Err(hata) => println!("HATA {satir}: {hata}"),
                }
            }
            Err(std::sync::mpsc::TryRecvError::Empty) => oyun.don(Duration::from_millis(50)),
            Err(_) => return Ok(()),
        }
    }
}
