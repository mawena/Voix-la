package com.mawena.voixla.ui

import android.content.ComponentName
import androidx.annotation.OptIn
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import androidx.media3.ui.PlayerView
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.lecture.LectureService
import com.mawena.voixla.lecture.Fichiers
import com.mawena.voixla.reseau.Doublage
import com.mawena.voixla.reseau.ErreurApi
import kotlinx.coroutines.launch

/** Lecteur d'un doublage fini : Media3 par le service de lecture (lecture en arrière-plan possible). */
@OptIn(UnstableApi::class)
@kotlin.OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EcranLecteur(id: Long, retour: () -> Unit) {
    val contexte = LocalContext.current
    val appli = contexte.applicationContext as VoixlaAppli
    val portee = rememberCoroutineScope()
    var doublage by remember { mutableStateOf<Doublage?>(null) }
    var erreur by remember { mutableStateOf<String?>(null) }
    var controleur by remember { mutableStateOf<MediaController?>(null) }
    var partage by remember { mutableStateOf<Float?>(null) }

    LaunchedEffect(id) {
        try { doublage = appli.api.doublage(id) } catch (e: ErreurApi) {
            if (e.code == 401) appli.reglages.deconnecter() else erreur = e.message
        } catch (e: Exception) { erreur = "Serveur injoignable : ${e.message}" }
    }

    // Connexion au service de lecture ; libérée en quittant l'écran.
    DisposableEffect(Unit) {
        val jeton = SessionToken(contexte, ComponentName(contexte, LectureService::class.java))
        val futur = MediaController.Builder(contexte, jeton).buildAsync()
        futur.addListener({ controleur = runCatching { futur.get() }.getOrNull() }, ContextCompat.getMainExecutor(contexte))
        onDispose {
            controleur?.let { it.stop(); it.clearMediaItems() }
            MediaController.releaseFuture(futur)
            controleur = null
        }
    }

    // Dès que le doublage et le contrôleur sont prêts, on charge le fichier.
    LaunchedEffect(doublage, controleur) {
        val d = doublage ?: return@LaunchedEffect
        val c = controleur ?: return@LaunchedEffect
        if (!d.pret) { erreur = "Ce doublage n'est pas encore prêt."; return@LaunchedEffect }
        val item = MediaItem.Builder()
            .setMediaId(d.id.toString())
            .setUri(appli.api.url(d.fichier ?: "/doublages/${d.id}/fichier"))
            .setMediaMetadata(MediaMetadata.Builder().setTitle(d.titre).setArtist("Voix-là · ${d.voix ?: ""}").build())
            .build()
        c.setMediaItem(item); c.prepare(); c.play()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(doublage?.titre ?: "Lecture", maxLines = 1) },
                navigationIcon = { IconButton(onClick = retour) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Retour") } },
                actions = {
                    doublage?.takeIf { it.pret }?.let { d ->
                        IconButton(onClick = { Fichiers.telecharger(contexte, d) }) { Icon(Icons.Filled.Download, contentDescription = "Télécharger") }
                        IconButton(enabled = partage == null, onClick = {
                            partage = 0f
                            portee.launch {
                                try { Fichiers.partager(contexte, d) { partage = it } } catch (e: Exception) { erreur = "Partage impossible : ${e.message}" }
                                partage = null
                            }
                        }) { Icon(Icons.Filled.Share, contentDescription = "Partager") }
                    }
                },
            )
        },
    ) { marges ->
        Column(Modifier.padding(marges).fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            erreur?.let { BandeauErreur(it) }
            partage?.let { Text("Préparation du partage… ${(it * 100).toInt()} %", style = MaterialTheme.typography.bodySmall) }
            val c = controleur
            if (c == null || doublage == null) {
                if (erreur == null) Box(Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            } else {
                AndroidView(
                    factory = { ctx -> PlayerView(ctx).apply { player = c; setShowNextButton(false); setShowPreviousButton(false) } },
                    update = { it.player = c },
                    modifier = Modifier.fillMaxWidth().aspectRatio(if (doublage?.video == true) 16f / 9f else 2f).background(Color.Black),
                )
                doublage?.let { d ->
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(d.voix?.let { "Voix : $it" } ?: "", style = MaterialTheme.typography.bodyMedium)
                        d.duree_s?.let { Text("Doublé en ${duree(it)}", style = MaterialTheme.typography.bodyMedium) }
                    }
                }
            }
        }
    }
}
