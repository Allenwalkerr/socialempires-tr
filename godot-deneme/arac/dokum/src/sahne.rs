//! Oyunun sahnesi: ekran boyu ile oyunun kendi tam ekran dizilişi birlikte yürür. Masaüstü aracı da bu dosyayı kullanır.

use ruffle_core::{Color, Player, ViewportDimensions};

/// Haritanın bittiği yerde görünen zemin: web sayfasındakiyle (templates/js/oyun.js backgroundColor) aynı çim yeşili.
/// Verilmezse yükleyicinin beyazı kalır ve geniş ekranda haritanın köşesi beyaz görünür.
pub fn zemin(oyuncu: &mut Player) {
    oyuncu.set_background_color(Some(Color { r: 0x66, g: 0x9C, b: 0x2C, a: 255 }));
}

#[derive(Default)]
pub struct Sahne {
    olcu: Option<(u32, u32, f64)>,
    tam: bool,
}

impl Sahne {
    /// Yeni boyu verir. Oyun menülerini yalnızca tam ekrana geçerken, o anki sahne boyuna göre bir kez dizer
    /// (StateNormal/setFullScreen): boy her değiştiğinde olağan dizilişe dönülüp yeniden geçilir, yoksa menüler eski boyda
    /// kalır. Boy ile geçiş tek çağrıdadır: ayrı gönderildiklerinde oyun küçük ekrana göre dizilip sonra büyüyordu.
    pub fn ayarla(&mut self, oyuncu: &mut Player, en: u32, boy: u32, olcek: f64, tam: bool) {
        let ayni = self.olcu == Some((en, boy, olcek));
        oyuncu.set_viewport_dimensions(ViewportDimensions { width: en, height: boy, scale_factor: olcek });
        if ayni && tam == self.tam {
            return;
        }
        if self.tam {
            oyuncu.set_fullscreen(false);
        }
        if tam {
            oyuncu.set_fullscreen(true);
        }
        (self.olcu, self.tam) = (Some((en, boy, olcek)), tam);
    }
}
