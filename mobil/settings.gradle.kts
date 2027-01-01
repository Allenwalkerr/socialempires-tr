pluginManagement {
    repositories {
        google()
        // Maven Central paylaşılan CI adreslerine sık sık 429 verir (S-95, S-100, S-104); önce Google'ın resmî aynası
        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        // Maven Central paylaşılan CI adreslerine sık sık 429 verir (S-95, S-100, S-104); önce Google'ın resmî aynası
        maven("https://maven-central.storage-download.googleapis.com/maven2/")
        mavenCentral()
    }
}

rootProject.name = "SocialEmpiresMobil"
include(":app")
