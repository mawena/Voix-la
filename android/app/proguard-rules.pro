# Règles R8 de Voix-là.
# kotlinx.serialization, OkHttp, Media3, WorkManager et security-crypto embarquent leurs propres
# règles ; on garde en plus, par prudence, les sérialiseurs générés de nos modèles.
-keepattributes *Annotation*, InnerClasses, Signature, EnclosingMethod
-keepclassmembers @kotlinx.serialization.Serializable class com.mawena.voixla.** {
    *** Companion;
    kotlinx.serialization.KSerializer serializer(...);
}
-keep,includedescriptorclasses class com.mawena.voixla.**$$serializer { *; }
-keepclassmembers class com.mawena.voixla.** {
    *** Companion;
}

# OkHttp : plateformes TLS facultatives absentes d'Android.
-dontwarn org.bouncycastle.**
-dontwarn org.conscrypt.**
-dontwarn org.openjsse.**
-dontwarn okhttp3.internal.platform.**

# Tink (security-crypto) et Guava (Media3) : annotations de compilation absentes à l'exécution.
-dontwarn com.google.errorprone.annotations.**
-dontwarn javax.annotation.**
-dontwarn com.google.j2objc.annotations.**
-dontwarn org.checkerframework.**
-dontwarn com.google.api.client.http.**
-dontwarn org.joda.time.**

# Le service de lecture est désigné dans le manifeste : R8 le garde déjà, on garde son nom lisible.
-keep class com.mawena.voixla.lecture.LectureService { <init>(); }
