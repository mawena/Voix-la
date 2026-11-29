package com.mawena.voixla.donnees

import android.content.Context
import android.content.SharedPreferences
import android.os.Build
import androidx.core.content.edit
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/** Réglages gardés chiffrés sur l'appareil : jeton de session, adresse du serveur, compte. */
class Reglages(contexte: Context) {

    private val prefs: SharedPreferences = ouvrir(contexte)

    private val _connecte = MutableStateFlow(prefs.getString(CLE_JETON, null) != null)
    /** Vrai tant qu'un jeton est gardé ; l'interface s'y abonne pour revenir à la connexion. */
    val connecte: StateFlow<Boolean> = _connecte

    var jeton: String?
        get() = prefs.getString(CLE_JETON, null)
        set(v) {
            prefs.edit { if (v == null) remove(CLE_JETON) else putString(CLE_JETON, v) }
            _connecte.value = v != null
        }

    var serveur: String
        get() = prefs.getString(CLE_SERVEUR, null)?.takeIf { it.isNotBlank() } ?: SERVEUR_DEFAUT
        set(v) = prefs.edit { putString(CLE_SERVEUR, v.trim().trimEnd('/')) }

    var email: String?
        get() = prefs.getString(CLE_EMAIL, null)
        set(v) = prefs.edit { putString(CLE_EMAIL, v) }

    /** États déjà vus des doublages (id -> état), pour notifier une seule fois la fin. */
    var etatsConnus: Map<Long, String>
        get() = prefs.getString(CLE_ETATS, "").orEmpty().split(';').mapNotNull {
            val (id, etat) = it.split('=').takeIf { p -> p.size == 2 } ?: return@mapNotNull null
            id.toLongOrNull()?.let { n -> n to etat }
        }.toMap()
        set(v) = prefs.edit { putString(CLE_ETATS, v.entries.joinToString(";") { "${it.key}=${it.value}" }) }

    /** Jeton d'envoi en cours pour une source (pour reprendre après une coupure). */
    fun jetonEnvoi(source: String): String? = prefs.getString("envoi:$source", null)
    fun garderJetonEnvoi(source: String, jeton: String?) =
        prefs.edit { if (jeton == null) remove("envoi:$source") else putString("envoi:$source", jeton) }

    fun deconnecter() {
        prefs.edit { remove(CLE_JETON); remove(CLE_EMAIL); remove(CLE_ETATS) }
        _connecte.value = false
    }

    companion object {
        const val SERVEUR_DEFAUT = "https://voix-la.mawena.cloud"
        private const val CLE_JETON = "jeton"
        private const val CLE_SERVEUR = "serveur"
        private const val CLE_EMAIL = "email"
        private const val CLE_ETATS = "etats"

        /** Nom de l'appareil envoyé au serveur (liste des sessions). */
        val appareil: String get() = "${Build.MANUFACTURER} ${Build.MODEL}".trim()

        private fun ouvrir(contexte: Context): SharedPreferences = try {
            val cle = MasterKey.Builder(contexte).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build()
            EncryptedSharedPreferences.create(
                contexte, "voixla_reglages", cle,
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
            )
        } catch (e: Exception) {
            // Keystore illisible (restauration d'une sauvegarde…) : on repart de zéro.
            contexte.deleteSharedPreferences("voixla_reglages")
            val cle = MasterKey.Builder(contexte).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build()
            EncryptedSharedPreferences.create(
                contexte, "voixla_reglages", cle,
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
            )
        }
    }
}
