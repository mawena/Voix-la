package com.mawena.voixla.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

// Charte « Graphite » (~/.claude/regles/charte-graphite.md) : gris neutres, l'accent est l'encre,
// la couleur est réservée aux états (succès, alerte, erreur). Pas de couleur dynamique (Material You).
// En sombre, les lignes rgba(255,255,255,.08/.14) sont aplaties sur le fond #0E0E10.
private val Clair = lightColorScheme(
    primary = Color(0xFF18181B), onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFEFEFF1), onPrimaryContainer = Color(0xFF18181B),
    inversePrimary = Color(0xFFECECEE),
    secondary = Color(0xFF52525B), onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFEFEFF1), onSecondaryContainer = Color(0xFF18181B),
    tertiary = Color(0xFF2F7D4F), onTertiary = Color(0xFFFFFFFF),
    tertiaryContainer = Color(0xFFE6F1EA), onTertiaryContainer = Color(0xFF1B4A2F),
    error = Color(0xFFC0392B), onError = Color(0xFFFFFFFF),
    errorContainer = Color(0xFFF8E7E5), onErrorContainer = Color(0xFF7A2219),
    background = Color(0xFFF7F7F8), onBackground = Color(0xFF18181B),
    surface = Color(0xFFFFFFFF), onSurface = Color(0xFF18181B),
    surfaceVariant = Color(0xFFEFEFF1), onSurfaceVariant = Color(0xFF52525B),
    surfaceTint = Color(0xFF18181B),
    inverseSurface = Color(0xFF18181B), inverseOnSurface = Color(0xFFECECEE),
    surfaceBright = Color(0xFFFFFFFF), surfaceDim = Color(0xFFEFEFF1),
    surfaceContainerLowest = Color(0xFFFFFFFF), surfaceContainerLow = Color(0xFFFFFFFF),
    surfaceContainer = Color(0xFFEFEFF1), surfaceContainerHigh = Color(0xFFEFEFF1),
    surfaceContainerHighest = Color(0xFFE4E4E7),
    outline = Color(0xFFD4D4D8), outlineVariant = Color(0xFFE4E4E7),
    scrim = Color(0xFF000000),
)

private val Sombre = darkColorScheme(
    primary = Color(0xFFECECEE), onPrimary = Color(0xFF111113),
    primaryContainer = Color(0xFF1C1C1F), onPrimaryContainer = Color(0xFFECECEE),
    inversePrimary = Color(0xFF18181B),
    secondary = Color(0xFFA1A1AA), onSecondary = Color(0xFF111113),
    secondaryContainer = Color(0xFF1C1C1F), onSecondaryContainer = Color(0xFFECECEE),
    tertiary = Color(0xFF4CAF7A), onTertiary = Color(0xFF111113),
    tertiaryContainer = Color(0xFF15261C), onTertiaryContainer = Color(0xFFBFE3CD),
    error = Color(0xFFE5685C), onError = Color(0xFF111113),
    errorContainer = Color(0xFF2E1714), onErrorContainer = Color(0xFFF5C9C4),
    background = Color(0xFF0E0E10), onBackground = Color(0xFFECECEE),
    surface = Color(0xFF161618), onSurface = Color(0xFFECECEE),
    surfaceVariant = Color(0xFF1C1C1F), onSurfaceVariant = Color(0xFFA1A1AA),
    surfaceTint = Color(0xFFECECEE),
    inverseSurface = Color(0xFFECECEE), inverseOnSurface = Color(0xFF18181B),
    surfaceBright = Color(0xFF1C1C1F), surfaceDim = Color(0xFF0E0E10),
    surfaceContainerLowest = Color(0xFF0E0E10), surfaceContainerLow = Color(0xFF161618),
    surfaceContainer = Color(0xFF1C1C1F), surfaceContainerHigh = Color(0xFF1C1C1F),
    surfaceContainerHighest = Color(0xFF242427),
    outline = Color(0xFF303032), outlineVariant = Color(0xFF212123),
    scrim = Color(0xFF000000),
)

/** Police : système sans empattements (Roboto sur Android), comme le veut la charte. */
private val Sans = FontFamily.SansSerif

private val Typo = Typography().let { t ->
    Typography(
        displayLarge = t.displayLarge.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        displayMedium = t.displayMedium.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        displaySmall = t.displaySmall.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        headlineLarge = t.headlineLarge.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        headlineMedium = t.headlineMedium.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        headlineSmall = t.headlineSmall.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        titleLarge = t.titleLarge.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        titleMedium = t.titleMedium.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        titleSmall = t.titleSmall.copy(fontFamily = Sans, fontWeight = FontWeight.SemiBold),
        bodyLarge = t.bodyLarge.copy(fontFamily = Sans),
        bodyMedium = t.bodyMedium.copy(fontFamily = Sans),
        bodySmall = t.bodySmall.copy(fontFamily = Sans),
        labelLarge = t.labelLarge.copy(fontFamily = Sans, fontWeight = FontWeight.Medium),
        labelMedium = t.labelMedium.copy(fontFamily = Sans, fontWeight = FontWeight.Medium),
        labelSmall = t.labelSmall.copy(fontFamily = Sans, fontWeight = FontWeight.Medium),
    )
}

/** Rayons de la charte : 8 / 12 / 16 (pilules à part). */
private val Formes = Shapes(
    extraSmall = RoundedCornerShape(8.dp), small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(12.dp), large = RoundedCornerShape(16.dp), extraLarge = RoundedCornerShape(16.dp),
)

/** Couleurs d'état : « succès » et « attente » (alerte de la charte) selon le thème. */
object Teintes {
    @Composable fun ok() = MaterialTheme.colorScheme.tertiary
    @Composable fun origine() = if (isSystemInDarkTheme()) Color(0xFFD9A03F) else Color(0xFFB26B00)
}

@Composable
fun VoixlaTheme(contenu: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) Sombre else Clair,
        typography = Typo,
        shapes = Formes,
        content = contenu,
    )
}
