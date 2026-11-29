package com.mawena.voixla.ui

import android.net.Uri
import androidx.browser.customtabs.CustomTabsIntent
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.VisibilityOff
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import com.mawena.voixla.MainActivity
import com.mawena.voixla.R
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.donnees.Reglages
import com.mawena.voixla.reseau.ErreurApi
import com.mawena.voixla.suivi.SuiviWorker
import kotlinx.coroutines.launch

/** Connexion par adresse et mot de passe, ou par Google / Portier dans un onglet personnalisé. */
@Composable
fun EcranConnexion(activite: MainActivity) {
    val appli = activite.application as VoixlaAppli
    val portee = rememberCoroutineScope()
    var email by rememberSaveable { mutableStateOf(appli.reglages.email.orEmpty()) }
    var mdp by rememberSaveable { mutableStateOf("") }
    var voirMdp by remember { mutableStateOf(false) }
    var occupe by remember { mutableStateOf(false) }
    var erreur by remember { mutableStateOf<String?>(null) }
    var serveur by rememberSaveable { mutableStateOf(appli.reglages.serveur) }
    var reglerServeur by remember { mutableStateOf(false) }
    val messageRetour by activite.messageConnexion.collectAsState()

    fun seConnecter() {
        if (email.isBlank() || mdp.isEmpty()) { erreur = "Indiquez votre adresse et votre mot de passe."; return }
        occupe = true; erreur = null
        portee.launch {
            try {
                appli.reglages.serveur = serveur
                val rep = appli.api.connexion(email.trim(), mdp, Reglages.appareil)
                appli.reglages.email = rep.compte.email.ifBlank { email.trim() }
                appli.reglages.jeton = rep.jeton
                SuiviWorker.planifier(activite)
            } catch (e: ErreurApi) {
                erreur = when (e.code) {
                    401 -> e.message ?: "Adresse ou mot de passe incorrect."
                    else -> e.message
                }
            } finally {
                occupe = false
            }
        }
    }

    fun fournisseur(nom: String) {
        appli.reglages.serveur = serveur
        activite.messageConnexion.value = null
        CustomTabsIntent.Builder().setShowTitle(true).build()
            .launchUrl(activite, Uri.parse(appli.api.urlAuth(nom, Reglages.appareil)))
    }

    Scaffold { marges ->
        Column(
            Modifier.fillMaxSize().padding(marges).safeDrawingPadding().imePadding()
                .verticalScroll(rememberScrollState()).padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Spacer(Modifier.height(24.dp))
            Image(painterResource(R.drawable.logo), contentDescription = null, modifier = Modifier.size(72.dp))
            Text("Voix-là", style = MaterialTheme.typography.displaySmall)
            Text(
                "Doublez vos vidéos avec votre propre voix.",
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(8.dp))
            Column(Modifier.widthIn(max = 460.dp).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                (erreur ?: messageRetour)?.let { BandeauErreur(it) }
                OutlinedTextField(
                    value = email, onValueChange = { email = it },
                    label = { Text("Adresse e-mail") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Next),
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = mdp, onValueChange = { mdp = it },
                    label = { Text("Mot de passe") }, singleLine = true,
                    visualTransformation = if (voirMdp) VisualTransformation.None else PasswordVisualTransformation(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = { seConnecter() }),
                    trailingIcon = {
                        IconButton(onClick = { voirMdp = !voirMdp }) {
                            Icon(
                                if (voirMdp) Icons.Filled.VisibilityOff else Icons.Filled.Visibility,
                                contentDescription = if (voirMdp) "Masquer le mot de passe" else "Afficher le mot de passe",
                            )
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                )
                Button(onClick = ::seConnecter, enabled = !occupe, modifier = Modifier.fillMaxWidth().height(52.dp)) {
                    if (occupe) CircularProgressIndicator(Modifier.size(22.dp).semantics { contentDescription = "Connexion en cours" }, strokeWidth = 2.dp)
                    else Text("Se connecter")
                }
                Row3(Modifier.fillMaxWidth())
                OutlinedButton(onClick = { fournisseur("google") }, enabled = !occupe, modifier = Modifier.fillMaxWidth().height(52.dp)) {
                    Text("Continuer avec Google")
                }
                OutlinedButton(onClick = { fournisseur("portier") }, enabled = !occupe, modifier = Modifier.fillMaxWidth().height(52.dp)) {
                    Text("Continuer avec Portier")
                }
                TextButton(onClick = { reglerServeur = !reglerServeur }, modifier = Modifier.align(Alignment.CenterHorizontally)) {
                    Text(if (reglerServeur) "Masquer le serveur" else "Serveur : ${Uri.parse(serveur).host ?: serveur}")
                }
                if (reglerServeur) {
                    OutlinedTextField(
                        value = serveur, onValueChange = { serveur = it },
                        label = { Text("Adresse du serveur") }, singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                        supportingText = { Text("Par défaut : ${Reglages.SERVEUR_DEFAUT}") },
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
        }
    }
}

/** Séparateur « ou ». */
@Composable
private fun Row3(modifier: Modifier) {
    androidx.compose.foundation.layout.Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        HorizontalDivider(Modifier.weight(1f))
        Text("  ou  ", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        HorizontalDivider(Modifier.weight(1f))
    }
}
