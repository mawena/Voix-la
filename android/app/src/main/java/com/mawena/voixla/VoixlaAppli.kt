package com.mawena.voixla

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import com.mawena.voixla.donnees.Reglages
import com.mawena.voixla.reseau.Api
import com.mawena.voixla.suivi.SuiviWorker

/** Point d'entrée : réglages et client API partagés, canaux de notification. */
class VoixlaAppli : Application() {

    lateinit var reglages: Reglages
        private set
    lateinit var api: Api
        private set

    override fun onCreate() {
        super.onCreate()
        instance = this
        reglages = Reglages(this)
        api = Api(reglages)
        val gestion = getSystemService(NotificationManager::class.java)
        gestion.createNotificationChannel(
            NotificationChannel(CANAL_DOUBLAGES, getString(R.string.canal_doublages), NotificationManager.IMPORTANCE_DEFAULT)
                .apply { description = getString(R.string.canal_doublages_desc) },
        )
        gestion.createNotificationChannel(
            NotificationChannel(CANAL_ENVOIS, getString(R.string.canal_envois), NotificationManager.IMPORTANCE_LOW)
                .apply { description = getString(R.string.canal_envois_desc) },
        )
        if (reglages.jeton != null) SuiviWorker.planifier(this)
    }

    companion object {
        const val CANAL_DOUBLAGES = "doublages"
        const val CANAL_ENVOIS = "envois"
        lateinit var instance: VoixlaAppli
            private set
    }
}
