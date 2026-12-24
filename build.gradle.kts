plugins {
    id("com.android.application") version "9.5.3" apply false
    // Also pins the Kotlin Gradle Plugin used by AGP's built-in Kotlin to 2.5.0.
    id("org.jetbrains.kotlin.plugin.compose") version "2.5.0" apply false
}
