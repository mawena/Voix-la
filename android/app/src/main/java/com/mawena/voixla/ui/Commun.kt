package com.mawena.voixla.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import java.util.Locale

/** Boîte de confirmation avant une action qui ne se défait pas. */
@Composable
fun Confirmer(titre: String, texte: String, action: String, surOui: () -> Unit, surNon: () -> Unit) {
    AlertDialog(
        onDismissRequest = surNon,
        title = { Text(titre) },
        text = { Text(texte) },
        confirmButton = {
            TextButton(onClick = surOui) { Text(action, color = MaterialTheme.colorScheme.error) }
        },
        dismissButton = { TextButton(onClick = surNon) { Text("Annuler") } },
    )
}

/** Bandeau d'erreur lisible. */
@Composable
fun BandeauErreur(texte: String, modifier: Modifier = Modifier) {
    Surface(
        color = MaterialTheme.colorScheme.errorContainer,
        contentColor = MaterialTheme.colorScheme.onErrorContainer,
        shape = MaterialTheme.shapes.small,
        modifier = modifier.fillMaxWidth(),
    ) { Text(texte, Modifier.padding(12.dp), style = MaterialTheme.typography.bodyMedium) }
}

/** État vide : un titre et une phrase. */
@Composable
fun EtatVide(titre: String, texte: String, modifier: Modifier = Modifier) {
    Column(
        modifier.fillMaxWidth().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Text(titre, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
        Text(texte, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
    }
}

/** 312 -> « 5 min 12 s ». */
fun duree(secondes: Double?): String {
    val s = (secondes ?: 0.0).toLong().coerceAtLeast(0)
    val h = s / 3600; val m = (s % 3600) / 60; val r = s % 60
    return when {
        h > 0 -> "$h h ${"%02d".format(m)}"
        m > 0 -> "$m min ${"%02d".format(r)} s"
        else -> "$r s"
    }
}

/** 0.4 -> « 0,40 $ ». */
fun dollars(v: Double?): String = if (v == null) "—" else String.format(Locale.FRANCE, "%.2f $", v)

/** Nom lisible d'une étape du serveur. */
fun nomEtape(nom: String): String = when (nom) {
    "separation" -> "Séparation voix et musique"
    "transcription" -> "Transcription"
    "conversion" -> "Conversion de la voix"
    "mixage" -> "Mixage"
    "assemblage" -> "Assemblage"
    "preparation" -> "Préparation"
    else -> nom.replaceFirstChar { it.uppercase() }.replace('_', ' ')
}

/** Libellé d'un état quand le serveur n'en fournit pas. */
fun libelleEtat(etat: String): String = when (etat) {
    "en_file" -> "En file"
    "en_cours" -> "En cours"
    "fini" -> "Fini"
    "prete" -> "Prête"
    "erreur" -> "Erreur"
    "annule" -> "Annulé"
    else -> etat
}
