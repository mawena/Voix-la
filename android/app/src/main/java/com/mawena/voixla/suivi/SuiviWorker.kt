package com.mawena.voixla.suivi

import android.Manifest
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.mawena.voixla.MainActivity
import com.mawena.voixla.R
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.reseau.Doublage
import com.mawena.voixla.reseau.ErreurApi
import java.util.concurrent.TimeUnit

/** Relevé périodique (15 min) des doublages : notifie ceux qui viennent de finir ou d'échouer. */
class SuiviWorker(contexte: Context, params: WorkerParameters) : CoroutineWorker(contexte, params) {

    override suspend fun doWork(): Result {
        val appli = applicationContext as VoixlaAppli
        if (appli.reglages.jeton == null) return Result.success()
        return try {
            comparer(applicationContext, appli.api.doublages())
            Result.success()
        } catch (e: ErreurApi) {
            if (e.code == 401) { appli.reglages.deconnecter(); Result.success() } else Result.retry()
        }
    }

    companion object {
        private const val NOM = "suivi-doublages"

        fun planifier(contexte: Context) {
            val req = PeriodicWorkRequestBuilder<SuiviWorker>(15, TimeUnit.MINUTES)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build()
            WorkManager.getInstance(contexte).enqueueUniquePeriodicWork(NOM, ExistingPeriodicWorkPolicy.KEEP, req)
        }

        fun arreter(contexte: Context) = WorkManager.getInstance(contexte).cancelUniqueWork(NOM)

        /** Compare aux états déjà vus ; notifie les passages de « en file / en cours » à « fini / erreur ». */
        fun comparer(contexte: Context, doublages: List<Doublage>) {
            val reglages = (contexte.applicationContext as VoixlaAppli).reglages
            val avant = reglages.etatsConnus
            for (d in doublages) {
                val ancien = avant[d.id] ?: continue
                val etaitActif = ancien == "en_file" || ancien == "en_cours"
                if (etaitActif && (d.etat == "fini" || d.etat == "erreur")) notifier(contexte, d)
            }
            reglages.etatsConnus = doublages.associate { it.id to it.etat }
        }

        private fun notifier(contexte: Context, d: Doublage) {
            if (ContextCompat.checkSelfPermission(contexte, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED &&
                android.os.Build.VERSION.SDK_INT >= 33
            ) return
            val ouvrir = PendingIntent.getActivity(
                contexte, d.id.toInt(),
                Intent(contexte, MainActivity::class.java).setFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
            )
            val fini = d.etat == "fini"
            val notif = NotificationCompat.Builder(contexte, VoixlaAppli.CANAL_DOUBLAGES)
                .setSmallIcon(R.drawable.ic_notif)
                .setContentTitle(contexte.getString(if (fini) R.string.notif_fini else R.string.notif_erreur))
                .setContentText(if (fini) d.titre else "${d.titre} : ${d.message ?: ""}".trimEnd(' ', ':'))
                .setContentIntent(ouvrir)
                .setAutoCancel(true)
                .build()
            try {
                NotificationManagerCompat.from(contexte).notify(5000 + d.id.toInt(), notif)
            } catch (_: SecurityException) {
            }
        }
    }
}
