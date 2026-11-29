package com.mawena.voixla.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.mawena.voixla.BuildConfig
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.donnees.Reglages
import com.mawena.voixla.suivi.SuiviWorker
import kotlinx.coroutines.launch

/** Réglages : compte, serveur, déconnexion, version. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EcranReglages(retour: () -> Unit) {
    val contexte = LocalContext.current
    val appli = contexte.applicationContext as VoixlaAppli
    val reglages = appli.reglages
    val portee = rememberCoroutineScope()
    var serveur by remember { mutableStateOf(reglages.serveur) }
    var info by remember { mutableStateOf<String?>(null) }
    var confirmer by remember { mutableStateOf(false) }

    fun deconnecter() {
        portee.launch {
            runCatching { appli.api.deconnexion() } // le jeton est oublié même si le serveur ne répond pas
            SuiviWorker.arreter(contexte)
            reglages.deconnecter()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Réglages") },
                navigationIcon = { IconButton(onClick = retour) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Retour") } },
            )
        },
    ) { marges ->
        Column(
            Modifier.padding(marges).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Compte", style = MaterialTheme.typography.titleMedium)
                    Text(reglages.email ?: "Connecté", style = MaterialTheme.typography.bodyLarge)
                    OutlinedButton(onClick = { confirmer = true }) {
                        Icon(Icons.AutoMirrored.Filled.Logout, contentDescription = null)
                        Text("  Se déconnecter")
                    }
                }
            }
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Serveur", style = MaterialTheme.typography.titleMedium)
                    OutlinedTextField(
                        value = serveur, onValueChange = { serveur = it; info = null }, singleLine = true,
                        label = { Text("Adresse") }, modifier = Modifier.fillMaxWidth(),
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = {
                            val s = serveur.trim()
                            if (!s.startsWith("https://") && !s.startsWith("http://")) { info = "L'adresse doit commencer par https://"; return@Button }
                            reglages.serveur = s; serveur = reglages.serveur; info = "Serveur enregistré."
                        }) { Text("Enregistrer") }
                        TextButton(onClick = { reglages.serveur = Reglages.SERVEUR_DEFAUT; serveur = Reglages.SERVEUR_DEFAUT; info = "Serveur par défaut rétabli." }) {
                            Text("Par défaut")
                        }
                    }
                    info?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                }
            }
            Text("Voix-là ${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
    if (confirmer) Confirmer("Se déconnecter ?", "Le jeton de cet appareil sera révoqué.", "Se déconnecter",
        surOui = { confirmer = false; deconnecter() }, surNon = { confirmer = false })
}
