plugins { id("com.android.application") }

// Play needs a higher versionCode for every upload: GitHub's run number does that automatically.
val runNumber = (System.getenv("GITHUB_RUN_NUMBER") ?: "0").toInt()
val keystorePath: String? = System.getenv("UPLOAD_KEYSTORE")

android {
    namespace = "com.reactor.watchface"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.reactor.watchface"
        minSdk = 34
        targetSdk = 35
        versionCode = 100 + runNumber
        versionName = "1.0.$runNumber"
    }

    signingConfigs {
        if (keystorePath != null) {
            create("upload") {
                storeFile = file(keystorePath)
                storePassword = System.getenv("UPLOAD_STORE_PASSWORD")
                keyAlias = System.getenv("UPLOAD_KEY_ALIAS") ?: "upload"
                keyPassword = System.getenv("UPLOAD_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            isShrinkResources = false
            if (keystorePath != null) signingConfig = signingConfigs.getByName("upload")
        }
    }

    lint { checkReleaseBuilds = false }
}
