package com.mawena.voixla.reseau

import com.mawena.voixla.donnees.Reglages
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import java.io.File
import java.io.IOException
import java.util.concurrent.TimeUnit

/** Erreur renvoyée par le serveur (code HTTP et texte lisible), ou réseau (code 0). */
class ErreurApi(val code: Int, message: String, val corps: String? = null) : IOException(message)

/** Client de l'API : chaque requête porte `Authorization: Bearer <jeton>`. */
class Api(private val reglages: Reglages) {

    val json = Json { ignoreUnknownKeys = true; explicitNulls = false; coerceInputValues = true }

    val client: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(120, TimeUnit.SECONDS)
        .writeTimeout(180, TimeUnit.SECONDS)
        .addInterceptor { chaine ->
            val jeton = reglages.jeton
            val req = chaine.request().newBuilder().header("User-Agent", "Voix-la-Android")
            if (jeton != null && chaine.request().header("Authorization") == null) {
                req.header("Authorization", "Bearer $jeton")
            }
            chaine.proceed(req.build())
        }
        .build()

    private val typeJson = "application/json; charset=utf-8".toMediaType()

    /** Adresse complète d'un chemin du serveur (ex. « /doublages/7/fichier »). */
    fun url(chemin: String): String = reglages.serveur.trimEnd('/') + chemin

    private fun construire(chemin: String) = Request.Builder().url(url(chemin))

    /** Lance la requête, lève ErreurApi si le code n'est pas 2xx, renvoie le corps. */
    private suspend fun executer(req: Request, accepter: Set<Int> = emptySet()): Pair<Int, String> =
        withContext(Dispatchers.IO) {
            val rep: Response = try {
                client.newCall(req).execute()
            } catch (e: IOException) {
                throw ErreurApi(0, "Serveur injoignable : vérifiez la connexion.")
            }
            rep.use {
                val corps = it.body?.string().orEmpty()
                if (!it.isSuccessful && it.code !in accepter) {
                    throw ErreurApi(it.code, messageErreur(it.code, corps), corps)
                }
                it.code to corps
            }
        }

    /** Texte d'erreur : celui du serveur s'il y en a un, sinon un texte selon le code. */
    fun messageErreur(code: Int, corps: String): String {
        val texte = try {
            (json.parseToJsonElement(corps) as? JsonObject)?.get("erreur")?.jsonPrimitive?.content
        } catch (_: Exception) {
            null
        }
        return texte ?: when (code) {
            401 -> "Session expirée : reconnectez-vous."
            403 -> "Accès refusé."
            404 -> "Introuvable."
            413 -> "Fichier trop lourd."
            429 -> "Trop de demandes : réessayez dans un instant."
            in 500..599 -> "Le serveur a un souci ($code). Réessayez plus tard."
            else -> "Erreur $code."
        }
    }

    private inline fun <reified T> lire(corps: String): T = json.decodeFromString(corps)

    private fun corpsJson(objet: JsonObject): RequestBody = json.encodeToString(objet).toRequestBody(typeJson)

    // --- Connexion ---

    suspend fun connexion(email: String, motDePasse: String, appareil: String): Connexion {
        val corps = buildJsonObject {
            put("email", email); put("mot_de_passe", motDePasse); put("appareil", appareil)
        }
        // pas encore de jeton : l'intercepteur n'ajoute rien
        val req = construire("/api/v1/connexion").post(corpsJson(corps)).build()
        return lire(executer(req).second)
    }

    suspend fun deconnexion() {
        executer(construire("/api/v1/deconnexion").post(ByteArray(0).toRequestBody(null)).build())
    }

    fun urlAuth(fournisseur: String, appareil: String): String =
        url("/api/v1/auth/$fournisseur").toHttpUrl().newBuilder().addQueryParameter("appareil", appareil).build().toString()

    // --- Compte, voix, doublages ---

    suspend fun moi(): Moi = lire(executer(construire("/api/v1/moi").build()).second)

    suspend fun voix(): List<Voix> = lire<ListeVoix>(executer(construire("/api/v1/voix").build()).second).voix

    suspend fun supprimerVoix(id: Long) {
        executer(construire("/api/v1/voix/$id").delete().build())
    }

    suspend fun doublages(): List<Doublage> =
        lire<ListeDoublages>(executer(construire("/api/v1/doublages").build()).second).doublages

    suspend fun doublage(id: Long): Doublage = lire(executer(construire("/api/v1/doublages/$id").build()).second)

    suspend fun annuler(id: Long) {
        executer(construire("/api/v1/doublages/$id/annuler").post(ByteArray(0).toRequestBody(null)).build())
    }

    suspend fun supprimerDoublage(id: Long) {
        executer(construire("/api/v1/doublages/$id").delete().build())
    }

    suspend fun chansons(): List<Chanson> =
        lire<ListeChansons>(executer(construire("/assistant/chansons.json").build()).second).chansons

    /** Assistant de voix : prises lues (parole), prises chantées (chant) avec leur chanson. */
    suspend fun creerVoixAssistant(nom: String, paroles: List<File>, chants: List<Pair<String, File>>): Reponse {
        val typeSon = "audio/mp4".toMediaType()
        val corps = MultipartBody.Builder().setType(MultipartBody.FORM).addFormDataPart("nom", nom)
        paroles.forEach { corps.addFormDataPart("parole", it.name, it.asRequestBody(typeSon)) }
        chants.forEach { (chanson, f) ->
            corps.addFormDataPart("chant", f.name, f.asRequestBody(typeSon))
            corps.addFormDataPart("chant_chanson", chanson)
        }
        val (_, texte) = executer(construire("/voix/assistant").post(corps.build()).build(), accepter = setOf(400))
        val rep = lire<Reponse>(texte)
        if (!rep.ok) throw ErreurApi(400, rep.erreur ?: "Envoi refusé.")
        return rep
    }

    // --- Envoi par morceaux ---

    suspend fun debutEnvoi(champs: JsonObject): DebutEnvoi =
        lire(executer(construire("/envois").post(corpsJson(champs)).build()).second)

    /** Envoie un morceau à la position donnée ; renvoie la nouvelle position reçue par le serveur
     *  (en cas de 409, la position attendue par le serveur). */
    suspend fun morceau(jeton: String, debut: Long, octets: ByteArray, taille: Int): Long {
        val req = construire("/envois/$jeton")
            .put(octets.toRequestBody("application/octet-stream".toMediaType(), 0, taille))
            .header("X-Debut", debut.toString())
            .build()
        val (_, texte) = executer(req, accepter = setOf(409))
        return lire<EtatEnvoi>(texte).recu
    }

    suspend fun etatEnvoi(jeton: String): EtatEnvoi = lire(executer(construire("/envois/$jeton").build()).second)

    suspend fun finEnvoi(jeton: String): FinEnvoi =
        lire(executer(construire("/envois/$jeton/fin").post(ByteArray(0).toRequestBody(null)).build()).second)

    suspend fun abandonEnvoi(jeton: String) {
        try {
            executer(construire("/envois/$jeton").delete().build())
        } catch (_: ErreurApi) {
        }
    }

    /** Télécharge un fichier du serveur dans `dest` (pour le partage). */
    suspend fun telecharger(chemin: String, dest: File, progres: (Float) -> Unit = {}) = withContext(Dispatchers.IO) {
        val rep = try {
            client.newCall(construire(chemin).build()).execute()
        } catch (e: IOException) {
            throw ErreurApi(0, "Serveur injoignable : vérifiez la connexion.")
        }
        rep.use {
            if (!it.isSuccessful) throw ErreurApi(it.code, messageErreur(it.code, it.body?.string().orEmpty()))
            val corps = it.body ?: throw ErreurApi(0, "Réponse vide.")
            val total = corps.contentLength()
            dest.parentFile?.mkdirs()
            corps.byteStream().use { entree ->
                dest.outputStream().use { sortie ->
                    val tampon = ByteArray(64 * 1024)
                    var lus = 0L
                    while (true) {
                        val n = entree.read(tampon)
                        if (n < 0) break
                        sortie.write(tampon, 0, n)
                        lus += n
                        if (total > 0) progres(lus.toFloat() / total)
                    }
                }
            }
        }
    }
}
