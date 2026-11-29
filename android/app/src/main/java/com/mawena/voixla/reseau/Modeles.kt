package com.mawena.voixla.reseau

import kotlinx.serialization.Serializable

// Objets renvoyés par l'API de Voix-là (voir docs/api.md). Champs facultatifs : le serveur peut
// en ajouter, l'appli ignore ce qu'elle ne connaît pas.

@Serializable
data class Compte(val id: Long = 0, val email: String = "", val nom: String? = null, val admin: Boolean = false)

@Serializable
data class Budget(val restant: Double? = null, val plafond: Double? = null, val depense: Double? = null)

@Serializable
data class Limites(
    val taille_max_mo: Double? = null,
    val duree_max_s: Double? = null,
    val morceau: Long? = null,
    val max_voix: Int? = null,
    val max_attente: Int? = null,
    val max_voix_mo: Double? = null,
)

@Serializable
data class Moi(
    val compte: Compte = Compte(),
    val budget: Budget = Budget(),
    val limites: Limites = Limites(),
    val fournisseurs: List<String> = emptyList(),
)

@Serializable
data class Connexion(val jeton: String, val compte: Compte = Compte())

@Serializable
data class Voix(
    val id: Long,
    val nom: String,
    val etat: String = "",
    val libelle: String? = null,
    val message: String? = null,
    val cree_le: Double? = null,
) {
    val prete get() = etat == "prete"
    val active get() = etat == "en_file" || etat == "en_cours"
}

@Serializable
data class ListeVoix(val voix: List<Voix> = emptyList())

@Serializable
data class Etape(val nom: String, val debut: Double? = null, val fin: Double? = null, val duree_s: Double? = null)

@Serializable
data class Doublage(
    val id: Long,
    val titre: String = "",
    val voix: String? = null,
    val mode: String? = null,
    val etat: String = "",
    val libelle: String? = null,
    val message: String? = null,
    val position: Int? = null,
    val cout_estime_usd: Double? = null,
    val cout_usd: Double? = null,
    val cree_le: Double? = null,
    val debut: Double? = null,
    val fin: Double? = null,
    val duree_s: Double? = null,
    val etapes: List<Etape> = emptyList(),
    val pret: Boolean = false,
    val fichier: String? = null,
    val extension: String? = null,
) {
    val actif get() = etat == "en_file" || etat == "en_cours"
    val video get() = (extension ?: ".mp4").lowercase() in setOf(".mp4", ".mkv", ".webm", ".mov", ".avi")
}

@Serializable
data class ListeDoublages(val doublages: List<Doublage> = emptyList())

@Serializable
data class Chanson(
    val id: String,
    val titre: String = "",
    val emoji: String? = null,
    val tempo: Double? = null,
    val lignes: List<LigneChanson> = emptyList(),
)

@Serializable
data class LigneChanson(val syllabes: List<String> = emptyList())

@Serializable
data class ListeChansons(val chansons: List<Chanson> = emptyList())

@Serializable
data class DebutEnvoi(val jeton: String, val morceau: Long = 8L * 1024 * 1024)

@Serializable
data class EtatEnvoi(val recu: Long = 0, val taille: Long? = null)

@Serializable
data class FinEnvoi(val ok: Boolean = false, val message: String? = null, val doublage: Long? = null, val erreur: String? = null)

@Serializable
data class Reponse(val ok: Boolean = false, val message: String? = null, val erreur: String? = null)
