import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.chaquo.python")
}

// Derlemeden önce hazırlanır: python araclar/mobil_paketi.py (oyun dosyaları) ve bash mobil/derle-motor.sh (motor)
for ((klasor, komut) in mapOf("oyun-verisi" to "python araclar/mobil_paketi.py", "motor" to "bash mobil/derle-motor.sh",
    "godot" to "python araclar/godot_paketi.py <Godot 4.8>")) {
    if (!file("build/$klasor").isDirectory) throw GradleException("Önce çalıştırın: $komut")
}

android {
    namespace = "io.github.lahmacunveayran.socialempires"
    compileSdk = 36

    defaultConfig {
        // Eski uygulamadan (…socialempirestr) ayrı kimlik: yan yana kurulur, eskisinin kayıtlarına dokunmaz
        applicationId = "io.github.lahmacunveayran.socialempires"
        minSdk = 26 // Android 8: motorun sesi AAudio ile çıkar
        targetSdk = 35
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = System.getenv("SE_SURUM") ?: "gelistirme"
        ndk {
            // Motorun derlendiği mimariler (derle-motor.sh); denemede tek mimari yeter
            abiFilters += file("build/motor").list().orEmpty().toList()
        }
    }

    val imzaDosyasi = System.getenv("SE_IMZA_DOSYASI")?.let { file(it) }?.takeIf { it.isFile }
    signingConfigs {
        if (imzaDosyasi != null) {
            create("sahibin") {
                storeFile = imzaDosyasi
                storePassword = System.getenv("SE_IMZA_SIFRESI")
                keyAlias = System.getenv("SE_IMZA_ADI") ?: "socialempires"
                keyPassword = System.getenv("SE_IMZA_SIFRESI")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.getByName(if (imzaDosyasi != null) "sahibin" else "debug")
        }
    }

    sourceSets {
        getByName("main") {
            res.srcDir("build/oyun-res")
            jniLibs.srcDir("build/motor")
            assets.srcDir("build/godot")
        }
    }

    androidResources {
        noCompress += "pck" // Godot paketi sıkıştırılmadan, yerinden okunur
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    testOptions {
        unitTests.isIncludeAndroidResources = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

chaquopy {
    defaultConfig {
        version = "3.11" // 32 bit Android'i destekleyen son sürüm
        pip {
            // Sürümler tek yerde: requirements.txt. brotli Android'de yok, gerekmez
            rootDir.resolve("../requirements.txt").readLines().map { it.trim() }
                .filter { it.isNotEmpty() && !it.startsWith("#") && !it.startsWith("brotli==") }
                .forEach { install(it) }
        }
    }
    sourceSets {
        getByName("main") {
            srcDir("build/oyun-verisi")
        }
    }
}

// EkranTesti'nin Android taklidi. Robolectric onu test sırasında kendisi indirmesin: Gradle indirir, önbelleğinde tutar.
val androidTaklidi: Configuration by configurations.creating { isTransitive = false }
val androidTaklidiKlasoru = tasks.register<Sync>("androidTaklidi") {
    from(androidTaklidi)
    into(layout.buildDirectory.dir("android-taklidi"))
}
tasks.withType<Test>().configureEach {
    dependsOn(androidTaklidiKlasoru)
    systemProperty("robolectric.offline", "true")
    systemProperty("robolectric.dependency.dir", layout.buildDirectory.dir("android-taklidi").get().asFile.path)
}

dependencies {
    androidTaklidi("org.robolectric:android-all-instrumented:14-robolectric-10818077-i7") // EkranTesti'deki sdk = 34
    implementation(platform("androidx.compose:compose-bom:2025.12.00"))
    implementation("androidx.activity:activity-compose:1.12.3")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.10.0")
    implementation("org.godotengine:godot:4.8.0.stable") // köyün çizicisi (MIT); godot/ bununla aynı sürümde paketlenir
    implementation("androidx.fragment:fragment:1.8.9") // GodotActivity'nin üst sınıfı
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20250517")
    // EkranTesti: ekranlar cihaz olmadan, telefon ve tablet boyunda çizilir
    testImplementation("org.robolectric:robolectric:4.16")
    testImplementation(platform("androidx.compose:compose-bom:2025.12.00"))
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}
