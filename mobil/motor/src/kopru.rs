//! Oyunun dışarıyla konuşması: ExternalInterface çağrıları, klavye ve bağlantılar uygulamaya (Kotlin `MotorDinleyici`) gider.

use jni::objects::{GlobalRef, JValue};
use jni::{JNIEnv, JavaVM};
use ruffle_core::backend::navigator::OwnedFuture;
use ruffle_core::backend::ui::{
    DialogResultFuture, FileFilter, FontDefinition, FullscreenError, LanguageIdentifier, MouseCursor,
    MultiDialogResultFuture, NullUiBackend, UiBackend,
};
use ruffle_core::context::UpdateContext;
use ruffle_core::external::{ExternalInterfaceProvider, Value};
use ruffle_core::font::{FontFileData, FontQuery};
use ruffle_frontend_utils::backends::navigator::{FutureSpawner, NavigatorInterface};
use serde_json::Value as Json;
use std::cell::RefCell;
use std::fs::File;
use std::future::poll_fn;
use std::path::Path;
use std::pin::Pin;
use std::rc::{Rc, Weak};
use std::sync::Arc;
use std::sync::mpsc::Sender;
use std::task::Poll;
use url::Url;

use crate::Komut;

const NUNITO: &[u8] = include_bytes!("../../app/src/main/res/font/nunito_orta.ttf");
const NUNITO_KALIN: &[u8] = include_bytes!("../../app/src/main/res/font/nunito_kalin.ttf");

#[derive(Clone)]
pub struct Kopru(Arc<Ic>);

struct Ic {
    vm: JavaVM,
    dinleyici: GlobalRef,
}

impl Kopru {
    pub fn yeni(vm: JavaVM, dinleyici: GlobalRef) -> Self {
        Self(Arc::new(Ic { vm, dinleyici }))
    }

    fn cagir(&self, is: impl FnOnce(&mut JNIEnv, &GlobalRef) -> jni::errors::Result<()>) {
        let sonuc = self.0.vm.attach_current_thread_permanently().and_then(|mut env| {
            let sonuc = is(&mut env, &self.0.dinleyici);
            if env.exception_check().unwrap_or(false) {
                let _ = env.exception_describe();
                let _ = env.exception_clear();
            }
            sonuc
        });
        if let Err(hata) = sonuc {
            log::error!("Uygulamaya haber verilemedi: {hata}");
        }
    }

    fn iki_metin(&self, yontem: &str, a: &str, b: &str) {
        self.cagir(|env, d| {
            let (a, b) = (env.new_string(a)?, env.new_string(b)?);
            let degerler = [JValue::Object(&a), JValue::Object(&b)];
            env.call_method(d, yontem, "(Ljava/lang/String;Ljava/lang/String;)V", &degerler)?;
            env.delete_local_ref(a)?;
            env.delete_local_ref(b)
        });
    }

    /// Oyunun ExternalInterface.call'ı; `degerler` JSON dizisi.
    pub fn oyun_cagrisi(&self, ad: &str, degerler: &str) {
        self.iki_metin("oyunCagrisi", ad, degerler);
    }

    /// Motorun durumu: "cizici", "hata", "olcum".
    pub fn durum(&self, tur: &str, veri: &str) {
        self.iki_metin("motorDurumu", tur, veri);
    }

    pub fn klavye(&self, acik: bool) {
        self.cagir(|env, d| {
            env.call_method(d, "klavye", "(Z)V", &[JValue::Bool(acik.into())])?;
            Ok(())
        });
    }
}

pub fn jsona(deger: &Value) -> Json {
    match deger {
        Value::Undefined | Value::Null => Json::Null,
        Value::Bool(b) => Json::Bool(*b),
        // Tam sayılar "3.0" değil "3" gitsin: kimlikler uygulamada tam sayı okunur
        Value::Number(n) if n.fract() == 0.0 && n.abs() < 9e15 => Json::from(*n as i64),
        Value::Number(n) => Json::from(*n),
        Value::String(s) => Json::String(s.clone()),
        Value::Object(o) => Json::Object(o.iter().map(|(k, v)| (k.clone(), jsona(v))).collect()),
        Value::List(l) => Json::Array(l.iter().map(jsona).collect()),
    }
}

pub fn jsondan(deger: Json) -> Value {
    match deger {
        Json::Null => Value::Null,
        Json::Bool(b) => Value::Bool(b),
        Json::Number(n) => Value::Number(n.as_f64().unwrap_or_default()),
        Json::String(s) => Value::String(s),
        Json::Array(l) => Value::List(l.into_iter().map(jsondan).collect()),
        Json::Object(o) => Value::Object(o.into_iter().map(|(k, v)| (k, jsondan(v))).collect()),
    }
}

impl ExternalInterfaceProvider for Kopru {
    fn call_method(&self, _: &mut UpdateContext<'_>, ad: &str, degerler: &[Value]) -> Value {
        let liste = Json::Array(degerler.iter().map(jsona).collect()).to_string();
        self.oyun_cagrisi(ad, &liste);
        Value::Undefined
    }

    fn on_callback_available(&self, _: &str) {}

    fn get_id(&self) -> Option<String> {
        None
    }
}

/// Oyunun açtığı bağlantılar kendi başına tarayıcı açmaz; uygulamaya bildirilir.
#[derive(Clone)]
pub struct Baglantilar(pub Sender<Komut>);

impl NavigatorInterface for Baglantilar {
    fn navigate_to_website(&self, adres: Url) {
        let _ = self.0.send(Komut::Baglanti(adres.to_string()));
    }

    async fn open_file(&self, _: &Path) -> std::io::Result<File> {
        Err(std::io::ErrorKind::PermissionDenied.into())
    }

    async fn confirm_socket(&self, _: &str, _: u16) -> bool {
        false
    }
}

type Is = Pin<Box<dyn Future<Output = ()>>>;

thread_local! {
    /// Bitmemiş ağ işleri. Her biri oyunun tamamını (ve ekran belleğini) tutar.
    static BEKLEYEN: RefCell<Vec<Weak<RefCell<Option<Is>>>>> = const { RefCell::new(Vec::new()) };
}

/// Kapanışta motorun iş parçacığından çağrılır: bekleyen işler bırakılmazsa kapatılan oyun bellekte kalır (DNT-94).
pub fn bekleyenleri_birak() {
    for is in BEKLEYEN.take().iter().filter_map(Weak::upgrade) {
        let birakilan = is.borrow_mut().take();
        drop(birakilan);
    }
}

/// Ağ işlerini motorun kendi iş parçacığında sıraya koyar.
pub struct Sirala(pub Sender<Komut>);

impl<E: std::error::Error + 'static> FutureSpawner<E> for Sirala {
    fn spawn(&self, gelecek: OwnedFuture<(), E>) {
        let sira = self.0.clone();
        let kutu: Rc<RefCell<Option<Is>>> = Rc::new(RefCell::new(Some(Box::pin(async move {
            if let Err(hata) = gelecek.await {
                log::warn!("Ag istegi: {hata}");
            }
        }))));
        BEKLEYEN.with_borrow_mut(|liste| {
            liste.retain(|w| w.strong_count() > 0);
            liste.push(Rc::downgrade(&kutu));
        });
        let is = poll_fn(move |baglam| match kutu.borrow_mut().as_mut() {
            Some(is) => is.as_mut().poll(baglam),
            None => Poll::Ready(()),
        });
        let (calisacak, gorev) = async_task::spawn_local(is, move |r| {
            // Motor kapanmışsa görev bilerek bırakılmaz (forget): ağ iş parçacığında yok edilirse async_task süreci durdurur.
            // Kalan yalnızca boş kutudur; içindekini `bekleyenleri_birak` boşaltmıştır.
            if let Err(kapali) = sira.send(Komut::Gorev(r)) {
                std::mem::forget(kapali);
            }
        });
        gorev.detach();
        calisacak.schedule();
    }
}

pub struct Arayuz {
    kopru: Kopru,
    pano: String,
    bos: NullUiBackend,
}

impl Arayuz {
    pub fn yeni(kopru: Kopru) -> Self {
        Self { kopru, pano: String::new(), bos: NullUiBackend::new() }
    }
}

impl UiBackend for Arayuz {
    fn mouse_visible(&self) -> bool {
        false
    }
    fn set_mouse_visible(&mut self, _: bool) {}
    fn set_mouse_cursor(&mut self, _: MouseCursor) {}
    fn clipboard_content(&mut self) -> String {
        self.pano.clone()
    }
    fn set_clipboard_content(&mut self, icerik: String) {
        self.pano = icerik;
    }
    fn set_fullscreen(&mut self, _: bool) -> Result<(), FullscreenError> {
        Ok(())
    }
    fn display_root_movie_download_failed_message(&self, _: bool, hata: String) {
        self.kopru.durum("hata", &format!("Oyun dosyası yüklenemedi: {hata}"));
    }
    fn message(&self, ileti: &str) {
        log::info!("Oyun: {ileti}");
    }
    fn open_virtual_keyboard(&self) {
        self.kopru.klavye(true);
    }
    fn close_virtual_keyboard(&self) {
        self.kopru.klavye(false);
    }
    fn language(&self) -> LanguageIdentifier {
        "tr-TR".parse().unwrap_or_else(|_| self.bos.language())
    }
    fn display_unsupported_video(&self, _: Url) {}
    /// SWF'ye gömülmemiş yazı tipleri (Calibri, Times...) Android'de yoktur; verilmezse o yazılar hiç çizilmez.
    fn load_device_font(&self, istenen: &FontQuery, kaydet: &mut dyn FnMut(FontDefinition)) {
        let veri: &'static [u8] = if istenen.is_bold { NUNITO_KALIN } else { NUNITO };
        kaydet(FontDefinition::FontFile {
            name: istenen.name.clone(),
            is_bold: istenen.is_bold,
            is_italic: istenen.is_italic,
            data: FontFileData::new(veri),
            index: 0,
        });
    }
    fn sort_device_fonts(&self, _: &FontQuery, _: &mut dyn FnMut(FontDefinition)) -> Vec<FontQuery> {
        Vec::new()
    }
    fn display_file_open_dialog(&mut self, f: Vec<FileFilter>) -> Option<DialogResultFuture> {
        self.bos.display_file_open_dialog(f)
    }
    fn display_file_open_dialog_multiple(&mut self, f: Vec<FileFilter>) -> Option<MultiDialogResultFuture> {
        self.bos.display_file_open_dialog_multiple(f)
    }
    fn display_file_save_dialog(&mut self, ad: String, baslik: String) -> Option<DialogResultFuture> {
        self.bos.display_file_save_dialog(ad, baslik)
    }
    fn close_file_dialog(&mut self) {}
}
