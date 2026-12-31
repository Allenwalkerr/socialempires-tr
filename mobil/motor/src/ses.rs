//! Ses çıkışı (AAudio). Ses aygıtı açılamazsa ya da kulaklık çıkarılınca kapanırsa oyun sessiz sürer, çökmez.

use ndk::audio::{
    AudioCallbackResult, AudioDirection, AudioError, AudioFormat, AudioPerformanceMode, AudioStream,
    AudioStreamBuilder, AudioStreamState,
};
use ruffle_core::backend::audio::{
    AudioBackend, AudioMixer, DecodeError, RegisterError, SoundHandle, SoundInstanceHandle,
    SoundStreamInfo, SoundTransform, swf,
};
use ruffle_core::impl_audio_mixer_backend;
use std::time::{Duration, Instant};

const HIZ: i32 = 44100;
const YENIDEN_DENEME: Duration = Duration::from_secs(5);

pub struct Ses {
    akis: Option<AudioStream>,
    mixer: AudioMixer,
    caliyor: bool,
    son_deneme: Instant,
}

impl Ses {
    pub fn yeni() -> Self {
        let mut ses = Self {
            akis: None,
            mixer: AudioMixer::new(2, HIZ as u32),
            caliyor: false,
            son_deneme: Instant::now(),
        };
        ses.ac();
        ses
    }

    fn ac(&mut self) {
        self.son_deneme = Instant::now();
        self.akis = match self.akis_kur() {
            Ok(akis) => Some(akis),
            Err(hata) => {
                log::warn!("Ses acilamadi: {hata}");
                None
            }
        };
    }

    fn akis_kur(&self) -> Result<AudioStream, AudioError> {
        let karistirici = self.mixer.proxy();
        let akis = AudioStreamBuilder::new()?
            .direction(AudioDirection::Output)
            .format(AudioFormat::PCM_Float)
            .channel_count(2)
            .sample_rate(HIZ)
            // LowLatency değil: oyun müziği için gerekmez, yavaş tablette çıtırtı yapar
            .performance_mode(AudioPerformanceMode::None)
            .data_callback(Box::new(move |_, veri, kare| {
                // SAFETY: AAudio, `kare` × 2 kanal × f32 boyunda yazılabilir bir tampon verir
                let tampon =
                    unsafe { std::slice::from_raw_parts_mut(veri.cast::<f32>(), kare as usize * 2) };
                karistirici.mix(tampon);
                AudioCallbackResult::Continue
            }))
            .open_stream()?;
        if self.caliyor {
            akis.request_start()?;
        }
        Ok(akis)
    }

    /// Kulaklık/Bluetooth değişince Android akışı koparır; yeniden açılır.
    pub fn yokla(&mut self) {
        let koptu = self
            .akis
            .as_ref()
            .is_none_or(|a| a.state() == AudioStreamState::Disconnected);
        if koptu && self.caliyor && self.son_deneme.elapsed() > YENIDEN_DENEME {
            self.ac();
        }
    }
}

impl AudioBackend for Ses {
    impl_audio_mixer_backend!(mixer);

    fn play(&mut self) {
        // Motor "oynat"ı üst üste söyleyebilir; çalan akış yeniden başlatılmaz (InvalidState)
        if std::mem::replace(&mut self.caliyor, true) {
            return;
        }
        if let Some(Err(hata)) = self.akis.as_ref().map(|a| a.request_start()) {
            log::warn!("Ses baslatilamadi: {hata}");
        }
    }

    fn pause(&mut self) {
        self.caliyor = false;
        if let Some(Err(hata)) = self.akis.as_ref().map(|a| a.request_pause()) {
            log::warn!("Ses duraklatilamadi: {hata}");
        }
    }
}
