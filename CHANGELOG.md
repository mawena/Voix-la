# Journal des modifications

Toutes les modifications notables de ce projet sont consignées ici.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), et le projet respecte le
[versionnage sémantique](https://semver.org/lang/fr/).

## [Non publié]

## [0.34.1] - 2026-12-14

### Corrigé
- Service web : `robots.txt` autorise `/sitemap.xml`. Le `Disallow: /` le bloquait, et la Search Console
  ne pouvait pas lire le sitemap.

## [0.34.0] - 2026-12-13

### Ajouté

- Service web : pages mentions légales, politique de confidentialité (durées réelles de conservation, sous-traitants,
  droits, Umami) et conditions d'utilisation, liées depuis toutes les pages et le formulaire d'inscription.
- En-têtes de sécurité posés par l'application : Content-Security-Policy sans script en ligne, `nosniff`,
  `Referrer-Policy`, `Permissions-Policy`, `X-Frame-Options` ; `X-Robots-Tag: noindex` hors des pages publiques.
- Pages d'erreur 401, 403, 404, 429 et 500 à la charte Graphite (JSON sous `/api/`).
- `robots.txt`, `sitemap.xml`, balises Open Graph et Twitter, image de partage, favicon, icônes et manifeste web.
- Limitation des essais par adresse IP (connexion, inscription, mot de passe oublié, connexion de l'appli) avec
  réponse 429 et `Retry-After` ; pot de miel contre les robots sur les formulaires.
- Mesure d'audience Umami (stats.mawena.cloud) sans cookie, Do Not Track respecté, identifiants et jetons retirés
  des adresses envoyées.
- Sauvegarde quotidienne de la base vers la Storage Box (`storagebox:sauvegardes/voix-la`), relue après envoi,
  30 jours gardés ; elle efface aussi les envois abandonnés depuis plus d'un jour.
- nginx : compression gzip et cache de 7 jours des fichiers statiques versionnés.

### Modifié

- Scripts des pages sortis dans des fichiers (`pages.js`, `tableau.js`, `doublage.js`) ; confirmations sans
  `onclick` en ligne.
- Accessibilité : lien « Aller au contenu », décors masqués aux lecteurs d'écran, liens légaux dans un `nav`.
- Les jetons de validation et de réinitialisation expirés sont effacés de la base.

## [0.33.1] - 2026-12-09

### Corrigé

- Service web : la zone principale occupait 86rem et restait collée à gauche, laissant un grand vide à droite
  sur les écrans larges ; elle prend maintenant toute la largeur (jusqu'à 120rem, centrée).
- Champ « Chercher un doublage » sans style (fin, petite police) : il suit la charte comme les autres champs,
  et le filtre d'état se place à côté au lieu de passer à la ligne.

## [0.33.0] - 2026-12-09

### Modifié

- Charte visuelle « Graphite », commune aux applications de Charles : gris neutres, encre comme seul accent
  (quasi noir en clair, quasi blanc en sombre), plus de bleu, de violet, de dégradé ni de lueur ; la couleur est
  réservée aux états (succès, alerte, erreur). Thème clair et sombre suivant le système.
- Service web et site vitrine : jetons CSS clair/sombre, boutons principaux en aplat et secondaires au contour,
  élément actif en gris, rayons 8/12/16 px, transitions de 140 ms, police Inter ou système (chiffres en
  JetBrains Mono), icônes Lucide au trait à la place des emoji, formes d'onde en gris, favicons et
  `theme-color` Graphite.
- Appli Android : thème Material 3 sur les jetons, sans couleur dynamique, police système, barres système et
  icône Graphite (versionName 0.33.0).
- Interface GTK : accent libadwaita Graphite (rechargé au passage clair/sombre), pochettes par défaut en aplats
  gris, frise des chanteurs en gris alternés, jauge de niveau et notes fausses aux couleurs d'état, icône
  Graphite. Le jaune du karaoké incrusté dans les vidéos exportées ne change pas.

### Retiré

- Police Bricolage Grotesque (site, service web, appli Android) et sa conversion lors de la construction de l'APK.

## [0.32.0] - 2026-12-08

### Ajouté

- Moteur facultatif `elevenlabs` (`doubler --moteur elevenlabs`, ou `doubler --config moteur elevenlabs`) : la voix
  est convertie par le changement de voix speech-to-speech d'ElevenLabs (`POST /v1/voice-changer`), modèle
  `eleven_multilingual_sts_v2` par défaut, `eleven_english_sts_v2` avec `--elevenlabs-modele`. Module
  `moteur_elevenlabs.py` (bibliothèque standard et ffmpeg).
- Le noyau GPU (Kaggle, Modal ou Runpod) fait toujours la séparation, le nettoyage, la décision de hauteur et les
  paroles ; sur l'hôte, la voix source est transposée par Rubber Band du décalage décidé, envoyée à ElevenLabs par
  morceaux de 4 min (limite : 5 min par requête) recollés avec un fondu de 0,5 s, puis mixée comme d'habitude.
- Clé lue dans `ELEVENLABS_API_KEY`, sinon dans `~/.config/elevenlabs/cle` (chmod 600) ; jamais affichée, jamais
  envoyée au calcul distant : tout l'échange avec ElevenLabs part de l'hôte.
- Budget : avant chaque travail, estimation (1 000 crédits par minute de voix, plus 5 % de marge) comparée au reste du
  mois (`GET /v1/user/subscription`) ; travail refusé s'il ne suffit pas, avec un autre moteur proposé.
  `doubler --elevenlabs-credits` affiche l'offre, le reste du mois et la date de remise à zéro.
- Consentement : `doubler --confirmer-consentement VOIX` écrit le champ daté `consentement_confirme` dans
  `voix.json`, exigé avant le clonage instantané ; les voix d'artiste (`--voix-depuis`) sont refusées.
- Clonage : la voix clonée (`voice_id`) est gardée dans `voix.json` et reclonée si la référence change ;
  `doubler --voix-retirer-elevenlabs VOIX` la supprime chez ElevenLabs (un emplacement libéré sur les 10 de l'offre
  Starter).
- Tests sans réseau (`tests/test_moteur_elevenlabs.py`, transport HTTP injecté).

### Notes

- API de doublage d'ElevenLabs (`/v1/dubbing`) écartée : elle traduit forcément et ne laisse pas choisir la voix.
  `eleven_multilingual_v2`, `eleven_v3` et `eleven_flash_v2_5` sont des modèles texte→parole, sans changement de voix.
- Limites de cette première version : une seule voix (ni `--comparer`, ni duo ou plusieurs voix, ni `--affinee`) ; le
  noyau convertit quand même avec un moteur local (temps GPU perdu) ; ElevenLabs renvoie du MP3 128 k (le PCM exige
  l'offre Pro) ; l'interface GTK et le site web ne proposent pas encore ElevenLabs.

## [0.31.0] - 2026-11-29

### Ajouté

- Site : bouton ▶ dans « Mes voix » pour écouter l'enregistrement de référence d'une voix prête
  (`GET /voix/{id}/reference`).

## [0.30.0] - 2026-11-29

### Ajouté

- Site : temps restant estimé d'un doublage en file ou en cours (« ≈ 6 min restantes »), dans
  le tableau et la page du doublage, mis à jour en direct. Calcul : médiane du rapport durée / coût
  estimé des 20 derniers doublages finis, multipliée par le coût estimé du doublage.
- API : champ `reste_s` dans l'objet Doublage et dans `/doublages/{id}/etat`.

## [0.29.0] - 2026-11-29

### Ajouté

- Appli Android (`android/`, Kotlin et Jetpack Compose) : connexion par e-mail, Google ou Portier, tableau
  des doublages en direct, nouveau doublage par envoi en morceaux (et par partage depuis une autre appli),
  nouvelle voix au micro, lecture, téléchargement, partage, notifications. APK sur
  https://voix-la.mawena.cloud/android.
- Site : API `/api/v1` pour l'appli, avec des jetons Bearer révocables (`docs/api.md`).
- Site : page de suivi d'un doublage, avec les étapes en direct et le temps pris par chacune, le journal, un lecteur
  qui passe du doublage au beat seul, à la voix seule ou à la voix d'origine sans perdre la position,
  les paroles synchronisées et les pistes séparées à télécharger.
- Site : temps pris par chaque doublage dans le tableau ; commandes du lecteur sur l'écran verrouillé.
- Site : « Relancer » un doublage en erreur ou annulé dont la vidéo d'origine est encore là.

## [0.28.3] - 2026-11-29

### Corrigé

- Site : l'envoi des vidéos devenait de plus en plus lent. Les morceaux reçus s'ajoutaient au
  fichier sur le stockage rclone, qui retéléchargeait et renvoyait tout le fichier à chaque
  morceau ; les envois en cours sont maintenant gardés sur le disque local.

## [0.28.2] - 2026-11-29

### Corrigé

- Site : le téléchargement d'un doublage fini répondait « Introuvable » quand le dossier des
  comptes est un lien (stockage rclone) : le chemin du résultat est maintenant calculé sur les
  chemins réels.

## [0.28.1] - 2026-11-29

### Corrigé
- Doublage en échec (« Input/output error ») quand la voix est rangée sur le stockage monté par rclone :
  les copies et déplacements de fichiers ne recopient plus les métadonnées (attributs étendus que rclone refuse).

## [0.28.0] - 2026-11-29

### Modifié

- Site web : plus de limite de dépense par compte pour les doublages (seul le plafond global du
  mois reste) ; `budget_compte_usd = 0` ou absent : sans limite. L'admin peut toujours fixer un
  budget propre à un compte. Le tableau affiche alors la dépense du mois, sans jauge.

## [0.27.0] - 2026-11-29

### Modifié

- Assistant web « Ajouter une voix » repensé pour des adultes : présentation sobre (carte, barre
  d'étapes, boutons nets), vouvoiement, plus de mascotte ni de confettis, et plus de consignes
  lues à voix haute (seul le bouton « Écouter un exemple » fait parler le navigateur). Phrases à
  lire plus naturelles et airs connus pour tous les âges (Au clair de la lune, Frère Jacques,
  Ah ! vous dirai-je maman, Sur le pont d'Avignon, Joyeux anniversaire, Alouette).

### Corrigé

- Site sur mobile : l'en-tête ne s'étire plus quand la page est courte.

## [0.26.2] - 2026-11-29

### Corrigé

- Assistant web sur iPhone (Safari et Chrome) : le contexte audio est recréé après l'ouverture
  du micro, car celui créé avant restait muet. Si l'écoute reste coupée, le renard demande à être
  touché pour la relancer ; au second échec, un petit diagnostic s'affiche et l'enfant peut
  continuer. Les prises ne sont plus refusées comme silencieuses quand l'analyseur est aveugle.

## [0.26.1] - 2026-11-29

### Corrigé
- Assistant web : le test du micro n'entendait pas l'enfant. L'analyse du son est reliée à la sortie (sinon Safari
  la laisse muette), le contexte audio est relancé après l'ouverture du micro, le seuil est abaissé (volume
  automatique coupé) et la voix du navigateur ne bloque plus l'écoute plus de 4 s. Jauge en échelle logarithmique.

## [0.26.0] - 2026-11-29

### Ajouté
- Service web : assistant pas à pas pour ajouter sa voix (`/voix/nouvelle`), pensé pour qu'un enfant de 6 ans le
  suive seul : accord d'un adulte, prénom et animal-copain, test du micro, petites phrases lues à voix haute puis
  répétées (étoiles), karaoké sur des comptines du domaine public (Au clair de la lune, Frère Jacques, Ah ! vous
  dirai-je maman, Une souris verte, Sur le pont d'Avignon, Fais dodo Colas) avec mélodie jouée, syllabe surlignée et
  réglage du ton, envoi avec fusée et confettis.
- `POST /voix/assistant` : prises de parole mises bout à bout en un seul wav ; prises chantées rangées dans
  `voix/<nom>/chant/` pour un futur `affiner`. `GET /assistant/chansons.json` : les comptines (notes et syllabes).

## [0.25.0] - 2026-11-25

### Modifié
- Service web : nouveau design de tout le site, mêmes couleurs (ambre et violet) et mêmes thèmes clair et sombre.
  - En-tête public collant et flouté, pied de page, titre de l'accueil en dégradé, lecteur avec halo, étapes en
    cartes, ondes animées (coupées si le système demande moins d'animations).
  - Menu latéral avec icônes et avatar en dégradé ; barre collante sur téléphone.
  - Tableau de bord : compteurs, états vides illustrés, tableaux qui défilent sur petit écran, pastilles d'état
    colorées (le point clignote pendant le traitement), choix de voix et de contenu côte à côte.
  - Formulaires : halo au focus, listes et choix de fichier stylés, barre d'envoi en dégradé, messages avec icône.
  - Administration : cartes de chiffres (dépense du mois, comptes, doublages), actions alignées, badges.
## [0.24.2] - 2026-11-25

### Modifié
- Service web : les boutons des lignes du tableau (télécharger, annuler, supprimer un doublage ou une voix) sont des
  icônes, avec leur nom en infobulle et pour les lecteurs d'écran.

## [0.24.1] - 2026-11-25

### Corrigé
- Service web : « Supprimer » un doublage le retire enfin du tableau. Les fichiers étaient bien effacés mais la
  ligne restait affichée ; elle est maintenant marquée supprimée (colonne `supprime_le`, ajoutée d'elle-même aux
  bases existantes) et cachée, tout en restant comptée dans la dépense du mois.

## [0.24.0] - 2026-11-25

### Modifié
- Service web : nouveau design, sans la colonne centrée. Une fois connecté, une barre latérale (menu, compte,
  déconnexion) et un tableau en deux colonnes (doublages à gauche, voix et compte à droite, budget en haut).
  Connexion, inscription et mot de passe oublié sur un écran partagé avec une vitrine animée par des ondes.
  Accueil asymétrique : grand titre à gauche, faux lecteur « voix d'origine / votre voix » à droite, trois étapes.
  Mobile : la barre latérale devient une barre du haut. Thèmes clair et sombre.

## [0.23.0] - 2026-11-25

### Ajouté
- Service web : les vidéos à doubler et les enregistrements de voix partent par morceaux de 8 Mo, avec une barre
  d'avancement en temps réel (pourcentage, Mo envoyés, débit, temps restant). Un morceau perdu est renvoyé
  automatiquement (8 essais), l'envoi peut être annulé, et la page prévient avant de quitter un envoi en cours.
  Les envois abandonnés sont effacés au bout de 24 h. Le formulaire classique reste pour les navigateurs sans
  JavaScript.

## [0.22.2] - 2026-11-25

### Corrigé
- Modal et Runpod : `torchvision` fixé à 0.26.0 (assorti à torch 2.11 cu128). Avant, audio-separator en tirait un
  de PyPI, incompatible (« operator torchvision::nms does not exist »), et le doublage échouait au chargement de
  Seed-VC (« Could not import module 'WhisperModel' »).

## [0.22.1] - 2026-11-25

### Corrigé
- Service web : `doubler.py` est lancé avec le python du service (son venv), qui a numpy ; avant, le python du
  système échouait (« No module named 'numpy' ») à la création d'une voix. numpy ajouté à `web/requirements.txt`.
- Service web : le nom d'une voix est mis en minuscules, sans accents (« Charles Gamligo » → « charles-gamligo »),
  comme `doubler.py` l'exige.
- Service web : le journal d'une voix n'est plus pris pour son enregistrement.

## [0.22.0] - 2026-11-25

### Ajouté
- Service web `web/` : Voix-là en ligne sur https://voix-la.mawena.cloud. Comptes (inscription libre par e-mail et
  mot de passe avec validation, connexion Google et Portier, mot de passe oublié), voix et doublages par compte,
  file d'attente, calcul sur Modal, coût compté et budgets (global et par compte), page d'administration.
- Déploiement : service systemd utilisateur `voix-la-web` et site nginx `voix-la.mawena.cloud`.

## [0.21.1] - 2026-11-25

### Corrigé
- Test du coût Modal de l'interface : il supposait encore une L4 par défaut ; le paquet 0.21.0 ne se construisait pas.

## [0.21.0] - 2026-11-25

### Ajouté
- Modal : liste de repli de cartes, `B200,H200,H100` par défaut (la plus rapide libre ; la carte obtenue est affichée).
- Modal : plafond de coût par session, `modal.plafond_usd` (8 $ par défaut, de 0,5 à 30) : durée du conteneur bornée,
  session refusée si l'estimation le dépasse.
- Modal : conteneur à 6 cœurs et 24 Gio, TF32 et allocateur `expandable_segments`.

### Modifié
- Modal : la préparation des outils tourne sur une L4 (téléchargements seulement).
- Le client Modal est aussi cherché dans `~/.local/opt/modal` et d'après la commande `modal` du PATH.
- Cartes A100-80GB, L40S, H100, H200, B200 dans la table des prix.

## [0.20.2] - 2026-11-17

### Modifié
- Passage au dépôt APT unique de mawena, <https://apt.mawena.cloud/>. Le paquet ne fournit plus sa source
  `/etc/apt/sources.list.d/voix-la.sources` ni sa clé `/usr/share/keyrings/voix-la.gpg` : il dépend de
  `mawena-depot`, qui installe la source et la clé du dépôt unique. Un simple `sudo apt update && sudo apt upgrade`
  fait passer une machine existante au nouveau dépôt ; l'ancienne source est retirée proprement (`rm_conffile`).
- Installation : `curl -fsSL https://apt.mawena.cloud/installer.sh | sudo sh -s -- voix-la` (README, page de
  présentation, `installer.sh` du site qui lance désormais cet installateur). L'ancien dépôt
  `https://mawena.github.io/Voix-la/apt` reste en ligne jusqu'à mai 2027.

## [0.20.1] - 2026-11-12

### Corrigé

- **Interface : fuite de mémoire à chaque résultat ouvert** (1,4 Go après 44 min, 20 à 70 Mo par détail ouvert puis
  quitté). Une page de détail quittée n'était jamais libérée : ses widgets GTK étaient reliés à ses méthodes par des
  fermetures (signaux, raccourcis, fonction de dessin, minuteurs) et à elle par leurs attributs, une boucle que le
  ramasse-miettes de Python ne peut pas défaire quand l'arbre de widgets est tenu côté C. Elle est maintenant démontée
  (`gui/commun.demonter`) dès qu'elle est oubliée : signaux branchés depuis Python débranchés, raccourcis et fonctions de
  dessin retirés, liens vers la page coupés. Le spectrogramme ne reste plus accroché au gestionnaire de styles de
  l'application (`gui/visualisations.py`). Mesure et essai : `tests/mesure_memoire.py`, `tests/test_memoire_interface.py`.

## [0.20.0] - 2026-11-11

### Ajouté

- **Paroles d'un refrain bilingue** : une phrase dont la langue est douteuse est retranscrite dans ses deux langues les
  plus probables, puis on garde la version la plus sûre. Une phrase est jugée douteuse dans trois cas :
  - Whisper n'est pas sûr de sa langue ;
  - le lissage a changé sa langue ;
  - elle est isolée entre deux voisines d'une autre langue.

  La version la plus sûre est celle qui a la meilleure log-probabilité moyenne par jeton, avec une pénalité si le texte
  tourne en boucle. Plafond : 12 phrases et 20 % de la durée chantée, mais la phrase la plus douteuse passe toujours. La
  traduction française, les `.srt` et les `.lrc` suivent. Réglage `paroles_bilingue`, désactivable.
- **Voix affinée dans le doublage** : `doubler --affinee auto|oui|non` (clé `affinee`). Le chant d'une voix affinée par
  `affiner` passe par Seed-VC 44 kHz chargé avec son propre point de contrôle, au lieu des poids de base. Le point de
  contrôle est vérifié par sa somme SHA-256, puis envoyé dans le jeu de données privé de la session, sur Kaggle seulement.
  - `auto` (défaut) ne s'en sert que si `affinage_pret` est vrai (`doubler --config affinage_pret oui`), une fois
    l'affinage jugé bon à l'écoute. `oui` force l'essai, `non` s'en passe.
  - Avec plusieurs voix, chaque voix décide seule. Si le point de contrôle est absent ou abîmé, ou si son chargement est
    refusé, les poids de base servent, sans échec.
  - Le rapport (clé `affinage` par voix) et la sortie disent quelle voix a pris quel modèle.
  - Avec `--calcul modal` ou `runpod`, `oui` est refusé (« Kaggle seulement pour l'instant ») et `auto` garde les poids
    de base.
  - Interface : la page Doubler propose « Utiliser ma voix affinée » quand la voix choisie en a une.
- **Voix des vidéos** : `doubler --voix-depuis <doublage> <nom> [--chanteur N]` garde comme voix cible la voix d'un
  chanteur d'un doublage fini (une par chanteur en duo ou à N voix), sans nouvelle session GPU.
  - La voix est prise dans `travail/voix_source.wav`, sur les meilleurs passages où ce chanteur chante seul (ni
    unisson, ni chœurs, ni duo, ni muet), assemblés en 15 à 30 s et nettoyés comme avec `--ajouter-voix`.
  - Garde-fous « voix d'artiste, usage privé » : la fiche de la voix porte `origine: video`, `imitation_ia` et la
    mention, et un avertissement s'affiche à la création. Les doublages faits avec cette voix portent « imitation par
    IA » dans le commentaire du mp4, du mkv ou du mp3, et dans `rapport.json`.
  - Interface : « Garder cette voix » (une ligne par chanteur) dans les résultats, avec une case d'usage privé à cocher ;
    badge « Voix d'une vidéo · imitation IA » dans la page Voix.

## [0.19.0] - 2026-11-11

### Ajouté

- **Journal durable des sessions GPU** : doubler et affiner écrivent chaque session dans
  `~/.local/state/voix-la/sessions-gpu.jsonl`. Ce fichier est en ajout seul : une ligne au départ, une à la fin. Chaque
  ligne note le fournisseur (Kaggle, Modal ou Runpod), le noyau, le début, la fin, la durée, les cartes ou la machine, le
  statut (réussie, échouée, annulée, abandonnée) et la commande. Aucun chemin ni nom de vidéo. Si l'écriture échoue, le
  doublage continue.
- **Quota de la semaine** : l'interface lit ce journal en plus des rapports, des travaux et des fichiers de session, sans
  compter deux fois la même session. Le compte survit au ménage des dossiers.
- **Quota Kaggle lu avant de pousser un noyau** (doubler, affiner) : une ligne l'annonce, par exemple « Kaggle : 20 h de
  GPU restantes cette semaine, remise samedi… ». Un avertissement s'affiche si le quota est épuisé ou trop bas pour la
  session estimée.
  - En `--calcul auto`, doubler passe à Modal avant même d'envoyer le son ; `--sans-quota` l'en empêche.
  - « Lancer quand même » dans l'interface passe `--sans-quota`, pour que le doublage parte bien sur Kaggle.
  - Si la lecture échoue, le doublage continue avec un avertissement.

### Corrigé

- La frise d'octave montre chaque chanteur d'un doublage à trois voix cibles ou plus sous son nom (« Chanteur 3 → voix
  cible ») et dans sa propre couleur, la même que dans la frise « Voix de chaque passage », au lieu de « Voix inconnue » en
  ambre ; l'infobulle, la légende et l'indication de lecture suivent.

## [0.18.0] - 2026-11-10

### Ajouté

- **De deux à six voix par vidéo** : `--voix chanteur1:a,chanteur2:b,chanteur3:c…` (jusqu'à `chanteur6`) pour des chanteurs
  de même genre, `--voix personne1:a,personne2:b,…` pour des personnes (chant comme parole) ; `homme:`/`femme:` et les
  doublages à une ou deux voix ne changent pas (tests « comme avant » verts). Le premier qu'on entend prend la voix 1, le
  suivant la voix 2, etc.
  - **Chant** : les empreintes des morceaux sont regroupées en N chanteurs (k-moyennes sphériques, lissage de Viterbi à N
    états, section de 3 s au moins) ; un groupe n'est retenu que s'il est assez séparé et assez présent, sinon N − 1
    chanteurs, jusqu'au duo ou à la voix seule d'avant. Une octave par chanteur, un seul décalage de musique pour toutes les
    voix, passages chantés ensemble reconnus chanteur par chanteur (ressemblance aux N centres et hauteur).
  - **Parole** : diarisation par les empreintes CAMPPlus déjà dans le noyau (fenêtres glissantes de 1,5 s, regroupées en
    personnes, changements de personne placés au creux d'énergie et ajoutés aux coupes), puis chaque personne est convertie
    avec sa voix (Seed-VC 22 kHz). Choix justifié dans le README (pyannote écarté : poids à accès conditionné ; NeMo : lourd
    ou limité à 4 personnes). Les chevauchements restent un seul flux, dans la voix de la personne dominante.
  - **Correction à la main** : `--passage N=voix` avec N voix, `--passage N=a+c` (plusieurs voix ensemble), `deux`
    (toutes). Avec plus de deux voix, `--versions-duo` vaut `utiles` par défaut (`toutes` : N fois la conversion).
  - **Interface** : la page Doubler choisit 2 à 6 voix (« Nombre de voix », chanteurs ou personnes dans l'ordre, gardés dans
    `interface.json`), la frise « Voix de chaque passage » a six couleurs et une légende, le menu de correction une ligne
    par voix, la bibliothèque et les travaux nomment « A, B et C ».
  - **Durée estimée** (`estimer_noyau_s`) avec N voix ; page de manuel et `doubler --help` à jour.

## [0.17.2] - 2026-11-10

### Ajouté

- **Nouvelle page d'accueil** (`site/`, https://mawena.github.io/Voix-la/) : accroche, ce que Voix-là change et garde, schéma de
  la chaîne de traitement, visite de l'application avec de vraies captures (données inventées), fonctions, installation
  par APT avec boutons « Copier », mise à jour, vérification de la clé, usage responsable (« imitation par IA »), crédits et
  licences (YingMusic et NLLB : usage non commercial). Statique, sans traqueur ni CDN, claire et sombre, adaptée au
  téléphone ; police Bricolage Grotesque (SIL OFL) servie depuis le site.
- Installation en une ligne : `curl -fsSL https://mawena.github.io/Voix-la/installer.sh | sudo sh` (`site/installer.sh` :
  clé, dépôt, installation). README réorganisé : une ligne, pas à pas, mises à jour, `.deb` en dernier recours.

### Modifié

- `scripts/publier-apt.sh` publie tout le contenu de `site/` à la racine de `gh-pages` (et non plus seulement
  `index.html`), sans jamais toucher à `apt/`.

### Corrigé

- Interface : la page Doubler levait une erreur (`NameError`) à chaque ouverture de l'application depuis la 0.17.0,
  en lisant le moyen de calcul choisi dans les préférences ; le choix « Calcul » de la page reprend bien la préférence.
- Interface (essais sous Xvfb) : les scénarios « puis-… », « pause », « retour », « fermer » et « ab » du détail d'un
  doublage, déplacés par erreur dans l'essai du clavier lors d'une fusion, sont remis dans `scenario()`.

## [0.17.1] - 2026-11-10

### Corrigé

- Dépôt APT : la source posée par le paquet déclare `Architectures: amd64`, pour qu'`apt update` ne signale plus
  l'absence de paquets i386 sur un système qui accepte aussi le 32 bits (le paquet, en `all`, est toujours trouvé).

## [0.17.0] - 2026-11-10

### Ajouté

- **Doubler ailleurs que sur Kaggle** quand Kaggle n'est pas disponible (file « queued » sans fin, quota épuisé, refus) :
  option `--calcul kaggle|modal|runpod|auto` et clé `calcul` de la configuration (`kaggle` par défaut, donc rien ne change
  sans demande). `--gpu` garde son sens (le nombre de cartes). Le MÊME noyau `kaggle/doubler_kaggle.py` tourne partout :
  seuls ses chemins d'entrée et de sortie se déplacent, par `DOUBLER_ENTREES` et `DOUBLER_SORTIE` (Kaggle par défaut).
  - **Modal** (`calcul_modal.py`, `calcul_modal_hote.py`) : application éphémère (`with app.run()`) lancée avec le client
    installé dans `~/modal-venv` ; carte `modal.gpu` (L4 par défaut ; A10, A100-40GB, `L4:2`…) ; mêmes versions de
    bibliothèques que le noyau Kaggle (Python 3.13, torch 2.11.0, transformers 5.20.2…) ; modèles publics seulement dans le
    volume `voix-la-modeles` (`doubler --calcul modal --preparer-outils`, l'équivalent du noyau d'outils de Kaggle). Le son
    et la référence de la voix passent par un volume éphémère supprimé par Modal à la fin, et sont effacés du conteneur.
    Une session interrompue ne se reprend pas (l'application s'arrête avec le PC, rien n'est facturé) : `--reprendre` la
    clôt proprement.
  - **Runpod** (`calcul_runpod.py`), payant, **jamais automatique** : un pod RTX 4090 (image PyTorch officielle, SSH sur
    22/tcp, `runpodctl` 3, `ssh` et `scp`). Le pod est toujours supprimé : `finally` côté PC (essais, vérification),
    minuterie dans le pod posée avant tout envoi (`runpodctl` et `$RUNPOD_POD_ID` après `runpod.duree_max_min`, 90 min par
    défaut), pods nommés `voix-la-…`, et `doubler --nettoyer-runpod` qui supprime les restes de ce nom, jamais d'autres
    pods. `--reprendre` suit le pod, rapatrie, puis le supprime.
  - **auto** : Kaggle d'abord, puis Modal si Kaggle n'est pas disponible (jeton absent, refus, quota épuisé, accès refusé,
    ou « queued » au-delà de `kaggle.attente_file_min`, 20 min par défaut). En basculant, `doubler` dit que la version
    Kaggle reste en file et donne le lien de son notebook à annuler sur le site (l'outil `kaggle` ne sait pas l'annuler,
    et `doubler` n'appelle jamais `kaggle kernels delete`).
  - La durée et le coût sont estimés selon la carte, en dollars (estimations, pas des mesures : à corriger après les
    premiers essais réels) ; les rapports des sessions Modal et Runpod ne servent pas à estimer Kaggle.
  - **Confidentialité** : la référence et l'empreinte de la voix ne sont gardées ni sur Modal (le volume des modèles ne
    contient que des modèles publics) ni sur Runpod (le pod est supprimé) ; le dossier local envoyé est effacé.
  - Interface : « Secours » (Réglages > Doublage) branché sur Modal et Runpod, réglage « Calcul du GPU », ligne « Calcul »
    de la page Doubler avec la durée et le coût estimés en dollars ; un doublage sur Modal ou Runpod ne passe pas par le
    quota de Kaggle.

## [0.16.0] - 2026-11-10

### Ajouté

- Dépôt APT signé sur GitHub Pages (https://mawena.github.io/Voix-la/apt) : `apt upgrade` installe les nouvelles
  versions. Clé dédiée « Voix-là APT (mawena) » (`data/apt/`), publication par `make apt` / `scripts/publier-apt.sh`
  (index all et amd64, anciennes versions conservées), page d'accueil dans `site/`. Le paquet pose lui-même la source
  `/etc/apt/sources.list.d/voix-la.sources` et la clé `/usr/share/keyrings/voix-la.gpg`.

- **Affinage de la voix sur son chant** (commande `affiner`, pas encore essayée pour de vrai : aucune session Kaggle n'a
  encore tourné). Apprend le timbre chanté d'une voix sur 5 à 10 min de son chant, par un court entraînement de Seed-VC
  44,1 kHz sur le GPU gratuit de Kaggle (recherche, guide d'enregistrement et plan d'intégration au doublage dans
  `docs/affinage.md`) :
  - `affiner [nom]` lit les prises de `voix/<nom>/chant/` (celles de la séance d'enregistrement), quels que soient leur
    format et leur fréquence (m4a, aac, mp3, wav, ogg, opus, 3gp, amr, flac : ffmpeg les convertit), les contrôle sur le PC
    (saturation, bruit de fond, silence, niveau ; alerte sous 16 kHz), n'envoie que les prises retenues (2 min de chant
    exploitable au moins) dans un jeu de données privé, puis suit le noyau privé `kaggle/affiner_kaggle.py`, rapatrie et
    range le point de contrôle dans `voix/<nom>/affinage/` ; `--essai` fait tout sauf l'envoi, `--reprendre` finit un
    affinage interrompu, `--etat` affiche la fiche, `--evenements` suit l'avancement ;
  - interface, page Voix : le bouton « Affiner ma voix sur mon chant… » (à partir de 2 min de chant exploitable) ajoute un
    travail `affinage` à la file, avec suivi par étapes et annulation, comme un doublage ; il reste désactivé avec la
    mention « en préparation : l'essai réel n'est pas encore fait » tant que la clé `affinage_pret` de `config.json` n'est
    pas vraie ; « Reprendre l'affinage » ; badge « affinée » sur une voix qui a un point de contrôle ; nouveau module
    `voixla/affinage.py` ;
  - paquet Debian : `affiner`, `affiner.py`, `kaggle/affiner_kaggle.py` et la page de manuel `affiner(1)` ; `scripts/build-deb.sh`
    vérifie la version de `affiner` et la présence de ces fichiers dans le paquet ;
  - **Limite** : `doubler` n'utilise pas encore la voix affinée (Seed-VC 44k avec repli zéro-shot : voir `docs/affinage.md`).

## [0.15.0] - 2026-11-10

### Ajouté

- **Transposition de la chanson dans la tessiture de la voix cible** (`--transposer auto|non|N`, clé `transposer` de la
  configuration, `auto` par défaut). Mesuré avec les proches de la voix cible : ils ne la reconnaissent que lorsque la
  voix convertie chante près de sa zone naturelle (reconnue à 174 et 219 Hz, pas de 246 à 295 Hz, pour une zone vers
  190 Hz). Une chanson hors de la tessiture est donc transposée EN ENTIER, musique comprise, comme un changement de
  tonalité au karaoké :
  - le noyau choisit **un seul nombre entier de demi-tons `musique_dt` pour toute la chanson**, le plus petit possible,
    de −5 à +5, qui range au mieux la voix convertie dans la zone de la voix cible (règle de `banc/realisme/`, copiée dans
    le noyau) ; chaque voix reçoit `musique_dt` plus son octave (−12, 0 ou +12, règle d'avant inchangée) ; en duo, un
    seul décalage minimise l'écart total des deux voix à leur zone ; parole : jamais ;
  - la zone vient de `tessiture.json` du dossier de la voix, sinon de deux fois sa hauteur de parole, ±4 demi-tons ;
    elle part au noyau avec les autres données de la voix (réglages `zone`) ;
  - sur le PC, la musique seule est transposée par Rubber Band R3 (nouveau module `transposition.py`, par ctypes sur
    `librubberband.so.2`), à l'échantillon près, avant le mixage, et gardée dans `travail/instrumental_transpose_<dt>.wav`
    (`--remix` la réutilise). Le doublage et « Beat seul » sont sur la musique transposée ; « Original » et « Voix
    d'origine seule » ne le sont jamais ; l'auto-tune détecte sa gamme sur la musique transposée ;
  - sans `librubberband.so.2`, `doubler` avertit avant l'envoi, ne transpose pas, et la voix garde l'octave seule ; le paquet
    Debian dépend de `librubberband2` et installe `transposition.py` ;
  - la décision est dans `rapport.json` (`transposition` : `musique_dt`, décalage et octave par voix, médianes avant et
    après, zone, raison ; `mix.transposition` : ce que le PC a fait) et `doubler` l'affiche. `--remix` suit cette décision ;
    `--transposer non --remix` ne peut pas changer la voix sans reconvertir, et le dit sans erreur ;
  - interface : l'interrupteur « Transposer la chanson dans ma tessiture » (allumé par défaut, avec info-bulle) sur la page
    Doubler, la ligne « Chanson transposée de −3 demi-tons pour ta voix » dans le détail d'un résultat, `--transposer` parmi
    les options suivies. Page de manuel, `doubler --help` et README mis à jour ; l'estimation de durée n'a pas changé.
  - **Limites** : le Karaoké, le partage et les pistes reconstruites par l'interface lisent encore `travail/instrumental.wav`
    (non transposé) ; un rap sur un fond tonal passe en mode chant et est transposé comme lui.

## [0.14.0] - 2026-11-09

### Ajouté

- `doubler` accepte un fichier audio seul (mp3, wav, flac, m4a, ogg, opus ; la pochette jointe à un mp3 n'est pas une
  image) : même chaîne, sans image ni remise sur la vidéo. Sortie : `<titre> - voix <Nom>.mp3`, `.lrc`, `paroles/*.srt`
  si les paroles sont demandées et `travail/` comme pour une vidéo (pas de vidéo, pas de pistes audio en plus ;
  `source.json` porte `audio_seul`, l'événement `sortie` a `mp4` à `null`). `--debut` / `--duree` coupent exactement où
  on le demande (pas d'image clé), `--remix`, `--reprendre`, `--comparer` et l'auto-tune (mp3 et `.lrc`) marchent ;
  la bibliothèque affiche une pochette générée, la corbeille emporte les mêmes fichiers. Page de manuel et
  `doubler --help` mis à jour ; l'estimation de durée n'a pas changé (la remise sur la vidéo y pèse peu).
- Interface : « Chanter… » dans l'en-tête du détail d'un doublage, comme dans le menu « ⋮ » de la bibliothèque : il
  ouvre la page Karaoké sur ce doublage ; grisé, avec la raison, sans beat seul (`travail/instrumental.wav`).
- Interface : « Doubler ma prise… » dans la page Karaoké, sur le résultat d'une prise : choix de la voix cible, puis
  un travail `doubler` sur le mix ta voix + beat de la prise (FLAC `<titre> - ma prise AAAA-MM-JJ HHhMM.flac` dans
  `karaoke/`, `--mode=chant`), jugé sur le quota GPU comme la page Doubler. Le résultat arrive dans la bibliothèque.
  Choix du mix plutôt que de la voix seule : doubler sépare la voix de la musique, calcule la musique seule pour la
  remettre sous la voix convertie et décide chant ou parole d'après elle ; avec la voix seule (sèche, sans beat), il
  rendrait une voix sans rien dessous et pourrait prendre le chant pour de la parole.
- Interface, séance d'enregistrement : **tout le contenu des étapes 1, 2 et 5 est fourni**, pour que n'importe qui suive
  les consignes sans rien chercher ailleurs. Un encadré « Comment ça marche » (5 lignes) ; chaque étape affiche sa durée
  estimée, une case « Fait » gardée dans `voix/<nom>/seance.json` et le nom de fichier conseillé pour le téléphone
  (`1-parole`, `2-tessiture`, `3-notes`, `4-chanson`, `5-au-clair-de-la-lune`, `5-frere-jacques`).
  - Étape 1 : un texte de lecture affiché en grand, avec une taille réglable, puis « Parle librement (1 min) » et trois
    sujets (`voixla/seance_textes.py`).
  - Étape 2 : une piste guide réglée sur la voix (centre C tiré de `tessiture.json` ou de `voix.json`, sinon un choix
    « voix grave » ou « voix aiguë ») : 4 bips, six sirènes (trois sur « aaa », trois sur « ou ») puis la gamme sur « la »
    et sur « mi », avec le nom de la note en cours affiché en grand.
  - Étape 5 : « Au clair de la lune » (deux couplets) et « Frère Jacques » (deux fois), du domaine public
    (`voixla/seance_chansons.py`), transposées pour que la note médiane tombe sur le centre de la voix, à 88 battements
    par minute, avec deux pistes (avec la mélodie au piano et accords I, IV, V ; accompagnement seul avec un léger
    métronome) derrière 4 bips, et des paroles très grandes synchronisées, la syllabe en cours en surbrillance. La
    chanson d'un doublage reste possible. Synthèse par numpy et ffmpeg, sans téléchargement.
  - L'import reconnaît l'étape de chaque fichier à son nom et laisse la corriger avant d'importer.
  - Paroles : une taille « géante » du karaoké, réservée à la séance (hors des réglages).
- Essais : `tests/test_seance_contenu.py` (texte mot pour mot, syllabes et durées des chansons, transposition, accords,
  sirènes, gamme, `seance.json`, reconnaissance des noms).

### Modifié

- Interface : la carte d'un travail de comparaison (`doubler --comparer`) dans la page Travaux montre toutes les voix
  (« comparaison de 3 voix : A, B, C »), plus seulement la première.
- Interface : le message d'une attente anormale d'un GPU et la phrase d'aide de la section « Sur Kaggle » disent que la
  cause peut aussi être un incident chez Kaggle (« We are aware of an issue preventing notebooks from starting or
  staying connected »), visible dans la bannière de la page du notebook, que le bouton « Ouvrir la page sur Kaggle »
  ouvre.

## [0.13.0] - 2026-11-09

### Ajouté

- Interface : **séance d'enregistrement de la voix chantée**, dans la page Voix (bouton « Enregistrer ma voix chantée… »,
  sans onglet de plus). Cinq étapes aux grandes consignes (parole, tessiture, notes à tenir, chanson, chanson libre) et
  le rappel des consignes (téléphone à 20 cm, casque fermé, tape dans tes mains au 4e bip, pas de WhatsApp). Les pistes
  se préparent par ffmpeg hors du fil de l'interface, avec une progression, dans `~/.cache/voix-la/seance/` : les notes
  (6 notes, deux tours) et, pour n'importe quel doublage de la bibliothèque, le guide avec la voix d'origine à −6 dB et
  la musique seule derrière 4 bips à 880 Hz, dans la tonalité d'origine ou de −1 à −7 demi-tons (limiteur à 0,89). Elles
  se jouent avec le lecteur de l'application, avec les paroles synchronisées du doublage (décalées des 5 s de bips,
  « transcription automatique »). « Chansons conseillées pour ta voix » : les doublages classés selon l'écart entre la
  tessiture du chanteur d'origine (`rapport.json`) et la zone de chant de la voix (deux fois la hauteur de parole, ou
  `tessiture.json`), avec l'écart en demi-tons et la tonalité conseillée, dans les langues que parle la voix
  (`voix.json`, clé `langues`, `["fr"]` par défaut ; langue lue dans `rapport.json`, sinon le `.lrc` ou le suffixe des
  `.srt`), les autres étant derrière « Montrer toutes les langues ». « Importer mes enregistrements… » copie tels
  quels des fichiers de téléphone (m4a, aac, mp3, wav, ogg, opus, 3gp, amr) dans `voix/<nom>/chant/` ou `parole/` sous un
  nom horodaté, et les contrôle (durée, saturation, bruit de fond, musique du casque entendue dans la prise) ; la durée
  totale de chant et de parole est comptée face à 10 et 5 min. Module `voixla/seance.py`, vue `gui/seance.py`.

### Modifié

- Interface : le total « Chant pour l'affinage » de la page Voix compte aussi les fichiers importés par la séance
  d'enregistrement (formats du téléphone), pas seulement les `chant-*.wav`.
- Interface : l'« Écoute à l'aveugle » n'a plus d'onglet dans la barre latérale (elle servait peu). La page reste dans
  l'application : « Comparer les voix » d'un résultat l'ouvre toujours, ainsi que l'entrée « Écoute à l'aveugle (banc
  d'essai)… » du menu principal ☰ et le raccourci Alt+5.

## [0.12.0] - 2026-11-09

### Ajouté

- Interface : section « Sur Kaggle » en tête de la page Travaux, avec la file du compte Kaggle : les notebooks en
  attente d'un GPU ou en cours (même ceux d'un autre projet), leur état en clair, depuis quand ils sont lancés, un
  badge « Voix-là » sur celui de doubler, un bouton qui ouvre la page du notebook, les terminés récents en repli et
  « Actualiser » avec l'heure de la dernière lecture. Kaggle ne donne pas la place dans sa file : la section le dit.
  Lecture par `kaggle kernels list --mine` puis `kernels status` (au plus 6 appels par minute, hors du fil de
  l'interface, avec délai maxi), module `voixla/kaggle_file.py` ; résumé d'une ligne dans la page État.
- Comparer plusieurs voix en une session : `doubler <vidéo> --comparer voixA,voixB,voixC --debut 60 --duree 40` double
  le même extrait dans deux à six voix en une seule session Kaggle. L'envoi, le démarrage, la séparation, le nettoyage
  et les paroles ne sont payés qu'une fois ; seule la conversion est refaite pour chaque voix (les morceaux de toutes
  les voix se partagent les deux GPU), avec une analyse de la hauteur par voix (l'octave dépend de la voix). Chaque
  sortie est, au bit près, celle d'un doublage à cette voix seule. Une sortie complète par voix dans le dossier de la
  vidéo (`<titre> - voix A.<ext>`, `.mp3`, `travail/A/`…), `comparaison.json` qui les réunit ; `--remix` refait chacune
  (`--comparer … --remix`, ou `--voix B --remix` pour une seule). Remplace `--voix` ; refuse une voix par chanteur.
  L'estimation de durée compte les conversions en plus (`estimer_noyau_s(…, voix_comparees=N)`). Estimation sans
  historique, extrait de 55 s sur deux cartes : 11 min pour trois voix en une session, contre 26 min pour trois
  doublages séparés ; essai réel sur Kaggle à faire.
- Interface : page Doubler, « Comparer plusieurs voix » (cases à cocher, deux à six voix, gardées d'une session à
  l'autre) ; détail d'un résultat, « Comparer les voix » : écoute à l'aveugle des voix du même extrait dans la page
  Écoute (lettres tirées au hasard, passage d'une version à l'autre au même instant, voix seule, vote qui dévoile les
  voix, banc de la comparaison à part dans le cache). Le faux doubler des essais imite `--comparer`.

## [0.11.1] - 2026-11-09

### Ajouté

- Interface : « Abandonner la session » sur la page Travaux. Sur la bannière de reprise, et sur un travail de reprise
  ou un doublage refusé, un bouton ouvre une confirmation (Adw.AlertDialog) puis annule d'abord le travail de reprise
  encore actif, et RENOMME `~/.local/state/voix-la/session-en-cours.json` en `session-abandonnee-AAAAMMJJ-HHMM.json`
  (jamais effacé). Rien n'est renommé tant qu'un `doubler` vivant tient le verrou de la session. Le dialogue prévient
  que la version du notebook reste peut-être en attente sur Kaggle et consommera du quota si elle démarre (l'outil
  Kaggle ne sait pas l'annuler), et ouvre la page `https://www.kaggle.com/code/<noyau>` du notebook.
- Interface : un doublage refusé parce qu'une session Kaggle précédente n'est pas finie le dit en clair (au lieu d'un
  simple « échec ») et propose « Reprendre » ou « Abandonner la session ».
- Interface : quand le noyau reste « queued » trop longtemps (plus de 2 fois la durée prévue par `doubler`, au moins
  10 min et au plus 30 min ; 30 min sans estimation), le travail dit que Kaggle n'a pas encore donné de GPU, qu'une
  autre session du compte les occupe peut-être, et propose d'abandonner.

## [0.11.0] - 2026-11-09

### Ajouté

- Corriger à la main qui chante quoi dans un duo (une voix par chanteur). Le noyau convertit chaque passage dans les
  deux voix cibles, voix principale, chœurs et secours compris (`--versions-duo toutes|utiles|non`, clé `versions_duo`,
  `toutes` par défaut), et rapatrie les deux versions dans `travail/<a+b>/versions/` ; le doublage automatique reste
  identique au bit près. `doubler --remix --passage N=VOIX` (`N-M`, `N,M`, `N/piste=VOIX` ; `deux`, `auto`) et
  `--affectation FICHIER|auto` recomposent la voix convertie sur le PC, sans Kaggle, en quelques secondes ;
  l'affectation est gardée dans `travail/<a+b>/affectation.json`, un remix sans option la garde, `--affectation auto`
  rend le résultat du noyau au bit près. `rapport.json`, `courbes.json` (`voix_par_trame`) et la vidéo à cinq pistes la
  suivent. Mesuré sur un extrait de 55 s : +107 % de conversion (environ 3 min de GPU), session de 8,2 min.
- Interface : la frise « Voix de chaque passage » se corrige. Un clic sur un passage ouvre un menu (Chanté par A, par B,
  Les deux, Automatique, Aller à ce passage) ; « Appliquer » refait le doublage par un remix en tâche de fond ;
  « Revenir à l'automatique » ; les passages corrigés à la main sont marqués. Grisé, avec la raison, si le doublage n'a
  pas les deux versions ou si `doubler` ne connaît pas `--affectation`.
- Clés de configuration `envoi_flac` (16 ou 24) et `versions_duo`.

- Interface : page « Karaoké » (Alt+7 ; « Chanter… » dans le menu « ⋮ » de la bibliothèque). On chante sur le beat
  seul d'un doublage, les paroles défilent en karaoké après un décompte ; chanson entière, extrait ou extrait en
  boucle. Prise au micro du PC, beat et micro dans un même pipeline GStreamer ; latence du matériel réglable en ms ou
  mesurée par quatre bips. Note de justesse sur 100, par ligne et au total (écart ramené dans l'octave, médiane sur
  100 ms, calage cherché dans ±160 ms), courbe « ta voix contre l'original », lignes fausses. Réécoute, garder ou jeter
  la prise, mix en MP3 dans `<dossier du doublage>/karaoke/`. Calculs sous `nice`, par `file-attente` au-delà d'une
  minute de son.
- `python3 -m voixla.karaoke analyser|mp3` : la note et le mix en ligne de commande.

### Modifié

- Remise sur la vidéo : chaque son est encodé à part, en parallèle, puis multiplexé sans réencoder (4 min, cinq pistes :
  23 s au lieu de 62 s ; son décodé identique au bit près, calage inchangé ; en mkv, toute la vidéo peut glisser d'un
  bloc de 23 ms au plus).
- Le son part à Kaggle en FLAC 16 bits (6 Mo au lieu de 20 Mo en WAV sur un extrait de 55 s ; erreur à 88 dB sous le
  signal) ; `envoi_flac 24` revient à l'ancien envoi.
- Les `.srt` des paroles vont dans un sous-dossier `paroles/` de la sortie, pour que VLC et mpv ne les chargent plus
  d'office ; le `.lrc` reste à côté du mp3. `--remix` range ceux d'un ancien doublage ; la corbeille de l'interface les
  emporte avec la voix.
- L'estimation de durée compte les deux versions de chaque passage en duo.

### Corrigé

- mp4, m4v et mov : la piste de paroles n'est plus activée d'office (mpv l'affichait) : le drapeau « enabled » posé par
  ffmpeg sur la première piste de sous-titres est effacé quand aucune piste d'origine n'est « par défaut ».

## [0.10.0] - 2026-11-07

### Ajouté

- Interface : « Partager… » (en-tête du détail d'un doublage, menu « ⋮ » de la bibliothèque) fait une vidéo courte
  prête à partager (TikTok, Reels, Shorts, statut WhatsApp). Extrait de 15 à 60 s repris de la boucle A-B du lecteur,
  ou proposé (le refrain, sinon le passage le plus chanté) ; vertical 9:16, carré 1:1 ou format d'origine, image
  entière sur fond flou ou recadrée ; paroles karaoké incrustées (sous-titres ASS à effet `\kf`, même calage que le
  lecteur), traduction sous la ligne en option ; piste son au choix (doublage, auto-tune, beat seul, ma voix seule) ;
  mention « Voix générée par IA » allumée par défaut ; fondus du son et de l'image ; H.264 et AAC en mp4 faststart,
  40 Mo au plus pour 60 s. Aperçu d'une image ; export en tâche de fond par `file-attente`, avec avancement et
  annulation, dans `<dossier du doublage>/partage/` ; « Ouvrir le dossier ». Les vidéos à partager partent à la
  corbeille avec les fichiers de leur voix.
- `python3 -m voixla.export_social` : le même export en ligne de commande (`--refrain`, `--proposer`, `--apercu`,
  `--ass`).

### Corrigé

- Interface : des sous-titres semblaient incrustés sur la vidéo, et s'affichaient en double avec les paroles de
  l'interface (plein écran, « Sous-titres sur la vidéo »). Rien n'était incrusté dans le fichier : GStreamer dessinait
  de lui-même la première piste de sous-titres de la vidéo (les paroles ajoutées par `doubler`, en mp4 comme en mkv, ou
  les sous-titres d'une vidéo d'origine), le drapeau `text` de playbin étant actif par défaut. Le lecteur ouvre
  désormais chaque flux sans ce drapeau : les seules paroles sur l'image sont celles de l'interface, même après une
  bascule de piste, un déplacement, la vidéo d'origine ou une réouverture.
- Estimation de la durée d'une session à une carte (`--gpu 1`) : 18,5 min annoncées pour 22,8 sur une chanson de
  2 min 49 doublée le 06/11 (−19 %), contre −8 % à deux cartes sur la même chanson. La conversion en manquait 3 min :
  le débit médian des sessions passées (0,067 s par pas et par seconde de son) pour une chanson aux chœurs partout,
  convertis comme une seconde piste entière (0,099 mesurés), et des sessions à 50 pas comptées comme si la conversion
  était proportionnelle aux pas (50 pas en prennent 1,3 fois 30). Le reste : nettoyage 30 s, paroles plus denses
  40 s. Désormais, la conversion se mesure sur les sessions au même nombre de pas, et sur la même chanson si elle a
  déjà été doublée (même durée de son à 0,05 s près, plus d'une minute). À une carte, le temps de GPU noté par une
  session à deux cartes (cartes additionnées, sans la lecture ni l'écriture des pistes) compte 1,09 fois pour le
  nettoyage et 1,04 fois pour YingMusic-SVC, et ces deux étapes coûtent 3 et 13 s de plus que leur temps de GPU et
  leur chargement, oubliées jusqu'ici. Même chanson, même historique : 21,5 min annoncées à une carte (−6 %), 15,2 à
  deux (0 %, au lieu de −8 %). Rejouée sur les treize sessions du 04 au 06/11 (chacune d'après les autres) : écart
  médian +7 % à une carte comme avant, extrêmes −12 à +28 % (avant −18 à +20 %) ; à deux cartes −17 % au lieu de
  −21 %, la session au noyau actuel passant de −7 à +1 %.

## [0.9.0] - 2026-11-06

### Ajouté

- Interface : suivi du quota GPU Kaggle. La page État montre les heures utilisées et restantes de la semaine (jauge),
  la remise à zéro (samedi 00:00 UTC), les sessions comptées sur le poste et ce qui échappe au compte. Les chiffres
  viennent de `kaggle quota` quand il répond, sinon du compte local des sessions (rapports, file des travaux, sessions
  de `doubler` même lancées en ligne de commande, outils préparés, banc), chaque session comptée une fois. La page
  Doubler annonce « ce doublage prendra environ X min de GPU ; il restera Y », avec une alerte sous 2 h. Un doublage
  qui ne tient plus peut attendre la remise à zéro dans la file : il part tout seul à l'heure dite, même fenêtre fermée
  (« Lancer maintenant » dans la page Travaux), ou être lancé quand même. Réglages : quota et remise à zéro de repli,
  seuil d'alerte, comportement par défaut (Demander). Point d'accroche d'un secours (ancien PC, RunPod), rien de
  branché.
- Banc d'essai vitesse : extraits tirés des vidéos, variantes de précision et de recouvrement, de pas, de référence et
  d'égalisation, une suite d'étapes par carte, verrou Kaggle de doubler, `banc.py rapport`.

### Modifié

- Noyau : Roformer de séparation, karaoké et dereverb en demi-précision (autocast fp16). Sur une chanson de 2 min 49,
  le noyau passe de 852 à 656 s : nettoyage 351 → 137 s de GPU, séparation 116 → 60 s. Réglages
  `separation_precision`, `nettoyage_precision` (`autocast`, `fp16`, `fp16+compile`, `fp32`) et
  `separation_recouvrement`. Un son non fini en demi-précision est refait en fp32.

## [0.8.0] - 2026-11-06

### Ajouté

- Interface : la page Résultats devient une bibliothèque, en grille de cartes ou en liste triable par colonne (choix
  gardé). Chaque carte a une image de la vidéo doublée (16:9, préparée en tâche de fond sous `nice -n 19` et
  `ionice -c3`, deux à la fois, celles de l'écran d'abord, dans le cache des miniatures ; la pochette d'un MP3 ; sinon
  une pochette générée d'après le titre), le titre, les voix, la durée, la date et des badges (auto-tune, duo, extrait,
  langue des paroles, parole). Un bouton lit le doublage sans ouvrir le détail (son seul tant qu'on ne le regarde pas,
  puis la vidéo au même instant). Les versions d'une même chanson forment une carte « 2 versions », avec une pastille
  par voix. Tri (date, titre, voix, durée, mode), filtres (voix, chant ou parole, entier ou extrait, auto-tune, duo)
  avec des puces, recherche sans accents ; menu « ⋮ » et mode sélection dans les deux vues ; Ctrl+F, Espace, Suppr,
  Ctrl+A ; état vide avec « Doubler une vidéo » ; fenêtre étroite de 360 px. Avec 200 doublages : 77 ms au plus sans
  rendre la main au chargement, défilement sous 16 ms par image.
- `python3 -m voixla.pistes miniature FICHIER --large` : la miniature 16:9, ou la pochette intégrée d'un MP3.
- Interface : auto-tune dans le remix rapide des Résultats. Interrupteur « Version auto-tune », allumé si le
  doublage en a une, avec l'intensité (celle de `rapport.json`, sinon le défaut de la configuration, sinon 70) et la
  gamme (celle du rapport si elle avait été imposée, sinon Auto) de la page Doubler. Allumé : `--remix --autotune N`
  (et `--autotune-gamme`) ; éteint : `--remix --sans-autotune` (une version existante va à la corbeille ; sans version,
  la clé `autotune` de la configuration n'en refait pas). Grisé sans x42-plugins ou avec un doubler sans `--autotune`.
  Après le remix, la bascule Auto-tune (touche T) apparaît ou disparaît.
- Interface : enregistrement au micro d'un téléphone Android, pour une voix comme pour une prise de chant. La liste
  « Micro » propose les téléphones prêts (`adb devices -l`, `ADB_SERIAL` en premier, nom du modèle) ; scrcpy enregistre
  le micro en FLAC sans perte (`--no-video --no-playback --no-window --audio-source=mic-voice-recognition
  --audio-codec=flac --time-limit`, seulement les options que le scrcpy installé connaît), converti en WAV mono 48 kHz,
  24 bits en chant et 16 bits en parole. « Arrêter » envoie SIGINT, comme Ctrl+C. Pas de niveau en direct : le temps
  écoulé, puis le contrôle de qualité habituel. Sans téléphone, la raison (aucun, non autorisé, hors ligne, scrcpy ou
  adb absent) et « Réessayer », avec `adb connect` sur l'adresse sans fil indiquée. La source de la dernière prise est
  gardée (`source_enregistrement`). `VOIXLA_TELEPHONE_ESSAI=1` imite un téléphone pour les essais.
- Interface : plein écran du lecteur d'un résultat (bouton, F ou double-clic ; Échap ou F pour sortir). L'image seule
  sur fond noir, titre et commandes en surimpression masqués avec le pointeur après 3 s sans mouvement, paroles sur
  l'image, lisibles sur toute image ; pour un MP3, la pochette et les paroles en grand. Le lecteur reste celui de la
  page : lecture continue, MPRIS, pistes dans le même flux.
- Interface : lecteur complet. Temps écoulé et restant, volume et muet (M), vitesse de 0,5× à 2× en gardant la hauteur
  (scaletempo ; `[` et `]`), boucle A-B qui survit aux changements de piste (L), ±5 s (flèches), une image en pause
  (`,` et `.`), capture de l'image en PNG (S), touches 1 à 5 pour les pistes. Reprise à la dernière position en
  rouvrant un doublage, aussi depuis la bibliothèque. MPRIS : `Rate` réglable.
- Interface : chaque panneau du détail s'affiche ou se masque (menu « œil » et Réglages) : frise d'octave et « Voix de
  chaque passage » en plus des visualisations et des paroles ; mode cinéma (V) qui les masque tous d'un coup.
- Interface : paroles façon karaoké. Ligne en cours en grand et centrée, précédente et suivante estompées, mot en cours
  rempli au fil de sa durée, transitions douces, traduction sous chaque ligne ; panneau « Toutes les paroles » qui suit
  la lecture (P) ; sous-titres sur la vidéo hors du plein écran ; taille du texte réglable. Calage inchangé.

### Modifié

- Interface : le cache des miniatures passe de 20 à 60 Mo (images 16:9 de la bibliothèque en plus de celles de MPRIS).

### Corrigé

- Interface : fermer le dialogue d'enregistrement pendant le compte à rebours ne lance plus la prise derrière lui.
- Interface : dans le détail d'un résultat, Espace (lecture / pause) pouvait être pris par le bouton qui avait le
  focus, ou avalé par la fenêtre ; il va maintenant au lecteur, et le focus va à l'image à l'ouverture.
- Interface : le détail d'un résultat débordait à droite dans une fenêtre étroite (légende de la mélodie).

### Interne

- Interface : le défaut de la clé `bibliotheque` d'`interface.json` est déclaré dans `chemins.py`
  (`bibliotheque.declarer_preferences` retiré).

## [0.7.0] - 2026-11-06

### Performances

- Noyau : sur deux cartes, les paroles (Whisper large-v3, puis NLLB) tournent sur la carte 1 pendant que la carte 0
  commence la conversion YingMusic-SVC, puis la carte 1 rejoint la conversion : 365 → 324 s de la fin du nettoyage à
  la fin du noyau sur une chanson de 3 min 48, son et paroles identiques au bit près. `--gpu 1` et les machines à une
  carte gardent la chaîne d'avant.
- Noyau : mémoire du GPU au plus fort de YingMusic-SVC et des paroles dans le journal.

### Ajouté

- Interface : pour un doublage dont la vidéo a ses cinq pistes audio (doubler ≥ 0.6.0), Beat seul, Ma voix seule et
  Voix d'origine seule changent de piste audio dans la vidéo doublée elle-même (`current-audio` de playbin) : même
  position, l'image continue, plus aucune copie vidéo (environ 150 Mo de cache en moins par chanson de 4 min, 200 Mo
  avec l'auto-tune). Nouvelle piste entendue en 0,25 s, au même échantillon. Pistes repérées par leur titre d'après
  `pistes_audio` de `rapport.json`, sinon d'après les titres des flux. Sans la vidéo d'origine, Original lit la piste
  Original de la vidéo doublée, sur son image. Avec l'auto-tune, beat et voix d'origine se lisent dans la vidéo
  auto-tune. Les anciens doublages à une piste gardent les copies.
- Interface : « Enregistrer ma voix seule… » extrait la piste de la vidéo (`-map 0:a:N`) au lieu de recombiner la voix.

### Modifié

- Interface : l'estimation de la session Kaggle est celle de `doubler` lui-même (`estimer_noyau_s`, chargée depuis le
  `doubler.py` livré avec l'interface, sans le lancer) : paroles comptées comme lui, une voix par chanteur comprise. À
  deux cartes, l'interface annonçait environ 45 % de trop ; elle annonce maintenant la même durée que `doubler`. Sans
  `doubler.py` utilisable, son propre modèle compte les paroles de la même façon.
- Interface, page Travaux : une fois le noyau lancé, la durée prévue par `doubler` (`estimation_s`) s'affiche (« durée
  prévue par doubler ≈ 17 min », ou « au-delà de la durée prévue ») et le temps restant la suit.
- Estimation de la durée d'une session : à deux cartes avec YingMusic-SVC, les paroles comptent pour
  max(0,5 × P, P − Y) (P : leur durée sur la carte 1, attente du chargement de la carte 0 comprise ; Y : la conversion
  à deux cartes) au lieu de P en entier ; à une carte, en parole ou avec Seed-VC, P comme avant. Part de la conversion
  à deux cartes tirée des sessions passées sans la moitié de `paroles_pendant_conversion_s`. Le reste de la session
  (chargement de la séparation, fin du noyau), compté 60 s, se mesure sur les sessions passées (80 s sans
  historique). Sans historique, paroles : 25 s fixes (90) et 0,45 s par seconde de son (0,25).
- L'estimation lit aussi les doublages du dossier de sorties par défaut : un dossier neuf (`--sortie`) n'est plus
  estimé sur les seuls défauts.
- Interface : la préparation à l'avance de ces doublages se limite à la miniature ; ma voix seule n'est combinée qu'en
  MP3 ou quand on l'écoute (son seul fenêtre fermée).
- Interface : les analyses du son lisent toujours une piste désignée (`-map 0:a:N`), la première d'une vidéo doublée
  (le doublage), au lieu du choix automatique de ffmpeg.
- Étiquette de langue des cinq pistes audio de la vidéo doublée (et de sa version auto-tune) : la langue principale
  des paroles reconnues, et non plus celle du son d'origine. Une chanson française téléchargée avec un son étiqueté
  `eng` a désormais des pistes `fre`. Chanson bilingue : la langue chantée le plus longtemps (durée totale de ses
  lignes, comme la langue de `paroles.json`). Sans paroles (`--sans-paroles`, rien de reconnu, langue inconnue) :
  l'étiquette du son d'origine, comme avant. `--remix` réétiquette les anciens doublages qui ont un `paroles.json`.
  `rapport.json` : `pistes_audio.langue`.

### Corrigé

- Noyau : les paroles manquaient de mémoire GPU sur certains morceaux (`CUDA OutOfMemoryError` en horodatage par mot,
  morceau repassé deux fois en vain puis transcrit sans les mots : 4 min au lieu d'une sur une chanson de 2 min 49). Le
  pipeline de transformers cherche en faisceau (5) et gardait toute l'attention de l'encodeur (2,7 Gio) et, à chaque
  jeton, l'attention croisée des 32 couches du décodeur : une boucle de Whisper (448 jetons) demandait 16 Gio, plus
  qu'une T4, sur la carte 1 comme sur la carte 0. Whisper ne garde plus que ses têtes d'alignement (7,6 Gio mesurés
  pour une telle boucle), mêmes paroles au bit près ; allocateur à segments extensibles ; mémoire libre vérifiée avant
  le chargement ; un morceau qui en manque encore est coupé en deux plutôt que repassé tel quel. Sur la chanson en
  cause : transcription 253 → 101 s, douze morceaux sur douze en mot à mot, son identique au bit près. Sans morceau
  pour YingMusic-SVC, les paroles passent sur la carte 1, libre, et non plus sur la carte 0, où le noyau garde Seed-VC.
  `rapport.json` : `paroles.memoire_max_mo`, `memoire_passes_mo`, `coupes_memoire`.
- `doubler --sortie` vers un dossier neuf : les outils préparés (`--preparer-outils`) n'étaient pas montés (session
  environ 4 min plus longue). `outils.json` est cherché dans `<sortie>/.kaggle/`, dans `~/.local/state/voix-la/` (où
  `--preparer-outils` le copie, avec le nom du noyau d'outils), puis dans `<données>/sorties/.kaggle/`. Sans outils,
  `doubler` le dit.
- Interface : extrait dont la copie de l'image part d'une image clé antérieure (« image sans son au début ») : le son
  doublé y commence à `decalage_s` de `paroles.json`, et non à `decalage_son` de `source.json` (0 pour un extrait).
  Paroles, frise, courbe et bascules (vidéo ⇄ MP3, son seul, touche B) étaient en avance d'autant (0,48 s dans
  l'essai). La vidéo d'origine garde son propre calage.

## [0.6.0] - 2026-11-05

### Ajouté

- Cinq pistes audio dans la vidéo doublée, calées entre elles et sur l'image à l'échantillon près : Doublage (la
  première, seule par défaut), Original, Beat seul, Voix convertie seule (« Voix converties seules » avec une voix par
  chanteur ; voix sèche et reverb aux gains du mix, même limiteur, sans la musique) et Voix d'origine seule. Titres
  dans `title` et, en mp4, `handler_name` ; même codec que le doublage. La version auto-tune a les mêmes pistes, avec
  la voix auto-tunée. `--remix` refait la vidéo ainsi, sans Kaggle. Environ 25 à 30 Mo de plus pour une chanson de
  4 min. Clé `pistes_audio` et option `--pistes-audio toutes|doublage` pour revenir au doublage seul ;
  `rapport.json` : `pistes_audio`. Si ffmpeg refuse les pistes en plus, la vidéo est faite sans elles.
- Deux GPU : la machine Kaggle `NvidiaTeslaT4` (« GPU T4 x2 ») a deux cartes T4. Le nettoyage (dereverb de la voix
  principale et des chœurs en même temps), la conversion YingMusic-SVC (morceaux répartis) et la séparation d'un lot
  s'y partagent le travail. Le son est identique à celui d'une carte, au bit près. Chanson de 3 min 48 : session GPU de
  26,6 à 19,4 min.
- Clé `gpu` et option `--gpu auto|1|2` ; clé `kaggle.machine` (repli sur `NvidiaTeslaT4` si Kaggle refuse la machine
  demandée).
- Repli automatique sur une carte : machine à une seule carte, ou carte arrêtée en route.
- Interface : réglage « Cartes GPU » (Auto, 1 ou 2), écrit par `doubler --config gpu`, grisé si le `doubler` installé
  ne connaît pas la clé `gpu`.
- Interface : dans le détail d'un résultat à deux cartes, « GPU Kaggle (2 cartes T4) », et le temps de GPU additionné
  des deux cartes pour le nettoyage et YingMusic-SVC (`nettoyage_gpu_s`, `yingmusic_gpu_s`) à côté des durées réelles
  de la session, avec une note qui l'explique.
- Interface : le choix « Une voix pour tous / Une voix par chanteur », le duo (mixte ou même genre) et les deux voix
  choisies sont gardés d'une session à l'autre (`interface.json` : `voix_par_chanteur`, `duo_chanteurs`,
  `voix_chanteurs`). Une voix qui n'existe plus n'est pas présélectionnée.

### Modifié

- Estimation de durée à deux cartes. `rapport.json` : `temps_local.gpus`. `session.json` du noyau : `gpus`,
  `nettoyage_gpu_s`, `yingmusic_gpu_s`. À deux cartes, `temps.nettoyage_s` et `conversion_s` additionnent le temps de
  GPU des deux cartes.
- Interface : estimation de durée à deux cartes. Les doublages nettoyés à deux cartes ont leur propre pente, tirée de
  la durée réelle de la session et non de `temps.total_video_s`, qui additionne les deux cartes et surestimait
  d'environ 30 %. Sans historique : 4,1 s par seconde de son. La page Doubler estime selon les cartes prévues (clé
  `gpu`, machine Kaggle). Les rapports à une carte comptent comme avant.

### Corrigé

- Paroles d'un extrait mkv ou webm : `paroles.json` et les `.srt` écrits à côté des sorties étaient en avance sur la
  vidéo doublée, de 0,13 s (le décalage donné à ffmpeg, alors que le conteneur recale tout sur la première image), et
  d'autant plus quand la copie de l'image partait d'une image clé antérieure (0,96 s mesuré sur un webm VP9). Ils sont
  maintenant au temps de la vidéo doublée, comme ses pistes de paroles, à 2 ms près ; `decalage_s` donne l'instant où y
  commence le son doublé (0 pour un extrait), le `.lrc` reste au temps du mp3. Les pistes de la vidéo, les cinq pistes
  audio et les autres cas ne changent pas. `doubler --remix` recale les paroles d'un ancien doublage.
- Interface : paroles calées sur la piste lue. Pour un extrait mkv ou webm, elles venaient 0,155 s trop tôt sur la
  vidéo et 0,13 s sur le MP3 et les sons seuls ; pour une vidéo entière au son d'origine en retard, 0,15 à 0,18 s trop
  tard sur le MP3 et les sons seuls. L'écart restant est de 25 ms au plus.
- Interface : les notes du panneau des durées (attente d'une place GPU, session partagée) ne s'effacent plus l'une
  l'autre.
- Interface : le choix des voix « Chanteur 1 / 2 » ne glisse plus sur une autre voix quand la liste des voix change.
- Interface : pour une vidéo entière dont le son d'origine est en retard (`decalage_son` de `travail/source.json`), la
  frise d'octave, la courbe de mélodie et les autres visualisations suivent le son en vidéo ; elles avaient 0,18 à
  0,20 s d'avance. Le passage de la vidéo à une piste en son seul (beat ou voix seule sans copie vidéo, bascule
  Vidéo → MP3, son seul fenêtre fermée), puis le retour à la vidéo, gardent le même instant du son ; ils sautaient de
  0,15 à 0,20 s. Un extrait et une vidéo au son à l'heure ne changent pas. Écart restant : 26 ms au plus.

## [0.5.0] - 2026-11-04

### Ajouté

- Auto-tune (`--autotune [N]`, de 0 à 100, 70 sans valeur ; clé de configuration `autotune`, 0 ou absente :
  désactivé). En plus de la version normale, inchangée au bit près : `<titre> - voix <Nom> (auto-tune)` en vidéo (mêmes
  pistes de paroles et sous-titres d'origine), en mp3 et en `.lrc`. Fait sur le PC, sans GPU, par x42-autotune (paquet
  `x42-plugins`, recommandé ; filtre `lv2` de ffmpeg) sur la voix sèche, avant la reverb, au même niveau que la version
  normale. Bas : correction lente et partielle, vibrato gardé ; haut : correction totale, effet robotique (deux passes
  au-delà de 80). Gamme détectée sur la musique seule, avec son accord, repli chromatique si elle est peu sûre ;
  `--autotune-gamme` l'impose (`la-mineur`, `do#-majeur`, `Am`…). Hauteur avant et après dans `rapport.json`
  (`autotune`), `autotune_hz` dans `courbes.json`, champ `autotune` de l'événement `sortie`. Sans le greffon, doubler le
  dit et fait la version normale seule ; en parole, seulement sur demande explicite. `--sans-autotune` l'emporte ; avec
  `--remix`, il met la version auto-tune à la corbeille, et un `--remix` sans option la garde à jour.
- **Une voix par chanteur** : `--voix homme:jules,femme:marie` (duo mixte) ou `--voix chanteur1:jules,chanteur2:marie`
  (duo de même genre, chanteurs pris dans l'ordre d'apparition) donne à chaque chanteur sa propre voix cible.
  - Chaque piste de chaque passage (voix principale, chœurs, piste de secours) prend la voix du chanteur qu'on y
    reconnaît, par sa hauteur et son empreinte : quand les deux chantent ensemble, voix principale et chœurs peuvent
    chanter chacun dans sa voix. Une piste incertaine, ou trop faible (un reste du karaoké), prend la voix du passage.
  - Duo mixte annoncé : les chanteurs peuvent se répondre phrase à phrase, et l'empreinte (nettement d'homme, nettement
    de femme) l'emporte sur la hauteur (un chanteur qui monte à 345 Hz).
  - Octave décidée pour chaque couple chanteur → voix cible, d'après le centre de chant de chaque voix.
  - Une seule voix trouvée : tout prend la voix de sa classe, sinon la première, avec un message ; en parole, la
    première voix seule.
  - Sorties « <titre> - voix Jules et Marie.<ext> », `.mp3`, dossier `travail/jules+marie/` (mêmes noms quel que soit
    l'ordre donné) ; `--remix`, `--reprendre`, les paroles, la piste de secours et l'auto-tune suivent.
  - Rapport : voix cibles, chanteurs et décalage de chaque couple, voix de chaque piste sur chaque passage et sa raison,
    passages par voix ; `courbes.json` gagne `voix_cibles` et `voix_par_trame` (format 1 inchangé) ; l'événement
    `sortie` gagne `voix` (la liste des voix).
  - Surcoût mesuré : environ 3 s par session (une référence de plus par moteur, reconnaissance des pistes).
  - `--voix NOM` ne change pas : avec une seule voix, le résultat est le même qu'avant, au bit près.
- Interface, page Doubler : « Une voix pour tous / Une voix par chanteur », duo mixte (Voix d'homme, Voix de femme) ou
  de même genre (Chanteur 1, Chanteur 2).
- Interface, page Doubler et Réglages : auto-tune (interrupteur, intensité de 1 à 100, 70 par défaut, gamme Auto,
  Chromatique ou une tonalité) ; grisé, avec « installez x42-plugins », si `doubler` ne trouve pas le greffon ; défaut
  de chaque doublage écrit par `doubler --config autotune N`.
- Interface, page Résultats : bascule « Auto-tune » (touche T), à la même position, pour le doublage et la voix seule ;
  « Ma voix seule (auto-tune) » dans les pistes séparées, préparée à l'avance comme les autres ; tonalité détectée et
  écart aux notes avant et après ; courbe de la version auto-tune sur la mélodie (menu « œil » ou Réglages).
- Interface, page Résultats : « Voix de chaque passage » sous la frise d'octave (une couleur par voix, bandeau partagé
  quand les deux chantent ensemble) ; « Voix converties seules » au lieu de « Ma voix seule » pour une voix par
  chanteur ; décision par chanteur dans les informations ; remix avec les mêmes voix.
- Interface : la corbeille emporte aussi la version « (auto-tune) » d'une voix (vidéo, mp3, `.lrc`, voix seule
  enregistrée).

### Modifié

- Choix d'octave : un duo mixte annoncé par `--voix homme:…,femme:…` est cherché sans l'épreuve des sections (les
  chanteurs peuvent se répondre phrase à phrase). Sans voix par chanteur, la règle ne change pas.

## [0.4.0] - 2026-11-04

### Ajouté

- Interface : la musique continue en arrière-plan.
  - Un seul lecteur pour toute l'application : lancer une lecture ailleurs (autre résultat, écoute à l'aveugle,
    référence d'une voix, réécoute d'une prise, extrait à doubler) met la précédente en pause ; changer de piste dans
    un résultat reste une bascule à la même position.
  - Quitter la page n'arrête plus la lecture : on retrouve le résultat tel quel (position, piste, lecture ou pause).
    Suivi et visualisations s'arrêtent quand on ne les voit pas.
  - Barre « en cours de lecture » en bas de la fenêtre : image de la vidéo, titre, voix et piste, position,
    lecture/pause, stop, retour au résultat.
  - Fermer la fenêtre pendant une lecture : l'application reste en vie et la musique continue, sur le seul son de la
    piste (1,5 % d'un cœur au lieu de 24 % pour une vidéo 1080p) ; relancer voix-la rouvre la fenêtre telle quelle ;
    l'application quitte à la fin de la lecture, sur un stop, ou après 15 min de pause.
  - MPRIS (org.mpris.MediaPlayer2.voixla) : la lecture dans le menu du haut de GNOME, et les touches multimédia.
- Interface, page Résultats : « Mettre à la corbeille… » sur chaque ligne (menu « ⋮ ») et mode « Sélectionner » pour
  plusieurs doublages, avec une seule confirmation ; même règle que le détail (une voix : le dossier ; plusieurs : les
  fichiers de cette voix) ; la lecture d'un doublage mis à la corbeille s'arrête d'abord.
- Interface : beat seul, ma voix seule et voix d'origine seule se préparent à l'avance : à la fin de chaque doublage,
  même fenêtre fermée ; dès l'ouverture d'un résultat ; au démarrage pour les 5 derniers doublages, quand le poste
  est calme. Avancement affiché, « Réessayer » en cas d'échec.
- Interface, Réglages : « Taille du cache des pistes » (2 Go par défaut) ; les copies du doublage ouvert ou en lecture
  ne sont jamais purgées.

### Corrigé

- Interface : « Ma voix seule » et les autres pistes n'attendent plus derrière les travaux lourds des autres
  sessions. Leurs préparations, légères, ne passent plus par file-attente : elles tournent tout de suite, en priorité
  basse (nice 19, ionice idle), avec un garde-fou mémoire.
- Interface : un résultat quitté sans lecture ferme ses lecteurs (ils restaient ouverts jusqu'à la fermeture de la
  fenêtre).

### Modifié

- Interface, essais : les captures tournent sur un bus de session privé, sans aucun service (outils/bus-essai.conf).

## [0.3.1] - 2026-11-04

### Corrigé

- Interface, page Résultats : « Beat seul », « Ma voix seule » et « Voix d'origine seule » se lisent maintenant sur
  l'image de la vidéo doublée, qui avance avec le son, au lieu de l'image arrêtée. Chaque piste a sa copie vidéo,
  préparée une fois en cache (`~/.cache/voix-la/videos/`, 2 Go au plus) : l'image copiée sans réencodage, le son de la
  piste calé au même échantillon que le mix. Pendant la préparation (7 à 14 s pour une chanson de 4 min, sous nice),
  le son se lit sous l'image arrêtée, puis le lecteur passe sur la vidéo à la même position. Sans vidéo doublée, ou si
  la copie est impossible, l'écoute reste sans image, avec la raison.
- Interface, lecteur : une bascule faite avant que la piste précédente soit prête ne repart plus du début.

### Modifié

- Interface, page Voix : bouton « Ajouter une voix » bien visible à côté du titre (depuis un fichier audio ou vidéo,
  ou au micro), et glisser-déposer d'un fichier sur la page ; le seul « + » de la barre de titre passait inaperçu.

## [0.3.0] - 2026-11-04

### Ajouté

- **Paroles à chaque doublage** : Whisper large-v3 transcrit la voix principale (sinon la voix isolée), phrase
  chantée par phrase chantée, avec la langue de chaque phrase et l'horodatage de chaque mot ; garde-fous contre les
  mots inventés (silences rendus muets, seuils de Whisper, mots hors du chant, boucles, génériques de sous-titres).
  Traduction française ligne à ligne par NLLB-200 (distillé 600M) quand les paroles ne sont pas en français.
  - `travail/<voix>/paroles.json` (format 1), calé sur la vidéo de sortie (`decalage_s`).
  - Pistes de sous-titres « Paroles (<langue>) » et « Paroles (français, traduction) » ajoutées à la vidéo (mov_text
    en mp4, SubRip en mkv, WebVTT en webm), après celles d'origine, qui sont gardées.
  - `<titre> - voix <Nom>.<langue>.srt`, `.fr.srt` et `.lrc` (paroles synchronisées pour les lecteurs de musique).
  - `--sans-paroles` et la clé de configuration `paroles` (`doubler --config paroles oui|non`) ; `--remix` refait
    la vidéo avec les paroles déjà là, sans GPU.
  - L'événement `sortie` donne `paroles`, `srt` et `lrc`.
- **Passages perdus au nettoyage** : un passage que voix principale et chœurs secs ont perdu (souvent un « oooh » de
  fond très réverbéré, jeté par le dereverb) est repris de la voix complète par une troisième piste, « secours »,
  mêmes passages et mêmes décalages, porte ouverte seulement là. Zones dans `rapport.json` (`secours`). Rien de
  perdu : rien ne change.
- `kaggle/secours_local.py` : rejoue cette détection sur le PC, sans GPU, sur un doublage déjà fait.
- `--preparer-outils` prépare aussi Whisper large-v3 et NLLB-200 (environ 5,6 Go de plus).
- Essais `tests/` : détection des passages perdus, garde-fous des paroles, `.srt` et `.lrc`, calage des extraits,
  cas abîmés, mise en vidéo (ffmpeg).
- **Règle d'octave v2.3** : ancres de genre bâties sur un corpus public de parole lue (`octave/ancres.py`, aucune voix
  chantée ni voix cible) ; frontière « hauteur seule » fixe à 281 Hz ; empreinte de femme prise en compte dès 255 Hz.
  Un chanteur à voix haute ou éraillée n'est plus pris pour une femme.
- Interface, page Résultats : choix de ce qu'on écoute à la même position : Doublage, Original, Beat seul, Ma voix
  seule, Voix d'origine seule (touche B : doublage ⇄ original). « Ma voix seule » sonne comme dans le mix : voix sèche
  et réverbération aux gains du rapport, même limiteur, préparée en cache sous nice. Sans image, une piste se lit sous
  l'image arrêtée de la vidéo.
- Interface : « Enregistrer le beat… » et « Enregistrer ma voix seule… », en MP3 ou FLAC, nommés
  `<titre> - voix <Nom> (beat).mp3` et `<titre> - voix <Nom> (voix seule).mp3`.
- Interface : paroles synchronisées sous le lecteur (ligne en cours avec le mot en cours, ligne suivante ; langue
  d'origine, français ou les deux), depuis `travail/<voix>/paroles.json`, sinon les sous-titres de la vidéo doublée.
- Interface : interrupteur « Paroles » dans la page Doubler (`--sans-paroles`) et réglage par défaut
  (`doubler --config paroles oui|non`).
- Interface, écoute à l'aveugle : interrupteur « voix seule » (touche V).

### Modifié

- Interface : sans la vidéo d'origine, l'original se lit d'après `travail/original.wav`, sans image, au lieu de
  désactiver la bascule A/B.
- Interface : le spectrogramme montre la piste écoutée.
- L'estimation de la durée de session compte les paroles.
- En mkv, les pistes de sous-titres ajoutées ne s'affichent pas d'office.

## [0.2.0] - 2026-11-04

### Ajouté

- **Paquet Debian** `voix-la_<version>_all.deb` (Ubuntu 24.04 ou plus récent), construit par `make deb` :
  - commandes `/usr/bin/doubler` et `/usr/bin/voix-la`, code dans `/usr/lib/voix-la/` ;
  - entrée « Voix-là » du menu des applications, icône, pages de manuel `doubler(1)` et `voix-la(1)` ;
  - `scripts/build-deb.sh` vérifie les versions, lance les tests, range le paquet et `SHA256SUMS` dans `dist/`,
    puis passe `lintian`.
- Lanceurs `bin/doubler` et `bin/voix-la` : le code du dépôt, sinon celui du paquet.
- `doubler --version`.
- `VOIXLA_KAGGLE` choisit la commande `kaggle` de `doubler`, comme pour l'interface.
- `doubler --config` affiche la commande `kaggle`, le script du noyau et le fichier des ancres de genre utilisés.

### Modifié

- Les ancres de genre sont cherchées d'abord dans `~/.config/voix-la/ancres_genre.json`, puis dans
  `kaggle/ancres_genre.json` à côté de `doubler.py`.
- L'interface trouve son code, `doubler.py` et le noyau une fois installée dans `/usr/lib/voix-la`.

### Corrigé

- Interface : un doublage fini pouvait rester affiché « interrompu », avec une barre rouge. L'interface voyait
  le processus déjà terminé avant que l'exécuteur n'ait écrit « fini », et ne revenait plus sur cette conclusion.

## [0.1.0] - 2026-11-04

Première version publique.

### Ajouté

- **`doubler`** : remplace la voix d'une vidéo (chanson, duo, rap ou vidéo parlée) par une voix clonée, et rend la
  même vidéo et son audio.
  - Calcul sur le GPU gratuit de Kaggle, dans un jeu de données et un noyau privés.
  - Mix en local, avec ffmpeg et numpy.
  - Plusieurs vidéos dans une seule session, chacune avec son propre extrait (`vidéo@60+40`).
  - Reprise après une coupure réseau (`--reprendre`), avec un suivi qui tolère jusqu'à 3 h de coupure.
  - Verrou commun à la machine, pour ne jamais lancer deux sessions à la fois.
- **Chaîne de chant** : séparation MelBand-Roformer, puis nettoyage de la voix.
  - Le nettoyage sépare la voix principale des chœurs (karaoké) et retire la réverbération.
  - Conversion par YingMusic-SVC (par défaut) ou Seed-VC 44 kHz (`--moteur`), avec repli automatique sur Seed-VC.
  - `--sans-nettoyage` convertit la voix isolée complète.
- **Parole** : conversion Seed-VC 22 kHz.
- **Mode** : choix automatique entre chant et parole. Le rap n'est retenu que sur un fond musical tonal.
- **Règle d'octave** : un seul décalage par chanteur, décidé d'abord par la hauteur.
  - Une empreinte de voix facultative départage la zone ambiguë.
  - Les duos sont retenus à quatre conditions, avec des changements placés aux pauses.
- **Mix v2** :
  - suivi des nuances de la voix d'origine ;
  - dé-esseur ;
  - réverbération reprise de la voix d'origine ;
  - limiteur sur la crête vraie à −1 dBTP.

  `--mix-v1` garde l'ancien mix. `--remix` refait le mix sans repasser par le GPU.
- **Transport FLAC** 24 bits, dans les deux sens, avec un gain connu.
- **Sorties de chaque doublage** :
  - le rapport détaillé `rapport.json` ;
  - les courbes de mélodie `courbes.json` ;
  - des événements JSONL (`--evenements`) pour suivre le travail depuis un autre programme.
- **Configuration** dans `~/.config/voix-la/config.json` (`--config`) : compte Kaggle, dossier de données, moteur et voix par défaut.
- **Interface graphique** GTK4 et libadwaita (`voix-la`) :
  - voix, doublages, travaux, résultats et état de la machine ;
  - écoute à l'aveugle ;
  - bascule original ⇄ doublé à la même position ;
  - courbe de mélodie ; en option, spectrogramme, forme d'onde et vu-mètre ;
  - lanceur, entrée de menu et icône (`interface/installer.sh`).
- **Banc d'essai** (`banc/`) : compare plusieurs chaînes de conversion sur les mêmes extraits, avec des mesures
  (justesse, intelligibilité, ressemblance du timbre, aigus) et une écoute à l'aveugle.
- **Outils de mise au point** de la règle d'octave (`octave/`) : rejouer la décision sur des rapports existants, sans GPU.

### Corrigé

- La musique seule gardait la voix d'origine. Avec ffmpeg 6.1.1, `amix` ignore le signe des poids, si bien que la
  voix d'origine restait 6 dB au-dessus. La soustraction se fait maintenant en numpy, avec trois garde-fous.
- Les extraits de fichiers mkv commençaient par une image figée.
- Le limiteur décalait le son de 5 ms.
- Interface :
  - le décodage vidéo matériel Intel (VA-API) faisait planter la lecture. Le décodage est maintenant logiciel par défaut ;
    `VOIXLA_DECODAGE_MATERIEL=1` remet le décodage matériel ;
  - les essais automatiques laissaient le son de l'application coupé.

[Non publié]: https://github.com/mawena/Voix-la/compare/v0.33.1...HEAD
[0.33.1]: https://github.com/mawena/Voix-la/compare/v0.33.0...v0.33.1
[0.33.0]: https://github.com/mawena/Voix-la/compare/v0.32.0...v0.33.0
[0.32.0]: https://github.com/mawena/Voix-la/compare/v0.31.0...v0.32.0
[0.31.0]: https://github.com/mawena/Voix-la/compare/v0.30.0...v0.31.0
[0.30.0]: https://github.com/mawena/Voix-la/compare/v0.29.0...v0.30.0
[0.29.0]: https://github.com/mawena/Voix-la/compare/v0.28.3...v0.29.0
[0.28.3]: https://github.com/mawena/Voix-la/compare/v0.28.2...v0.28.3
[0.28.2]: https://github.com/mawena/Voix-la/compare/v0.28.1...v0.28.2
[0.28.1]: https://github.com/mawena/Voix-la/compare/v0.28.0...v0.28.1
[0.28.0]: https://github.com/mawena/Voix-la/compare/v0.27.0...v0.28.0
[0.27.0]: https://github.com/mawena/Voix-la/compare/v0.26.2...v0.27.0
[0.26.2]: https://github.com/mawena/Voix-la/compare/v0.26.1...v0.26.2
[0.26.1]: https://github.com/mawena/Voix-la/compare/v0.26.0...v0.26.1
[0.26.0]: https://github.com/mawena/Voix-la/compare/v0.25.0...v0.26.0
[0.25.0]: https://github.com/mawena/Voix-la/compare/v0.24.2...v0.25.0
[0.21.1]: https://github.com/mawena/Voix-la/compare/v0.21.0...v0.21.1
[0.21.0]: https://github.com/mawena/Voix-la/compare/v0.20.2...v0.21.0
[0.20.2]: https://github.com/mawena/Voix-la/compare/v0.20.1...v0.20.2
[0.20.1]: https://github.com/mawena/Voix-la/compare/v0.20.0...v0.20.1
[0.20.0]: https://github.com/mawena/Voix-la/compare/v0.19.0...v0.20.0
[0.19.0]: https://github.com/mawena/Voix-la/compare/v0.18.0...v0.19.0
[0.18.0]: https://github.com/mawena/Voix-la/compare/v0.17.2...v0.18.0
[0.17.2]: https://github.com/mawena/Voix-la/compare/v0.17.1...v0.17.2
[0.17.1]: https://github.com/mawena/Voix-la/compare/v0.17.0...v0.17.1
[0.17.0]: https://github.com/mawena/Voix-la/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/mawena/Voix-la/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/mawena/Voix-la/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/mawena/Voix-la/compare/v0.13.0...v0.14.0
[0.13.0]: https://github.com/mawena/Voix-la/compare/v0.12.0...v0.13.0
[0.12.0]: https://github.com/mawena/Voix-la/compare/v0.11.1...v0.12.0
[0.11.1]: https://github.com/mawena/Voix-la/compare/v0.11.0...v0.11.1
[0.11.0]: https://github.com/mawena/Voix-la/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/mawena/Voix-la/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/mawena/Voix-la/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/mawena/Voix-la/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/mawena/Voix-la/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/mawena/Voix-la/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/mawena/Voix-la/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/mawena/Voix-la/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/mawena/Voix-la/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/mawena/Voix-la/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/mawena/Voix-la/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/mawena/Voix-la/releases/tag/v0.1.0
