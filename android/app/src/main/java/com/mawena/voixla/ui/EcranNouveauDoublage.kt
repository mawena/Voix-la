package com.mawena.voixla.ui

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.AudioFile
import androidx.compose.material.icons.filled.VideoLibrary
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.envoi.EnvoiWorker
import com.mawena.voixla.reseau.ErreurApi
import com.mawena.voixla.reseau.Limites
import com.mawena.voixla.reseau.Voix
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.util.Locale

/** Extensions acceptées par le serveur (docs/api.md). */
private val FORMATS = setOf("mp4", "mkv", "webm", "mov", "avi", "mp3", "wav", "flac", "m4a", "ogg", "opus")

/** Fichier choisi, prêt à être envoyé (URI lisible par le travail d'envoi, même appli fermée). */
private data class Choisi(val uri: Uri, val nom: String, val taille: Long?)

/**
 * Garde l'accès au fichier pour le travail d'envoi : permission durable si le fournisseur
 * l'accepte, sinon copie dans le cache (partage entrant, Photo Picker ancien…).
 */
private suspend fun preparer(contexte: Context, uri: Uri, copierToujours: Boolean): Choisi = withContext(Dispatchers.IO) {
    val nom = EnvoiWorker.nomDe(contexte, uri)
    if (!copierToujours) {
        try {
            contexte.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            return@withContext Choisi(uri, nom, EnvoiWorker.tailleFichier(contexte, uri))
        } catch (_: SecurityException) { /* on copie */ }
    }
    val dossier = File(contexte.cacheDir, "envois").apply { mkdirs() }
    val dest = File(dossier, "${System.currentTimeMillis()}-" + nom.replace(Regex("[\\\\/:*?\"<>|]"), "_"))
    contexte.contentResolver.openInputStream(uri)?.use { e -> dest.outputStream().use { s -> e.copyTo(s, 1 shl 16) } }
        ?: throw java.io.IOException("fichier illisible")
    Choisi(Uri.fromFile(dest), nom, dest.length())
}

private fun verifier(c: Choisi, limites: Limites?): String? {
    val ext = c.nom.substringAfterLast('.', "").lowercase(Locale.ROOT)
    if (ext !in FORMATS) return "Format « .$ext » non accepté. Formats possibles : ${FORMATS.joinToString(", ")}."
    val max = limites?.taille_max_mo
    if (max != null && c.taille != null && c.taille > max * 1024 * 1024) {
        return "Fichier trop lourd (${"%.0f".format(c.taille / 1048576.0)} Mo, au plus ${max.toInt()} Mo)."
    }
    return null
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EcranNouveauDoublage(partage: Uri?, partageVu: () -> Unit, retour: () -> Unit, nouvelleVoix: () -> Unit) {
    val contexte = LocalContext.current
    val appli = contexte.applicationContext as VoixlaAppli
    val portee = rememberCoroutineScope()
    var voix by remember { mutableStateOf<List<Voix>?>(null) }
    var limites by remember { mutableStateOf<Limites?>(null) }
    var choisi by remember { mutableStateOf<Choisi?>(null) }
    var voixChoisie by remember { mutableStateOf<String?>(null) }
    var mode by remember { mutableStateOf("auto") }
    var erreur by remember { mutableStateOf<String?>(null) }
    var prepare by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            val v = appli.api.voix().filter { it.prete }
            voix = v
            if (voixChoisie == null) voixChoisie = v.firstOrNull()?.nom
            limites = appli.api.moi().limites
        } catch (e: ErreurApi) {
            if (e.code == 401) appli.reglages.deconnecter() else erreur = e.message
            if (voix == null) voix = emptyList()
        }
    }

    fun prendre(uri: Uri?, copier: Boolean) {
        if (uri == null) return
        prepare = true; erreur = null
        portee.launch {
            try {
                val c = preparer(contexte, uri, copier)
                choisi = c
                erreur = verifier(c, limites)
            } catch (e: Exception) {
                erreur = "Impossible de lire ce fichier : ${e.message}"
            } finally { prepare = false }
        }
    }

    // Vidéo ou son reçu par « Partager » depuis une autre appli.
    LaunchedEffect(partage) {
        if (partage != null) { prendre(partage, copier = true); partageVu() }
    }

    val galerie = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { prendre(it, copier = false) }
    val documents = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { prendre(it, copier = false) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Nouveau doublage") },
                navigationIcon = { IconButton(onClick = retour) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Retour") } },
            )
        },
    ) { marges ->
        Column(
            Modifier.padding(marges).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            erreur?.let { BandeauErreur(it) }

            Text("1. Le fichier", style = MaterialTheme.typography.titleMedium)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = {
                    galerie.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.VideoOnly))
                }) { Icon(Icons.Filled.VideoLibrary, null); Text("  Vidéo") }
                OutlinedButton(onClick = { documents.launch(arrayOf("video/*", "audio/*")) }) {
                    Icon(Icons.Filled.AudioFile, null); Text("  Fichier ou son")
                }
            }
            if (prepare) Row(verticalAlignment = Alignment.CenterVertically) {
                CircularProgressIndicator(Modifier.padding(end = 12.dp)); Text("Préparation du fichier…")
            }
            choisi?.let { c ->
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp)) {
                        Text(c.nom, style = MaterialTheme.typography.bodyLarge)
                        c.taille?.let { Text("%.1f Mo".format(it / 1048576.0), style = MaterialTheme.typography.bodySmall) }
                    }
                }
            }
            limites?.let { l ->
                val t = listOfNotNull(l.taille_max_mo?.let { "${it.toInt()} Mo" }, l.duree_max_s?.let { duree(it) })
                if (t.isNotEmpty()) Text("Au plus " + t.joinToString(" et ") + ".", style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }

            Text("2. La voix", style = MaterialTheme.typography.titleMedium)
            when {
                voix == null -> CircularProgressIndicator()
                voix!!.isEmpty() -> {
                    EtatVide("Aucune voix prête", "Créez d'abord une voix en lisant quelques phrases.")
                    TextButton(onClick = nouvelleVoix) { Text("Créer une voix") }
                }
                else -> voix!!.forEach { v ->
                    Ligne(v.nom, voixChoisie == v.nom) { voixChoisie = v.nom }
                }
            }

            Text("3. Le mode", style = MaterialTheme.typography.titleMedium)
            Ligne("Automatique (le serveur repère le chant et la parole)", mode == "auto") { mode = "auto" }
            Ligne("Chant", mode == "chant") { mode = "chant" }
            Ligne("Parole", mode == "parole") { mode = "parole" }

            val c = choisi
            Button(
                onClick = {
                    if (c == null || voixChoisie == null) return@Button
                    EnvoiWorker.lancer(contexte, c.uri, c.nom, c.taille ?: -1L, voixChoisie!!, mode)
                    retour()
                },
                enabled = c != null && voixChoisie != null && !prepare && erreur == null,
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Envoyer et doubler") }
            Text(
                "L'envoi continue en arrière-plan et reprend tout seul après une coupure de réseau.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun Ligne(texte: String, choisi: Boolean, choisir: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().selectable(selected = choisi, onClick = choisir, role = Role.RadioButton).padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected = choisi, onClick = null)
        Text(texte, Modifier.padding(start = 8.dp))
    }
}
