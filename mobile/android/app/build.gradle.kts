plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "org.satark.shield"
    compileSdk = 34

    defaultConfig {
        applicationId = "org.satark.shield"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "0.2.0"
        // Release builds talk to this address (https only). Override: gradle -PsatarkApi=https://shield.example.org assembleRelease
        buildConfigField("String", "DEFAULT_API", "\"${providers.gradleProperty("satarkApi").orElse("https://shield.example.org").get()}\"")
    }

    // Signing comes from the environment, never from the repository. Without these variables a release build is unsigned.
    signingConfigs {
        create("release") {
            val path = System.getenv("SATARK_KEYSTORE")
            if (path != null) {
                storeFile = file(path)
                storePassword = System.getenv("SATARK_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("SATARK_KEY_ALIAS")
                keyPassword = System.getenv("SATARK_KEY_PASSWORD")
            }
        }
    }
    buildFeatures { buildConfig = true }

    buildTypes {
        release {
            if (System.getenv("SATARK_KEYSTORE") != null) signingConfig = signingConfigs.getByName("release")
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    testOptions { unitTests.isReturnDefaultValues = true }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.core:core-splashscreen:1.0.1")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
