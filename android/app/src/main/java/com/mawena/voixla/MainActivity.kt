package com.mawena.voixla

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.core.content.IntentCompat
import androidx.lifecycle.lifecycleScope
import com.mawena.voixla.reseau.ErreurApi
import com.mawena.voixla.suivi.SuiviWorker
import com.mawena.voixla.ui.Navigation
import com.mawena.voixla.ui.VoixlaTheme
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch

/**
 * Activité unique (singleTask). Reçoit :
 * - le retour de connexion Google/Portier : `voixla://connexion?jeton=…` ou `?erreur=…` ;
 * - un partage entrant (ACTION_SEND d'une vidéo ou d'un son) : ouvre « Nouveau doublage ».
 */
class MainActivity : ComponentActivity() {

    /** Fichier partagé en attente d'être doublé. */
    val partage = MutableStateFlow<Uri?>(null)

    /** Message à montrer sur l'écran de connexion (erreur du fournisseur). */
    val messageConnexion = MutableStateFlow<String?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (savedInstanceState == null) traiter(intent)
        setContent { VoixlaTheme { Navigation(this) } }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        traiter(intent)
    }

    private fun traiter(intent: Intent?) {
        intent ?: return
        when (intent.action) {
            Intent.ACTION_VIEW -> intent.data?.takeIf { it.scheme == "voixla" && it.host == "connexion" }?.let { retourConnexion(it) }
            Intent.ACTION_SEND -> {
                val uri = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)
                if (uri != null) partage.value = uri
            }
        }
    }

    private fun retourConnexion(uri: Uri) {
        val appli = application as VoixlaAppli
        val jeton = uri.getQueryParameter("jeton")
        if (jeton.isNullOrBlank()) {
            messageConnexion.value = uri.getQueryParameter("erreur") ?: "Connexion annulée."
            return
        }
        appli.reglages.jeton = jeton
        SuiviWorker.planifier(this)
        lifecycleScope.launch {
            try {
                appli.reglages.email = appli.api.moi().compte.email
            } catch (e: ErreurApi) {
                if (e.code == 401) {
                    appli.reglages.deconnecter()
                    messageConnexion.value = "Le jeton reçu est refusé : réessayez."
                }
            }
        }
    }
}
