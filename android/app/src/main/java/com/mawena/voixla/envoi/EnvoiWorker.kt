package com.mawena.voixla.envoi

import android.content.Context
import android.content.pm.ServiceInfo
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import androidx.core.app.NotificationCompat
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.ForegroundInfo
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.mawena.voixla.R
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.reseau.ErreurApi
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File
import java.io.InputStream
import java.util.concurrent.TimeUnit

/**
 * Envoi d'un fichier à doubler, par morceaux, en travail expédié (service de premier plan).
 * Reprend là où le serveur s'est arrêté (GET /envois/{jeton}, ou 409 sur PUT) après une coupure ;
 * WorkManager relance le travail quand le réseau revient.
 */
class EnvoiWorker(contexte: Context, params: WorkerParameters) : CoroutineWorker(contexte, params) {

    private val appli = contexte.applicationContext as VoixlaAppli
    private val api = appli.api
    private val reglages = appli.reglages

    override suspend fun getForegroundInfo(): ForegroundInfo = infoPremierPlan(0f)

    private fun infoPremierPlan(part: Float): ForegroundInfo {
        val nom = inputData.getString(CLE_NOM).orEmpty()
        val notif = NotificationCompat.Builder(applicationContext, VoixlaAppli.CANAL_ENVOIS)
            .setSmallIcon(R.drawable.ic_notif)
            .setContentTitle(applicationContext.getString(R.string.envoi_en_cours))
            .setContentText(nom)
            .setOnlyAlertOnce(true)
            .setOngoing(true)
            .setProgress(1000, (part * 1000).toInt(), part <= 0f)
            .build()
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(ID_NOTIF, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(ID_NOTIF, notif)
        }
    }

    override suspend fun doWork(): Result {
        val source = inputData.getString(CLE_URI) ?: return echec("Fichier manquant.")
        val uri = Uri.parse(source)
        val nom = inputData.getString(CLE_NOM) ?: "fichier"
        val taille = inputData.getLong(CLE_TAILLE, -1L).takeIf { it > 0 } ?: tailleDe(uri)
            ?: return echec("Taille du fichier inconnue.")
        try {
            setForeground(infoPremierPlan(0f))
        } catch (_: Exception) {
            // premier plan refusé (Android 12+ en arrière-plan) : on continue quand même
        }
        try {
            // Reprise : jeton déjà obtenu pour cette source ?
            var jeton = reglages.jetonEnvoi(source)
            var position = 0L
            var morceau = 8L * 1024 * 1024
            if (jeton != null) {
                position = try {
                    api.etatEnvoi(jeton).recu
                } catch (e: ErreurApi) {
                    if (e.code == 404 || e.code == 410) { jeton = null; 0L } else throw e
                }
            }
            if (jeton == null) {
                val debut = api.debutEnvoi(buildJsonObject {
                    put("sorte", "doublage"); put("nom_fichier", nom); put("taille", taille)
                    put("voix", inputData.getString(CLE_VOIX).orEmpty())
                    put("mode", inputData.getString(CLE_MODE) ?: "auto")
                })
                jeton = debut.jeton
                morceau = debut.morceau.coerceIn(256L * 1024, 16L * 1024 * 1024)
                reglages.garderJetonEnvoi(source, jeton)
                position = 0L
            }
            setProgress(workDataOf(CLE_PART to position.toFloat() / taille, CLE_JETON to jeton, CLE_NOM to nom))

            val tampon = ByteArray(morceau.toInt())
            while (position < taille) {
                if (isStopped) return Result.failure()
                val lus = ouvrir(uri).use { flux -> sauter(flux, position); lireMorceau(flux, tampon) }
                if (lus <= 0) return echec("Lecture du fichier impossible.")
                position = api.morceau(jeton, position, tampon, lus)
                val part = position.toFloat() / taille
                setProgress(workDataOf(CLE_PART to part, CLE_JETON to jeton, CLE_NOM to nom))
                try { setForeground(infoPremierPlan(part)) } catch (_: Exception) {}
            }
            val fin = api.finEnvoi(jeton)
            reglages.garderJetonEnvoi(source, null)
            nettoyer(uri)
            return if (fin.ok) {
                Result.success(workDataOf(CLE_MESSAGE to (fin.message ?: "Doublage lancé."), CLE_DOUBLAGE to (fin.doublage ?: 0L)))
            } else {
                echec(fin.erreur ?: "Envoi refusé.")
            }
        } catch (e: ErreurApi) {
            // Réseau coupé ou serveur indisponible : on réessaie plus tard, au même endroit.
            if (e.code == 0 || e.code >= 500 || e.code == 429) {
                return if (runAttemptCount < 20) Result.retry() else echec(e.message ?: "Échec de l'envoi.")
            }
            reglages.garderJetonEnvoi(source, null)
            nettoyer(uri)
            return echec(e.message ?: "Envoi refusé.")
        } catch (e: SecurityException) {
            return echec("Accès au fichier perdu : choisissez-le à nouveau.")
        } catch (e: java.io.IOException) {
            return if (runAttemptCount < 20) Result.retry() else echec("Lecture du fichier impossible.")
        }
    }

    private fun echec(message: String) = Result.failure(workDataOf(CLE_MESSAGE to message))

    private fun ouvrir(uri: Uri): InputStream =
        applicationContext.contentResolver.openInputStream(uri) ?: throw java.io.IOException("illisible")

    private fun sauter(flux: InputStream, n: Long) {
        var reste = n
        while (reste > 0) {
            val s = flux.skip(reste)
            if (s <= 0) {
                if (flux.read() < 0) throw java.io.IOException("fin du fichier")
                reste -= 1
            } else reste -= s
        }
    }

    private fun lireMorceau(flux: InputStream, tampon: ByteArray): Int {
        var total = 0
        while (total < tampon.size) {
            val n = flux.read(tampon, total, tampon.size - total)
            if (n < 0) break
            total += n
        }
        return total
    }

    private fun tailleDe(uri: Uri): Long? = tailleFichier(applicationContext, uri)

    /** Copie faite dans le cache pour un partage entrant : supprimée à la fin. */
    private fun nettoyer(uri: Uri) {
        if (uri.scheme == "file") uri.path?.let { File(it).takeIf { f -> f.startsWith(applicationContext.cacheDir) }?.delete() }
    }

    companion object {
        const val TAG = "envoi"
        const val CLE_URI = "uri"
        const val CLE_NOM = "nom"
        const val CLE_TAILLE = "taille"
        const val CLE_VOIX = "voix"
        const val CLE_MODE = "mode"
        const val CLE_PART = "part"
        const val CLE_JETON = "jeton"
        const val CLE_MESSAGE = "message"
        const val CLE_DOUBLAGE = "doublage"
        private const val ID_NOTIF = 4201
        const val NOM_TRAVAIL = "envoi-doublage"

        fun lancer(contexte: Context, uri: Uri, nom: String, taille: Long, voix: String, mode: String) {
            val requete = OneTimeWorkRequestBuilder<EnvoiWorker>()
                .setInputData(workDataOf(CLE_URI to uri.toString(), CLE_NOM to nom, CLE_TAILLE to taille, CLE_VOIX to voix, CLE_MODE to mode))
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 15, TimeUnit.SECONDS)
                .addTag(TAG)
                .build()
            WorkManager.getInstance(contexte).enqueueUniqueWork(NOM_TRAVAIL, ExistingWorkPolicy.APPEND_OR_REPLACE, requete)
        }

        /** Nom affichable d'un fichier choisi. */
        fun nomDe(contexte: Context, uri: Uri): String {
            if (uri.scheme == "file") return File(uri.path ?: "").name
            contexte.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst() && !c.isNull(0)) return c.getString(0)
            }
            return uri.lastPathSegment?.substringAfterLast('/') ?: "fichier"
        }

        fun tailleFichier(contexte: Context, uri: Uri): Long? {
            if (uri.scheme == "file") return File(uri.path ?: "").length().takeIf { it > 0 }
            contexte.contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { c ->
                if (c.moveToFirst() && !c.isNull(0)) return c.getLong(0).takeIf { it > 0 }
            }
            return try {
                contexte.contentResolver.openAssetFileDescriptor(uri, "r")?.use { it.length.takeIf { n -> n > 0 } }
            } catch (_: Exception) {
                null
            }
        }
    }
}
