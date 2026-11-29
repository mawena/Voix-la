package com.mawena.voixla.ui

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.reseau.Chanson
import com.mawena.voixla.reseau.ErreurApi
import kotlinx.coroutines.launch
import java.io.File

/** Phrases à lire, reprises de l'assistant du site (assistant.js). */
private val PHRASES = listOf(
    "Le vent du nord souffle sur les toits gris de la ville.",
    "Pourriez-vous me dire à quelle heure part le prochain train ?",
    "J’ai acheté du pain, des fruits et un bouquet de fleurs jaunes.",
    "Chaque matin, je bois un café bien chaud avant de partir.",
    "Quelle belle surprise ! Je ne m’attendais pas du tout à vous voir ici.",
    "La rivière traverse doucement la vallée, entre les champs de blé.",
    "Il faut absolument que je pense à rappeler ma sœur ce soir.",
    "Six chaussettes sèches attendent sagement sur le séchoir.",
)
private const val MIN_PRISES = 3
private const val NB_PHRASES = 5

/** Enregistreur m4a/AAC mono 44,1 kHz, et lecture de contrôle d'une prise. */
private class Studio(private val contexte: Context) {
    private var enregistreur: MediaRecorder? = null
    private var lecteur: MediaPlayer? = null

    fun demarrer(f: File) {
        arreter()
        f.delete()
        val r = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(contexte) else @Suppress("DEPRECATION") MediaRecorder()
        r.setAudioSource(MediaRecorder.AudioSource.MIC)
        r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
        r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
        r.setAudioChannels(1)
        r.setAudioSamplingRate(44_100)
        r.setAudioEncodingBitRate(128_000)
        r.setOutputFile(f.absolutePath)
        r.prepare()
        r.start()
        enregistreur = r
    }

    /** Arrête l'enregistrement ; renvoie faux si la prise est inutilisable (trop courte). */
    fun arreter(): Boolean {
        val r = enregistreur ?: return false
        enregistreur = null
        return try { r.stop(); true } catch (_: RuntimeException) { false } finally { r.release() }
    }

    fun ecouter(f: File, fin: () -> Unit) {
        lecteur?.release()
        lecteur = MediaPlayer().apply {
            setDataSource(f.absolutePath)
            setOnCompletionListener { fin() }
            prepare(); start()
        }
    }

    fun liberer() { arreter(); lecteur?.release(); lecteur = null }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EcranNouvelleVoix(retour: () -> Unit) {
    val contexte = LocalContext.current
    val appli = contexte.applicationContext as VoixlaAppli
    val portee = rememberCoroutineScope()
    val dossier = remember { File(contexte.cacheDir, "prises").apply { deleteRecursively(); mkdirs() } }
    val studio = remember { Studio(contexte) }
    DisposableEffect(Unit) { onDispose { studio.liberer(); dossier.deleteRecursively() } }

    val phrases = remember { PHRASES.shuffled().take(NB_PHRASES) }
    var nom by remember { mutableStateOf("") }
    var accord by remember { mutableStateOf(false) }
    var micro by remember {
        mutableStateOf(ContextCompat.checkSelfPermission(contexte, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED)
    }
    var enCours by remember { mutableStateOf<String?>(null) } // clé de la prise en cours d'enregistrement
    var ecoute by remember { mutableStateOf<String?>(null) }
    val prises = remember { mutableStateMapOf<String, File>() } // "parole-N" ou "chant-<id>"
    var chansons by remember { mutableStateOf<List<Chanson>>(emptyList()) }
    var erreur by remember { mutableStateOf<String?>(null) }
    var envoi by remember { mutableStateOf(false) }
    var aDemander by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        chansons = try { appli.api.chansons() } catch (_: Exception) { emptyList() }
    }

    fun commencer(cle: String) {
        try {
            val f = File(dossier, "$cle.m4a")
            prises.remove(cle)
            studio.demarrer(f)
            enCours = cle; erreur = null
        } catch (e: Exception) {
            enCours = null; erreur = "Le micro ne répond pas : ${e.message}"
        }
    }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { ok ->
        micro = ok
        if (ok) aDemander?.let { commencer(it) }
        else erreur = "Sans le micro, impossible d'enregistrer votre voix. Autorisez-le dans les réglages d'Android."
        aDemander = null
    }

    fun basculer(cle: String) {
        if (enCours == cle) {
            val ok = studio.arreter()
            enCours = null
            if (ok) prises[cle] = File(dossier, "$cle.m4a") else erreur = "Prise trop courte, recommencez."
        } else if (!micro) {
            aDemander = cle; permission.launch(Manifest.permission.RECORD_AUDIO)
        } else {
            if (enCours != null) basculer(enCours!!)
            commencer(cle)
        }
    }

    val nbParoles = prises.keys.count { it.startsWith("parole-") }
    val pret = nom.isNotBlank() && accord && nbParoles >= MIN_PRISES && enCours == null && !envoi

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Nouvelle voix") },
                navigationIcon = { IconButton(onClick = retour) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Retour") } },
            )
        },
    ) { marges ->
        Column(
            Modifier.padding(marges).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            erreur?.let { BandeauErreur(it) }
            OutlinedTextField(
                value = nom, onValueChange = { nom = it.take(40) }, label = { Text("Nom de la voix") },
                singleLine = true, modifier = Modifier.fillMaxWidth(),
            )
            Text("Lisez à voix haute au moins $MIN_PRISES phrases, dans un endroit calme, téléphone à 20 cm.",
                style = MaterialTheme.typography.bodyMedium)
            phrases.forEachIndexed { i, phrase ->
                val cle = "parole-${i + 1}"
                Prise(phrase, null, cle, enCours, ecoute, prises[cle] != null, { basculer(cle) }) {
                    prises[cle]?.let { f -> ecoute = cle; studio.ecouter(f) { ecoute = null } }
                }
            }

            if (chansons.isNotEmpty()) {
                Text("Comptines (facultatif)", style = MaterialTheme.typography.titleMedium)
                Text("Chantez une comptine pour que votre voix sache aussi chanter.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                chansons.forEach { ch ->
                    val cle = "chant-${ch.id}"
                    val paroles = ch.lignes.joinToString("\n") { it.syllabes.joinToString(" ") }
                    Prise(paroles, listOfNotNull(ch.emoji, ch.titre).joinToString(" "), cle, enCours, ecoute, prises[cle] != null,
                        { basculer(cle) }) {
                        prises[cle]?.let { f -> ecoute = cle; studio.ecouter(f) { ecoute = null } }
                    }
                }
            }

            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = accord, onCheckedChange = { accord = it })
                Text("J’accepte que ma voix soit enregistrée et utilisée pour créer mes doublages. " +
                    "Je peux la supprimer à tout moment depuis le tableau.", style = MaterialTheme.typography.bodySmall)
            }
            Button(
                enabled = pret, modifier = Modifier.fillMaxWidth(),
                onClick = {
                    envoi = true; erreur = null
                    portee.launch {
                        try {
                            val paroles = prises.filterKeys { it.startsWith("parole-") }.toSortedMap().values.toList()
                            val chants = prises.filterKeys { it.startsWith("chant-") }.map { (k, f) -> k.removePrefix("chant-") to f }
                            appli.api.creerVoixAssistant(nom.trim(), paroles, chants)
                            retour()
                        } catch (e: ErreurApi) {
                            if (e.code == 401) appli.reglages.deconnecter() else erreur = e.message
                        } catch (e: Exception) {
                            erreur = "Envoi impossible : ${e.message}"
                        } finally { envoi = false }
                    }
                },
            ) {
                if (envoi) CircularProgressIndicator(Modifier.padding(end = 8.dp), strokeWidth = 2.dp)
                Text(if (envoi) "Envoi…" else "Créer la voix ($nbParoles/$MIN_PRISES prises)")
            }
        }
    }
}

@Composable
private fun Prise(
    texte: String, titre: String?, cle: String, enCours: String?, ecoute: String?, faite: Boolean,
    basculer: () -> Unit, ecouter: () -> Unit,
) {
    val actif = enCours == cle
    Card(
        Modifier.fillMaxWidth(),
        colors = if (actif) CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer) else CardDefaults.cardColors(),
    ) {
        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                titre?.let { Text(it, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold) }
                Text(texte, style = MaterialTheme.typography.bodyLarge)
                if (actif) Text("Enregistrement… touchez ■ pour arrêter", style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary)
            }
            if (faite && !actif) {
                Icon(Icons.Filled.CheckCircle, contentDescription = "Prise enregistrée", tint = Teintes.ok())
                IconButton(onClick = ecouter, enabled = ecoute == null) { Icon(Icons.Filled.PlayArrow, contentDescription = "Réécouter") }
            }
            FilledIconButton(
                onClick = basculer,
                colors = if (actif) IconButtonDefaults.filledIconButtonColors(containerColor = MaterialTheme.colorScheme.error)
                else IconButtonDefaults.filledIconButtonColors(),
            ) {
                Icon(if (actif) Icons.Filled.Stop else Icons.Filled.Mic,
                    contentDescription = if (actif) "Arrêter l'enregistrement" else if (faite) "Recommencer la prise" else "Enregistrer")
            }
        }
    }
}
