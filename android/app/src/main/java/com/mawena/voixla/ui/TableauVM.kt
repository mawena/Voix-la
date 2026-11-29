package com.mawena.voixla.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.mawena.voixla.VoixlaAppli
import com.mawena.voixla.reseau.Doublage
import com.mawena.voixla.reseau.ErreurApi
import com.mawena.voixla.reseau.Moi
import com.mawena.voixla.reseau.Voix
import com.mawena.voixla.suivi.SuiviWorker
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Données du tableau, gardées pendant qu'on va au lecteur ou aux réglages. */
class TableauVM(application: Application) : AndroidViewModel(application) {
    private val appli = application as VoixlaAppli
    private val verrou = Mutex()

    val moi = MutableStateFlow<Moi?>(null)
    val voix = MutableStateFlow<List<Voix>>(emptyList())
    val doublages = MutableStateFlow<List<Doublage>>(emptyList())
    /** Heure (ms) du dernier relevé réussi : sert à faire avancer les durées entre deux relevés. */
    val releve = MutableStateFlow(0L)
    val erreur = MutableStateFlow<String?>(null)
    private val _charge = MutableStateFlow(false)
    val charge: StateFlow<Boolean> = _charge

    /** Quelque chose bouge côté serveur : on relève toutes les 5 s. */
    val actif get() = doublages.value.any { it.actif } || voix.value.any { it.active }

    /** Relève compte, voix et doublages en parallèle. */
    suspend fun relever() = verrou.withLock {
        try {
            val api = appli.api
            val m = viewModelScope.async { api.moi() }
            val v = viewModelScope.async { api.voix() }
            val d = viewModelScope.async { api.doublages() }
            doublages.value = d.await(); voix.value = v.await(); moi.value = m.await()
            releve.value = System.currentTimeMillis()
            erreur.value = null
            SuiviWorker.comparer(appli, doublages.value)
        } catch (e: ErreurApi) {
            if (e.code == 401) appli.reglages.deconnecter()
            else erreur.value = e.message
        }
    }

    fun rafraichir() {
        viewModelScope.launch {
            _charge.value = true
            try { relever() } finally { _charge.value = false }
        }
    }

    /** Lance une action (annuler, supprimer…) puis relève. */
    fun action(bloc: suspend () -> Unit) {
        viewModelScope.launch {
            try { bloc() } catch (e: ErreurApi) {
                if (e.code == 401) appli.reglages.deconnecter() else erreur.value = e.message
            }
            relever()
        }
    }
}
