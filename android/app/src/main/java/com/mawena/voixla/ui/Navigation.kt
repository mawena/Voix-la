package com.mawena.voixla.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.mawena.voixla.MainActivity
import com.mawena.voixla.VoixlaAppli

/** Écrans de l'appli. Sans jeton, on revient toujours à la connexion. */
@Composable
fun Navigation(activite: MainActivity) {
    val appli = activite.application as VoixlaAppli
    val nav = rememberNavController()
    val connecte by appli.reglages.connecte.collectAsState()
    val partage by activite.partage.collectAsState()

    LaunchedEffect(connecte) {
        val cible = if (connecte) "tableau" else "connexion"
        if (nav.currentDestination?.route != cible) {
            nav.navigate(cible) { popUpTo(0) { inclusive = true } }
        }
    }
    LaunchedEffect(partage, connecte) {
        if (partage != null && connecte && nav.currentDestination?.route != "nouveau") nav.navigate("nouveau")
    }

    NavHost(nav, startDestination = if (connecte) "tableau" else "connexion") {
        composable("connexion") { EcranConnexion(activite) }
        composable("tableau") {
            EcranTableau(
                nouveauDoublage = { nav.navigate("nouveau") },
                nouvelleVoix = { nav.navigate("voix") },
                reglages = { nav.navigate("reglages") },
                lire = { id -> nav.navigate("lecteur/$id") },
            )
        }
        composable("nouveau") {
            EcranNouveauDoublage(
                partage = partage,
                partageVu = { activite.partage.value = null },
                retour = { nav.popBackStack() },
                nouvelleVoix = { nav.navigate("voix") },
            )
        }
        composable("voix") { EcranNouvelleVoix(retour = { nav.popBackStack() }) }
        composable("reglages") { EcranReglages(retour = { nav.popBackStack() }) }
        composable("lecteur/{id}", arguments = listOf(navArgument("id") { type = NavType.LongType })) { entree ->
            EcranLecteur(id = entree.arguments?.getLong("id") ?: 0L, retour = { nav.popBackStack() })
        }
    }
}
