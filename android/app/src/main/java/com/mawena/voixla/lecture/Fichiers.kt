package com.mawena.voixla.lecture

import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Environment
import androidx.core.content.FileProvider
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.reseau.Doublage
import java.io.File

/** Téléchargement (DownloadManager, dossier Téléchargements) et partage d'un doublage fini. */
object Fichiers {

    fun nomFichier(d: Doublage): String {
        val base = d.titre.ifBlank { "doublage-${d.id}" }.replace(Regex("[\\\\/:*?\"<>|]"), "_")
        return "$base-voix-la${d.extension ?: ".mp4"}"
    }

    private fun typeMime(d: Doublage) = when ((d.extension ?: ".mp4").lowercase()) {
        ".mp3" -> "audio/mpeg"
        ".wav" -> "audio/wav"
        ".m4a" -> "audio/mp4"
        ".mkv" -> "video/x-matroska"
        ".webm" -> "video/webm"
        else -> if (d.video) "video/mp4" else "audio/mpeg"
    }

    /** Confie le téléchargement au système : il suit la notification et garde le fichier. */
    fun telecharger(contexte: Context, d: Doublage) {
        val appli = contexte.applicationContext as VoixlaAppli
        val url = appli.api.url(d.fichier ?: "/doublages/${d.id}/fichier")
        val req = DownloadManager.Request(Uri.parse(url))
            .addRequestHeader("Authorization", "Bearer ${appli.reglages.jeton}")
            .setTitle(nomFichier(d))
            .setDescription("Voix-là")
            .setMimeType(typeMime(d))
            .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
            .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, nomFichier(d))
        contexte.getSystemService(DownloadManager::class.java).enqueue(req)
    }

    /** Récupère le fichier dans le cache puis ouvre la feuille de partage. */
    suspend fun partager(contexte: Context, d: Doublage, progres: (Float) -> Unit) {
        val appli = contexte.applicationContext as VoixlaAppli
        val dossier = File(contexte.cacheDir, "partage").apply { mkdirs() }
        dossier.listFiles()?.forEach { it.delete() }
        val dest = File(dossier, nomFichier(d))
        appli.api.telecharger(d.fichier ?: "/doublages/${d.id}/fichier", dest, progres)
        val uri = FileProvider.getUriForFile(contexte, "${contexte.packageName}.fichiers", dest)
        val envoi = Intent(Intent.ACTION_SEND)
            .setType(typeMime(d))
            .putExtra(Intent.EXTRA_STREAM, uri)
            .putExtra(Intent.EXTRA_TITLE, d.titre)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        contexte.startActivity(Intent.createChooser(envoi, "Partager le doublage").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }
}
