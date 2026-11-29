# API de voix-la.mawena.cloud (appli Android)

Base : `https://voix-la.mawena.cloud`. Toutes les réponses sont en JSON (sauf les fichiers).
Erreur : code HTTP 4xx et `{"erreur": "texte lisible en français"}`.

## Authentification

Chaque requête de l'appli porte `Authorization: Bearer <jeton>`. Avec un jeton, le CSRF
(`X-CSRF`, champ `csrf`) n'est pas demandé. Jeton invalide ou révoqué : `401 {"erreur": …}`.

- `POST /api/v1/connexion` — corps `{"email", "mot_de_passe", "appareil"}` →
  `{"jeton": "…", "compte": Compte}`. 401 si identifiants faux, 403 si compte bloqué ou adresse
  non confirmée.
- `GET /api/v1/auth/{google|portier}?appareil=<nom>` — à ouvrir dans un onglet personnalisé
  (Custom Tab). Après la connexion chez le fournisseur, le site redirige vers
  `voixla://connexion?jeton=<jeton>` (ou `voixla://connexion?erreur=<texte>`).
- `POST /api/v1/deconnexion` — révoque le jeton courant → `{"ok": true}`.

## Compte

`GET /api/v1/moi` →

```json
{"compte": {"id": 1, "email": "a@ex.fr", "nom": "Ana", "admin": false},
 "budget": {"restant": 4.2, "plafond": 5.0, "depense": 0.8},
 "limites": {"taille_max_mo": 300, "duree_max_s": 600, "morceau": 8388608,
             "max_voix": 10, "max_attente": 3, "max_voix_mo": 50},
 "fournisseurs": ["google", "portier"]}
```

`plafond` vaut `null` s'il n'y a pas de limite par compte.

## Voix

- `GET /api/v1/voix` → `{"voix": [{"id", "nom", "etat", "libelle", "message", "cree_le"}]}`
  (`etat` : `en_file`, `en_cours`, `prete`, `erreur`).
- `DELETE /api/v1/voix/{id}` → `{"ok": true}`.
- Créer une voix avec l'assistant : `POST /voix/assistant` (multipart) — champs `nom`,
  fichiers `parole` (1 ou plus, prises lues à voix haute), `chant` (facultatif), `chant_chanson`
  (identifiant de la chanson de chaque prise chantée, même ordre). Réponse
  `{"ok": true, "message": …}` ou `{"ok": false, "erreur": …}`.
- Comptines de l'assistant : `GET /assistant/chansons.json` →
  `{"chansons": [{"id", "titre", "emoji", "tempo", "lignes": [{"syllabes": [...], "notes": [[midi, durée], …]}]}]}`.
- Ou envoyer un enregistrement déjà fait par morceaux (`sorte: "voix"`, voir plus bas).

## Doublages

Objet `Doublage` :

```json
{"id": 7, "titre": "clip", "voix": "charles", "mode": "auto", "etat": "en_cours",
 "libelle": "en cours", "message": "separation : …", "position": null,
 "cout_estime_usd": 0.4, "cout_usd": null, "cree_le": 1764400000.0,
 "debut": 1764400100.0, "fin": null, "duree_s": 312.0, "reste_s": 540.0,
 "etapes": [{"nom": "separation", "debut": 1764400110.0, "fin": 1764400190.0, "duree_s": 80.0}],
 "pret": false, "fichier": "/doublages/7/fichier", "extension": ".mp4"}
```

`etat` : `en_file` (avec `position` dans la file), `en_cours`, `fini`, `erreur`, `annule`.
`duree_s` : temps écoulé depuis le début (en cours) ou total (fini).
`reste_s` : temps restant estimé (en file ou en cours, d'après les doublages déjà finis), sinon `null`.
`GET /doublages/{id}/etat` renvoie aussi `reste_s`.

- `GET /api/v1/doublages` → `{"doublages": [Doublage]}` (50 derniers, plus récent d'abord).
- `GET /api/v1/doublages/{id}` → `Doublage`.
- `POST /api/v1/doublages/{id}/annuler` → `{"ok": true}`.
- `POST /api/v1/doublages/{id}/relancer` → `{"ok": true}` (doublage en `erreur` ou `annule`
  dont la vidéo d'origine est encore là ; 409 sinon, 400 si budget ou file pleine).
- `DELETE /api/v1/doublages/{id}` → `{"ok": true}`.
- `GET /doublages/{id}/fichier` → le résultat (mp4 ou mp3), avec `Range` (lecture en flux).

## Envoi par morceaux (vidéo à doubler, ou enregistrement de voix)

1. `POST /envois` — `{"sorte": "doublage", "nom_fichier": "clip.mp4", "taille": 12345678,
   "voix": "charles", "mode": "auto|chant|parole"}` (ou `{"sorte": "voix", "nom": "ma-voix", …}`)
   → `{"jeton": "<32 hex>", "morceau": 8388608}`. 400 `{"erreur"}` si refusé (voix inconnue,
   trop de doublages en attente, budget, format, taille).
   Formats acceptés : mp4 mkv webm mov avi mp3 wav flac m4a ogg opus.
2. `PUT /envois/{jeton}` — corps : octets bruts du morceau (≤ `morceau`), en-tête
   `X-Debut: <position>` → `{"recu": n}`. 409 `{"recu": n}` si la position diffère : reprendre
   à `n`.
3. `GET /envois/{jeton}` → `{"recu", "taille"}` (pour reprendre après une coupure).
4. `POST /envois/{jeton}/fin` → `{"ok": true, "message": "Doublage lancé…", "doublage": 7}`
   ou 409 si incomplet.
5. `DELETE /envois/{jeton}` : abandon.
