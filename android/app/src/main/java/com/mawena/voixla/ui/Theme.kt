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
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.mawena.voixla.R

// Couleurs reprises du site (web/voixla_web/statique/style.css).
private val Clair = lightColorScheme(
    primary = Color(0xFF6A3AD0), onPrimary = Color.White,
    primaryContainer = Color(0xFFEFEAFD), onPrimaryContainer = Color(0xFF2E1470),
    secondary = Color(0xFF8F5200), onSecondary = Color.White,
    secondaryContainer = Color(0xFFFBF0DE), onSecondaryContainer = Color(0xFF4A2A00),
    tertiary = Color(0xFF1E7A46), tertiaryContainer = Color(0xFFE5F4EB), onTertiaryContainer = Color(0xFF0C3D21),
    error = Color(0xFFB3261E), errorContainer = Color(0xFFFCECEA), onErrorContainer = Color(0xFF5C120E),
    background = Color(0xFFF5F4FA), onBackground = Color(0xFF17172B),
    surface = Color(0xFFF5F4FA), onSurface = Color(0xFF17172B),
    surfaceVariant = Color(0xFFFAF9FD), onSurfaceVariant = Color(0xFF5A5A72),
    surfaceContainerLowest = Color.White, surfaceContainerLow = Color.White,
    surfaceContainer = Color(0xFFFFFFFF), surfaceContainerHigh = Color(0xFFFAF9FD),
    surfaceContainerHighest = Color(0xFFEFEDF6),
    outline = Color(0xFFCFCCE0), outlineVariant = Color(0xFFE3E1EE),
)

private val Sombre = darkColorScheme(
    primary = Color(0xFFB39CFF), onPrimary = Color(0xFF1F0E57),
    primaryContainer = Color(0xFF221E45), onPrimaryContainer = Color(0xFFDCD2FF),
    secondary = Color(0xFFF2B04C), onSecondary = Color(0xFF3A2400),
    secondaryContainer = Color(0xFF2A2112), onSecondaryContainer = Color(0xFFF8D9A6),
    tertiary = Color(0xFF7DDB9F), tertiaryContainer = Color(0xFF14291F), onTertiaryContainer = Color(0xFFBDEFCD),
    error = Color(0xFFFF8A80), errorContainer = Color(0xFF331A1E), onErrorContainer = Color(0xFFFFD2CD),
    background = Color(0xFF0C0D1A), onBackground = Color(0xFFECEBF6),
    surface = Color(0xFF0C0D1A), onSurface = Color(0xFFECEBF6),
    surfaceVariant = Color(0xFF191A33), onSurfaceVariant = Color(0xFFA3A2BD),
    surfaceContainerLowest = Color(0xFF08091A), surfaceContainerLow = Color(0xFF121329),
    surfaceContainer = Color(0xFF15162B), surfaceContainerHigh = Color(0xFF191A33),
    surfaceContainerHighest = Color(0xFF22233F),
    outline = Color(0xFF3A3B5C), outlineVariant = Color(0xFF2A2B48),
)

@OptIn(ExperimentalTextApi::class)
private fun bricolage(poids: Int) = Font(
    R.font.bricolage, FontWeight(poids),
    variationSettings = FontVariation.Settings(FontVariation.weight(poids)),
)

private val Bricolage = FontFamily(bricolage(400), bricolage(500), bricolage(600), bricolage(700), bricolage(800))

private val Typo = Typography().let { t ->
    Typography(
        displayLarge = t.displayLarge.copy(fontFamily = Bricolage, fontWeight = FontWeight.ExtraBold),
        displayMedium = t.displayMedium.copy(fontFamily = Bricolage, fontWeight = FontWeight.ExtraBold),
        displaySmall = t.displaySmall.copy(fontFamily = Bricolage, fontWeight = FontWeight.Bold),
        headlineLarge = t.headlineLarge.copy(fontFamily = Bricolage, fontWeight = FontWeight.Bold),
        headlineMedium = t.headlineMedium.copy(fontFamily = Bricolage, fontWeight = FontWeight.Bold),
        headlineSmall = t.headlineSmall.copy(fontFamily = Bricolage, fontWeight = FontWeight.Bold),
        titleLarge = t.titleLarge.copy(fontFamily = Bricolage, fontWeight = FontWeight.Bold),
        titleMedium = t.titleMedium.copy(fontFamily = Bricolage, fontWeight = FontWeight.SemiBold),
        titleSmall = t.titleSmall.copy(fontFamily = Bricolage, fontWeight = FontWeight.SemiBold),
        bodyLarge = t.bodyLarge.copy(fontFamily = Bricolage),
        bodyMedium = t.bodyMedium.copy(fontFamily = Bricolage),
        bodySmall = t.bodySmall.copy(fontFamily = Bricolage),
        labelLarge = t.labelLarge.copy(fontFamily = Bricolage, fontWeight = FontWeight.SemiBold),
        labelMedium = t.labelMedium.copy(fontFamily = Bricolage, fontWeight = FontWeight.Medium),
        labelSmall = t.labelSmall.copy(fontFamily = Bricolage, fontWeight = FontWeight.Medium),
    )
}

private val Formes = Shapes(
    extraSmall = RoundedCornerShape(6.dp), small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp), large = RoundedCornerShape(16.dp), extraLarge = RoundedCornerShape(24.dp),
)

/** Couleur « succès » (vert du site) et « origine » (ambre) selon le thème. */
object Teintes {
    @Composable fun ok() = MaterialTheme.colorScheme.tertiary
    @Composable fun origine() = MaterialTheme.colorScheme.secondary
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
