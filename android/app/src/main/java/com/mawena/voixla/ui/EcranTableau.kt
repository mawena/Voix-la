package com.mawena.voixla.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Cancel
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.work.WorkInfo
import androidx.work.WorkManager
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.envoi.EnvoiWorker
import com.mawena.voixla.lecture.Fichiers
import com.mawena.voixla.reseau.Doublage
import com.mawena.voixla.reseau.ErreurApi
import com.mawena.voixla.reseau.Moi
import com.mawena.voixla.reseau.Voix
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Tableau : budget, envois en cours, doublages et voix. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EcranTableau(nouveauDoublage: () -> Unit, nouvelleVoix: () -> Unit, reglages: () -> Unit, lire: (Long) -> Unit) {
    val contexte = LocalContext.current
    val appli = contexte.applicationContext as VoixlaAppli
    val vm: TableauVM = viewModel()
    val moi by vm.moi.collectAsState()
    val voix by vm.voix.collectAsState()
    val doublages by vm.doublages.collectAsState()
    val releve by vm.releve.collectAsState()
    val erreur by vm.erreur.collectAsState()
    val charge by vm.charge.collectAsState()
    val envois by remember { WorkManager.getInstance(contexte).getWorkInfosByTagFlow(EnvoiWorker.TAG) }
        .collectAsState(initial = emptyList())
    val messages = remember { SnackbarHostState() }
    val portee = rememberCoroutineScope()
    var maintenant by remember { mutableLongStateOf(System.currentTimeMillis()) }
    var aConfirmer by remember { mutableStateOf<Triple<String, String, () -> Unit>?>(null) }
    var vus by remember { mutableStateOf(setOf<java.util.UUID>()) }

    // Android 13 et plus : la notification de fin demande une autorisation, demandée une fois.
    val notifs = androidx.activity.compose.rememberLauncherForActivityResult(
        androidx.activity.result.contract.ActivityResultContracts.RequestPermission()) { }
    LaunchedEffect(Unit) {
        if (android.os.Build.VERSION.SDK_INT >= 33 &&
            androidx.core.content.ContextCompat.checkSelfPermission(contexte, android.Manifest.permission.POST_NOTIFICATIONS) !=
            android.content.pm.PackageManager.PERMISSION_GRANTED) notifs.launch(android.Manifest.permission.POST_NOTIFICATIONS)
    }

    // Relevé : toutes les 5 s si un doublage ou une voix avance, sinon toutes les 30 s,
    // seulement quand l'écran est visible.
    val cycle = LocalLifecycleOwner.current
    LaunchedEffect(cycle) {
        cycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                vm.relever()
                delay(if (vm.actif || envois.any { !it.state.isFinished }) 5_000 else 30_000)
            }
        }
    }
    // Horloge d'une seconde pour le temps écoulé des doublages en cours.
    LaunchedEffect(Unit) { while (true) { delay(1_000); maintenant = System.currentTimeMillis() } }
    // Un envoi qui se termine : message, puis relevé pour voir le nouveau doublage.
    LaunchedEffect(envois) {
        envois.filter { it.state.isFinished && it.id !in vus }.forEach { info ->
            vus = vus + info.id
            when (info.state) {
                WorkInfo.State.SUCCEEDED -> {
                    vm.relever()
                    messages.showSnackbar(info.outputData.getString(EnvoiWorker.CLE_MESSAGE) ?: "Doublage lancé.")
                }
                WorkInfo.State.FAILED -> messages.showSnackbar(
                    "Envoi échoué : " + (info.outputData.getString(EnvoiWorker.CLE_MESSAGE) ?: "erreur inconnue."),
                )
                else -> Unit
            }
        }
    }

    aConfirmer?.let { (titre, texte, faire) ->
        Confirmer(titre, texte, "Confirmer", surOui = { aConfirmer = null; faire() }, surNon = { aConfirmer = null })
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Voix-là") },
                actions = {
                    IconButton(onClick = nouvelleVoix) { Icon(Icons.Filled.Mic, contentDescription = "Nouvelle voix") }
                    IconButton(onClick = reglages) { Icon(Icons.Filled.Settings, contentDescription = "Réglages") }
                },
            )
        },
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = nouveauDoublage,
                icon = { Icon(Icons.Filled.Add, contentDescription = null) },
                text = { Text("Nouveau doublage") },
            )
        },
        snackbarHost = { SnackbarHost(messages) },
    ) { marges ->
        PullToRefreshBox(isRefreshing = charge, onRefresh = vm::rafraichir, modifier = Modifier.padding(marges).fillMaxSize()) {
            LazyColumn(
                Modifier.fillMaxSize(),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp, 8.dp, 16.dp, 96.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                erreur?.let { item { BandeauErreur(it) } }
                moi?.let { item { CarteBudget(it) } }

                val enCours = envois.filter { !it.state.isFinished }
                items(enCours, key = { it.id.toString() }) { info ->
                    CarteEnvoi(info) {
                        aConfirmer = Triple("Arrêter l'envoi ?", "Le fichier déjà envoyé sera perdu.") {
                            WorkManager.getInstance(contexte).cancelWorkById(info.id)
                            info.progress.getString(EnvoiWorker.CLE_JETON)?.let { j ->
                                portee.launch { appli.api.abandonEnvoi(j) }
                            }
                        }
                    }
                }

                item { Titre("Doublages") }
                if (doublages.isEmpty() && releve > 0) {
                    item { EtatVide("Aucun doublage", "Touchez « Nouveau doublage » pour doubler une vidéo ou un son avec une de vos voix.") }
                }
                items(doublages, key = { "d" + it.id }) { d ->
                    CarteDoublage(
                        d = d,
                        ecoule = if (d.etat == "en_cours" && releve > 0) (d.duree_s ?: 0.0) + (maintenant - releve) / 1000.0 else d.duree_s,
                        decalage = if (releve > 0) (maintenant - releve) / 1000.0 else 0.0,
                        lire = { lire(d.id) },
                        telecharger = {
                            try { Fichiers.telecharger(contexte, d); portee.launch { messages.showSnackbar("Téléchargement lancé dans Téléchargements.") } }
                            catch (e: Exception) { portee.launch { messages.showSnackbar("Téléchargement impossible : ${e.message}") } }
                        },
                        partager = {
                            portee.launch {
                                messages.showSnackbar("Préparation du partage…", withDismissAction = false, duration = androidx.compose.material3.SnackbarDuration.Short)
                            }
                            portee.launch {
                                try { Fichiers.partager(contexte, d) {} } catch (e: ErreurApi) { messages.showSnackbar("Partage impossible : ${e.message}") }
                            }
                        },
                        annuler = {
                            aConfirmer = Triple("Annuler ce doublage ?", "« ${d.titre} » sera arrêté.") { vm.action { appli.api.annuler(d.id) } }
                        },
                        supprimer = {
                            aConfirmer = Triple("Supprimer ce doublage ?", "« ${d.titre} » et son fichier seront effacés.") {
                                vm.action { appli.api.supprimerDoublage(d.id) }
                            }
                        },
                    )
                }

                item {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Titre("Voix", Modifier.weight(1f))
                        TextButton(onClick = nouvelleVoix) { Text("Nouvelle voix") }
                    }
                }
                if (voix.isEmpty() && releve > 0) {
                    item { EtatVide("Aucune voix", "Enregistrez quelques phrases pour créer votre première voix.") }
                }
                items(voix, key = { "v" + it.id }) { v ->
                    CarteVoix(v) {
                        aConfirmer = Triple("Supprimer la voix « ${v.nom} » ?", "Ses enregistrements seront effacés du serveur.") {
                            vm.action { appli.api.supprimerVoix(v.id) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun Titre(texte: String, modifier: Modifier = Modifier) {
    Text(texte, style = MaterialTheme.typography.titleLarge, modifier = modifier.padding(top = 8.dp))
}

@Composable
private fun CarteBudget(moi: Moi) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("Budget", style = MaterialTheme.typography.titleMedium)
            val b = moi.budget
            Row(verticalAlignment = Alignment.Bottom) {
                Text(dollars(b.restant), style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.width(8.dp))
                Text(
                    if (b.plafond != null) "restants sur ${dollars(b.plafond)}" else "restants (pas de plafond)",
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            if (b.plafond != null && b.plafond > 0 && b.depense != null) {
                LinearProgressIndicator(
                    progress = { (b.depense / b.plafond).toFloat().coerceIn(0f, 1f) },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            b.depense?.let { Text("Dépensé : ${dollars(it)}", style = MaterialTheme.typography.bodySmall) }
            val l = moi.limites
            val lignes = listOfNotNull(
                l.taille_max_mo?.let { "fichier ≤ ${it.toInt()} Mo" },
                l.duree_max_s?.let { "durée ≤ ${duree(it)}" },
                l.max_voix?.let { "$it voix au plus" },
                l.max_attente?.let { "$it doublages en attente au plus" },
            )
            if (lignes.isNotEmpty()) {
                Text("Limites : " + lignes.joinToString(" · "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if (moi.fournisseurs.isNotEmpty()) {
                Text("Calcul : " + moi.fournisseurs.joinToString(", "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun CarteEnvoi(info: WorkInfo, arreter: () -> Unit) {
    val part = info.progress.getFloat(EnvoiWorker.CLE_PART, 0f)
    val nom = info.progress.getString(EnvoiWorker.CLE_NOM) ?: "Fichier"
    Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Envoi de $nom", style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(
                        when (info.state) {
                            WorkInfo.State.RUNNING -> "${(part * 100).toInt()} %"
                            WorkInfo.State.ENQUEUED -> if (info.runAttemptCount > 0) "Reprise dès que le réseau revient…" else "En attente du réseau…"
                            else -> "En attente…"
                        },
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
                IconButton(onClick = arreter) { Icon(Icons.Filled.Cancel, contentDescription = "Arrêter l'envoi") }
            }
            if (info.state == WorkInfo.State.RUNNING) LinearProgressIndicator(progress = { part }, modifier = Modifier.fillMaxWidth())
            else LinearProgressIndicator(Modifier.fillMaxWidth())
        }
    }
}

@Composable
private fun Pastille(etat: String, texte: String) {
    val (fond, encre) = when (etat) {
        "fini", "prete" -> Teintes.ok().copy(alpha = 0.16f) to Teintes.ok()
        "erreur" -> MaterialTheme.colorScheme.errorContainer to MaterialTheme.colorScheme.onErrorContainer
        "en_cours" -> MaterialTheme.colorScheme.primaryContainer to MaterialTheme.colorScheme.onPrimaryContainer
        "en_file" -> Teintes.origine().copy(alpha = 0.16f) to Teintes.origine()
        else -> MaterialTheme.colorScheme.surfaceVariant to MaterialTheme.colorScheme.onSurfaceVariant
    }
    androidx.compose.material3.Surface(color = fond, contentColor = encre, shape = MaterialTheme.shapes.small) {
        Text(texte, Modifier.padding(horizontal = 8.dp, vertical = 3.dp), style = MaterialTheme.typography.labelMedium)
    }
}

private fun nomMode(mode: String?) = when (mode) {
    "chant" -> "chant"; "parole" -> "parole"; null -> null; else -> "automatique"
}

@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
@Composable
private fun CarteDoublage(
    d: Doublage, ecoule: Double?, decalage: Double,
    lire: () -> Unit, telecharger: () -> Unit, partager: () -> Unit, annuler: () -> Unit, supprimer: () -> Unit,
) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(d.titre.ifBlank { "Doublage ${d.id}" }, style = MaterialTheme.typography.titleMedium,
                    maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                Spacer(Modifier.width(8.dp))
                Pastille(d.etat, d.libelle ?: libelleEtat(d.etat))
            }
            val infos = listOfNotNull(
                d.voix?.let { "voix $it" },
                nomMode(d.mode)?.let { "mode $it" },
                if (d.etat == "en_file" && d.position != null) "n° ${d.position} dans la file" else null,
                ecoule?.takeIf { d.etat != "en_file" && it > 0 }?.let { (if (d.etat == "en_cours") "depuis " else "en ") + duree(it) },
            )
            if (infos.isNotEmpty()) Text(infos.joinToString(" · "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (d.etat == "en_cours") LinearProgressIndicator(Modifier.fillMaxWidth())
            if (d.etapes.isNotEmpty()) {
                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    d.etapes.forEach { e ->
                        val enCours = e.fin == null && d.etat == "en_cours"
                        val t = if (enCours) (e.duree_s ?: 0.0) + decalage else e.duree_s
                        Row {
                            Text((if (enCours) "▸ " else "✓ ") + nomEtape(e.nom), style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                            Text(duree(t), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
            val couts = listOfNotNull(
                d.cout_usd?.let { "coût ${dollars(it)}" },
                if (d.cout_usd == null) d.cout_estime_usd?.let { "estimé ${dollars(it)}" } else null,
            )
            if (couts.isNotEmpty()) Text(couts.joinToString(" · ").replaceFirstChar { it.uppercase() }, style = MaterialTheme.typography.bodySmall)
            if (d.etat == "erreur" && !d.message.isNullOrBlank()) {
                Text(d.message, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
            } else if (d.actif && !d.message.isNullOrBlank()) {
                Text(d.message, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                if (d.pret) {
                    FilledTonalButton(onClick = lire) { Icon(Icons.Filled.PlayArrow, null, Modifier.size(18.dp)); Spacer(Modifier.width(4.dp)); Text("Lire") }
                    IconButton(onClick = telecharger) { Icon(Icons.Filled.Download, contentDescription = "Télécharger") }
                    IconButton(onClick = partager) { Icon(Icons.Filled.Share, contentDescription = "Partager") }
                }
                if (d.actif) OutlinedButton(onClick = annuler) { Text("Annuler") }
                else IconButton(onClick = supprimer) { Icon(Icons.Filled.Delete, contentDescription = "Supprimer le doublage") }
            }
        }
    }
}

@Composable
private fun CarteVoix(v: Voix, supprimer: () -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Row(Modifier.padding(start = 16.dp, top = 8.dp, bottom = 8.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(v.nom, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f, fill = false))
                    Spacer(Modifier.width(8.dp))
                    Pastille(v.etat, v.libelle ?: libelleEtat(v.etat))
                }
                if (v.active) LinearProgressIndicator(Modifier.fillMaxWidth().height(3.dp))
                if (!v.message.isNullOrBlank() && !v.prete) {
                    Text(v.message, style = MaterialTheme.typography.bodySmall,
                        color = if (v.etat == "erreur") MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            IconButton(onClick = supprimer) { Icon(Icons.Filled.Delete, contentDescription = "Supprimer la voix ${v.nom}") }
        }
    }
}
