#!/usr/bin/python3
"""doubler (Voix-là) : remplace la voix d'une vidéo par une voix clonée (YingMusic-SVC, Seed-VC ; GPU gratuit de Kaggle).

  doubler <vidéo> [<vidéo>…] [--voix NOM | --voix homme:NOM,femme:NOM | --voix chanteur1:NOM,…,chanteur6:NOM
                              | --voix personne1:NOM,…,personne6:NOM]
          [--comparer NOM,NOM[,NOM…]]
          [--mode auto|chant|parole] [--octave auto|0|-12|+12] [--transposer auto|non|N] [--pas 30]
          [--moteur yingmusic|seedvc] [--affinee auto|oui|non] [--sans-nettoyage] [--sans-paroles] [--gpu auto|1|2] [--voix-db 4] [--reverb-db -13]
          [--mix-v1] [--pistes-audio toutes|doublage]
          [--autotune [N]] [--autotune-gamme auto|chromatique|la-mineur…] [--sans-autotune]
          [--debut S --duree S] [--remix] [--sortie DIR] [--comparer-pas 50] [--donnees DIR] [--evenements FICHIER]
  doubler --ajouter-voix <nom> <enregistrement>      ajoute une voix (n'importe quel audio ou vidéo)
  doubler --voix-depuis <doublage> <nom> [--chanteur N]   garde comme voix la voix d'un chanteur d'un doublage fini
  doubler --voix-liste [--json]                      voix disponibles
  doubler --config [CLE VALEUR]                      affiche la configuration, ou écrit une clé
  doubler --reprendre                                finit une session Kaggle ou Runpod interrompue (sans GPU)
  doubler --nettoyer-runpod                          supprime les pods Runpod voix-la-… restants
  doubler … --calcul kaggle|modal|runpod|auto        où tourne le GPU (clé « calcul » ; défaut kaggle)
  doubler "clip.mp4@60+40" "film.mkv@1:10+35"        un extrait propre à chaque vidéo d'un lot
  doubler chanson.mp3 [--debut S --duree S]          un fichier audio seul (mp3, wav, flac, m4a, ogg, opus…)

Les vidéos données ensemble partent dans UNE seule session Kaggle (installation payée une fois) :
  1. sur le PC, le son de chaque vidéo est extrait (44,1 kHz stéréo flottant ; extrait calé sur une image clé avec
     --debut/--duree), puis envoyé en FLAC 16 bits (crête ramenée à -1 dBFS par un gain connu, retiré sur Kaggle) ;
  2. sur Kaggle (jeu de données et noyau privés), un seul noyau GPU sépare chaque voix, choisit le mode et la hauteur
     (en chant, un décalage d'octave par chanteur), et convertit (kaggle/doubler_kaggle.py) ; la voix isolée revient
     elle aussi en FLAC. En chant, la voix est d'abord nettoyée (voix principale et chœurs séparés, reverb d'origine
     retirée), puis convertie par YingMusic-SVC (--moteur seedvc : Seed-VC 44 kHz ; --sans-nettoyage : la voix isolée
     complète, comme avant, plus rapide) ; un passage perdu au nettoyage (voix de fond prise pour de la reverb) est
     repris de la voix complète ; en parole, Seed-VC 22 kHz sur la voix isolée complète. Paroles (sauf --sans-paroles
     ou doubler --config paroles non) : Whisper large-v3 sur la voix principale, horodatées par mot, et traduction
     française (NLLB-200) quand elles ne sont pas en français. La machine Kaggle (NvidiaTeslaT4) a deux cartes T4 : le
     nettoyage et YingMusic-SVC (et la séparation d'un lot) s'y partagent le travail, sans changer le résultat (--gpu 1 :
     une carte, comme avant ; une machine à une seule carte : repli automatique) ;
  3. de retour sur le PC : mixage puis remise sur chaque vidéo, image et sous-titres d'origine copiés sans réencodage,
     paroles ajoutées en pistes de sous-titres. Mixage v2 (défaut) : la voix suit les nuances de la voix d'origine (gain
     par fenêtres de 10 ms, lissé sur 150 ms, borné à ±6 dB, seulement là où les deux voix chantent), « s » adoucis
     (dé-esseur), voix +4 dB et reverb -13 dB en chant ; parole sans reverb. --mix-v1 : l'ancien mixage.
Sorties : <sortie>/<titre>/<titre> - voix <Nom>.<conteneur d'origine> et .mp3, .<langue>.srt, .fr.srt (traduction) et
.lrc (paroles synchronisées, à côté du mp3) ; travail/ (son d'origine, voix isolée, reste) et travail/<voix>/ (voix
convertie, rapport.json avec les temps de chaque étape, paroles.json). La vidéo a cinq pistes audio, calées entre elles
et sur l'image : Doublage (la première, seule jouée par défaut), Original, Beat seul, Voix convertie seule (telle
qu'elle sonne dans le mix) et Voix d'origine seule ; --pistes-audio doublage (clé « pistes_audio ») : le doublage seul.
Leur étiquette de langue est celle des paroles reconnues (la plus chantée, si la chanson en mêle deux), sinon celle du
son d'origine. --remix refait seulement le mixage et la remise sur la vidéo, paroles et pistes audio comprises. Seuls
le son des vidéos et la référence de la voix choisie partent sur Kaggle.
Transposition de la chanson (chant ; --transposer auto|non|N, clé « transposer » de la configuration) : ses proches ne
reconnaissent la voix cible que lorsqu'elle chante près de sa zone naturelle. Une chanson hors de cette zone est donc
transposée EN ENTIER, musique comprise, comme un changement de tonalité au karaoké. Le noyau choisit un seul nombre entier
de demi-tons pour toute la chanson (le plus petit possible, au plus ±5), qui range au mieux la voix convertie dans la zone
de la voix cible (tessiture.json de son dossier, sinon 2 x sa hauteur de parole ±4 demi-tons) ; chaque voix reçoit ce
décalage plus son octave (-12, 0 ou +12, comme avant ; --octave la force). Un duo (une voix par chanteur) : un seul
décalage, qui minimise l'écart total des deux voix à leur zone. Parole : jamais. Sur le PC, la musique seule est transposée
par Rubber Band R3 (paquet librubberband2) avant le mixage, à durée exacte, gardée dans travail/instrumental_transpose_<N>.wav
(--remix la réutilise) ; le doublage et « Beat seul » sont sur la musique transposée, « Original » et « Voix d'origine
seule » ne le sont jamais. Sans Rubber Band : avertissement, pas de transposition, octave seule. La décision (décalage,
octave par chanteur, médianes avant et après, zone, raison) est dans rapport.json (« transposition ») et affichée à la fin.
--remix suit la décision déjà prise : --transposer non ne peut pas changer la voix sans reconvertir (message, sans erreur).
Une voix par chanteur (--voix homme:A,femme:B pour un duo mixte, chanteur1:A,chanteur2:B[,chanteur3:C…, jusqu'à 6] pour des
chanteurs de même genre) : chaque piste de chaque passage (voix principale, chœurs, secours) prend la voix du chanteur qu'on y
reconnaît, l'octave se décide pour chaque couple chanteur -> voix ; sorties <titre> - voix A et B.<ext> (A, B et C…),
travail/A+B/. Une voix par personne (--voix personne1:A,personne2:B[,… jusqu'à 6]) : en chant comme chanteurN ; en parole
(film, interview, sketch), le noyau repère qui parle et quand (empreintes de voix CAMPPlus sur des fenêtres glissantes,
regroupées en N personnes dans l'ordre d'apparition) et chaque personne prend sa voix (Seed-VC 22 kHz). Avec plus de
deux voix, --versions-duo vaut utiles par défaut (toutes : N fois la conversion).
Un fichier audio seul (mp3, wav, flac, m4a, ogg, opus… : tout fichier sans image ; la pochette jointe d'un mp3 n'en est
pas une) suit la même chaîne, sans image : pas de remise sur la vidéo, la sortie est <titre> - voix <Nom>.mp3 (320 kbps)
avec .lrc, paroles/*.srt (si les paroles sont demandées) et travail/ comme pour une vidéo (son d'origine, beat seul,
voix d'origine, voix convertie, rapport.json). --debut/--duree coupent exactement où on le demande (pas d'image clé),
--remix et --reprendre fonctionnent comme pour une vidéo, --pistes-audio n'a pas d'objet, l'auto-tune donne son mp3 et son
.lrc. Le dossier de sortie porte le nom du fichier : un mp3 et une vidéo de même nom se partageraient le même dossier.
Comparer des voix (--comparer A,B,C, avec --debut/--duree pour un extrait) : le même extrait est doublé dans chaque voix
en UNE seule session Kaggle. Envoi, démarrage, séparation, nettoyage et paroles ne sont payés qu'une fois ; seule la
conversion est refaite pour chaque voix (les morceaux de toutes les voix se partagent les deux GPU). Une sortie complète
par voix, côte à côte dans le dossier de la vidéo (<titre> - voix A.<ext>, <titre> - voix B.<ext>…, travail/A/,
travail/B/…) et comparaison.json qui les réunit ; --remix refait chacune. Chaque voix chante toute la chanson : pas de
--voix ni de voix par chanteur avec --comparer.
Auto-tune (--autotune [N], de 0 à 100, 70 sans valeur ; clé « autotune » de la configuration, 0 ou absente : désactivé) :
en plus de la version normale, inchangée, <titre> - voix <Nom> (auto-tune).<conteneur>, .mp3 et .lrc, faits sur le PC
par x42-autotune (paquet x42-plugins, filtre lv2 de ffmpeg) sur la voix sèche, avant la reverb, dans la gamme détectée
sur la musique seule (--autotune-gamme). Bas : notes juste rendues plus justes ; haut : effet robotique, sauts de note.
Données (voix/, sorties/) : --donnees, sinon $VOIXLA_DONNEES, sinon « donnees » de ~/.config/voix-la/config.json,
sinon ~/Music/Voix-là. Voix par défaut : « voix » du même fichier (doubler --config voix NOM), sinon la seule voix de
<données>/voix. Compte Kaggle : « kaggle.compte » (doubler --config kaggle.compte <nom>) ; moteur du chant par
défaut : « moteur » (doubler --config moteur seedvc), sinon yingmusic. Pistes audio de la vidéo : « pistes_audio »
(toutes, défaut, ou doublage). Cartes GPU : « gpu » (auto, 1 ou 2) ; machine Kaggle : « kaggle.machine »
(NvidiaTeslaT4 par défaut : GPU T4 x2). Commande kaggle : $VOIXLA_KAGGLE, sinon ~/kaggle-venv/bin/kaggle. Ancres de
genre (facultatives) : ~/.config/voix-la/ancres_genre.json, sinon kaggle/ du dépôt.
Calcul ailleurs que sur Kaggle (--calcul, clé « calcul », voir calcul.py) : le MÊME noyau tourne sur Modal (application
éphémère, carte « modal.gpu », L4 par défaut ; modèles publics dans le volume « voix-la-modeles », préparés par
doubler --calcul modal --preparer-outils) ou sur un pod Runpod RTX 4090 (payant : seulement avec --calcul runpod ; pod
« voix-la-… » toujours supprimé : finally, minuterie dans le pod, doubler --nettoyer-runpod). auto : Kaggle d'abord, puis
Modal si Kaggle n'est pas disponible (la version Kaggle restée en file est à annuler sur le site : le lien est donné).
La référence de la voix et le son ne sont gardés ni sur Modal ni sur Runpod : envoyés pour le calcul, effacés à la fin.
Durée et coût estimés (en dollars) selon la carte. --reprendre : Runpod se reprend (pod suivi puis supprimé) ; une session
Modal interrompue est perdue (l'application s'arrête avec le PC) et close proprement.
YingMusic-SVC : code MIT, poids CC BY-NC 4.0, donc usage personnel et non commercial seulement.
"""
import argparse
import base64
import datetime
import fcntl
import hashlib
import importlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VERSION = "0.33.0"
# Dossier du code : le dépôt, ou /usr/lib/voix-la une fois le paquet installé (/usr/bin/doubler lance ce fichier)
DEPOT = Path(__file__).resolve().parent
SCRIPT_NOYAU = DEPOT / 'kaggle' / 'doubler_kaggle.py'   # le noyau envoyé à Kaggle
# Commande kaggle, absente du paquet : $VOIXLA_KAGGLE, sinon l'environnement Python dédié (README, Prérequis)
KAGGLE = (Path(os.environ['VOIXLA_KAGGLE']).expanduser() if os.environ.get('VOIXLA_KAGGLE')
          else Path.home() / 'kaggle-venv/bin/kaggle')
JETON = Path.home() / '.kaggle/access_token'
CONFIG = Path.home() / '.config' / 'voix-la' / 'config.json'
DONNEES_DEFAUT = Path.home() / 'Music' / 'Voix-là'
# Identifiants Kaggle : <compte>/<nom>, compte lu dans CONFIG (jamais dans le code : le dépôt est public)
KAGGLE_DEFAUTS = {'jeu': 'doublage-voix-entrees', 'noyau': 'doublage-voix-gpu',
                  'outils': 'doublage-outils'}   # outils : wheels, Seed-VC, poids des modèles (doubler --preparer-outils)
# Machine Kaggle demandée à l'envoi du noyau (kernel-metadata.json, machine_shape) : « NvidiaTeslaT4 » est la machine
# « GPU T4 x2 », deux cartes T4 de 16 Go (doc. de la CLI kaggle, kernels_metadata.md ; vérifié par nvidia-smi -L sur un
# noyau privé le 05/11/2026). Le quota GPU hebdomadaire se compte en heures de session, pas en heures par carte.
MACHINE_DEFAUT = 'NvidiaTeslaT4'
MACHINE_SYNTAXE = r'[A-Za-z][A-Za-z0-9]{1,39}'
GPU_CHOIX = ('auto', '1', '2')   # cartes utilisées par le noyau ; auto : toutes celles de la machine, deux au plus
# Pistes audio de la vidéo doublée : toutes (le doublage, en premier et seul par défaut, puis l'original, le beat seul,
# la voix convertie seule et la voix d'origine seule) ou doublage (lui seul, comme avant le 05/11/2026)
PISTES_AUDIO = ('toutes', 'doublage')
PISTES_AUDIO_DEFAUT = 'toutes'
CALCULS = ('kaggle', 'modal', 'runpod', 'auto')   # où tourne le noyau GPU (calcul.py) ; défaut : Kaggle, comme avant
CALCUL_DEFAUT = 'kaggle'
ATTENTE_FILE_MIN_DEFAUT = 20   # calcul auto : file « queued » de Kaggle tolérée avant de passer à Modal
NOMS_CALCUL = {'kaggle': 'Kaggle', 'modal': 'Modal', 'runpod': 'Runpod'}
CLES_CONFIG = {'autotune':'intensité de l\'auto-tune à chaque doublage, de 0 (désactivé, défaut) à 100',
               'calcul': 'où tourne le GPU : kaggle (défaut), modal, runpod (payant, jamais automatique) ou auto (Kaggle '
                         'd\'abord, puis Modal si Kaggle n\'est pas disponible)',
               'donnees': 'dossier des données (voix/, sorties/)',
               'affinee': 'voix affinée sur le chant (voir affiner) : auto (défaut : seulement si « affinage_pret » est vrai), '
                          'oui (toujours, pour une voix qui en a une) ou non',
               'affinage_pret': 'oui quand l\'affinage a été jugé bon à l\'écoute (active la voix affinée en mode auto et le '
                                'bouton de l\'interface) ; non par défaut',
               'envoi_flac': 'son envoyé à Kaggle en FLAC 16 bits (défaut) ou 24 bits (comme avant le 06/11/2026)',
               'gpu': 'cartes GPU utilisées par le noyau : auto (défaut : les deux T4 de la machine, une seule si elle '
                      'n\'en a qu\'une), 1 (une carte, comme avant) ou 2',
               'kaggle.compte': 'compte Kaggle (nom d\'utilisateur)',
               'kaggle.attente_file_min': 'calcul auto : minutes de file « queued » sur Kaggle avant de passer à Modal '
                                          '(défaut : 20)',
               'kaggle.jeu': 'jeu de données privé des entrées',
               'kaggle.machine': f'machine Kaggle demandée à l\'envoi du noyau (défaut : {MACHINE_DEFAUT}, GPU T4 x2)',
               'kaggle.noyau': 'noyau GPU privé du doublage',
               'kaggle.outils': 'noyau privé des outils préparés',
               'modal.gpu': 'carte GPU de Modal : liste de repli « B200,H200,H100 » (défaut : la plus rapide libre, 3,95 à '
                            '6,25 $/h), ou une seule carte : H100, A100-80GB, L40S, A10, L4… ; « L4:2 » pour deux cartes',
               'modal.plafond_usd': 'plafond d\'une session Modal en dollars (défaut : 8) : la durée du conteneur est '
                                    'bornée en conséquence, et une session estimée au-delà n\'est pas lancée',
               'moteur': 'moteur de conversion du chant : yingmusic (défaut), seedvc ou elevenlabs (API, clé sur l\'hôte, crédits '
                         'vérifiés avant chaque travail)',
               'paroles': 'paroles à chaque doublage (transcription, traduction française, sous-titres) : oui (défaut) '
                          'ou non',
               'pistes_audio': 'pistes audio de la vidéo doublée : toutes (défaut : doublage, original, beat seul, voix '
                               'convertie seule, voix d\'origine seule ; le doublage par défaut) ou doublage (lui seul)',
               'runpod.duree_max_min': 'minuterie du pod Runpod : minutes avant qu\'il se supprime seul (défaut : 90, '
                                       'relevée si la session estimée est plus longue)',
               'runpod.gpu': 'identifiant de la carte du pod Runpod (défaut : « NVIDIA GeForce RTX 4090 »)',
               'versions_duo': 'une voix par chanteur : chaque passage converti dans les deux voix pour corriger qui chante '
                               "quoi au remix : toutes (défaut), utiles (passages incertains, voisins d'un changement de "
                               'voix, chantés ensemble) ou non',
               'transposer': 'transposition de la chanson pour la tessiture de la voix cible : auto (défaut), non, ou un '
                             'nombre entier de demi-tons',
               'voix': 'voix cible par défaut, un dossier de <données>/voix (sinon la seule voix présente)'}
OUI = {'oui', 'o', 'yes', 'y', 'true', 'vrai', '1', 'on'}
NON = {'non', 'n', 'no', 'false', 'faux', '0', 'off'}
NOM_VOIX = r'[a-z0-9][a-z0-9_-]{0,39}'   # nom d'une voix : celui de son dossier
MOTEURS = ('yingmusic', 'seedvc')   # chant ; la parole passe toujours par Seed-VC 22 kHz
MOTEURS_TOUS = MOTEURS + ('elevenlabs',)   # elevenlabs : noyau en yingmusic, puis conversion par l'API depuis l'hôte
AFFINEES = ('auto', 'oui', 'non')   # voix affinée sur le chant (affiner) : auto = seulement si « affinage_pret » est vrai
AFFINEE_DEFAUT = 'auto'
MOTEUR_DEFAUT = 'yingmusic'         # gagnant du banc d'essai du 04/11/2026 (mesures et écoute à l'aveugle)
# Fixés par configurer() et configurer_kaggle() au lancement, d'après les options, l'environnement et CONFIG
DONNEES = DONNEES_DEFAUT
SORTIES = DONNEES_DEFAUT / 'sorties'
VOIX = DONNEES_DEFAUT / 'voix'   # une voix = un dossier (reference.wav, voix.json)
JEU = NOYAU = OUTILS = None
MACHINE = MACHINE_DEFAUT   # configurer_kaggle() : clé « kaggle.machine » de CONFIG
VOIX_DEFAUT = None   # voix_par_defaut() : clé « voix » de CONFIG, sinon la seule voix de VOIX
VOIX_DEFAUT_SOURCE = None
FACTEUR_CHANT = 2.0   # centre de chant d'une voix ≈ 2 x sa hauteur de parole (ex. 100 Hz -> 200 Hz ; frontière 0/-12 à 1,41 x ce centre)
# Réglages du noyau : ceux validés à l'écoute d'une chanson (modèle chant, cfg 0.7, référence à -26 LUFS) et ceux
# du choix du mode et de la hauteur (calibrés sur une chanteuse seule, un faux duo, et de la parole ; voir README)
NOYAU_REGLAGES = {
    'cfg': 0.7, 'fp16': True, 'pad_s': 0.25, 'fondu_s': 0.06, 'graine': 1234, 'modele_parole': 'parole22k',
    'seuil_tonalite': 0.35, 'seuil_reste_db': -12, 'seuil_tenue': 0.12, 'voix_dense': 0.6,
    'voise_min_s': 0.8, 'centre_homme_hz': 250, 'centre_femme_hz': 420,
    'sil_parole': 0.2,
    'paroles_bilingue': True,   # paroles : phrases ambiguës (refrain mêlant deux langues) essayées dans leurs deux langues
    'nettoyage_recouvrement': 4,   # recouvrement des Roformer du nettoyage (banc : 8, deux fois plus lent)
}
# Facultatif, jamais publié : empreintes CAMPPlus moyennes (192 nombres) d'une voix d'homme et d'une voix de femme
# chantées, {"homme": […], "femme": […]} ; sans lui, la décision d'octave se passe d'empreinte (voir lire_ancres).
# Cherché d'abord à côté de la configuration (paquet installé), puis dans le dépôt (installation de développement)
ANCRES = (CONFIG.parent / 'ancres_genre.json', DEPOT / 'kaggle' / 'ancres_genre.json')
CONTENEURS = {   # extension -> (codec audio, options, sous-titres copiables)
    '.mp4': (['-c:a', 'aac', '-b:a', '256k'], ['-movflags', '+faststart'], {'mov_text'}),
    '.m4v': (['-c:a', 'aac', '-b:a', '256k'], ['-movflags', '+faststart'], {'mov_text'}),
    '.mov': (['-c:a', 'aac', '-b:a', '256k'], ['-movflags', '+faststart'], {'mov_text'}),
    '.mkv': (['-c:a', 'aac', '-b:a', '256k'], [], {'subrip', 'ass', 'ssa', 'webvtt', 'text', 'hdmv_pgs_subtitle',
                                                   'dvd_subtitle', 'dvb_subtitle'}),
    '.webm': (['-c:a', 'libopus', '-b:a', '192k'], [], {'webvtt'}),
}


def dire(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def abrege(chemin):
    """Chemin sous le dossier personnel écrit « ~/… » (aide de la commande)."""
    try:
        return '~/' + str(Path(chemin).relative_to(Path.home()))
    except ValueError:
        return str(chemin)


# --- Configuration et dossier des données -----------------------------------------------------------------------------

SECRETS = re.compile(r'jeton|token|secret|password|mot.?de.?passe|(^|[._])(cle|clé|key)($|[._])', re.I)


def lire_config():
    try:
        conf = json.loads(CONFIG.read_text())
    except FileNotFoundError:
        return {}
    except ValueError as e:
        raise SystemExit(f'{CONFIG} illisible ({e}) : corriger le JSON, ou l\'effacer et refaire doubler --config …')
    if not isinstance(conf, dict):
        raise SystemExit(f'{CONFIG} : un objet JSON est attendu ({{"kaggle": {{"compte": "…"}}}})')
    return conf


def valeur_config(conf, cle):
    for morceau in cle.split('.'):
        if not isinstance(conf, dict) or morceau not in conf:
            return None
        conf = conf[morceau]
    return conf


def ecrire_config(cle, valeur):
    """Écrit une clé connue (« kaggle.compte » -> {"kaggle": {"compte": …}}) ; écriture atomique, autres clés gardées."""
    if cle not in CLES_CONFIG:
        raise SystemExit(f'clé inconnue : {cle} (clés : {", ".join(CLES_CONFIG)})')
    if cle == 'donnees':
        valeur = str(Path(valeur).expanduser().resolve())
    if cle == 'moteur' and valeur not in MOTEURS_TOUS:
        raise SystemExit(f'moteur inconnu : {valeur} (moteurs : {", ".join(MOTEURS_TOUS)})')
    if cle == 'gpu':
        valeur = str(valeur).strip().lower()
        if valeur not in GPU_CHOIX:
            raise SystemExit(f'gpu : auto, 1 ou 2 attendu (reçu : {valeur})')
    if cle == 'calcul':
        valeur = str(valeur).strip().lower()
        if valeur not in CALCULS:
            raise SystemExit(f'calcul : {", ".join(CALCULS)} attendu (reçu : {valeur})')
    if cle in ('modal.gpu', 'runpod.gpu'):
        try:
            charger_calcul().lire_gpu(valeur, cle.split('.')[0])
        except ValueError as e:
            raise SystemExit(f'{cle} : {e}') from None
        valeur = str(valeur).strip()
    if cle == 'modal.plafond_usd':
        try:
            valeur = float(str(valeur).strip().replace(',', '.'))
            if not 0.5 <= valeur <= 30:
                raise ValueError
        except ValueError:
            raise SystemExit(f'{cle} : un montant en dollars entre 0,5 et 30 attendu (reçu : {valeur})') from None
    if cle in ('kaggle.attente_file_min', 'runpod.duree_max_min'):
        try:
            valeur = int(str(valeur).strip())
            if not 1 <= valeur <= 24 * 60:
                raise ValueError
        except ValueError:
            raise SystemExit(f'{cle} : un nombre entier de minutes (1 à 1440) attendu (reçu : {valeur})') from None
    if cle == 'pistes_audio':
        valeur = str(valeur).strip().lower()
        if valeur not in PISTES_AUDIO:
            raise SystemExit(f'pistes_audio : toutes ou doublage attendu (reçu : {valeur})')
    if cle == 'versions_duo':
        valeur = str(valeur).strip().lower()
        if valeur not in VERSIONS_DUO:
            raise SystemExit(f"versions_duo : {', '.join(VERSIONS_DUO)} attendu (reçu : {valeur})")
    if cle == 'envoi_flac':
        valeur = str(valeur).strip().lower().removesuffix('bits').strip()
        if valeur not in ENVOI_FLAC:
            raise SystemExit(f'envoi_flac : 16 ou 24 attendu (reçu : {valeur})')
        valeur = int(valeur)
    if cle == 'affinee':
        valeur = str(valeur).strip().lower()
        if valeur not in AFFINEES:
            raise SystemExit(f'affinee : {", ".join(AFFINEES)} attendu (reçu : {valeur})')
    if cle == 'affinage_pret':
        booleen = oui_non(valeur)
        if booleen is None:
            raise SystemExit(f'affinage_pret : oui ou non attendu (reçu : {valeur})')
        valeur = booleen
    if cle == 'transposer':
        try:
            valeur = lire_transposer(valeur)
        except ValueError as e:
            raise SystemExit(f'transposer : {e}') from None
    if cle == 'kaggle.machine' and not re.fullmatch(MACHINE_SYNTAXE, valeur):
        raise SystemExit(f'kaggle.machine : nom de machine Kaggle attendu, par exemple {MACHINE_DEFAUT} (reçu : {valeur})')
    if cle == 'voix' and not re.fullmatch(NOM_VOIX, valeur):
        raise SystemExit(f'nom de voix invalide : {valeur} (minuscules, chiffres, - ou _ ; ex. marie, jean-b)')
    if cle == 'paroles':
        booleen = oui_non(valeur)
        if booleen is None:
            raise SystemExit(f'paroles : oui ou non attendu (reçu : {valeur})')
        valeur = booleen
    if cle == 'autotune':
        try:
            valeur = intensite_autotune(valeur)
        except ValueError as e:
            raise SystemExit(f'autotune : {e} ; 0 le désactive') from None
    conf = lire_config()
    d = conf
    *chemin, fin = cle.split('.')
    for morceau in chemin:
        if not isinstance(d.get(morceau), dict):
            d[morceau] = {}
        d = d[morceau]
    d[fin] = valeur
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_name(CONFIG.name + '.tmp')
    tmp.write_text(json.dumps(conf, ensure_ascii=False, indent=1) + '\n')
    os.replace(tmp, CONFIG)
    print(f'{cle} = {valeur}  ({CONFIG})')
    if cle == 'voix' and not (VOIX / valeur / 'voix.json').exists():
        print(f'attention : pas (encore) de voix {valeur} dans {VOIX} (ajouter : doubler --ajouter-voix {valeur} <enregistrement>)')


def oui_non(valeur):
    """oui / non (et true, false, 1, 0…) -> True / False ; un booléen JSON tel quel ; None si ce n'est ni l'un ni l'autre."""
    if isinstance(valeur, bool):
        return valeur
    v = str(valeur).strip().lower()
    return True if v in OUI else False if v in NON else None


def paroles_config(conf):
    """Clé « paroles » de la configuration (vrai par défaut ; une valeur illisible compte comme vrai, avec un avis)."""
    v = valeur_config(conf, 'paroles')
    if v is None:
        return True
    b = oui_non(v)
    if b is None:
        dire(f'attention : « paroles » de {CONFIG} illisible ({v!r}) : paroles gardées (doubler --config paroles oui|non)')
        return True
    return b


def gpu_config(conf):
    """Clé « gpu » de la configuration : auto (défaut), 1 ou 2 ; une valeur illisible compte comme auto, avec un avis."""
    v = valeur_config(conf, 'gpu')
    if v is None:
        return 'auto'
    v = str(v).strip().lower()
    if v not in GPU_CHOIX:
        dire(f'attention : « gpu » de {CONFIG} illisible ({v!r}) : auto (doubler --config gpu auto|1|2)')
        return 'auto'
    return v


def pistes_audio_config(conf):
    """Clé « pistes_audio » de la configuration : toutes (défaut) ou doublage ; une valeur illisible compte comme
    toutes, avec un avis."""
    v = valeur_config(conf, 'pistes_audio')
    if v is None:
        return PISTES_AUDIO_DEFAUT
    v = str(v).strip().lower()
    if v not in PISTES_AUDIO:
        dire(f'attention : « pistes_audio » de {CONFIG} illisible ({v!r}) : {PISTES_AUDIO_DEFAUT} '
             '(doubler --config pistes_audio toutes|doublage)')
        return PISTES_AUDIO_DEFAUT
    return v


def charger_calcul(nom='calcul'):
    """Un module des moyens de calcul (calcul, calcul_modal, calcul_runpod), à côté de ce fichier : importé à la demande,
    sans rien lancer (l'interface charge ce fichier sans le mettre dans sys.path)."""
    if str(DEPOT) not in sys.path:
        sys.path.insert(0, str(DEPOT))
    return importlib.import_module(nom)


def calcul_config(conf):
    """Clé « calcul » : kaggle (défaut), modal, runpod ou auto ; une valeur illisible compte comme kaggle, avec un avis."""
    v = valeur_config(conf, 'calcul')
    if v is None:
        return CALCUL_DEFAUT
    v = str(v).strip().lower()
    if v not in CALCULS:
        dire(f'attention : « calcul » de {CONFIG} illisible ({v!r}) : {CALCUL_DEFAUT} (doubler --config calcul '
             f'{"|".join(CALCULS)})')
        return CALCUL_DEFAUT
    return v


def entier_config(conf, cle, defaut, mini=1, maxi=24 * 60):
    v = valeur_config(conf, cle)
    if v is None:
        return defaut
    try:
        n = int(str(v).strip())
        if mini <= n <= maxi:
            return n
    except ValueError:
        pass
    dire(f'attention : « {cle} » de {CONFIG} illisible ({v!r}) : {defaut}')
    return defaut


def plafond_modal(conf, calcul):
    """Plafond en dollars d'une session Modal (« modal.plafond_usd », entre 0,5 et 30 $), avec son défaut."""
    v = valeur_config(conf, 'modal.plafond_usd')
    if v is None or str(v).strip() == '':
        return calcul.PLAFOND_MODAL_USD
    try:
        x = float(str(v).replace(',', '.'))
        if 0.5 <= x <= 30:
            return x
    except ValueError:
        pass
    dire(f'attention : « modal.plafond_usd » de {CONFIG} illisible ({v!r}) : {calcul.PLAFOND_MODAL_USD}')
    return calcul.PLAFOND_MODAL_USD


def gpu_calcul_config(conf, calcul_nom):
    """Carte demandée pour Modal (« modal.gpu ») ou Runpod (« runpod.gpu »), avec son défaut."""
    c = charger_calcul()
    defaut = c.GPU_MODAL_DEFAUT if calcul_nom == 'modal' else c.GPU_RUNPOD_DEFAUT
    v = valeur_config(conf, f'{calcul_nom}.gpu')
    if v is None or not str(v).strip():
        return defaut
    try:
        c.lire_gpu(v, calcul_nom)
    except ValueError:
        dire(f'attention : « {calcul_nom}.gpu » de {CONFIG} illisible ({v!r}) : {defaut}')
        return defaut
    return str(v).strip()


# Transposition de la chanson : auto (défaut), non, ou N demi-tons entiers imposés (au plus ±12 ; la règle auto reste dans ±5)
TRANSPOSER_MAX = 12


def lire_transposer(valeur):
    """'auto', 'non' ou un entier de demi-tons (« -3 », « +2 ») -> 'auto', 'non' ou l'entier ; ValueError sinon."""
    if valeur is None:
        return 'auto'
    if isinstance(valeur, bool):
        raise ValueError('auto, non ou un nombre entier de demi-tons attendu')
    if isinstance(valeur, (int, float)) and float(valeur).is_integer():
        valeur = int(valeur)
    v = str(valeur).strip().lower().replace('−', '-')
    if v in ('auto', 'automatique', ''):
        return 'auto'
    if re.fullmatch(r'[+-]?\d+', v):   # « 0 » est un nombre (0 demi-ton imposé), pas un « non »
        n = int(v)
        if abs(n) > TRANSPOSER_MAX:
            raise ValueError(f'{n} demi-tons : au plus ±{TRANSPOSER_MAX} (au-delà, la musique transposée ne s\'écoute plus)')
        return n
    if v in NON or v in ('aucune', 'jamais'):
        return 'non'
    raise ValueError(f'auto, non ou un nombre entier de demi-tons attendu (reçu : {valeur})')


def transposer_config(conf):
    """Clé « transposer » de la configuration : auto (défaut), non, ou N ; une valeur illisible compte comme auto, avec un avis."""
    v = valeur_config(conf, 'transposer')
    if v is None:
        return 'auto'
    try:
        return lire_transposer(v)
    except ValueError:
        dire(f'attention : « transposer » de {CONFIG} illisible ({v!r}) : auto (doubler --config transposer auto|non|N)')
        return 'auto'


def _option_transposer(texte):
    try:
        return lire_transposer(texte)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def affinee_config(conf):
    """Clé « affinee » de la configuration : auto (défaut), oui ou non ; une valeur illisible compte comme auto, avec un avis."""
    v = valeur_config(conf, 'affinee')
    if v is None:
        return AFFINEE_DEFAUT
    if str(v).strip().lower() in AFFINEES:
        return str(v).strip().lower()
    dire(f'attention : « affinee » de {CONFIG} illisible ({v!r}) : auto (doubler --config affinee auto|oui|non)')
    return AFFINEE_DEFAUT


def affinage_pret_config(conf):
    """Clé « affinage_pret » : vrai seulement si elle est vraie (l'affinage a été jugé bon) ; faux par défaut."""
    return oui_non(valeur_config(conf, 'affinage_pret')) is True


def moyen_pret(nom):
    """(prêt, raison) d'un moyen de calcul : kaggle (outil et jeton présents), modal, runpod (voir leurs modules)."""
    if nom == 'kaggle':
        if not KAGGLE.exists() or not JETON.exists():
            return False, f'commande ({KAGGLE}) ou clé (~/.kaggle/access_token) absente'
        return True, ''
    return charger_calcul('calcul_' + nom).pret()


def cartes_prevues(gpu, machine):
    """Cartes que le noyau utilisera probablement (estimation de durée) : 1 si on le demande ; 2 si on le demande, ou
    en auto sur la machine à deux T4 (NvidiaTeslaT4) ; 1 sur une autre machine en auto (nombre inconnu)."""
    if str(gpu) == '1':
        return 1
    return 2 if str(gpu) == '2' or machine == MACHINE_DEFAUT else 1


def masquer(conf):
    """Copie de la configuration sans aucune valeur secrète (le jeton Kaggle n'y est jamais écrit, mais par prudence)."""
    if isinstance(conf, dict):
        return {k: ('***' if SECRETS.search(str(k)) else masquer(v)) for k, v in conf.items()}
    return conf


def configurer(a):
    """Dossier des données : --donnees, sinon $VOIXLA_DONNEES, sinon « donnees » de CONFIG, sinon ~/Music/Voix-là.
    voix/ et sorties/ en dépendent ; $DOUBLER_VOIX et --sortie gardent la priorité (compatibilité). Puis la voix par
    défaut (voix_par_defaut)."""
    global DONNEES, SORTIES, VOIX, VOIX_DEFAUT, VOIX_DEFAUT_SOURCE
    conf = lire_config()
    for valeur, source in ((getattr(a, 'donnees', None), 'option --donnees'), (os.environ.get('VOIXLA_DONNEES'), 'VOIXLA_DONNEES'),
                           (valeur_config(conf, 'donnees'), str(CONFIG)), (str(DONNEES_DEFAUT), 'défaut')):
        if valeur:
            DONNEES = Path(str(valeur)).expanduser()
            a.source_donnees = source
            break
    VOIX = Path(os.environ['DOUBLER_VOIX']).expanduser() if os.environ.get('DOUBLER_VOIX') else DONNEES / 'voix'
    SORTIES = DONNEES / 'sorties'
    if not a.sortie:
        a.sortie = str(SORTIES)
    VOIX_DEFAUT, VOIX_DEFAUT_SOURCE = voix_par_defaut(conf)
    return conf


def voix_presentes():
    return sorted(p.parent.name for p in VOIX.glob('*/voix.json'))


def voix_par_defaut(conf):
    """Voix cible par défaut : clé « voix » de CONFIG (doubler --config voix NOM), sinon la seule voix de VOIX.
    Rend (nom, ou None s'il n'y en a pas ; d'où vient le nom, ou pourquoi il n'y en a pas)."""
    nom = valeur_config(conf, 'voix')
    if nom:
        return str(nom), str(CONFIG)
    presentes = voix_presentes()
    if len(presentes) == 1:
        return presentes[0], f'seule voix de {VOIX}'
    if not presentes:
        return None, f'aucune voix dans {VOIX}'
    return None, f'{len(presentes)} voix dans {VOIX} et aucune choisie (doubler --config voix NOM)'


def exiger_voix_defaut():
    """Sans --voix : la voix par défaut, ou un message qui dit comment la choisir."""
    presentes = voix_presentes()
    if VOIX_DEFAUT and VOIX_DEFAUT in presentes:
        return VOIX_DEFAUT
    if VOIX_DEFAUT:
        raise SystemExit(f"voix par défaut « {VOIX_DEFAUT} » (clé voix de {CONFIG}) absente de {VOIX} (disponibles : "
                         f"{', '.join(presentes) or 'aucune'}) : choisir avec --voix NOM, ou doubler --config voix NOM")
    if not presentes:
        raise SystemExit(f'aucune voix dans {VOIX} : en ajouter une (doubler --ajouter-voix <nom> <enregistrement>)')
    raise SystemExit(f"plusieurs voix dans {VOIX} ({', '.join(presentes)}) et aucune par défaut : choisir avec --voix NOM, "
                     'ou une fois pour toutes avec doubler --config voix NOM')


def configurer_kaggle(conf=None):
    """Identifiants <compte>/<nom> du jeu de données et des noyaux, d'après CONFIG ; le compte n'a pas de défaut. Machine
    Kaggle demandée à l'envoi : « kaggle.machine », sinon MACHINE_DEFAUT."""
    global JEU, NOYAU, OUTILS, MACHINE
    conf = lire_config() if conf is None else conf
    k = conf.get('kaggle') if isinstance(conf.get('kaggle'), dict) else {}
    machine = str(k.get('machine') or '').strip()
    if machine and not re.fullmatch(MACHINE_SYNTAXE, machine):
        dire(f'attention : « kaggle.machine » de {CONFIG} illisible ({machine!r}) : {MACHINE_DEFAUT}')
        machine = ''
    MACHINE = machine or MACHINE_DEFAUT
    compte = str(k.get('compte') or '').strip()
    if not compte:
        raise SystemExit(f'compte Kaggle non configuré. Écrire :\n  doubler --config kaggle.compte <nom_du_compte_kaggle>\n'
                         f'ou dans {CONFIG} : {{"kaggle": {{"compte": "<nom_du_compte_kaggle>"}}}}')
    noms = {n: f"{compte}/{k.get(n) or d}" for n, d in KAGGLE_DEFAUTS.items()}
    JEU, NOYAU, OUTILS = noms['jeu'], noms['noyau'], noms['outils']
    return noms


def afficher_config(a, en_json=False):
    conf = lire_config()
    try:
        noms = configurer_kaggle(conf)
    except SystemExit:
        noms = {n: None for n in KAGGLE_DEFAUTS}
    moteur = valeur_config(conf, 'moteur') or MOTEUR_DEFAUT
    ancres = fichier_ancres()
    paroles = paroles_config(conf)
    autotune = autotune_config(conf)
    gpu = gpu_config(conf)
    pistes_audio = pistes_audio_config(conf)
    envoi = envoi_flac_config(conf)
    fat1 = trouver_fat1()
    effectif = {'config': str(CONFIG), 'donnees': str(DONNEES), 'source_donnees': a.source_donnees, 'voix': str(VOIX),
                'sorties': a.sortie, 'voix_defaut': VOIX_DEFAUT, 'source_voix_defaut': VOIX_DEFAUT_SOURCE,
                'moteur': moteur, 'paroles': paroles, 'autotune': autotune, 'gpu': gpu, 'pistes_audio': pistes_audio,
                'envoi_flac': envoi, 'versions_duo': versions_duo_config(conf), 'transposer': transposer_config(conf),
                'calcul': calcul_config(conf), 'affinee': affinee_config(conf), 'affinage_pret': affinage_pret_config(conf),
                'attente_file_min': entier_config(conf, 'kaggle.attente_file_min', ATTENTE_FILE_MIN_DEFAUT),
                'modal': {'gpu': gpu_calcul_config(conf, 'modal'), 'pret': moyen_pret('modal')[0]},
                'runpod': {'gpu': gpu_calcul_config(conf, 'runpod'), 'pret': moyen_pret('runpod')[0],
                           'duree_max_min': entier_config(conf, 'runpod.duree_max_min', None)},
                'rubberband': transposition_disponible()[0],
                'x42_autotune': str(fat1) if fat1 else None,
                'kaggle': {'compte': valeur_config(conf, 'kaggle.compte'), **noms, 'machine': MACHINE},
                'jeton_kaggle': 'présent' if JETON.exists() else 'absent', 'commande_kaggle': str(KAGGLE),
                'script_noyau': str(SCRIPT_NOYAU), 'ancres_genre': str(ancres) if ancres else None,
                'contenu': masquer(conf)}
    if en_json:
        print(json.dumps(effectif, ensure_ascii=False, indent=1))
        return
    print(f"configuration : {CONFIG}{'' if CONFIG.exists() else ' (absente)'}")
    print(json.dumps(masquer(conf), ensure_ascii=False, indent=1))
    print('valeurs utilisées :')
    print(f"  données        {DONNEES}  ({a.source_donnees})")
    print(f"  voix           {VOIX}{'  ($DOUBLER_VOIX)' if os.environ.get('DOUBLER_VOIX') else ''}")
    print(f"  sorties        {a.sortie}")
    print(f"  voix (défaut)  {VOIX_DEFAUT or '—'}  ({VOIX_DEFAUT_SOURCE})")
    print(f"  moteur (chant) {moteur}{'' if valeur_config(conf, 'moteur') else '  (défaut)'}")
    print(f"  paroles        {'oui' if paroles else 'non'}{'' if valeur_config(conf, 'paroles') is not None else '  (défaut)'}")
    print(f"  auto-tune      {autotune or 'désactivé'}{'' if valeur_config(conf, 'autotune') is not None else '  (défaut)'}"
          f" ; x42-autotune {fat1 or 'absent (sudo apt install x42-plugins)'}")
    print(f"  gpu            {gpu}{'' if valeur_config(conf, 'gpu') is not None else '  (défaut)'}"
          f" : {'une carte' if gpu == '1' else 'deux cartes' if gpu == '2' else 'les cartes de la machine, deux au plus'}")
    print(f"  pistes audio   {pistes_audio}{'' if valeur_config(conf, 'pistes_audio') is not None else '  (défaut)'} : "
          + ('le doublage seul' if pistes_audio == 'doublage' else
             "doublage (par défaut), original, beat seul, voix convertie seule, voix d'origine seule"))
    print(f"  versions duo   {versions_duo_config(conf)}{'' if valeur_config(conf, 'versions_duo') is not None else '  (défaut)'}"
          ' : une voix par chanteur, chaque passage dans les deux voix (corriger au remix)')
    print(f"  transposer     {transposer_config(conf)}{'' if valeur_config(conf, 'transposer') is not None else '  (défaut)'}"
          " : chanson transposée dans la tessiture de la voix cible (auto, non, ou N demi-tons) ; "
          f"Rubber Band {'présent' if transposition_disponible()[0] else 'ABSENT (sudo apt install librubberband2)'}")
    print(f"  voix affinée   {effectif['affinee']}{'' if valeur_config(conf, 'affinee') is not None else '  (défaut)'}"
          f" : affinage jugé bon (affinage_pret) : {'oui' if effectif['affinage_pret'] else 'non'}")
    print(f"  envoi FLAC     {envoi} bits{'' if valeur_config(conf, 'envoi_flac') is not None else '  (défaut)'}")
    print(f"  calcul         {effectif['calcul']}{'' if valeur_config(conf, 'calcul') is not None else '  (défaut)'}"
          f" : kaggle, modal, runpod (payant, jamais automatique) ou auto (Kaggle, puis Modal après "
          f"{effectif['attente_file_min']} min de file ou un refus)")
    for nom_c in ('modal', 'runpod'):
        pret_c, raison_c = moyen_pret(nom_c)
        print(f"  {nom_c + '.gpu':14s} {effectif[nom_c]['gpu']}  ({'prêt' if pret_c else 'pas prêt : ' + raison_c})")
    for n in KAGGLE_DEFAUTS:
        print(f"  kaggle.{n:8s} {noms[n] or '— (kaggle.compte manque : doubler --config kaggle.compte <nom>)'}")
    print(f"  kaggle.machine {MACHINE}{'' if valeur_config(conf, 'kaggle.machine') else '  (défaut : GPU T4 x2)'}")
    print(f"  jeton Kaggle   {'présent' if JETON.exists() else 'absent'} ({JETON}, jamais affiché)")
    print(f"  outil kaggle   {KAGGLE}{'' if KAGGLE.exists() else '  (absent)'}"
          f"{'  ($VOIXLA_KAGGLE)' if os.environ.get('VOIXLA_KAGGLE') else ''}")
    print(f"  script noyau   {SCRIPT_NOYAU}{'' if SCRIPT_NOYAU.exists() else '  (ABSENT)'}")
    print(f"  ancres genre   {ancres or 'absentes (facultatives : ' + ' ou '.join(map(abrege, ANCRES)) + ')'}")
    print('clés : ' + ' ; '.join(f'{c} ({d})' for c, d in CLES_CONFIG.items()))


# --- Événements pour une interface (--evenements) ---------------------------------------------------------------------

class Evenements:
    """Un événement JSON par ligne, vidé à chaque écriture (fichier ouvert en ajout). Champs toujours présents : t (heure
    ISO locale), type, video (titre de la vidéo : nom de son dossier de sortie ; null pour la commande entière)."""

    def __init__(self):
        self.f = None

    def ouvrir(self, chemin):
        if chemin:
            Path(chemin).expanduser().parent.mkdir(parents=True, exist_ok=True)
            self.f = open(Path(chemin).expanduser(), 'a', encoding='utf-8')

    def __call__(self, type_, video=None, **champs):
        if not self.f:
            return
        ev = {'t': datetime.datetime.now().astimezone().isoformat(timespec='milliseconds'), 'type': type_, 'video': video}
        ev.update({k: v for k, v in champs.items() if v is not None})
        try:
            self.f.write(json.dumps(ev, ensure_ascii=False, default=str) + '\n')
            self.f.flush()
        except OSError:
            pass   # l'interface a pu fermer le fichier : le doublage continue


EV = Evenements()


class Etape:
    """Événements « etape » debut, puis fin (avec duree_s) ou erreur, pour une ou plusieurs vidéos (étapes communes au
    lot : envoi, attente, kaggle, rapatriement)."""

    def __init__(self, etape, videos, message=None):
        self.etape, self.message = etape, message
        self.videos = [videos] if isinstance(videos, str) or videos is None else list(videos)

    def __enter__(self):
        self.t0, self.fini = time.time(), False
        for v in self.videos:
            EV('etape', v, etape=self.etape, etat='debut', message=self.message)
        return self

    def finir(self, erreur=None, message=None):
        if self.fini:
            return
        self.fini = True
        duree = round(time.time() - self.t0, 1)
        for v in self.videos:
            EV('etape', v, etape=self.etape, etat='erreur' if erreur else 'fin', duree_s=duree,
               message=str(erreur) if erreur else (message or self.message))

    def __exit__(self, genre, exc, tb):
        self.finir(exc)
        return False


def lancer(cmd, **k):
    r = subprocess.run(cmd, capture_output=True, text=True, **k)
    if r.returncode:
        raise RuntimeError(f"échec : {' '.join(map(str, cmd[:6]))}…\n{(r.stderr or r.stdout)[-1500:]}")
    return r.stdout


def ff(*args, env=None):
    lancer(['nice', '-n', '10', 'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, args)],
           **({'env': env} if env is not None else {}))


def sonder(video):
    return json.loads(lancer(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(video)]))


def moyenne_db(fichier):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(fichier), '-af', 'volumedetect', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.search(r'mean_volume: ([-0-9.]+)', r.stderr)
    if not m:
        raise RuntimeError(f'niveau illisible : {fichier}')
    return float(m.group(1))


def duree_s(fichier):
    return float(lancer(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(fichier)]).strip())


def crete_dbfs(fichier):
    """Crête (dBFS) mesurée en flottant par astats : volumedetect passe par des entiers 16 bits et plafonne à 0 dBFS."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(fichier), '-af',
                        'astats=measure_perchannel=none:measure_overall=Peak_level', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.findall(r'Peak level dB: (-?inf|-?[0-9.]+)', r.stderr)
    if r.returncode or not m:
        raise RuntimeError(f'crête illisible : {fichier}')
    return float(m[-1])


CRETE_FLAC_DBFS = -1.0   # crête des FLAC échangés avec Kaggle
# Son envoyé à Kaggle : FLAC 16 bits depuis le 06/11/2026 (24 bits avant) : 16,4 Mo au lieu de 30,9 pour une chanson,
# erreur 88 dB sous le signal (après la séparation, elle reste bien sous ce que la séparation elle-même laisse passer).
# Clé « envoi_flac » de la configuration : 24 pour revenir à l'envoi d'avant
ENVOI_FLAC = ('16', '24')
ENVOI_FLAC_DEFAUT = '16'


def encoder_flac(wav, flac, bits=16):
    """WAV flottant -> FLAC 16 bits (défaut ; 24 avec bits=24), environ quatre fois plus léger que le WAV flottant (deux
    fois en 24 bits). Le FLAC est en entiers et écrêterait au-delà de 0 dBFS, où l'original monte souvent : la crête est
    ramenée à -1 dBFS par un gain connu, rendu ici et transmis au noyau (réglage gain_entree), qui le retire à la lecture
    (soundfile lit les deux en flottant, sans changement du noyau). Écart après l'aller-retour : environ 88 dB sous le
    signal en 16 bits, -140 dBFS en 24 bits (mesuré sur une chanson dont la crête atteint +0,5 dBFS)."""
    crete = crete_dbfs(wav)
    gain = 10 ** ((CRETE_FLAC_DBFS - crete) / 20) if math.isfinite(crete) else 1.0
    format_ = ['-sample_fmt', 's16'] if int(bits) == 16 else ['-sample_fmt', 's32', '-bits_per_raw_sample', '24']
    ff('-i', wav, '-af', f'volume={gain:.17g}', '-c:a', 'flac', *format_,
       '-compression_level', '8', '-metadata', f'comment=doubler : gain {gain:.17g} appliqué (crête à -1 dBFS), à retirer', flac)
    return gain


VERSIONS_DUO = ('toutes', 'utiles', 'non')   # voir kaggle/doubler_kaggle.py (versions_duo)
VERSIONS_DUO_DEFAUT = 'toutes'
# Plus de deux voix : « toutes » convertirait chaque passage dans les N voix (N fois la conversion) ; par défaut seulement
# les passages utiles (incertains, de hauteur ambiguë, chantés ensemble ou voisins d'un changement de voix)
VERSIONS_PLUSIEURS_DEFAUT = 'utiles'


def versions_duo_config(conf):
    """Clé « versions_duo » de la configuration : toutes (défaut), utiles ou non ; une valeur illisible compte comme
    toutes, avec un avis."""
    v = valeur_config(conf, 'versions_duo')
    if v is None:
        return VERSIONS_DUO_DEFAUT
    v = str(v).strip().lower()
    if v not in VERSIONS_DUO:
        dire(f'attention : « versions_duo » de {CONFIG} illisible ({v!r}) : {VERSIONS_DUO_DEFAUT} '
             '(doubler --config versions_duo toutes|utiles|non)')
        return VERSIONS_DUO_DEFAUT
    return v


def envoi_flac_config(conf):
    """Clé « envoi_flac » de la configuration : 16 (défaut) ou 24 bits ; une valeur illisible compte comme 16, avec un
    avis."""
    v = valeur_config(conf, 'envoi_flac')
    if v is None:
        return int(ENVOI_FLAC_DEFAUT)
    v = str(v).strip().lower().removesuffix('bits').strip()
    if v not in ENVOI_FLAC:
        dire(f'attention : « envoi_flac » de {CONFIG} illisible ({v!r}) : {ENVOI_FLAC_DEFAUT} bits '
             '(doubler --config envoi_flac 16|24)')
        return int(ENVOI_FLAC_DEFAUT)
    return int(v)


def decoder_flac(flac, wav):
    """Voix isolée revenue de Kaggle en FLAC 24 bits (crête à -1 dBFS) -> WAV flottant au niveau d'origine : le gain
    inscrit par le noyau dans <fichier>.flac.json est retiré. Rend la fiche du noyau."""
    fiche = json.loads(Path(str(flac) + '.json').read_text())
    gain = float(fiche['gain_lineaire'])
    if not gain > 0:
        raise RuntimeError(f'gain illisible dans {flac}.json : {gain}')
    ff('-i', flac, '-af', f'volume={1 / gain:.17g}', '-c:a', 'pcm_f32le', wav)
    return fiche


def kaggle(*args):
    """Commande kaggle avec une limite de temps : une coupure réseau ne doit jamais la bloquer (le 03/11, un « status »
    figé 4 h a gardé le verrou et bloqué les doublages suivants). L'expiration compte comme une panne, et l'appelant réessaie."""
    limite = 120 if args[:2] in (('kernels', 'status'), ('datasets', 'status'), ('datasets', 'files')) else 1800
    try:
        r = subprocess.run([str(KAGGLE), *args], capture_output=True, text=True, timeout=limite)
    except subprocess.TimeoutExpired:
        return 124, f'kaggle {" ".join(args[:2])} : pas de réponse en {limite} s (réseau ?)'
    return r.returncode, (r.stdout or '') + (r.stderr or '')


class Chrono:
    def __init__(self):
        self.t = {}

    def __call__(self, nom, debut):
        self.t[nom] = round(self.t.get(nom, 0) + time.time() - debut, 1)


# --- Voix ------------------------------------------------------------------------------------------------------------

def charger_voix(nom):
    d = VOIX / nom
    fiche = d / 'voix.json'
    if not fiche.exists():
        dispo = ', '.join(sorted(p.parent.name for p in VOIX.glob('*/voix.json'))) or 'aucune'
        raise SystemExit(f'voix inconnue : {nom} (disponibles : {dispo} ; ajouter : doubler --ajouter-voix {nom} <enregistrement>)')
    f = json.loads(fiche.read_text())
    ref = d / f.get('reference', 'reference.wav')
    if not ref.exists():
        raise SystemExit(f'référence absente : {ref}')
    f0 = f.get('hauteur_parole_mediane_hz')
    if not f0:
        raise SystemExit(f'{fiche} : hauteur_parole_mediane_hz manque')
    return {'id': nom, 'affichage': f.get('nom') or nom.capitalize(), 'reference': ref, 'f0': float(f0), 'fiche': f,
            'zone': zone_de_chant(d, float(f0))}


ZONE_CONFORT_DT = 4.0   # sans tessiture mesurée : zone de confort = centre de chant x 2^(±4/12)


def zone_de_chant(dossier, f0_parole):
    """Zone de chant de la voix cible, envoyée au noyau avec ses autres données : {'confort': [bas, haut], 'centre_hz',
    'origine'}, en Hz. tessiture.json du dossier de la voix (écrit par la séance d'enregistrement ; schéma {p05, p10, p50, p90,
    p95, confort: [bas, haut]}) s'il est lisible, sinon le centre = FACTEUR_CHANT x la hauteur de parole médiane, avec une
    zone de ±ZONE_CONFORT_DT demi-tons autour."""
    try:
        t = json.loads((Path(dossier) / 'tessiture.json').read_text())
        bas, haut = sorted(float(x) for x in t['confort'])
        if 40 <= bas < haut <= 2000:
            z = {'confort': [round(bas, 1), round(haut, 1)], 'centre_hz': round(math.sqrt(bas * haut), 1),
                 'origine': 'tessiture'}
            for cle in ('p05', 'p10', 'p50', 'p90', 'p95'):
                if isinstance(t.get(cle), (int, float)) and not isinstance(t.get(cle), bool):
                    z[cle] = round(float(t[cle]), 1)
            return z
    except (OSError, ValueError, KeyError, TypeError):
        pass
    centre = FACTEUR_CHANT * f0_parole
    return {'confort': [round(centre * 2 ** (-ZONE_CONFORT_DT / 12), 1), round(centre * 2 ** (ZONE_CONFORT_DT / 12), 1)],
            'centre_hz': round(centre, 1), 'origine': 'parole'}


# Une voix par chanteur : --voix homme:NOM,femme:NOM (duo mixte) ou chanteur1:NOM,chanteur2:NOM (duo de même genre,
# chanteurs pris dans l'ordre d'apparition). Le noyau reçoit voix_cibles (kaggle/doubler_kaggle.py, decider_chanteurs).
# Jusqu'à VOIX_MAXI voix : chanteur1…chanteur6 (chant, dans l'ordre d'apparition), personne1…personne6 (chant comme
# parole : en parole, qui parle et quand est repéré, puis chaque personne prend sa voix). homme/femme : deux voix.
VOIX_MAXI = 6
CLES_VOIX = {'genre': ('homme', 'femme'),
             'ordre': tuple(f'chanteur{k}' for k in range(1, VOIX_MAXI + 1)),
             'personnes': tuple(f'personne{k}' for k in range(1, VOIX_MAXI + 1))}


def joindre_noms(noms):
    """« A », « A et B », « A, B et C »."""
    noms = list(noms)
    return noms[0] if len(noms) == 1 else ', '.join(noms[:-1]) + ' et ' + noms[-1] if noms else ''


def lire_spec_voix(texte):
    """« NOM » -> (None, [(None, NOM)]) ; « homme:a,femme:b », « chanteur1:a,chanteur2:b,chanteur3:c » (jusqu'à
    chanteur6) ou « personne1:a,personne2:b,… » -> (mode, [(clé, nom)]), rangé dans l'ordre des clés ; les clés
    chanteurN / personneN se suivent de 1 à N. ValueError si la syntaxe est fausse."""
    texte = str(texte).strip()
    if ':' not in texte and ',' not in texte:
        if not re.fullmatch(NOM_VOIX, texte):
            raise ValueError(f'nom de voix invalide : « {texte} » (minuscules, chiffres, - ou _)')
        return None, [(None, texte)]
    toutes = [c for cles in CLES_VOIX.values() for c in cles]
    paires = []
    for morceau in (m.strip() for m in texte.split(',')):
        if not morceau:
            continue
        cle, sep, nom = (x.strip() for x in morceau.partition(':'))
        cle = cle.lower().replace(' ', '').replace('-', '').replace('_', '')
        if not sep or not nom:
            raise ValueError(f'« {morceau} » : clé:voix attendu ({", ".join(f"{c}:NOM" for c in toutes)})')
        if cle not in toutes:
            raise ValueError(f'clé inconnue « {cle} » : homme et femme (duo mixte), chanteur1 à chanteur{VOIX_MAXI} '
                             f'(chant) ou personne1 à personne{VOIX_MAXI} (chant ou parole)')
        if not re.fullmatch(NOM_VOIX, nom):
            raise ValueError(f'nom de voix invalide : « {nom} » (minuscules, chiffres, - ou _)')
        if cle in (c for c, _ in paires):
            raise ValueError(f'clé {cle} donnée deux fois')
        paires.append((cle, nom))
    if not paires:
        raise ValueError('aucune voix')
    modes = {m for m, cles in CLES_VOIX.items() for c, _ in paires if c in cles}
    if len(modes) > 1:
        raise ValueError('homme/femme, chanteurN et personneN ne se mélangent pas : homme:…,femme:… pour un duo mixte, '
                         'chanteur1:…,chanteur2:…,… pour des chanteurs de même genre, personne1:…,personne2:…,… pour des '
                         'personnes (parole ou chant)')
    mode = modes.pop()
    paires = sorted(paires, key=lambda p: CLES_VOIX[mode].index(p[0]))
    if mode != 'genre' and [c for c, _ in paires] != list(CLES_VOIX[mode][:len(paires)]):
        raise ValueError(f"les clés se suivent de 1 à N sans trou ({', '.join(CLES_VOIX[mode][:len(paires)])})")
    return mode, paires


def charger_voix_spec(texte):
    """La voix de --voix : une voix (charger_voix, comme avant), ou plusieurs voix, une par chanteur, réunies en une voix
    combinée : id « a+b » (dossier travail/a+b/), affichage « A et B » (« <titre> - voix A et B.<ext> »), référence et
    hauteur de la première (celles de l'analyse), plus mode, membres (chacun avec sa clé) et spec (à garder pour
    --reprendre). Une seule voix différente (« homme:a » seul, ou la même deux fois) : la voix seule, comme avant."""
    try:
        mode, paires = lire_spec_voix(texte)
    except ValueError as e:
        raise SystemExit(f'--voix {texte} : {e}') from None
    noms = list(dict.fromkeys(n for _, n in paires))
    if mode is None or len(noms) == 1:
        v = charger_voix(noms[0])
        if mode is not None:
            dire(f'--voix {texte} : une seule voix différente ({noms[0]}) : doublage à une voix, comme --voix {noms[0]}')
        return v
    premiere = {}   # clé de la première occurrence de chaque voix (une voix donnée à deux chanteurs ne compte qu'une fois)
    for cle, nom in paires:
        premiere.setdefault(nom, cle)
    membres = [charger_voix(n) for n in noms]
    for nom, m in zip(noms, membres):
        m['cle'] = premiere[nom]
    return {'id': '+'.join(noms), 'affichage': joindre_noms(m['affichage'] for m in membres),
            'reference': membres[0]['reference'], 'f0': membres[0]['f0'], 'fiche': membres[0]['fiche'], 'mode': mode,
            'membres': membres, 'spec': ','.join(f'{c}:{n}' for c, n in paires)}


COMPARER_MAXI = 6   # voix comparées en une session : la conversion de chacune coûte du GPU (quota Kaggle)


def charger_voix_comparees(texte):
    """La voix de --comparer : « A,B,C », des voix entières (une voix par chanteur ne se compare pas), au moins deux
    différentes et COMPARER_MAXI au plus. Rend la première (voix d'analyse : id, référence et hauteur) avec la liste
    des voix dans « comparees » et leur liste dans « spec » (à garder pour --reprendre)."""
    noms = [n.strip() for n in str(texte).split(',') if n.strip()]
    if any(':' in n for n in noms):
        raise SystemExit(f'--comparer {texte} : des noms de voix seulement (A,B,C) ; une voix par chanteur '
                         '(homme:A,femme:B) ne se compare pas')
    for n in noms:
        if not re.fullmatch(NOM_VOIX, n):
            raise SystemExit(f'--comparer : nom de voix invalide « {n} » (minuscules, chiffres, - ou _)')
    noms = list(dict.fromkeys(noms))
    if len(noms) < 2:
        raise SystemExit('--comparer demande au moins deux voix différentes (A,B,C) ; une seule : --voix NOM')
    if len(noms) > COMPARER_MAXI:
        raise SystemExit(f'--comparer : {len(noms)} voix, {COMPARER_MAXI} au plus en une session (la conversion de chacune '
                         'coûte du GPU)')
    membres = [charger_voix(n) for n in noms]
    return {**membres[0], 'comparees': membres, 'spec': ','.join(noms)}


def voix_a_envoyer(voix):
    """Les voix dont la référence part sur Kaggle : celles d'une comparaison, d'un duo, ou la voix seule."""
    return voix.get('comparees') or voix_membres(voix)


def sortie_de_voix(tr, voix):
    """Une comparaison : la sortie de la vidéo pour la voix donnée (son travail/<voix>/ et son nom de fichier), dans le
    même dossier que les autres. Le son d'origine, la voix isolée et la musique seule (travail/) sont communs."""
    return {**tr, 'tv': tr['travail'] / voix['id'], 'base': f"{tr['video'].stem} - voix {voix['affichage']}"}


COMPARAISON = 'comparaison.json'


def ecrire_comparaison(tr, comparees):
    """<dossier de la vidéo>/comparaison.json : les voix comparées (dans l'ordre demandé), pour que l'interface les
    réunisse. Refait à chaque doublage ou remix ; la date de la première comparaison est gardée."""
    f = tr['dossier'] / COMPARAISON
    cree = None
    try:
        cree = json.loads(f.read_text()).get('cree_le')
    except (OSError, ValueError, AttributeError):
        pass
    f.write_text(json.dumps({
        'format': 1, 'cree_le': cree or datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'voix': [{'id': v['id'], 'nom': v['affichage'], 'fichier': sortie_de_voix(tr, v)['base']} for v in comparees]},
        ensure_ascii=False, indent=1))


def voix_membres(voix):
    """Les voix réelles d'une voix (combinée ou non)."""
    return voix.get('membres') or [voix]


def sha256_fichier(chemin):
    h = hashlib.sha256()
    with open(chemin, 'rb') as f:
        for bloc in iter(lambda: f.read(1 << 20), b''):
            h.update(bloc)
    return h.hexdigest()


def lire_affinage(nom):
    """L'affinage de la voix <nom> (voix/<nom>/affinage/, rangé par affiner), ou (None, raison) : sa fiche, son point de
    contrôle présent et sa somme SHA-256 conforme à la fiche (un point corrompu ou changé ne part jamais). Rend
    ({'fichier', 'config', 'sha256', 'pas', 'complet', 'taille_mo', 'chemin', 'chemin_config'}, None) si tout va bien."""
    d = VOIX / nom / 'affinage'
    try:
        fiche = json.loads((d / 'affinage.json').read_text())
        point = d / fiche.get('point', 'affinage.pth')
    except (OSError, ValueError, AttributeError):
        return None, 'pas d\'affinage'
    if not point.is_file():
        return None, 'point de contrôle absent'
    somme = fiche.get('sha256')
    if somme and sha256_fichier(point) != somme:
        return None, 'point de contrôle différent de la fiche (somme SHA-256) : refaire l\'affinage'
    cfg = d / fiche['config'] if fiche.get('config') else None
    return {'fichier': f'affinage-{nom}.pth', 'config': f'affinage-{nom}.yml' if cfg and cfg.is_file() else None,
            'sha256': somme or sha256_fichier(point), 'pas': fiche.get('pas'), 'complet': bool(fiche.get('complet')),
            'taille_mo': fiche.get('taille_mo'), 'chemin': point,
            'chemin_config': cfg if cfg and cfg.is_file() else None}, None


def choisir_affinage(a, conf, voix):
    """Quelle voix prend son modèle Seed-VC 44 kHz affiné (affiner) : pose voix['affinage'] (ou celui de chaque membre)
    pour celles qui le prennent, et rend {id de la voix : affinage}, vide sinon. --affinee (clé « affinee ») :
    non : jamais ; auto (défaut) : une voix qui a un affinage, SEULEMENT si « affinage_pret » est vrai dans la
    configuration (l'affinage doit d'abord avoir été jugé bon) ; oui : toute voix qui a un affinage, prêt ou non.
    Kaggle seulement pour l'instant (Modal et Runpod : refus avec oui, sans effet en auto) ; pas avec --comparer. Chaque
    voix d'un duo choisit seule : une voix sans affinage garde les poids de base. Une voix affinée convertit son chant
    par Seed-VC 44 kHz affiné (YingMusic-SVC n'en prend pas) : a.moteur passe à seedvc."""
    choix = getattr(a, 'affinee', None) or AFFINEE_DEFAUT
    membres = [] if voix.get('comparees') else voix_membres(voix)
    for m in voix_membres(voix):
        m.pop('affinage', None)
    if choix == 'non':
        return {}
    if voix.get('comparees'):
        if choix == 'oui':
            raise SystemExit('--affinee oui ne va pas avec --comparer (la comparaison utilise les poids de base)')
        return {}
    trouves, raisons = {}, {}
    for m in membres:
        info, raison = lire_affinage(m['id'])
        if info:
            trouves[m['id']] = info
        else:
            raisons[m['id']] = raison
    if choix == 'oui':
        if not trouves:
            raise SystemExit('--affinee oui : aucune des voix choisies n\'a d\'affinage utilisable ('
                             + ', '.join(f'{k} : {r}' for k, r in raisons.items()) + ' ; voir « affiner »)')
        for k, r in raisons.items():
            if r != 'pas d\'affinage' or len(membres) > 1:
                dire(f'voix affinée : {k} garde les poids de base ({r})')
    else:   # auto
        if not trouves:
            return {}
        if not affinage_pret_config(conf):
            dire('voix affinée : ' + ', '.join(trouves) + ' a un affinage, mais « affinage_pret » n\'est pas vrai (il doit '
                 'd\'abord être jugé bon à l\'écoute) : poids de base, comme avant. --affinee oui l\'essaie, '
                 'doubler --config affinage_pret oui l\'active')
            return {}
    if getattr(a, 'calcul', None) in ('modal', 'runpod'):
        if choix == 'oui':
            raise SystemExit('voix affinée : Kaggle seulement pour l\'instant (--calcul kaggle, ou --affinee non)')
        dire('voix affinée : Kaggle seulement pour l\'instant : poids de base sur ' + NOMS_CALCUL[a.calcul])
        return {}
    for m in membres:
        if m['id'] in trouves:
            m['affinage'] = trouves[m['id']]
    dire('voix affinée : ' + ', '.join(f"{k} (Seed-VC 44 kHz affiné, {i['pas'] or '?'} pas)" for k, i in trouves.items())
         + ('' if len(trouves) == len(membres) else ' ; les autres voix gardent les poids de base'))
    if a.moteur != 'seedvc':
        dire('moteur du chant : Seed-VC 44 kHz (YingMusic-SVC ne prend pas de voix affinée)'
             + ('' if len(membres) == 1 else ' pour toutes les voix de ce doublage'))
        a.moteur = 'seedvc'
    return trouves


def reglage_affinage(m, kaggle=True):
    """Réglage « affinage » envoyé au noyau pour une voix (ses fichiers sont dans le jeu de données), ou None."""
    i = m.get('affinage') if kaggle else None
    if not i:
        return None
    return {'fichier': i['fichier'], 'config': i['config'], 'sha256': i['sha256'], 'pas': i['pas'], 'complet': i['complet']}


def decrire_voix(voix):
    """« jules », ou « homme → jules, femme → marie » (plusieurs voix)."""
    if not voix.get('membres'):
        return voix['id']
    return ', '.join(f"{m['cle'].replace('chanteur', 'chanteur ').replace('personne', 'personne ')} → {m['id']}"
                     for m in voix['membres'])


def lignes_affinage(rapport):
    """Quelle voix a utilisé quel modèle (rapport['affinage'] du noyau : voix affinée) ; [] sans voix affinée."""
    lignes = []
    for nom, i in (rapport.get('affinage') or {}).items():
        if i.get('utilise'):
            lignes.append(f"voix {nom} : Seed-VC 44 kHz affiné ({i.get('pas') or '?'} pas)")
        else:
            lignes.append(f"voix {nom} : poids de base de Seed-VC 44 kHz, l'affinage n'a pas servi ({i.get('raison')})")
    return lignes


def lignes_voix_cibles(rapport):
    """Ce qu'il faut dire après un doublage à plusieurs voix (rapport du noyau) : la décision (duo, ou une seule voix
    trouvée, avec la raison), puis les secondes chantées par chaque voix et les passages en duo. [] avec une seule voix."""
    vc = rapport.get('voix_cibles')
    if not isinstance(vc, dict):
        return []
    if vc.get('message'):   # parole : la première voix seule
        return [f"voix cibles : {vc['message']}"]
    dh = rapport.get('decision_hauteur') or {}
    lignes = []
    if (dh.get('voix') or 0) >= 2:
        nb = dh['voix']
        nom = ('duo mixte' if vc.get('mode') == 'genre' else 'duo') if nb == 2 else f'{nb} voix'
        lignes.append(f"voix cibles, {nom} ("
                      f"{'axe du genre' if dh.get('axe') == 'genre' else 'qui parle quand, empreintes de voix' if dh.get('axe') == 'diarisation' else 'empreintes de la chanson'}) : "
                      + ', '.join(f"{c.get('nom')} → {c.get('voix')}"
                                  + ('' if c.get('decalage') is None or dh.get('axe') == 'diarisation' else f" ({c['decalage']:+d} dt)")
                                  for c in dh.get('chanteurs') or []))
    elif dh.get('message'):
        lignes.append(f"ATTENTION : {dh['message']}" + (f" ({dh['pourquoi_une_voix']})" if dh.get('pourquoi_une_voix') else ''))
    aff = rapport.get('affectation') or {}
    sec = aff.get('secondes_par_voix') or {}
    if sec:
        lignes.append('voix entendues : ' + ', '.join(f'{v} {s:.0f} s' for v, s in sec.items() if v != 'ensemble')
                      + (f", ensemble {sec['ensemble']:.0f} s" if sec.get('ensemble') else '')
                      + (f" ; {aff['morceaux_en_duo']} passage(s) en duo (voix principale et chœurs)"
                         if aff.get('morceaux_en_duo') else ''))
    if aff.get('erreur'):
        lignes.append(f"ATTENTION : reconnaissance des pistes impossible ({aff['erreur']}) : chaque piste prend la voix "
                      'du passage')
    return lignes


def liste_voix(en_json=False):
    fiches = sorted(VOIX.glob('*/voix.json'))
    if en_json:
        voix = []
        for p in fiches:
            f = json.loads(p.read_text())
            ref = p.parent / f.get('reference', 'reference.wav')
            f0 = f.get('hauteur_parole_mediane_hz')
            voix.append({'id': p.parent.name, **f, 'chemin_reference': str(ref), 'reference_presente': ref.exists(),
                         'dossier': str(p.parent), 'defaut': p.parent.name == VOIX_DEFAUT,
                         'centre_chant_hz': round(FACTEUR_CHANT * f0, 1) if f0 else None})
        print(json.dumps(voix, ensure_ascii=False, indent=1))
        return
    if not fiches:
        print(f'aucune voix dans {VOIX} (ajouter : doubler --ajouter-voix <nom> <enregistrement>)')
        return
    print(f"{'voix':14s} {'nom affiché':16s} {'parole':>8s} {'chant':>8s} {'durée':>7s}  date        origine")
    for p in fiches:
        f = json.loads(p.read_text())
        f0 = f.get('hauteur_parole_mediane_hz') or 0
        defaut = ' (défaut)' if p.parent.name == VOIX_DEFAUT else ''
        print(f"{p.parent.name:14s} {(f.get('nom') or '') + defaut:16s} {f0:6.1f} Hz {FACTEUR_CHANT * f0:5.0f} Hz "
              f"{f.get('duree_s', 0):5.1f} s  {f.get('date', ''):10s}  {f.get('origine', '')[:70]}")
    if not VOIX_DEFAUT:
        print('aucune voix par défaut : --voix NOM à chaque doublage, ou une fois pour toutes : doubler --config voix NOM')
    elif VOIX_DEFAUT not in [p.parent.name for p in fiches]:
        print(f'voix par défaut « {VOIX_DEFAUT} » ({VOIX_DEFAUT_SOURCE}) absente de {VOIX} : doubler --config voix NOM')


NOTES = ['C', 'C♯', 'D', 'D♯', 'E', 'F', 'F♯', 'G', 'G♯', 'A', 'A♯', 'B']


def note(f):
    import numpy as np
    m = int(round(69 + 12 * np.log2(f / 440)))
    return f'{NOTES[m % 12]}{m // 12 - 1}'


def lire_brut(fichier, filtre=None, sr=44100):
    import numpy as np
    cmd = ['ffmpeg', '-v', 'error', '-i', str(fichier), '-vn', '-ac', '1', '-ar', str(sr)]
    if filtre:
        cmd += ['-af', filtre]
    r = subprocess.run(cmd + ['-f', 'f32le', '-'], capture_output=True)
    if r.returncode or not r.stdout:
        raise SystemExit(f'son illisible : {fichier}\n{r.stderr.decode(errors="replace")[-500:]}')
    return np.frombuffer(r.stdout, np.float32).astype(np.float64)


def yin(x, sr=16000, W=640, H=160, fmin=60, fmax=500, seuil=0.15):
    """Hauteur (Hz, 0 = non voisé) et niveau (dBFS) toutes les 10 ms : YIN vectorisé, léger."""
    import numpy as np
    tmin, tmax = int(sr / fmax), int(sr / fmin)
    n = max(0, (len(x) - W - tmax) // H)
    f0, rms = np.zeros(n), np.full(n, -120.0)
    for d in range(0, n, 2000):
        idx = np.arange(d, min(n, d + 2000))[:, None] * H + np.arange(W + tmax)[None, :]
        fr = x[idx]
        a = fr[:, :W]
        rms[d:d + len(fr)] = 10 * np.log10((a ** 2).mean(1) + 1e-12)
        N = 2048
        r = np.fft.irfft(np.conj(np.fft.rfft(a, N)) * np.fft.rfft(fr, N), N)[:, :tmax + 1]
        c = np.cumsum(np.pad(fr ** 2, ((0, 0), (1, 0))), axis=1)
        dt = c[:, W][:, None] + (c[:, W:W + tmax + 1] - c[:, :tmax + 1]) - 2 * r
        cm = np.ones_like(dt)
        cm[:, 1:] = dt[:, 1:] * np.arange(1, tmax + 1) / (np.cumsum(dt[:, 1:], axis=1) + 1e-12)
        for i in range(len(fr)):
            row = cm[i]
            cand = np.where(row[tmin:] < seuil)[0]
            if not len(cand):
                continue
            t = tmin + cand[0]
            while t + 1 <= tmax and row[t + 1] < row[t]:
                t += 1
            if 1 <= t < tmax:
                y0, y1, y2 = row[t - 1], row[t], row[t + 1]
                den = y0 - 2 * y1 + y2
                t = t + (0.5 * (y0 - y2) / den if den != 0 else 0)
            f0[d + i] = sr / t
    return f0, rms


def enveloppe(x, pas=441, fen=1764):
    import numpy as np
    n = len(x) // pas + 1
    p = np.pad(x ** 2, (fen // 2, fen // 2 + pas))
    c = np.concatenate([[0.0], np.cumsum(p)])
    i = np.arange(n) * pas
    e = 10 * np.log10((c[i + fen] - c[i]) / fen + 1e-12)
    lin = 10 ** (e / 10)
    return e, 10 * np.log10(np.convolve(lin, np.ones(15) / 15, mode='same') + 1e-12)


def hauteur_parole(fichier):
    """Médiane et 10e-90e centiles de la hauteur de parole : YIN, puis les sauts d'octave (fréquents sur les voix graves)
    ramenés autour d'une première médiane. Vérifié contre RMVPE sur deux enregistrements de parole."""
    import numpy as np
    f0, rms = yin(lire_brut(fichier, sr=16000), seuil=0.1)
    v = f0[(f0 > 0) & (rms > -50)]
    if len(v) < 100:
        raise SystemExit('hauteur introuvable : la référence ne contient pas assez de voix')
    m = np.median(v)
    v = np.where(v > 1.6 * m, v / 2, np.where(v < 0.6 * m, v * 2, v))
    return tuple(float(np.percentile(v, q)) for q in (50, 10, 90))


def ajouter_voix(nom, enregistrement):
    """Nettoie un enregistrement de parole et en fait une voix : mono, passe-haut 70 Hz, silences du début et de la fin
    coupés, pauses raccourcies, meilleur extrait continu de 20-25 s, -26 LUFS, hauteur de parole mesurée."""
    import numpy as np
    if not re.fullmatch(NOM_VOIX, nom):
        raise SystemExit('nom de voix : minuscules, chiffres, - ou _ (ex. marie, jean-b)')
    src = Path(enregistrement).expanduser().resolve()
    if not src.is_file():
        raise SystemExit(f'fichier introuvable : {src}')
    d = VOIX / nom
    if (d / 'voix.json').exists():
        raise SystemExit(f'la voix {nom} existe déjà ({d}) : choisir un autre nom ou effacer ce dossier')
    sr = 44100
    brut = lire_brut(src)
    x = lire_brut(src, 'highpass=f=70')
    alertes = []
    satures = int((np.abs(brut) >= 0.999).sum())
    if satures > max(10, 1e-5 * len(brut)):
        alertes.append(f'saturé : {satures} échantillons à 0 dBFS (enregistrer moins fort)')
    env, lisse = enveloppe(x)
    seuil = max(float(np.percentile(lisse, 95)) - 35, -60.0)
    actif = lisse > seuil
    bruit, parole = float(np.percentile(env, 10)), float(np.percentile(env, 90))
    if parole - bruit < 25:
        alertes.append(f'bruité : la parole n\'est que {parole - bruit:.0f} dB au-dessus du fond (au moins 25 conseillés)')
    if not actif.any():
        raise SystemExit('aucune parole détectée')
    # silences du début et de la fin coupés, pauses de plus de 0,35 s ramenées à 0,25 s
    k0, k1 = max(0, int(np.argmax(actif)) - 10), min(len(actif) - 1, len(actif) - int(np.argmax(actif[::-1])) + 10)
    garde, k = [], k0
    while k < k1:
        if actif[k]:
            j = k
            while j < k1 and actif[j]:
                j += 1
            garde.append((k, j))
            k = j
        else:
            j = k
            while j < k1 and not actif[j]:
                j += 1
            pause = j - k
            garde.append((k, j) if pause <= 35 else (k, k + 12))
            if pause > 35:
                garde.append((j - 13, j))
            k = j
    morceaux, bornes, actifs = [], [], []
    for a, b in garde:
        y = x[a * 441:b * 441].copy()
        if len(y) > 882:
            f = np.linspace(0, 1, 441)
            y[:441] *= f
            y[-441:] *= f[::-1]
        if not actif[a] and len(morceaux):
            bornes.append(sum(len(m) for m in morceaux) + len(y) // 2)
        morceaux.append(y)
        actifs.append(np.repeat(actif[a:b], 441)[:len(y)])
    y = np.concatenate(morceaux)
    act = np.concatenate(actifs)
    parole_s = float(act.mean() * len(y) / sr)
    if parole_s < 15:
        alertes.append(f'trop court : {parole_s:.0f} s de parole (au moins 15 ; 30 à 60 conseillées)')
    # meilleur extrait de 20 à 25 s, borné par des pauses : le plus de parole, le moins de saturation
    if len(y) <= 25 * sr:
        a, b = 0, len(y)
    else:
        bornes = [0] + bornes + [len(y)]
        cands = [(i, j) for i in bornes for j in bornes if 20 * sr <= j - i <= 25 * sr]
        if not cands:
            centre = int(np.argmax(np.convolve(act, np.ones(sr), 'same')))
            cands = [(max(0, centre - int(11.25 * sr)), min(len(y), centre + int(11.25 * sr)))]
        a, b = max(cands, key=lambda c: (act[c[0]:c[1]].mean(), c[1] - c[0]))
    fiche, med = ecrire_voix(nom, d, y[a:b], sr, parole_s, parole - bruit, alertes,
                             f'{src} (doubler --ajouter-voix : passe-haut 70 Hz, pauses raccourcies, '
                             f'extrait {a / sr:.1f}–{b / sr:.1f} s de la version nettoyée, normalisé)')
    print(f"voix {nom} ajoutée ({d}) : {fiche['duree_s']} s, parole {med:.0f} Hz ({note(med)}), centre de chant "
          f"{FACTEUR_CHANT * med:.0f} Hz ; envoyée sur Kaggle (privé) à la première utilisation")
    for al in alertes:
        print('  ATTENTION :', al)


def ecrire_voix(nom, d, extrait, sr, parole_s, rsb, alertes, origine, extra=None):
    """Écrit la voix <nom> dans le dossier d : reference.wav (extrait mono normalisé à -26 LUFS, crêtes sous -1 dBFS)
    et voix.json (hauteur de parole mesurée, origine, consentement, alertes ; extra : clés en plus). Sert à
    --ajouter-voix et à --voix-depuis. Rend (fiche, hauteur médiane en Hz)."""
    import numpy as np
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / '.brut.wav'
    import wave
    with wave.open(str(tmp), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(extrait / (np.abs(extrait).max() + 1e-9) * 0.5, -1, 1) * 32767).astype('<i2').tobytes())
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(tmp), '-af', 'ebur128=peak=sample', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    lufs = float(re.findall(r'I:\s+(-?[0-9.]+) LUFS', r)[-1])
    crete = float(re.findall(r'Peak:\s+(-?[0-9.inf]+) dBFS', r)[-1])
    gain = -26 - lufs
    if crete + gain > -1:
        alertes.append(f'crêtes fortes : sonie ramenée à {-1 - crete + lufs:.1f} LUFS au lieu de -26 pour ne pas saturer')
        gain = -1 - crete
    ff('-i', tmp, '-af', f'volume={gain:.2f}dB', '-c:a', 'pcm_s16le', d / 'reference.wav')
    tmp.unlink()
    med, p10, p90 = hauteur_parole(d / 'reference.wav')
    fiche = {'nom': nom.replace('-', ' ').replace('_', ' ').title(), 'reference': 'reference.wav',
             'duree_s': round(len(extrait) / sr, 2), 'frequence_hz': sr, 'canaux': 1, 'sonie_lufs': round(lufs + gain, 1),
             'hauteur_parole_mediane_hz': round(med, 1), 'hauteur_parole_10_90_hz': [round(p10, 1), round(p90, 1)],
             'note_mediane': note(med), 'origine': origine,
             'consentement': 'à confirmer : uniquement la voix d\'une personne d\'accord pour être clonée',
             'parole_s': round(parole_s, 1), 'rapport_signal_bruit_db': round(rsb, 1), 'alertes': alertes,
             'date': datetime.date.today().isoformat(), **(extra or {})}
    (d / 'voix.json').write_text(json.dumps(fiche, ensure_ascii=False, indent=2))
    return fiche, med


# --- Voix d'une vidéo (voix d'un chanteur d'origine gardée comme voix cible) ------------------------------------------

MENTION_IA = 'imitation par IA'
USAGE_ARTISTE = "voix d'artiste, usage privé"
AVERTISSEMENT_ARTISTE = "voix d'artiste : imitation par IA, pour un usage privé seulement"
MENTION_SORTIE = None   # texte du « comment » des fichiers du doublage en cours, quand une voix est une imitation par IA
REF_VIDEO_MIN_S, REF_VIDEO_CIBLE_S, REF_VIDEO_MAX_S = 15.0, 25.0, 30.0   # durée de la référence assemblée
PASSAGE_SEUL_MIN_S, PASSAGE_SEUL_MIN_VOISE = 1.5, 0.45                    # passage utilisable : durée, part voisée


def comment_ia():
    """Texte du « comment » des fichiers produits (mp4, mkv, mp3) avec une voix imitée par IA."""
    return f'{MENTION_IA} ({USAGE_ARTISTE})'


def meta_ia():
    """Options ffmpeg de la mention « imitation par IA » : rien tant que le doublage n'a pas de voix d'une vidéo."""
    return ['-metadata', f'comment={MENTION_SORTIE}'] if MENTION_SORTIE else []


def voix_imitation_ia(voix):
    """Les voix réelles (voix_membres) dont la fiche porte imitation_ia."""
    return [m for m in voix_membres(voix) if (m.get('fiche') or {}).get('imitation_ia')]


def mentionner_imitation_ia(voix, rapport):
    """Avec une voix gardée d'une vidéo : « imitation par IA » dans rapport['imitation_ia'] et dans le comment des
    fichiers produits (MENTION_SORTIE, lu par meta_ia) ; sinon rien, comme avant."""
    global MENTION_SORTIE
    imitees = voix_imitation_ia(voix)
    MENTION_SORTIE = comment_ia() if imitees else None
    if imitees:
        rapport['imitation_ia'] = {'mention': MENTION_IA, 'usage': USAGE_ARTISTE, 'voix': [m['id'] for m in imitees]}
    else:
        rapport.pop('imitation_ia', None)


def dossier_de_resultat(source):
    """(dossier travail/, dossier travail/<voix>/ avec rapport.json) d'un doublage : source = son dossier de résultat
    (<sorties>/<titre>), son dossier travail/, ou une vidéo (ou un mp3) doublée, rangée dans ce dossier."""
    p = Path(source).expanduser().resolve()
    if not p.exists():
        raise SystemExit(f'introuvable : {p}')
    d = p.parent if p.is_file() else p
    t = d if (d / 'voix_source.wav').is_file() else d / 'travail'
    if not (t / 'voix_source.wav').is_file():
        raise SystemExit(f'{p} n\'est pas un doublage fait par doubler (travail/voix_source.wav manque ; '
                         'un doublage plus ancien se refait avec --remix)')
    rapports = sorted(t.glob('*/rapport.json'))
    if not rapports:
        raise SystemExit(f'{t} : aucun rapport.json (doublage inachevé ?)')
    return t, rapports[0].parent


def chanteurs_du_rapport(rapport):
    """Les chanteurs d'un doublage, dans l'ordre d'apparition : [(clé, secondes chantées)]. La clé est celle de la voix
    cible du passage (homme, femme, chanteur1…) ; « voix » quand le doublage n'en distingue pas."""
    ordre = {}
    for m in rapport.get('morceaux') or []:
        if m.get('muet') or not (m.get('voise_s') or 0) > 0:
            continue
        cle = m.get('chanteur') or 'voix'
        ordre[cle] = ordre.get(cle, 0.0) + float(m['fin_s']) - float(m['debut_s'])
    return list(ordre.items())


def choisir_chanteur(chanteurs, demande):
    """La clé du chanteur voulu (--chanteur N, 1 pour le premier à chanter, ou sa clé) ; seul : pas besoin de le dire."""
    cles = [c for c, _ in chanteurs]
    if not cles:
        raise SystemExit('aucun passage chanté ou parlé dans ce doublage')
    liste = ', '.join(f'{k} = {c} ({s:.0f} s)' for k, (c, s) in enumerate(chanteurs, 1))
    if demande is None:
        if len(cles) > 1:
            raise SystemExit(f'{len(cles)} voix dans ce doublage : dire laquelle garder avec --chanteur N ({liste})')
        return cles[0]
    if demande in cles:
        return demande
    if str(demande).isdigit() and 1 <= int(demande) <= len(cles):
        return cles[int(demande) - 1]
    raise SystemExit(f'--chanteur {demande} : pas dans ce doublage ({liste})')


def passages_seuls(rapport, chanteur):
    """Les passages où seul ce chanteur chante : [(début_s, fin_s, part voisée)] d'après rapport.json. Écartés : les
    muets, ceux d'un autre chanteur, ceux avec chœurs, voix à l'unisson ou plusieurs voix (voix_pistes, passages en
    duo de l'affectation), les trop courts et les trop peu voisés."""
    ensemble = [(float(p['debut_s']), float(p['fin_s'])) for p in (rapport.get('affectation') or {}).get('passages') or []
                if isinstance(p.get('voix'), list) and len(p['voix']) > 1]
    sortie = []
    for m in rapport.get('morceaux') or []:
        a, b = float(m['debut_s']), float(m['fin_s'])
        if m.get('muet') or (m.get('chanteur') or 'voix') != chanteur or m.get('f0_med') is None:
            continue
        if m.get('unisson') or m.get('plusieurs'):
            continue
        vp = m.get('voix_pistes') or {}
        if any(str(k).startswith('choeurs') for k in vp) or any(isinstance(v, list) for v in vp.values()):
            continue
        if len(set(vp.values())) > 1:
            continue
        if any(min(b, fb) - max(a, fa) > 0.05 for fa, fb in ensemble):
            continue
        voise = float(m.get('voise_s') or 0) / max(b - a, 1e-6)
        if b - a >= PASSAGE_SEUL_MIN_S and voise >= PASSAGE_SEUL_MIN_VOISE:
            sortie.append((a, b, voise))
    return sortie


def choisir_passages(passages, niveaux):
    """Les meilleurs passages seuls pour une référence de REF_VIDEO_CIBLE_S : on prend d'abord ceux dont la voix est la
    plus présente (niveau, part voisée), sans dépasser REF_VIDEO_MAX_S ; rendus dans l'ordre du temps, avec leur total.
    niveaux : niveau en dB de chaque passage (même ordre que passages)."""
    haut = max(niveaux) if niveaux else 0.0
    classes = sorted(zip(passages, niveaux), key=lambda pn: -(50 * pn[0][2] + 1.5 * (pn[1] - haut)))
    pris, total = [], 0.0
    for (a, b, v), _ in classes:
        if total >= REF_VIDEO_CIBLE_S:
            break
        if total + (b - a) <= REF_VIDEO_MAX_S:
            pris.append((a, b, v))
            total += b - a
    return sorted(pris), total


def voix_depuis(source, nom, chanteur=None):
    """Garde comme voix cible la voix d'un chanteur d'un doublage fini : d'après rapport.json, ses meilleurs passages
    de chant seul (voir passages_seuls et choisir_passages) pris dans travail/voix_source.wav (voix d'origine isolée,
    sans musique) sont assemblés en une référence de 15 à 30 s, comme --ajouter-voix. La fiche porte origine « video »,
    imitation_ia et « voix d'artiste, usage privé » ; aucun calcul sur GPU."""
    import numpy as np
    if not re.fullmatch(NOM_VOIX, nom):
        raise SystemExit('nom de voix : minuscules, chiffres, - ou _ (ex. voix-b, chanteur2)')
    d = VOIX / nom
    if (d / 'voix.json').exists():
        raise SystemExit(f'la voix {nom} existe déjà ({d}) : choisir un autre nom ou effacer ce dossier')
    t, tv = dossier_de_resultat(source)
    rapport = json.loads((tv / 'rapport.json').read_text())
    cle = choisir_chanteur(chanteurs_du_rapport(rapport), chanteur)
    passages = passages_seuls(rapport, cle)
    if not passages:
        raise SystemExit(f'aucun passage où {cle} chante seul (chœurs, unisson ou voix mêlées partout) : '
                         'cette voix ne peut pas être gardée proprement')
    sr = 44100
    x = lire_brut(t / 'voix_source.wav', 'highpass=f=70', sr)
    niveaux = []
    for a, b, _ in passages:
        y = x[int(a * sr):int(b * sr)]
        niveaux.append(float(10 * np.log10(np.mean(y ** 2) + 1e-12)) if len(y) else -120.0)
    pris, total = choisir_passages(passages, niveaux)
    if total < REF_VIDEO_MIN_S / 2:
        raise SystemExit(f'{total:.0f} s de chant seul seulement pour {cle} (au moins {REF_VIDEO_MIN_S / 2:.0f} s) : '
                         'trop peu pour une voix')
    alertes = []
    if total < REF_VIDEO_MIN_S:
        alertes.append(f'court : {total:.0f} s de chant seul (au moins {REF_VIDEO_MIN_S:.0f} conseillées)')
    marge, pause = int(0.05 * sr), np.zeros(int(0.2 * sr))
    morceaux = []
    for a, b, _ in pris:
        y = x[int(a * sr) + marge:int(b * sr) - marge].copy()
        f = np.linspace(0, 1, min(441, len(y) // 2))
        y[:len(f)] *= f
        y[-len(f):] *= f[::-1]
        morceaux += [y, pause]
    extrait = np.concatenate(morceaux[:-1])
    env, _ = enveloppe(extrait)
    rsb = float(np.percentile(env, 90) - np.percentile(env, 10))
    detail = (f'doubler --voix-depuis : {len(pris)} passages de chant seul du chanteur « {cle} » '
              f'({", ".join(f"{a:.1f}–{b:.1f} s" for a, b, _ in pris)}) de la voix d\'origine isolée')
    extra = {'origine': 'video', 'imitation_ia': True, 'mention': USAGE_ARTISTE, 'origine_detail': detail,
             'consentement': 'voix d\'artiste : imitation par IA, usage privé seulement ; jamais publiée ni diffusée',
             'chanteur': cle, 'passages_s': [[round(a, 2), round(b, 2)] for a, b, _ in pris]}
    fiche, med = ecrire_voix(nom, d, extrait, sr, float(total), rsb, alertes, detail, extra)
    print(f"voix {nom} gardée ({d}) : {fiche['duree_s']} s de {len(pris)} passages de chant seul de « {cle} », parole "
          f"{med:.0f} Hz ({note(med)}), centre de chant {FACTEUR_CHANT * med:.0f} Hz")
    print(f'attention : {AVERTISSEMENT_ARTISTE}')
    for al in alertes:
        print('  ATTENTION :', al)


# --- Choix des flux et de l'extrait -----------------------------------------------------------------------------------

def flux(info, genre):
    return [s for s in info['streams'] if s.get('codec_type') == genre]


def flux_video(info):
    v = [s for s in flux(info, 'video') if not s.get('disposition', {}).get('attached_pic')]
    if not v:
        raise RuntimeError('aucune image dans ce fichier')
    return v[0]


def a_une_image(info):
    """Vrai si le fichier a une image (une pochette jointe à un mp3 n'en est pas une) ; sinon c'est un son seul (mp3,
    wav, flac, m4a, ogg, opus…) : doubler le traite sans image, ni remise sur la vidéo."""
    return any(not s.get('disposition', {}).get('attached_pic') for s in flux(info, 'video'))


def flux_audio(info):
    a = flux(info, 'audio')
    if not a:
        raise RuntimeError('aucun son dans ce fichier')
    return next((s for s in a if s.get('disposition', {}).get('default')), a[0])


def image_cle(video, info, t):
    """Dernière image clé à t ou avant (temps relatif au début du fichier) : l'image est copiée sans réencodage, l'extrait
    commence donc là, son et image ensemble."""
    v = flux_video(info)
    debut_fichier = float(info['format'].get('start_time', 0) or 0)
    absolu = t + debut_fichier
    sortie = lancer(['ffprobe', '-v', 'error', '-select_streams', str(v['index']), '-skip_frame', 'nokey',
                     '-show_entries', 'frame=pts_time,best_effort_timestamp_time', '-of', 'csv=p=0',
                     '-read_intervals', f'{max(0.0, absolu - 30):.3f}%{absolu + 0.05:.3f}', str(video)])
    temps = []
    for ligne in sortie.split():
        for champ in ligne.split(','):
            try:
                temps.append(float(champ))
                break
            except ValueError:
                continue
    avant = [x for x in temps if x <= absolu + 1e-3]
    return (max(avant) - debut_fichier) if avant else t


def preparer_source(video, info, debut, duree, travail):
    a = flux_audio(info)
    src = {'video': str(video), 'flux_audio': a['index'], 'langue': a.get('tags', {}).get('language'),
           'canaux_origine': a.get('channels'), 'codec_origine': a.get('codec_name')}
    if not a_une_image(info):
        # son seul : pas d'image clé, l'extrait commence où on le demande ; rien à caler sur une image
        src['audio_seul'] = True
        total = float(info['format'].get('duration') or 0) or None
        if debut is not None or duree is not None:
            demande = debut or 0.0
            if total is not None and demande >= total:
                raise RuntimeError(f'--debut {demande:g} s : après la fin du son ({total:.1f} s)')
            fin = (demande + duree) if duree else total
            if total is not None and fin is not None:
                fin = min(fin, total)
            src.update({'debut_demande': demande, 'debut': round(demande, 3)})
            if fin is not None:
                src['duree'] = round(fin - demande, 3)
        src['decalage_son'] = 0.0
        coupe = (['-ss', src['debut']] + (['-t', src['duree']] if 'duree' in src else [])) if 'debut' in src else []
        ff(*coupe, '-i', video, '-map', f"0:{a['index']}", '-ac', 2, '-ar', 44100, '-c:a', 'pcm_f32le',
           travail / 'original.wav')
        with open(travail / 'source.json', 'w') as f:
            json.dump(src, f, ensure_ascii=False, indent=1)
        return src
    if debut is not None or duree is not None:
        demande = debut or 0.0
        k = image_cle(video, info, demande)
        fin = (demande + duree) if duree else float(info['format']['duration'])
        src.update({'debut_demande': demande, 'debut': round(k + 0.001, 3), 'duree': round(fin - k, 3)})
        decalage = 0.0
    else:
        debut_fichier = float(info['format'].get('start_time', 0) or 0)
        decalage = float(a.get('start_time', 0) or 0) - debut_fichier
    src['decalage_son'] = round(decalage, 4) if abs(decalage) > 0.001 else 0.0
    coupe = (['-ss', src['debut'], '-t', src['duree']] if 'debut' in src else [])
    ff(*coupe, '-i', video, '-map', f"0:{a['index']}", '-ac', 2, '-ar', 44100, '-c:a', 'pcm_f32le', travail / 'original.wav')
    with open(travail / 'source.json', 'w') as f:
        json.dump(src, f, ensure_ascii=False, indent=1)
    return src


# --- Kaggle ----------------------------------------------------------------------------------------------------------

class KaggleIndisponible(RuntimeError):
    """Kaggle ne peut pas prendre la session (refus, quota épuisé, accès refusé, file « queued » trop longue) : avec
    --calcul auto, doubler passe alors à Modal."""


def charger_quota():
    """Le module voixla.quota de l'interface (sans GTK) : lecture de « kaggle quota » et son cache, déjà utilisés par
    l'interface ; à côté de ce fichier une fois le paquet installé (/usr/lib/voix-la/voixla), dans interface/ du dépôt.
    None s'il est introuvable. Rien n'est lancé à l'import ; voixla n'importe jamais doubler.py au chargement."""
    for base in (DEPOT, DEPOT / 'interface'):
        if (base / 'voixla' / 'quota.py').is_file():
            if str(base) not in sys.path:
                sys.path.insert(0, str(base))
            return importlib.import_module('voixla.quota')
    return None


def quota_kaggle_avant_poussee(estimation_s, auto=False, sans_quota=False):
    """Lit le quota de GPU Kaggle (la même lecture, et le même cache, que l'interface) avant de pousser un noyau et le
    dit en une ligne. Quota épuisé ou trop bas pour l'estimation (avec la marge de l'interface) : un avertissement ;
    avec --calcul auto, KaggleIndisponible, donc la bascule sur Modal (sans_quota : --sans-quota, pas de bascule).
    Lecture impossible (pas de réseau, commande absente, module introuvable) : un avertissement, le doublage continue.
    Rend la lecture {utilise_s, total_s, remise, lu_le}, ou None."""
    try:
        q = charger_quota()
        if q is None:
            raise RuntimeError('module du quota introuvable')
        lecture, raison = q.lecture_kaggle(commande=KAGGLE)
    except Exception as e:  # noqa: BLE001
        lecture, raison = None, str(e) or type(e).__name__
    if not lecture:
        dire(f'Kaggle : quota non lu ({raison}) : la session continue sans lecture du quota')
        return None
    # une lecture gardée avant la remise à zéro n'est plus vraie : la semaine repart de zéro
    if lecture['remise'] <= time.time():
        dire('Kaggle : la remise à zéro du quota est passée depuis la dernière lecture : quota entier supposé')
        return lecture
    reste = max(0.0, lecture['total_s'] - lecture['utilise_s'])
    dire(f"Kaggle : {q.heures(reste)} de GPU restantes cette semaine, remise {q.jour_heure(lecture['remise'])}"
         + (f' (dernière lecture, Kaggle ne répond pas : {raison})' if raison else ''))
    besoin = estimation_s * (1 + q.MARGE)
    if reste > 0 and besoin <= reste:
        return lecture
    motif = ('quota épuisé' if reste <= 0 else
             f'la session estimée à {q.heures(estimation_s)} ({q.heures(besoin)} avec la marge) ne tient pas dans '
             f'les {q.heures(reste)} restantes')
    if auto and not sans_quota:
        raise KaggleIndisponible(f'Kaggle : {motif}')
    dire(f'attention : {motif} ; Kaggle laisse parfois finir une session commencée, sinon elle sera arrêtée. '
         'Attendre la remise, ou --calcul auto (Modal en secours)')
    return lecture


def preparer_jeu(travaux, voix, dossier, bits=16):
    """Le dossier « jeu » d'une session : la référence de la voix choisie (de chaque voix, avec une voix par chanteur) et le
    son des vidéos seulement, en FLAC 16 bits (bits=24 : clé envoi_flac ; gain de chaque vidéo noté dans tr['gain_entree'],
    à transmettre au noyau). Rend (dossier, octets envoyés, octets en WAV). Kaggle l'envoie en jeu de données, Modal et
    Runpod le portent dans leur conteneur ; il n'est jamais gardé après la session."""
    jeu = dossier / 'jeu'
    shutil.rmtree(jeu, ignore_errors=True)
    jeu.mkdir(parents=True)
    for m in voix_a_envoyer(voix):
        shutil.copyfile(m['reference'], jeu / f"voix-{m['id']}.wav")
    taille, taille_wav = 0, 0
    for tr in travaux:
        tr['gain_entree'] = encoder_flac(tr['travail'] / 'original.wav', jeu / tr['entree'], bits)
        tr['bits_envoi'] = int(bits)
        tr['taille_envoi'] = (jeu / tr['entree']).stat().st_size
        taille += tr['taille_envoi']
        taille_wav += (tr['travail'] / 'original.wav').stat().st_size
    return jeu, taille, taille_wav


def joindre_affinages(jeu, voix):
    """Voix affinées (choisir_affinage) : le point de contrôle compact et sa config de chaque voix qui en prend un, dans
    le jeu de données privé de la session, avec la référence (Kaggle seulement : jamais sur Modal ni Runpod). Rend la
    taille envoyée, en octets."""
    taille = 0
    for m in voix_membres(voix):
        i = m.get('affinage')
        if not i:
            continue
        shutil.copyfile(i['chemin'], jeu / i['fichier'])
        taille += (jeu / i['fichier']).stat().st_size
        if i.get('chemin_config'):
            shutil.copyfile(i['chemin_config'], jeu / i['config'])
    return taille


def envoyer_jeu(travaux, voix, dossier, bits=16):
    """Une version du jeu de données privé par session : la référence de la voix choisie (de chaque voix, avec une voix
    par chanteur) et le son des vidéos seulement, en FLAC 16 bits (bits=24 : clé envoi_flac ; gain de chaque vidéo noté
    dans tr['gain_entree'], à transmettre au noyau)."""
    jeu, taille, taille_wav = preparer_jeu(travaux, voix, dossier, bits)
    joindre_affinages(jeu, voix)
    with open(jeu / 'dataset-metadata.json', 'w') as f:
        json.dump({'title': JEU.split('/')[1], 'id': JEU, 'licenses': [{'name': 'unknown'}]}, f)
    existe = kaggle('datasets', 'status', JEU)[0] == 0
    noms = [m['id'] for m in voix_a_envoyer(voix)]
    dire(f'Kaggle : envoi du son de {len(travaux)} vidéo(s) ({taille / 1e6:.0f} Mo en FLAC {bits} bits au lieu de '
         f'{taille_wav / 1e6:.0f} Mo '
         f"en WAV) et de {'la voix ' + noms[0] if len(noms) == 1 else 'les voix ' + ' et '.join(noms)} dans le jeu privé {JEU}")
    code, texte = (kaggle('datasets', 'version', '-p', str(jeu), '-m', f"{len(travaux)} video(s), voix {voix['id']}") if existe
                   else kaggle('datasets', 'create', '-p', str(jeu)))
    if code or re.search(r'error|fail|invalid', texte, re.I):
        raise KaggleIndisponible('Kaggle : jeu de données refusé : ' + texte.strip()[-500:])
    debut = time.time()
    while True:
        _, fichiers = kaggle('datasets', 'files', JEU)
        _, etat = kaggle('datasets', 'status', JEU)
        if all(tr['entree'] in fichiers for tr in travaux) and re.search('ready', etat, re.I):
            break
        if time.time() - debut > 20 * 60:
            raise RuntimeError('Kaggle : jeu de données toujours en préparation après 20 min')
        time.sleep(10)
    time.sleep(30)   # le noyau monte la dernière version prête
    shutil.rmtree(jeu, ignore_errors=True)


# Sans historique (voir estimer_noyau_s), sur deux cartes : part du temps de GPU (deux cartes additionnées) que le
# nettoyage et YingMusic-SVC prennent en temps réel, chargements à part (mesuré le 05/11/2026 : 0,69 et 0,55) ; part de
# leur durée que coûtent les paroles, faites sur la carte 1 pendant que la carte 0 commence la conversion YingMusic-SVC :
# la moitié (la carte 0 convertit seule pendant ce temps ; mesuré le 06/11/2026 : 0,4 à 0,45), jamais moins que ce qui
# dépasse la conversion (paroles plus longues que toute la conversion à deux cartes)
FACTEURS_DEUX_CARTES = {'nettoyage': 0.70, 'conversion': 0.55, 'paroles': 0.5}
# Une carte (cartes=1) : le temps de GPU du nettoyage et de YingMusic-SVC que notent les sessions à deux cartes (deux
# cartes additionnées, tâches et morceaux seuls) ramené à celui d'une carte seule, qui lit, assemble et écrit chaque
# piste dans ce temps-là (mesuré le 06/11/2026 sur la même chanson de 2 min 49, à une puis à deux cartes : nettoyage
# 376 s contre 346, conversion 504 s contre 482). Toujours à une carte, ce que ces deux étapes prennent en plus de leur
# temps de GPU et de leur chargement, quelle que soit la durée du son (démarrage de leur processus, préparation de la
# voix de référence…), sans session passée à une carte pour le mesurer (04 au 06/11/2026 : 3 à 4 s et 13 à 15 s)
FACTEURS_UNE_CARTE = {'nettoyage': 1.09, 'conversion': 1.04}
SURCOUTS_UNE_CARTE_S = {'nettoyage': 3.5, 'conversion': 13.5}
# Même chanson, déjà doublée : son de même durée, à MEME_CHANSON_S près, plus long que MEME_CHANSON_MIN_S (un extrait
# court peut tomber sur la durée d'un autre)
MEME_CHANSON_S, MEME_CHANSON_MIN_S = 0.05, 60.0


def rapports_passes(sorties, n=30):
    """Les n derniers rapport.json (<sorties>/*/travail/*/rapport.json) d'un dossier de sorties, ou de plusieurs (une
    liste ; un rapport vu deux fois ne compte qu'une fois), du plus ancien au plus récent."""
    dossiers = [sorties] if isinstance(sorties, (str, os.PathLike)) else list(sorties)
    vus = {}
    for s in dossiers:
        for p in Path(s).expanduser().glob('*/travail/*/rapport.json'):
            try:
                vus.setdefault(p.resolve(), p.stat().st_mtime)
            except OSError:
                continue
    return sorted(vus, key=vus.get)[-n:]


# Une voix par chanteur avec les deux versions de chaque passage (versions_duo) : la conversion de chaque piste est à
# refaire dans l'autre voix. Part de la conversion automatique que cela ajoute : tous les passages (toutes), environ
# la moitié (utiles : incertains, ambigus, chantés ensemble ou voisins d'un changement de voix)
SURCOUT_VERSIONS_DUO = {'toutes': 1.0, 'utiles': 0.5, 'non': 0.0}


def estimer_noyau_s(durees_s, pas, sorties, nettoyage=True, mode='auto', moteur=MOTEUR_DEFAUT, paroles=True, voix_cibles=1,
                    cartes=1, versions_duo='non', voix_comparees=1, personnes=False):
    """Durée probable d'une session (de l'envoi du noyau à sa fin), d'après la durée audio des vidéos et les rapports
    passés (rapports_passes : sous <sorties>/*/travail/*/, sorties pouvant être une liste de dossiers) : démarrage (file
    Kaggle comprise) + installation + chargement des modèles, le reste de la session (chargement de la séparation, fin
    des vidéos, fin du noyau), puis par seconde d'audio la séparation et l'analyse, le nettoyage (chant) et la conversion
    (par pas de diffusion ; voix nettoyée : voix principale, chœurs et passages repris par la piste de secours convertis
    à part, environ 1,5 fois plus), enfin les paroles (une part fixe : démarrage, chargement de Whisper large-v3 et du
    traducteur depuis leur copie locale ; puis transcription et traduction, par seconde d'audio).
    La conversion se mesure sur les sessions passées au même nombre de pas s'il y en a (elle n'est pas proportionnelle
    aux pas : 50 pas prennent 1,3 fois 30 pas sur la même chanson), et sur la même chanson si elle a déjà été doublée
    (même durée de son, MEME_CHANSON_S) : elle dépend surtout de la place des chœurs, que la durée seule ne dit pas (du
    04 au 06/11/2026, de 0,042 à 0,099 s par pas et par seconde de son ; une chanson aux chœurs partout en fait deux
    pistes entières).
    Le mode n'est connu qu'après la séparation : en mode auto, l'estimation suppose du chant (la plus longue). Défauts
    prudents sans historique (nettoyage : banc d'essai du 04/11/2026 ; paroles : essais du 06/11/2026).
    Deux cartes (cartes=2, machine GPU T4 x2) : les temps par seconde d'audio restent des temps de GPU (somme des
    cartes) ; le nettoyage et la conversion YingMusic-SVC, partagés entre les cartes, n'en prennent qu'une part en temps
    réel (FACTEURS_DEUX_CARTES, ou ce qu'ont pris les sessions passées à deux cartes), et la séparation d'un lot environ
    la moitié (jamais moins que la plus longue vidéo). Avec YingMusic-SVC, les paroles (P, leur durée sur la carte 1,
    attente du chargement de la carte 0 comprise) passent pendant la conversion (Y, sa durée à deux cartes) : elles
    coûtent max(0,5 × P, P − Y). Une carte, la parole ou Seed-VC : les paroles après la conversion, P en entier.
    Une carte (cartes=1) : le temps de GPU du nettoyage et de YingMusic-SVC noté par une session à deux cartes compte
    pour ce qu'il aurait pris sur une carte seule (FACTEURS_UNE_CARTE), et ces deux étapes coûtent en plus ce qu'elles
    prennent hors de leur temps de GPU et de leur chargement (SURCOUTS_UNE_CARTE_S, ou ce qu'elles ont pris aux
    sessions passées à une carte)."""
    # Voix à comparer (voix_comparees > 1) : la séparation, le nettoyage et les paroles ne se font qu'une fois ; la
    # conversion est refaite pour chaque voix (elle seule se multiplie), avec la référence de chaque voix à préparer.
    # Les sessions passées qui comparaient des voix ne servent pas aux parts fixes (leur durée mêle les voix).
    import statistics
    une = cartes <= 1
    fixes, autres, extras, sep, net, convs, par, par_fixes, par_fixes_carte = [], [], [], [], [], [], [], [], []
    f_net, f_conv = [], []
    surcouts = {'nettoyage': [], 'conversion': []}
    f_par = FACTEURS_DEUX_CARTES['paroles']
    for p in rapports_passes(sorties):
        try:
            r = json.loads(p.read_text())
            d, tps = float(r['duree_s']), r.get('temps', {})
            tl = r.get('temps_local', {})
            if tl.get('calcul', 'kaggle') != 'kaggle':
                continue   # session Modal ou Runpod : d'autres cartes, d'autres temps ; l'estimation est celle de Kaggle
            sk = tl.get('session_kaggle', {})
            v = r.get('variantes', {}).get('voix_convertie.flac', {})
            nettoyee = bool((r.get('nettoyage') or {}).get('applique'))
            seule = tl.get('videos_dans_la_session') == 1 and not tl.get('voix_comparees')
            deux = (tl.get('gpus') or 1) >= 2
            ying_v = (v.get('moteur') or 'yingmusic') == 'yingmusic'
            # paroles faites sur la carte 1 pendant la conversion (leur durée, comprise dans yingmusic_total_s)
            pendant = sk.get('paroles_pendant_conversion_s')
            if sk.get('installation_s') is not None:
                fixes.append(sk['installation_s'] + (sk.get('chargement_modeles_s') or 0)
                             + (tl.get('attente_demarrage_noyau_s') or 0))
                if sk.get('chargement_nettoyage_s') is not None or sk.get('chargement_yingmusic_s') is not None:
                    extras.append((sk.get('chargement_nettoyage_s') or 0) + (sk.get('chargement_yingmusic_s') or 0))
                if seule and d > 5 and tl.get('noyau_depuis_envoi_s') and not tl.get('reprise'):
                    # le reste de la session, hors des parts estimées ici : démarrage du noyau, chargement de la
                    # séparation, fin de la vidéo, écriture et fin du noyau, jusqu'à ce que doubler la voie finie
                    ying_s = sk.get('yingmusic_total_s')
                    reste = (tl['noyau_depuis_envoi_s'] - (tl.get('attente_demarrage_noyau_s') or 0) - sk['installation_s']
                             - (sk.get('chargement_modeles_s') or 0) - (tps.get('separation_s') or 0)
                             - (tps.get('analyse_s') or 0) - (sk.get('nettoyage_totale_s') or 0)
                             - (ying_s if ying_s is not None else (tps.get('conversion_s') or 0))
                             - (0 if pendant is not None else (sk.get('paroles_total_s') or 0)))
                    if 0 < reste < 600:
                        autres.append(reste)
            if d > 5 and tps.get('separation_s'):
                sep.append((tps['separation_s'] + tps.get('analyse_s', 0)) / d)
            # estimation à une carte d'après une session à deux cartes : son temps de GPU ramené à une carte seule
            # (la conversion seulement si YingMusic-SVC l'a partagée entre les cartes)
            if d > 5 and nettoyee and tps.get('nettoyage_s'):
                net.append(tps['nettoyage_s'] / d * (FACTEURS_UNE_CARTE['nettoyage'] if une and deux else 1.0))
            if d > 5 and v.get('conversion_s') and v.get('pas_diffusion'):
                e = FACTEURS_UNE_CARTE['conversion'] if une and deux and sk.get('yingmusic_gpu_s') and ying_v else 1.0
                # (par pas et par seconde de son, pas, voix nettoyée, durée du son : même pas, même chanson)
                convs.append((v['conversion_s'] / d / v['pas_diffusion'] * e, v['pas_diffusion'], nettoyee, d))
            if not deux and seule:
                # une carte : ce que le nettoyage et YingMusic-SVC prennent hors de leur temps de GPU et de leur chargement
                if nettoyee and tps.get('nettoyage_s') and sk.get('nettoyage_totale_s') is not None:
                    x = sk['nettoyage_totale_s'] - (sk.get('chargement_nettoyage_s') or 0) - tps['nettoyage_s']
                    if 0 <= x < 120:
                        surcouts['nettoyage'].append(x)
                if (ying_v and v.get('conversion_s') and sk.get('yingmusic_total_s') is not None
                        and len(r.get('variantes') or {}) == 1):
                    x = sk['yingmusic_total_s'] - (sk.get('chargement_yingmusic_s') or 0) - v['conversion_s']
                    if 0 <= x < 120:
                        surcouts['conversion'].append(x)
            if 'paroles_copie_s' in sk and sk.get('paroles_total_s') is not None and seule:
                # tout ce qui n'est pas transcription (démarrage du processus, chargements, traduction) compte comme fixe ;
                # seulement les noyaux qui copient les modèles sur le disque local (avant : 5 min de chargement). Sur la
                # carte 1 pendant la conversion, l'attente du chargement de YingMusic-SVC sur la carte 0 en fait partie
                (par_fixes_carte if pendant is not None else par_fixes).append(
                    max(float(sk['paroles_total_s']) - float(tps.get('paroles_s') or 0), 0.0))
            if d > 5 and tps.get('paroles_s'):
                par.append(tps['paroles_s'] / d)
            if deux and seule:
                # part du temps de GPU (somme des cartes) que le nettoyage et YingMusic-SVC ont pris en temps réel ;
                # paroles pendant la conversion : leur part (f_par) retirée, si la carte 1 a rejoint la conversion
                if sk.get('nettoyage_gpu_s'):
                    f_net.append((sk['nettoyage_totale_s'] - (sk.get('chargement_nettoyage_s') or 0)) / sk['nettoyage_gpu_s'])
                if sk.get('yingmusic_gpu_s'):
                    x = sk['yingmusic_total_s'] - (sk.get('chargement_yingmusic_s') or 0)
                    if pendant is None or x > pendant:
                        f_conv.append((x - f_par * (pendant or 0)) / sk['yingmusic_gpu_s'])
        except (OSError, ValueError, KeyError, TypeError):
            continue

    def debit_conversion(duree, nettoyee):
        """Conversion par pas et par seconde de son d'une vidéo de cette durée : sessions passées au même nombre de pas
        s'il y en a, celles de la même chanson parmi elles s'il y en a ; None sans historique."""
        genre = [c for c in convs if c[2] == nettoyee]
        memes_pas = [c for c in genre if c[1] == pas] or genre
        meme = [c[0] for c in memes_pas if duree > MEME_CHANSON_MIN_S and abs(c[3] - duree) <= MEME_CHANSON_S]
        return statistics.median(meme or [c[0] for c in memes_pas]) if memes_pas else None

    fixe = statistics.median(fixes) if fixes else 120.0
    autre = statistics.median(autres) if autres else 80.0
    t_sep = statistics.median(sep) if sep else 0.8
    t_net = 0.0
    chant = mode != 'parole'
    nettoie = nettoyage and chant
    if nettoie:
        fixe += statistics.median(extras) if extras else 90.0   # chargement des deux Roformer et de YingMusic-SVC
        t_net = statistics.median(net) if net else 2.3           # banc : ~9 min de plus pour 4 min de chant
    elif chant and moteur == 'yingmusic':
        fixe += 30.0   # chargement de YingMusic-SVC

    def t_conv(duree):
        t = debit_conversion(duree, False)
        t = 0.045 if t is None else t
        if nettoie:   # sans voix nettoyée passée : 1,5 fois la voix complète
            t_n = debit_conversion(duree, True)
            t = 1.5 * t if t_n is None else t_n
        return t
    if voix_cibles > 1 and personnes and not chant:   # parole à plusieurs voix : qui parle quand, une référence par voix
        fixe += 20.0 * (voix_cibles - 1) + 10.0
    if voix_cibles > 1 and chant:   # une voix par chanteur : chaque référence préparée par moteur, pistes reconnues
        fixe += 20.0 * (voix_cibles - 1)
        t_sep += 0.05
    comparees = max(1, int(voix_comparees or 1))
    if comparees > 1:   # chaque référence préparée par moteur, une analyse de la hauteur par voix
        fixe += 20.0 * (comparees - 1)
        t_sep += 0.02 * (comparees - 1)
    total, plus_longue = float(sum(durees_s)), float(max(durees_s, default=0.0))
    conversion = pas * sum(float(x) * t_conv(float(x)) for x in durees_s)
    if comparees > 1 and chant:   # la conversion de chaque voix (une voix de plus = une conversion de plus)
        conversion *= comparees
    if voix_cibles > 1 and chant:   # les deux versions de chaque passage (versions_duo)
        # chaque autre voix est une conversion de plus : (N - 1) fois la part ajoutée en duo
        conversion *= 1 + SURCOUT_VERSIONS_DUO.get(versions_duo, 0.0) * (voix_cibles - 1)
    # paroles : part fixe (copie locale des modèles) et transcription, traduction comprise, par seconde d'audio
    t_par = statistics.median(par) if par else 0.45
    p_fixe = statistics.median(par_fixes) if par_fixes else 25.0
    t_paroles = (p_fixe + total * t_par) if paroles else 0.0
    ying = chant and moteur == 'yingmusic'
    if une:
        # le nettoyage et YingMusic-SVC prennent un peu plus que leur temps de GPU et leur chargement
        surcout = sum((statistics.median(surcouts[k]) if surcouts[k] else SURCOUTS_UNE_CARTE_S[k])
                      for k, oui in (('nettoyage', nettoie), ('conversion', ying)) if oui)
        return round(autre + fixe + t_paroles + surcout + total * (t_sep + t_net) + conversion)
    # Deux cartes : seuls le nettoyage, la conversion YingMusic-SVC et la séparation d'un lot se partagent entre les
    # cartes ; les paroles passent sur la carte 1 pendant la conversion YingMusic-SVC
    f_sep = max(0.5, plus_longue / total) if len(durees_s) > 1 and total > 0 else 1.0
    borne = lambda f: min(1.0, max(0.4, f))
    fn = borne(statistics.median(f_net)) if f_net else FACTEURS_DEUX_CARTES['nettoyage']
    fc = borne(statistics.median(f_conv)) if f_conv else FACTEURS_DEUX_CARTES['conversion']
    conversion *= fc if ying else 1.0
    if paroles and ying:
        # sans session passée de ce genre : la part fixe d'avant, plus l'attente du chargement de YingMusic-SVC sur la
        # carte 0 (les modèles se chargent l'un après l'autre)
        p = (statistics.median(par_fixes_carte) if par_fixes_carte else p_fixe + 25.0) + total * t_par
        t_paroles = max(f_par * p, p - conversion)
    return round(autre + fixe + t_paroles + total * (t_sep * f_sep + t_net * fn) + conversion)


PANNE_MAXI_S = 3 * 3600   # coupure réseau tolérée pendant le suivi et le rapatriement (le noyau, lui, continue sur Kaggle)
RESEAU = re.compile(r'pas de réponse|timed? ?out|connection|connexion|network|réseau|temporary failure|name or service|'
                    r'resolve|unreachable|max retries|ssl|reset by peer|50[234]|bad gateway|service unavailable', re.I)


def panne_reseau(code, texte):
    """Échec d'une commande kaggle dû au réseau (à attendre), plutôt qu'à une vraie erreur (à signaler vite)."""
    return code == 124 or bool(RESEAU.search(texte or ''))


MACHINE_REFUSEE = re.compile(r'machine.?shape|accelerator|machineshape', re.I)


def metadonnees_noyau(noyau, jeux, sources, machine):
    """kernel-metadata.json du noyau : privé, GPU et internet, sur la machine demandée (machine_shape)."""
    return {'id': noyau, 'title': noyau.split('/')[1], 'code_file': 'doubler_kaggle.py', 'language': 'python',
            'kernel_type': 'script', 'is_private': True, 'enable_gpu': True, 'enable_tpu': False,
            'enable_internet': True, 'machine_shape': machine, 'dataset_sources': list(jeux),
            'competition_sources': [], 'kernel_sources': list(sources), 'model_sources': []}


def construire_script(reglages):
    """Le noyau prêt à partir : __REGLAGES__ remplacé (JSON en base64) et SOURCE (sa propre source) ; le même texte pour
    Kaggle, Modal et Runpod."""
    script = SCRIPT_NOYAU.read_text().replace(
        '__REGLAGES__', base64.b64encode(json.dumps(reglages).encode()).decode())
    # Kaggle exécute le script en carnet, sans fichier : il reçoit sa propre source, pour ses étapes à part (nettoyage,
    # YingMusic-SVC), chacune dans son processus
    marque = "SOURCE = '__SOURCE__'"
    if script.count(marque) != 1:
        raise RuntimeError(f'kaggle/doubler_kaggle.py : « {marque} » attendu une fois')
    return script.replace(marque, f"SOURCE = '{base64.b64encode(script.encode()).decode()}'")


def pousser_noyau(reglages, dossier, attente_maxi, noyau, jeux, sources=(), videos=()):
    """Écrit et pousse le noyau (GPU + internet, machine MACHINE : deux T4 par défaut) ; attend une place si les sessions
    GPU du compte sont prises. Une autre machine (kaggle.machine) refusée par Kaggle : nouvel essai sur MACHINE_DEFAUT (le
    noyau s'adapte au nombre de cartes qu'il trouve). Rend (heure de la poussée, numéro de version Kaggle ou None)."""
    envoi = dossier / f"envoi-{noyau.split('/')[1]}"
    shutil.rmtree(envoi, ignore_errors=True)
    envoi.mkdir(parents=True)
    (envoi / 'doubler_kaggle.py').write_text(construire_script(reglages))
    machine = MACHINE

    def ecrire_metadonnees():
        with open(envoi / 'kernel-metadata.json', 'w') as f:
            json.dump(metadonnees_noyau(noyau, jeux, sources, machine), f, indent=1)
    ecrire_metadonnees()
    debut, attente = time.time(), None
    try:
        while True:   # deux sessions GPU au plus sur le compte : la suivante attend une place
            code, texte = kaggle('kernels', 'push', '-p', str(envoi))
            if re.search(r'successfully pushed', texte, re.I):
                dire('Kaggle : noyau GPU lancé (' + texte.strip().splitlines()[-1].split('.')[0] + f', machine {machine})')
                break
            if machine != MACHINE_DEFAUT and MACHINE_REFUSEE.search(texte) and not re.search(r'GPU session count', texte, re.I):
                dire(f'Kaggle : machine {machine} refusée ({texte.strip().splitlines()[-1][-200:]}) : nouvel essai sur '
                     f'{MACHINE_DEFAUT} (GPU T4 x2)')
                machine = MACHINE_DEFAUT
                ecrire_metadonnees()
                continue
            if not re.search(r'GPU session count|concurrent|too many', texte, re.I) or time.time() - debut > attente_maxi:
                raise KaggleIndisponible('Kaggle : noyau refusé : ' + texte.strip()[-500:])
            if attente is None:
                dire('Kaggle : sessions GPU toutes prises, attente d\'une place')
                attente = Etape('attente', videos, 'sessions GPU Kaggle toutes prises : attente d\'une place').__enter__()
            time.sleep(60)
    except BaseException as e:
        if attente:
            attente.finir(e)
        raise
    if attente:
        attente.finir()
    m = re.search(r'version (\d+)', texte, re.I)
    return time.time(), (int(m.group(1)) if m else None)


def suivre_noyau(noyau, pousse, attente_maxi, videos=(), estimation_s=None, origine_limite=None, file_maxi_s=None):
    """Suit l'état du noyau jusqu'à la fin ; rend l'état final (COMPLETE, ERROR…). Une coupure réseau n'arrête pas le
    suivi : on réessaie à intervalles croissants (20 s à 5 min) jusqu'à PANNE_MAXI_S de coupure continue ; le noyau
    continue sur Kaggle et « doubler --reprendre » le retrouve. La limite attente_maxi ne compte pas les coupures.
    file_maxi_s (calcul auto) : un noyau toujours en file (QUEUED) sans avoir jamais tourné au-delà de cette durée
    lève KaggleIndisponible : doubler passe à Modal."""
    origine = pousse if origine_limite is None else origine_limite
    etat, dit, vu, pannes, roule = '', '', False, 0, False
    panne_depuis, panne_totale, pause = None, 0.0, 20.0
    etape = Etape('kaggle', videos, f"noyau {noyau}" + (f', environ {estimation_s / 60:.0f} min' if estimation_s else '')).__enter__()
    try:
        while True:
            time.sleep(pause)
            code, texte = kaggle('kernels', 'status', noyau)
            maintenant = time.time()
            if code:
                if panne_reseau(code, texte):
                    if panne_depuis is None:
                        panne_depuis = maintenant
                        dire(f"Kaggle injoignable ({texte.strip().splitlines()[-1][-120:] if texte.strip() else code}) : "
                             f'nouvel essai à intervalles croissants, jusqu\'à {PANNE_MAXI_S / 3600:.0f} h de coupure')
                    for v in videos:
                        EV('kaggle', v, statut='injoignable', depuis_s=round(maintenant - pousse),
                           panne_s=round(maintenant - panne_depuis), estimation_s=estimation_s)
                    if maintenant - panne_depuis > PANNE_MAXI_S:
                        raise RuntimeError(f'Kaggle injoignable depuis {(maintenant - panne_depuis) / 3600:.1f} h ; le noyau '
                                           'a pu finir sur Kaggle : relancer plus tard « doubler --reprendre »')
                    pause = min(300.0, pause * 1.5)
                    continue
                pannes += 1   # autre erreur (droits, noyau introuvable…) : on ne s'acharne pas
                if pannes >= 15:
                    raise RuntimeError('Kaggle : état indisponible : ' + texte.strip()[-300:])
                continue
            if panne_depuis is not None:
                panne_totale += maintenant - panne_depuis
                dire(f'Kaggle de nouveau joignable, après {(maintenant - panne_depuis) / 60:.0f} min de coupure')
                panne_depuis = None
            pannes, pause = 0, 20.0
            m = re.search(r'status "?(?:\w+\.)?(\w+)"?', texte, re.I)
            etat = (m.group(1) if m else 'inconnu').upper()
            for v in videos:
                EV('kaggle', v, statut=etat.lower(), depuis_s=round(maintenant - pousse), estimation_s=estimation_s)
            if etat != dit:
                dire(f'Kaggle : {etat.lower()} ({(maintenant - pousse) / 60:.1f} min)')
                dit = etat
            en_cours = bool(re.search(r'QUEUED|RUNNING|NEW|PENDING', etat))
            vu = vu or en_cours
            roule = roule or 'RUNNING' in etat
            if file_maxi_s and not roule and re.search(r'QUEUED|NEW|PENDING', etat) \
                    and maintenant - pousse - panne_totale > file_maxi_s:
                raise KaggleIndisponible(f'Kaggle : noyau toujours en file ({etat.lower()}) après '
                                         f'{(maintenant - pousse - panne_totale) / 60:.0f} min, sans GPU')
            if not en_cours and (vu or maintenant - pousse - panne_totale > 300):
                break
            if maintenant - origine - panne_totale > attente_maxi:
                raise RuntimeError(f'Kaggle : noyau toujours en cours après {attente_maxi // 60} min')
    except BaseException as e:
        etape.finir(e)
        raise
    # un échec du noyau est signalé ici, mais son journal est rapatrié quand même (message d'erreur plus bas)
    etape.finir(None if etat == 'COMPLETE' else f'noyau terminé en {etat.lower()}')
    return etat


def lire_journal(retour):
    """Lignes des journaux *.log du noyau rapatriés dans retour (liste JSON de {data}, comme ceux de Kaggle)."""
    lignes = []
    for f in Path(retour).glob('*.log'):
        try:
            lignes += [l.get('data', '').rstrip() for l in json.loads(f.read_text())]
        except ValueError:
            pass
    return [l for l in '\n'.join(lignes).splitlines() if l.strip()]


def erreur_sortie(retour, etat, attendu, moyen):
    """L'exception d'une sortie de noyau inutilisable (accès ou fichier refusé, noyau fini sans résultat), ou None. Chez
    Kaggle, un accès refusé (GPU ou internet absents du noyau) est KaggleIndisponible ; ailleurs, une vraie erreur."""
    journal = lire_journal(retour)
    refus = next((l for l in journal if 'ACCÈS REFUSÉ' in l or 'FICHIER ABSENT' in l), None)
    if refus:
        return (KaggleIndisponible if moyen == 'Kaggle' and 'ACCÈS REFUSÉ' in refus else RuntimeError)(f'{moyen} : {refus}')
    if etat != 'COMPLETE' or not (Path(retour) / attendu).exists():
        utiles = [l for l in journal if not re.search(r'Warning|warn\(|NbConvert|it/s\]|s/it\]', l)]
        return RuntimeError(f'{moyen} : noyau terminé en {etat.lower()} sans résultat ; fin du journal :\n'
                            + '\n'.join(utiles[-25:]))
    return None


def rapatrier_noyau(noyau, retour, etat, motif=None, attendu='session.json', videos=(), etapes=None):
    """Télécharge les sorties du noyau dans retour (coupures réseau tolérées comme pour le suivi), puis vérifie qu'il n'a
    pas été refusé et qu'il a rendu le fichier attendu. etapes (dict) : l'étape « rapatriement » y est laissée ouverte
    en cas de réussite, pour que l'appelant la close après le décodage des fichiers. Rend la durée du téléchargement."""
    debut = time.time()
    shutil.rmtree(retour, ignore_errors=True)
    retour.mkdir(parents=True)
    rapatriement = Etape('rapatriement', videos, 'téléchargement des résultats du noyau').__enter__()
    try:
        essais, pause = 0, 15.0
        while True:
            code, texte = kaggle('kernels', 'output', noyau, '-p', str(retour), '--force', *(['--file-pattern', motif] if motif else []))
            if code == 0:
                break
            essais += 1
            if panne_reseau(code, texte):
                if time.time() - debut > PANNE_MAXI_S:
                    raise RuntimeError('Kaggle injoignable : sorties du noyau non rapatriées ; relancer plus tard « doubler --reprendre »')
                if essais == 1:
                    dire('Kaggle injoignable pendant le rapatriement : nouvel essai à intervalles croissants')
            elif essais >= 5:
                break   # pas une coupure : la vérification ci-dessous dira ce qui manque
            time.sleep(pause)
            pause = min(300.0, pause * 1.5)
    except BaseException as e:
        rapatriement.finir(e)
        raise
    duree = round(time.time() - debut, 1)
    erreur = erreur_sortie(retour, etat, attendu, 'Kaggle')
    if erreur:
        rapatriement.finir(str(erreur).splitlines()[0])
        raise erreur
    if etapes is None:
        rapatriement.finir()
    else:
        etapes['rapatriement'] = rapatriement
    return duree


def lancer_noyau(reglages, dossier, retour, attente_maxi, noyau=None, jeux=None, sources=(), motif=None,
                 attendu='session.json', videos=(), estimation_s=None, etapes=None, apres_poussee=None, file_maxi_s=None,
                 commande='doubler', cartes=None):
    """Pousse le noyau, suit son état, rapatrie ses sorties dans retour. apres_poussee(heure, version) est appelé dès
    que Kaggle a accepté le noyau (fichier de session pour --reprendre). La session GPU est inscrite au journal durable
    (sessions-gpu.jsonl) dès la poussée, et close dès que le noyau a fini : commande dit qui l'a lancée."""
    noyau = noyau or NOYAU
    jeux = (JEU,) if jeux is None else jeux
    pousse, version = pousser_noyau(reglages, dossier, attente_maxi, noyau, jeux, sources, videos)
    journal_gpu_debut('kaggle', noyau, pousse, commande, cartes=cartes, machine=MACHINE, version=version,
                      estimation_s=estimation_s)
    if apres_poussee:
        apres_poussee(pousse, version)
    try:
        etat = suivre_noyau(noyau, pousse, attente_maxi, videos, estimation_s, file_maxi_s=file_maxi_s)
    except BaseException as e:
        journal_gpu_fin('kaggle', pousse, statut_gpu(e))
        raise
    fin = time.time()
    journal_gpu_fin('kaggle', pousse, 'reussie' if etat == 'COMPLETE' else 'echouee', fin)
    rapatriement_s = rapatrier_noyau(noyau, retour, etat, motif, attendu, videos, etapes)
    return {'pousse_epoch': pousse, 'version_noyau': version, 'noyau_depuis_envoi_s': round(fin - pousse, 1),
            'rapatriement_s': rapatriement_s}


# --- Mixage et remise sur la vidéo -----------------------------------------------------------------------------------

# Mix v2. Nuances : la voix convertie suit l'enveloppe de niveau de la voix d'origine (couplets doux, refrains
# puissants). Seed-VC et la compression aplatissent l'interprétation : sur un duo homme/femme, la voix d'origine varie de
# 5,6 dB d'une tranche de 10 s à l'autre, la voix convertie de 3 dB. Enveloppes mesurées sous 4 kHz (les « s » n'y
# comptent pas : le dé-esseur s'en charge), fenêtres RMS de 50 ms toutes les 10 ms, écart rapporté à son médian,
# borné, puis lissé ; nul hors des trames où les deux voix sont présentes (le bruit des silences n'est pas remonté).
NUANCES = {'trame_s': 0.01, 'fenetre_trames': 5, 'lissage_trames': 15, 'borne_db': 6.0, 'presence_db': 35.0,
           'plancher_dbfs': -70.0, 'bande_hz': 4000}
# « S » adoucis : deesser de ffmpeg, réglé (i=0,45) pour une voix au niveau actif DEESSER_NIVEAU_DBFS ; il dépend du
# niveau (±6 dB d'entrée : de -1,6 à -13,7 dB sur les « s »), d'où une mise au niveau avant et le gain inverse après.
# Mesuré sur la voix convertie d'un duo homme/femme : « s » -7 dB (bande 5-9 kHz), voyelles -0,02 dB (brillance -0,3 dB).
DEESSER = 'deesser=i=0.45:m=0.5:f=0.5'
DEESSER_NIVEAU_DBFS = -18.5
LIMITE = 10 ** (-1 / 20)   # limiteur final : -1 dBTP (0,891), au lieu de 0,95 sur les échantillons jusqu'au 04/11/2026


def energies_trames(fichier, filtre=None, sr=16000, trame_s=0.01):
    """Énergie moyenne (carré) de chaque trame de 10 ms du fichier mis en mono, lue en continu par ffmpeg (jamais le
    fichier entier en mémoire : une vidéo d'une heure passe aussi)."""
    import numpy as np
    pas = int(sr * trame_s)
    cmd = ['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-i', str(fichier), '-vn', '-ac', '1', '-ar', str(sr),
           *(['-af', filtre] if filtre else []), '-f', 'f32le', '-']
    with tempfile.TemporaryFile() as erreurs:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=erreurs)
        morceaux, reste = [], np.zeros(0, np.float32)
        while True:
            b = proc.stdout.read(pas * 4 * 1000)   # 10 s
            if not b:
                break
            x = np.concatenate([reste, np.frombuffer(b[:len(b) // 4 * 4], np.float32)])
            n = len(x) // pas * pas
            morceaux.append((x[:n].astype(np.float64).reshape(-1, pas) ** 2).mean(1))
            reste = x[n:]
        proc.stdout.close()
        if proc.wait():
            erreurs.seek(0)
            raise RuntimeError(f'lecture impossible : {fichier}\n{erreurs.read().decode(errors="replace")[-800:]}')
    return np.concatenate(morceaux) if morceaux else np.zeros(0)


def niveau_actif_db(e, presence_db=35.0, plancher=-70.0):
    """Niveau (dBFS) des trames où le son est présent : à moins de presence_db sous le haut de l'enveloppe."""
    import numpy as np
    if not len(e):
        return None
    L = 10 * np.log10(e + 1e-12)
    actif = L > max(float(np.percentile(L, 95)) - presence_db, plancher)
    return float(10 * np.log10(e[actif].mean() + 1e-12)) if actif.any() else None


def courbe_nuances(e_src, e_conv, R=NUANCES):
    """Correction (dB, une valeur par trame de 10 ms) pour que la voix convertie suive les nuances de la voix d'origine."""
    import numpy as np
    n = min(len(e_src), len(e_conv))
    k = np.ones(R['fenetre_trames']) / R['fenetre_trames']
    Ls = 10 * np.log10(np.convolve(e_src[:n], k, 'same') + 1e-12)
    Lc = 10 * np.log10(np.convolve(e_conv[:n], k, 'same') + 1e-12)

    def presente(L):
        return L > max(float(np.percentile(L, 95)) - R['presence_db'], R['plancher_dbfs'])
    deux = presente(Ls) & presente(Lc)
    info = {'trames_deux_voix': round(float(deux.mean()), 3)}
    if deux.sum() < 100:   # moins d'une seconde en commun : rien à suivre
        return np.zeros(n), {**info, 'appliquee': False}
    d = Ls - Lc
    centre = float(np.median(d[deux]))
    brut = np.where(deux, d - centre, 0.0)
    c = np.clip(brut, -R['borne_db'], R['borne_db'])
    h = np.hanning(R['lissage_trames'] + 2)[1:-1]
    c = np.convolve(c, h / h.sum(), 'same')
    info.update({'appliquee': True, 'ecart_median_db': round(centre, 2),
                 'part_bornee': round(float((np.abs(brut[deux]) > R['borne_db']).mean()), 3),
                 'correction_p5_p95_db': [round(float(v), 2) for v in np.percentile(c[deux], [5, 95])]})
    return c, info


def appliquer_courbe(entree, sortie, c_db, trame_s=0.01, sr=44100):
    """sortie = entree x 10^(c/20), gain interpolé entre les centres des trames ; lu et écrit en continu (ffmpeg)."""
    import numpy as np
    ch = int(sonder(entree)['streams'][0]['channels'])
    centres = (np.arange(len(c_db)) + 0.5) * trame_s
    g = 10 ** (np.asarray(c_db, np.float64) / 20)
    with tempfile.TemporaryFile() as err_l, tempfile.TemporaryFile() as err_e:
        lecteur = subprocess.Popen(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-i', str(entree), '-ar', str(sr),
                                    '-f', 'f32le', '-'], stdout=subprocess.PIPE, stderr=err_l)
        ecrivain = subprocess.Popen(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(sr),
                                     '-ac', str(ch), '-i', '-', '-c:a', 'pcm_f32le', str(sortie)],
                                    stdin=subprocess.PIPE, stderr=err_e)
        pos = 0
        try:
            while True:
                b = lecteur.stdout.read(sr * 10 * ch * 4)
                if not b:
                    break
                x = np.frombuffer(b[:len(b) // (4 * ch) * 4 * ch], np.float32).reshape(-1, ch)
                gi = np.interp((pos + np.arange(len(x))) / sr, centres, g) if len(g) else np.ones(len(x))
                ecrivain.stdin.write((x * gi[:, None]).astype(np.float32).tobytes())
                pos += len(x)
        finally:
            ecrivain.stdin.close()
            lecteur.stdout.close()
            codes = (lecteur.wait(), ecrivain.wait())
        if any(codes):
            err_l.seek(0)
            err_e.seek(0)
            raise RuntimeError(f'gain des nuances impossible : {entree}\n'
                               f'{(err_l.read() + err_e.read()).decode(errors="replace")[-800:]}')


def calculer_reste(t):
    """instrumental.wav (musique, bruits) = original.wav - voix_source.wav, recalculé à chaque mixage, --remix compris :
    un instrumental.wav existant n'est jamais réutilisé. Soustraction en numpy, lue et écrite en continu : amix de
    ffmpeg 6.1 ignore le signe des poids (weights='1 -1' additionnait, d'où une voix d'origine 6 dB trop forte sous la
    voix convertie dans les doublages faits jusqu'au 04/11/2026). Garde-fous : reste + voix = original, reste pas plus
    fort que l'original, et presque pas corrélé à la voix (0,03 quand c'est juste, 0,84 avec l'ancienne erreur)."""
    import numpy as np
    sortie, tmp = t / 'instrumental.wav', t / '.instrumental.wav'
    with tempfile.TemporaryFile() as err_o, tempfile.TemporaryFile() as err_v, tempfile.TemporaryFile() as err_e:
        lecteurs = [subprocess.Popen(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-i', str(f), '-ac', '2', '-ar', '44100',
                                      '-f', 'f32le', '-'], stdout=subprocess.PIPE, stderr=err)
                    for f, err in ((t / 'original.wav', err_o), (t / 'voix_source.wav', err_v))]
        ecrivain = subprocess.Popen(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', '44100',
                                     '-ac', '2', '-i', '-', '-c:a', 'pcm_f32le', str(tmp)], stdin=subprocess.PIPE, stderr=err_e)
        so = sv = sr = srv = se = 0.0
        n_o = n_v = 0
        try:
            while True:
                bo, bv = (l.stdout.read(44100 * 10 * 8) for l in lecteurs)   # 10 s stéréo
                if not bo and not bv:
                    break
                o = np.frombuffer(bo[:len(bo) // 8 * 8], np.float32).reshape(-1, 2).astype(np.float64)
                v = np.frombuffer(bv[:len(bv) // 8 * 8], np.float32).reshape(-1, 2).astype(np.float64)
                n_o, n_v = n_o + len(o), n_v + len(v)
                if len(v) < len(o):   # voix plus courte (ne devrait pas arriver : le noyau la cale sur l'original)
                    v = np.vstack([v, np.zeros((len(o) - len(v), 2))])
                v = v[:len(o)]
                r = (o - v).astype(np.float32)
                ecrivain.stdin.write(r.tobytes())
                r = r.astype(np.float64)
                so, sv, sr = so + (o * o).sum(), sv + (v * v).sum(), sr + (r * r).sum()
                srv, se = srv + (r * v).sum(), se + ((r + v - o) ** 2).sum()
        finally:
            ecrivain.stdin.close()
            for l in lecteurs:
                l.stdout.close()
            codes = [l.wait() for l in lecteurs] + [ecrivain.wait()]
        if any(codes):
            for e in (err_o, err_v, err_e):
                e.seek(0)
            tmp.unlink(missing_ok=True)
            raise RuntimeError('calcul de la musique seule impossible :\n'
                               + b''.join(e.read() for e in (err_o, err_v, err_e)).decode(errors='replace')[-800:])
    db = lambda e: 10 * math.log10(e / max(n_o, 1) / 2 + 1e-30)
    m = {'niveau_original_db': round(db(so), 2), 'niveau_voix_db': round(db(sv), 2), 'niveau_reste_db': round(db(sr), 2),
         'correlation_reste_voix': round(srv / math.sqrt(sr * sv), 4) if sr > 0 and sv > 0 else 0.0,
         'ecart_reconstruction_db': round(db(se) - db(so), 1) if so > 0 else None, 'echantillons': n_o,
         'echantillons_voix': n_v}
    erreurs = []
    if abs(n_v - n_o) > 4410:
        erreurs.append(f'voix isolée de {n_v} échantillons pour un original de {n_o}')
    if m['niveau_reste_db'] > m['niveau_original_db'] + 1.0:
        erreurs.append(f"musique seule plus forte que l'original ({m['niveau_reste_db']:.1f} dB contre "
                       f"{m['niveau_original_db']:.1f} dB) : la voix a été ajoutée au lieu d'être retirée ?")
    if m['correlation_reste_voix'] > 0.3:
        erreurs.append(f"il reste de la voix dans la musique seule (corrélation {m['correlation_reste_voix']:.2f} avec la "
                       'voix isolée ; 0,03 attendu)')
    if m['ecart_reconstruction_db'] is not None and m['ecart_reconstruction_db'] > -100:
        erreurs.append(f"musique + voix ne redonnent pas l'original (écart {m['ecart_reconstruction_db']:.0f} dB)")
    if erreurs:
        tmp.unlink(missing_ok=True)
        raise RuntimeError('musique seule fausse, mixage arrêté : ' + ' ; '.join(erreurs))
    os.replace(tmp, sortie)
    return m


# --- Transposition de la chanson : la musique seule, sur le PC (Rubber Band R3, transposition.py) -----------------------

_TRANSPOSITION = None
_AVIS_RUBBERBAND = []


def charger_transposition():
    """Le module transposition.py (à côté de doubler.py), chargé par son chemin."""
    global _TRANSPOSITION
    if _TRANSPOSITION is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location('transposition_voixla', DEPOT / 'transposition.py')
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _TRANSPOSITION = m
    return _TRANSPOSITION


# ---------------------------------------------------------------- moteur ElevenLabs (facultatif, depuis l'hôte)
# La clé ne quitte jamais l'hôte : le noyau (Kaggle, Modal, Runpod) tourne en yingmusic, puis la voix source
# (transposée) est convertie ici par l'API speech-to-speech d'ElevenLabs.

_ELEVENLABS = None


def charger_elevenlabs():
    """Le module moteur_elevenlabs.py (à côté de doubler.py), chargé par son chemin."""
    global _ELEVENLABS
    if _ELEVENLABS is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location('moteur_elevenlabs_voixla', DEPOT / 'moteur_elevenlabs.py')
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _ELEVENLABS = m
    return _ELEVENLABS


def fiche_voix_maj(nom, **champs):
    """Met à jour voix.json de la voix `nom` (écriture atomique) ; rend la fiche. Un champ à None est retiré."""
    fiche = VOIX / nom / 'voix.json'
    if not fiche.exists():
        raise SystemExit(f'voix inconnue : {nom}')
    f = json.loads(fiche.read_text())
    for k, v in champs.items():
        if v is None:
            f.pop(k, None)
        else:
            f[k] = v
    tmp = fiche.with_name('voix.json.tmp')
    tmp.write_text(json.dumps(f, ensure_ascii=False, indent=2) + '\n')
    os.replace(tmp, fiche)
    return f


def voix_artiste(fiche):
    """Vrai pour une voix gardée d'une vidéo (imitation d'artiste) : jamais clonée chez un tiers."""
    return bool(fiche.get('imitation_ia') or fiche.get('origine') == 'video')


def confirmer_consentement(nom):
    """Note dans voix.json que la personne a donné son accord pour être clonée (champ daté)."""
    f = json.loads((VOIX / nom / 'voix.json').read_text()) if (VOIX / nom / 'voix.json').exists() else None
    if f is None:
        raise SystemExit(f'voix inconnue : {nom}')
    if voix_artiste(f):
        raise SystemExit(f'{nom} est une voix d\'artiste gardée d\'une vidéo : pas de consentement possible ici')
    quand = datetime.datetime.now().isoformat(timespec='seconds')
    fiche_voix_maj(nom, consentement_confirme=quand,
                   consentement=f'confirmé le {quand[:10]} : la personne est d\'accord pour être clonée')
    print(f'consentement de {nom} confirmé ({quand})')


def consentement_ok(fiche):
    return bool(fiche.get('consentement_confirme'))


def client_elevenlabs():
    el = charger_elevenlabs()
    ok, raison = el.pret()
    if not ok:
        raise SystemExit(f'ElevenLabs indisponible : {raison}. Autre moteur : {el.AUTRES_MOTEURS}')
    return el.Client()


def afficher_credits_elevenlabs(en_json=False):
    el = charger_elevenlabs()
    try:
        abo = client_elevenlabs().abonnement()
    except el.ErreurElevenLabs as e:
        raise SystemExit(str(e))
    info = {'offre': abo.get('tier'), 'limite': abo.get('character_limit'), 'utilises': abo.get('character_count'),
            'restant': abo['restant'], 'remise': abo['remise'],
            'clonage_instantane': abo.get('can_use_instant_voice_cloning'),
            'voix': abo.get('voice_slots_used'), 'voix_max': abo.get('voice_limit')}
    if en_json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return
    print(f"ElevenLabs, offre {info['offre']} : {info['restant']} crédits restants sur {info['limite']} ce mois-ci"
          + (f", remise à zéro le {info['remise']}" if info['remise'] else '')
          + (f" ; voix clonées : {info['voix']}/{info['voix_max']}" if info['voix_max'] is not None else ''))
    print(f'  1 minute de voix convertie ≈ {el.CREDITS_PAR_MINUTE} crédits')


def retirer_clone_elevenlabs(nom):
    """Supprime chez ElevenLabs le clone de la voix `nom` et l'oublie dans voix.json."""
    fiche = VOIX / nom / 'voix.json'
    if not fiche.exists():
        raise SystemExit(f'voix inconnue : {nom}')
    clone = json.loads(fiche.read_text()).get('elevenlabs') or {}
    if not clone.get('voice_id'):
        print(f'{nom} : aucun clone ElevenLabs')
        return
    el = charger_elevenlabs()
    try:
        client_elevenlabs().supprimer_voix(clone['voice_id'])
    except el.ErreurElevenLabs as e:
        if e.statut != 404:
            raise SystemExit(str(e))
    fiche_voix_maj(nom, elevenlabs=None)
    print(f'{nom} : clone ElevenLabs supprimé')


def verifier_voix_elevenlabs(voix):
    """Refuse une voix d'artiste ou sans consentement confirmé (avant tout envoi à ElevenLabs)."""
    f = voix.get('fiche') or {}
    if voix_artiste(f):
        raise SystemExit(f"{voix['id']} est une voix d'artiste gardée d'une vidéo : jamais clonée chez ElevenLabs "
                         f'(usage privé seulement). Autre moteur : {charger_elevenlabs().AUTRES_MOTEURS}')
    if not consentement_ok(f):
        raise SystemExit(f"{voix['id']} : consentement non confirmé. Seulement la voix d'une personne d'accord pour "
                         f"être clonée ; si c'est le cas : doubler --confirmer-consentement {voix['id']}")


def clone_elevenlabs(client, voix, abo):
    """voice_id du clone de la voix : celui de voix.json s'il correspond encore à la référence, sinon un nouveau
    clone (l'ancien est alors supprimé)."""
    el = charger_elevenlabs()
    verifier_voix_elevenlabs(voix)
    sha = sha256_fichier(voix['reference'])
    clone = (voix.get('fiche') or {}).get('elevenlabs') or {}
    if clone.get('voice_id') and clone.get('reference_sha256') == sha:
        return clone['voice_id']
    el.verifier_clonage(abo, deja_clonee=bool(clone.get('voice_id')))
    dire(f"ElevenLabs : clonage instantané de {voix['affichage']}")
    vid = client.cloner(f"voixla-{voix['id']}", [voix['reference']], 'Voix-là, avec le consentement de la personne')
    if clone.get('voice_id'):
        try:
            client.supprimer_voix(clone['voice_id'])
        except el.ErreurElevenLabs:
            pass
    nouveau = {'voice_id': vid, 'cree': datetime.datetime.now().isoformat(timespec='seconds'), 'reference_sha256': sha}
    voix['fiche'] = fiche_voix_maj(voix['id'], elevenlabs=nouveau)
    return vid


def duree_prevue(v, a):
    """Durée (s) de voix à convertir pour une vidéo, si elle se sait sans rien télécharger ; sinon None."""
    chemin, debut, duree = lire_video(v, a)
    if duree:
        return float(duree)
    f = Path(str(chemin)).expanduser()
    if not f.is_file():
        return None
    try:
        return max(0.0, duree_s(f) - float(debut or 0))
    except Exception:  # noqa: BLE001
        return None


def preparer_elevenlabs(a, voix):
    """Avant le lot : clé présente, une seule voix, consentement confirmé, crédits du mois suffisants pour ce qui se
    mesure d'avance (chaque conversion revérifie juste avant, sur sa durée réelle). Sinon refuse et propose un autre
    moteur."""
    el = charger_elevenlabs()
    if voix.get('comparees') or len(voix_membres(voix)) > 1:
        raise SystemExit('--moteur elevenlabs : une seule voix (ni --comparer, ni une voix par chanteur). '
                         f'Autre moteur : {el.AUTRES_MOTEURS}')
    verifier_voix_elevenlabs(voix)
    client = client_elevenlabs()
    try:
        abo = client.abonnement()
        durees = [duree_prevue(v, a) for v in a.videos]
        connues = sum(d for d in durees if d)
        credits = el.estimer_credits(connues)
        el.verifier_budget(abo, max(credits, 1))
        clone = (voix.get('fiche') or {}).get('elevenlabs') or {}
        el.verifier_clonage(abo, deja_clonee=bool(clone.get('voice_id')))
    except el.ErreurElevenLabs as e:
        raise SystemExit(str(e))
    inconnues = sum(1 for d in durees if not d)
    dire(f"ElevenLabs ({a.elevenlabs_modele}) : ≈ {credits} crédits estimés"
         + (f" (+ {inconnues} vidéo(s) de durée encore inconnue)" if inconnues else '')
         + f", {abo['restant']} restants ce mois-ci" + (f", remise à zéro le {abo['remise']}" if abo['remise'] else ''))


def elevenlabs_session(a):
    """Champs de SESSION qui permettent à --reprendre de refaire la voix ElevenLabs."""
    if not getattr(a, 'elevenlabs', False):
        return {}
    return {'elevenlabs': True, 'elevenlabs_modele': a.elevenlabs_modele}


def decalage_elevenlabs(rapport):
    """Demi-tons appliqués à la voix source avant conversion : ceux du noyau pour la voix principale."""
    try:
        d = rapport['transposition']['voix'][0].get('decalage_voix_dt')
        if d is not None:
            return float(d)
    except (KeyError, IndexError, TypeError, AttributeError):
        pass
    try:
        return float(rapport['decision_hauteur']['voix_principale']['decalage'] or 0)
    except (KeyError, TypeError, ValueError):
        return 0.0


def convertir_elevenlabs(tr, a, voix):
    """Remplace voix_convertie.flac (du noyau) par la conversion ElevenLabs de la voix source transposée ; vérifie
    les crédits juste avant. Ne refait rien si rapport.json dit déjà elevenlabs (pas de double paiement)."""
    el = charger_elevenlabs()
    f_rapport = tr['tv'] / 'rapport.json'
    rapport = json.loads(f_rapport.read_text())
    if rapport.get('moteur') == 'elevenlabs':
        return
    source = tr['travail'] / 'voix_source.wav'
    if not source.exists():
        raise RuntimeError(f'ElevenLabs : voix source absente ({source})')
    client = client_elevenlabs()
    abo = client.abonnement()
    duree = el.duree_echantillons(source) / el.SR
    credits = el.estimer_credits(duree)
    el.verifier_budget(abo, credits)
    vid = clone_elevenlabs(client, voix, abo)
    dt = decalage_elevenlabs(rapport)
    entree = source
    if abs(dt) > 1e-3:
        entree = tr['travail'] / 'elevenlabs_source_transposee.wav'
        charger_transposition().transposer_fichier(source, entree, dt)
    modele = getattr(a, 'elevenlabs_modele', None) or el.MODELE_DEFAUT
    dire(f'ElevenLabs : conversion de {duree:.0f} s (≈ {credits} crédits sur {abo["restant"]} restants, {modele})')
    t0 = time.time()
    res = el.convertir_fichier(client, vid, entree, tr['tv'] / 'voix_convertie.flac', tr['travail'] / 'elevenlabs',
                               modele=modele, dire=dire)
    rapport['moteur_noyau'] = rapport.get('moteur') or a.moteur
    rapport['moteur'] = 'elevenlabs'
    info = rapport.setdefault('moteur_info', {})
    info['noyau'] = rapport['moteur_noyau']
    info['utilise'] = 'elevenlabs'
    rapport['elevenlabs'] = {'modele': modele, 'voice_id': vid, 'morceaux': res['morceaux'],
                             'duree_s': round(res['duree_s'], 2), 'credits_estimes': res['credits_estimes'],
                             'credits_restants_avant': abo['restant'], 'decalage_dt': round(dt, 3),
                             'conversion_s': round(time.time() - t0, 1)}
    tmp = f_rapport.with_name('rapport.json.tmp')
    tmp.write_text(json.dumps(rapport, ensure_ascii=False, indent=2))
    os.replace(tmp, f_rapport)


def transposition_disponible():
    """(vrai, '') si Rubber Band R3 est utilisable (librubberband.so.2, paquet librubberband2), sinon (faux, raison)."""
    try:
        return charger_transposition().disponible()
    except Exception as e:  # noqa: BLE001 — module absent ou illisible : pas de transposition
        return False, str(e)


def transposition_demandee(a):
    """Valeur de « transposer » envoyée au noyau pour ce doublage : celle demandée (auto, non ou N), mais « non » si Rubber
    Band manque : la voix garde alors l'octave seule (règle d'avant), avec un avertissement (une fois par session)."""
    v = getattr(a, 'transposer', 'auto')
    if v == 'non':
        return v
    ok, raison = transposition_disponible()
    if ok:
        return v
    if not _AVIS_RUBBERBAND:
        _AVIS_RUBBERBAND.append(raison)
        dire(f'ATTENTION : Rubber Band indisponible ({raison}) : la chanson ne sera pas transposée, la voix garde le décalage '
             "d'octave seul, comme avant. Pour transposer : sudo apt install librubberband2")
    return 'non'


def musique_transposee(t, dt):
    """La musique seule à mixer : (fichier, info). dt = 0 : travail/instrumental.wav. Sinon travail/instrumental_transpose_<dt>.wav,
    la musique seule transposée de dt demi-tons par Rubber Band R3, à durée exacte, gardée en cache dans travail/ (un
    --remix la réutilise tant que le son d'origine et la voix isolée n'ont pas changé). Sans Rubber Band, ou si la
    transposition échoue : avertissement et travail/instrumental.wav (info['applique'] faux)."""
    inst = t / 'instrumental.wav'
    info = {'musique_dt': dt, 'applique': False}
    if not dt:
        return inst, info
    ok, raison = transposition_disponible()
    if not ok:
        dire(f"ATTENTION : Rubber Band indisponible ({raison}) : la musique n'est PAS transposée de {dt:+d} demi-tons alors que "
             "la voix convertie l'a été : elle sera fausse sur la musique d'origine. Installer librubberband2 "
             "(sudo apt install librubberband2), puis refaire le mixage avec --remix")
        return inst, {**info, 'raison': f'Rubber Band indisponible : {raison}'}
    sortie = t / f'instrumental_transpose_{dt}.wav'
    n_inst = echantillons(inst)[0]
    sources = [t / 'original.wav', t / 'voix_source.wav']
    try:
        frais = (sortie.exists() and echantillons(sortie)[0] == n_inst
                 and sortie.stat().st_mtime_ns >= max(f.stat().st_mtime_ns for f in sources if f.exists()))
    except Exception:  # noqa: BLE001 — cache illisible : on le refait
        frais = False
    if frais:
        return sortie, {**info, 'applique': True, 'cache': True, 'fichier': sortie.name, 'moteur': 'Rubber Band R3'}
    tmp = t / f'.instrumental_transpose_{dt}.wav'
    debut = time.time()
    try:
        n = charger_transposition().transposer_fichier(inst, tmp, dt)
        if abs(n - n_inst) > 0:
            raise RuntimeError(f'durée transposée de {n} échantillons pour {n_inst}')
        os.replace(tmp, sortie)
    except Exception as e:  # noqa: BLE001 — jamais de mixage en moins : musique d'origine, avec avertissement
        tmp.unlink(missing_ok=True)
        dire(f"ATTENTION : transposition de la musique impossible ({str(e).strip().splitlines()[-1][:200] if str(e).strip() else e!r}) : "
             "musique d'origine gardée, la voix convertie sera fausse dessus")
        return inst, {**info, 'raison': f'transposition échouée : {e}'}
    return sortie, {**info, 'applique': True, 'cache': False, 'fichier': sortie.name, 'moteur': 'Rubber Band R3',
                    'secondes': round(time.time() - debut, 1)}


def avis_remix_transposition(a, rapport):
    """--remix suit la décision du rapport (la voix est déjà convertie) : dit clairement ce qu'une demande contraire
    (--transposer non ou N, ou la configuration) ne peut pas changer sans reconvertir. Rend le texte de l'avis, ou None."""
    dt = int((rapport.get('transposition') or {}).get('musique_dt') or 0)
    voulu = getattr(a, 'transposer', 'auto')
    if not getattr(a, 'remix', False) or voulu == 'auto':
        return None
    if voulu == 'non' and dt:
        return (f'--transposer non ne peut pas changer la voix avec --remix : elle a été convertie dans la chanson transposée '
                f'de {dt:+d} demi-tons, et la musique transposée reste la seule juste avec elle. Pour doubler sans '
                'transposition, relancer sans --remix (reconversion sur Kaggle)')
    if isinstance(voulu, int) and voulu != dt:
        return (f'--transposer {voulu:+d} ne peut pas changer la voix avec --remix : elle a été convertie avec une transposition '
                f'de {dt:+d} demi-tons, gardée ; pour {voulu:+d}, relancer sans --remix (reconversion sur Kaggle)')
    return None


def ligne_transposition(rapport):
    """Une ligne lisible de rapport['transposition'] (doubler, interface), ou None sans décision (rapports d'avant)."""
    tp = rapport.get('transposition')
    if not isinstance(tp, dict):
        return None
    dt = int(tp.get('musique_dt') or 0)
    if tp.get('mode') != 'chant':
        return None
    if not dt:
        return f"chanson non transposée ({tp.get('raison') or 'octave seule'})"
    v = (tp.get('voix') or [{}])[0]
    med = ''
    if v.get('avant_hz') and v.get('apres_hz'):
        med = f" : médiane {v['avant_hz']['p50']:.0f} → {v['apres_hz']['p50']:.0f} Hz"
    zone = f", zone {v['zone_hz'][0]:.0f}–{v['zone_hz'][1]:.0f} Hz" if v.get('zone_hz') else ''
    return f"chanson transposée de {dt:+d}".replace('-', '−') + f' demi-tons pour la voix{med}{zone}'


def voix_v2(t, tv, voix_fichier, hp, info):
    """Voix sèche du mix v2 : chaîne v1 (passe-haut, compression douce), puis dé-esseur au niveau de référence, puis
    nuances de la voix d'origine. Rend le fichier stéréo seche_<voix>.wav (mêmes noms de fichiers qu'en v1)."""
    seche = tv / f'seche_{voix_fichier.stem}.wav'
    comprimee, deessee = tv / f'.comprimee_{voix_fichier.stem}.wav', tv / f'.deessee_{voix_fichier.stem}.wav'
    try:
        ff('-i', voix_fichier, '-af',
           f'highpass=f={hp},acompressor=threshold=-20dB:ratio=2.5:attack=10:release=150,pan=stereo|c0=c0|c1=c0',
           '-c:a', 'pcm_f32le', comprimee)
        bande = f"lowpass=f={NUANCES['bande_hz']}"
        e_conv = energies_trames(comprimee, bande)
        e_src = energies_trames(t / 'voix_source.wav', f'highpass=f={hp},{bande}')
        actif = niveau_actif_db(e_conv)
        mise = 0.0 if actif is None else DEESSER_NIVEAU_DBFS - actif
        ff('-i', comprimee, '-af', f'volume={mise:.3f}dB,{DEESSER},volume={-mise:.3f}dB', '-c:a', 'pcm_f32le', deessee)
        c, info['nuances'] = courbe_nuances(e_src, e_conv)
        info['deesser'] = {'filtre': DEESSER, 'niveau_actif_voix_dbfs': None if actif is None else round(actif, 1),
                           'mise_au_niveau_db': round(mise, 2)}
        appliquer_courbe(deessee, seche, c)
    finally:
        for f in (comprimee, deessee):
            f.unlink(missing_ok=True)
    return seche


def mixer(t, tv, mode, voix_db, reverb_db, voix_fichier, sortie_wav, gains=None, version=2, info=None, musique=None):
    """Voix sèche (passe-haut, compression douce ; en v2, dé-esseur et nuances de la voix d'origine) au niveau moyen de
    la voix d'origine + voix_db ; en chant, reverb synthétique reverb_db en dessous ; limiteur à 0,95. gains imposés :
    ceux du mix principal (variantes de comparaison). info reçoit les mesures du mix v2. musique : la musique seule du
    mix (défaut travail/instrumental.wav ; la chanson transposée, musique_transposee, quand la voix l'est)."""
    musique = musique or t / 'instrumental.wav'
    duree = duree_s(musique)
    hp = 90 if mode == 'chant' else 70
    info = {} if info is None else info
    info['version'] = version
    if version >= 2:
        seche = voix_v2(t, tv, voix_fichier, hp, info)
    else:
        seche = tv / f'seche_{voix_fichier.stem}.wav'
        ff('-i', voix_fichier, '-af',
           f'highpass=f={hp},acompressor=threshold=-20dB:ratio=2.5:attack=10:release=150,pan=stereo|c0=c0|c1=c0',
           '-c:a', 'pcm_f32le', seche)
    cible = moyenne_db(t / 'voix_source.wav')
    g = dict(gains or {})
    if 'seche' not in g:
        g['seche'] = cible - moyenne_db(seche) + voix_db
    rev = None
    if mode == 'chant':
        rev = reverb(tv, seche, f'reverb_{voix_fichier.stem}.wav', duree)
        if 'reverb' not in g:
            g['reverb'] = cible - moyenne_db(rev) + voix_db + reverb_db
    assembler(t, seche, rev, g, sortie_wav, musique=True, fichier_musique=musique)
    return g, cible


def reverb(tv, seche, nom, duree):
    """Reverb synthétique de la voix sèche (réponse impulsionnelle tv/reverb_ir.wav, faite une fois), coupée à duree."""
    ir = tv / 'reverb_ir.wav'
    if not ir.exists():
        ff('-f', 'lavfi', '-i', 'anoisesrc=d=1.6:c=pink:r=44100:a=0.5:seed=11', '-f', 'lavfi',
           '-i', 'anoisesrc=d=1.6:c=pink:r=44100:a=0.5:seed=23', '-filter_complex',
           '[0][1]join=inputs=2:channel_layout=stereo,afade=t=out:st=0:d=1.6:curve=exp,highpass=f=250,lowpass=f=6500', ir)
    rev = tv / nom
    ff('-i', seche, '-i', ir, '-filter_complex', '[0:a]adelay=25|25[d];[d][1:a]afir[w]',
       '-map', '[w]', '-t', f'{duree:.3f}', '-c:a', 'pcm_f32le', rev)
    return rev


def assembler(t, seche, rev, g, sortie_wav, musique=True, fichier_musique=None):
    """Mix final : musique seule + voix sèche (gain g['seche']) + reverb (g['reverb'], s'il y en a une), puis limiteur.
    musique faux : la voix convertie seule, telle qu'elle sonne dans le mix (piste « voix convertie seule » de la vidéo) :
    même graphe, musique mise à zéro (elle ne sert plus qu'à donner au résultat la durée du mix). fichier_musique : la
    musique seule à mixer (défaut travail/instrumental.wav ; la chanson transposée, de même durée, avec une voix transposée)."""
    entrees = ['-i', fichier_musique or t / 'instrumental.wav', '-i', seche]
    graphe, fond = ('', '[0:a]') if musique else ('[0:a]volume=0[z];', '[z]')
    graphe += f"[1:a]volume={g['seche']:.2f}dB[s];"
    if rev is not None:
        entrees += ['-i', rev]
        graphe += f"[2:a]volume={g['reverb']:.2f}dB[r];{fond}[s][r]amix=inputs=3:normalize=0:duration=first,"
    else:
        graphe += f'{fond}[s]amix=inputs=2:normalize=0:duration=first,'
    # limiteur sur la crête vraie (détection suréchantillonnée x4), -1 dBTP environ ; latency=1 : sans elle, alimiter
    # retarde le mix de 5 ms (son en retard sur l'image)
    graphe += f'aresample={4 * 44100},alimiter=limit={LIMITE:.4f}:level=disabled:latency=1,aresample=44100[m]'
    ff(*entrees, '-filter_complex', graphe, '-map', '[m]', '-c:a', 'pcm_s24le', sortie_wav)


# --- Auto-tune : x42-autotune (fat1) par le filtre lv2 de ffmpeg, sur la voix sèche, avant la reverb ------------------
#
# La voix sèche du mix (seche_voix_convertie.wav) passe dans fat1, puis la reverb et le mix sont refaits aux gains du
# mix normal (même niveau : les deux versions se comparent à l'oreille) : seche_voix_autotune.wav,
# reverb_voix_autotune.wav (chant), mix_autotune.wav, puis « <titre> - voix <Nom> (auto-tune).<ext> », .mp3 et .lrc.
# La version normale n'est jamais touchée (mêmes commandes, mêmes fichiers qu'avant). Tout sur le PC, sans GPU.

FAT1_URI = 'http://gareus.org/oss/lv2/fat1'   # x42-Autotune : masque de 12 notes (ports m00 à m11, do à si)
# Dossiers LV2 cherchés après $LV2_PATH : ceux de lilv (la bibliothèque LV2 de ffmpeg), et les dossiers multiarch
LV2_STANDARD = ['~/.lv2', '/usr/local/lib/lv2', '/usr/lib/lv2', '/usr/local/lib/*-linux-gnu*/lv2', '/usr/lib/*-linux-gnu*/lv2']
AUTOTUNE_DEFAUT = 70   # --autotune sans valeur
# Bornes déclarées des ports (fat1.ttl) : toujours respectées ; hors bornes, fat1 peut planter ffmpeg (filter 0,005 :
# erreur de segmentation, essai du 04/11/2026)
FAT1_BORNES = {'mode': (0, 2), 'tuning': (400.0, 480.0), 'bias': (0.0, 1.0), 'filter': (0.02, 0.5), 'corr': (0.0, 1.0),
               'offset': (-2.0, 2.0), 'fastmode': (0, 1)}
FAT1_LATENCE = 1056   # échantillons (44,1 et 48 kHz, tous réglages sauf fastmode) ; remesurée à chaque doublage
# Krumhansl-Kessler (1982) : poids des 12 degrés en majeur et en mineur, depuis la tonique
KK_MAJEUR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
KK_MINEUR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)
GAMMES = {'majeur': (0, 2, 4, 5, 7, 9, 11), 'mineur': (0, 2, 3, 5, 7, 8, 10)}   # mineur naturel
NOTES_FR = ['do', 'do#', 'ré', 'ré#', 'mi', 'fa', 'fa#', 'sol', 'sol#', 'la', 'la#', 'si']
TONIQUES = {'majeur': ['do', 'réb', 'ré', 'mib', 'mi', 'fa', 'fa#', 'sol', 'lab', 'la', 'sib', 'si'],
            'mineur': ['do', 'do#', 'ré', 'mib', 'mi', 'fa', 'fa#', 'sol', 'sol#', 'la', 'sib', 'si']}
TONIQUES_EN = {'majeur': ['C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'],
               'mineur': ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'G#', 'A', 'Bb', 'B']}
LETTRES = {'do': 0, 're': 2, 'mi': 4, 'fa': 5, 'sol': 7, 'la': 9, 'si': 11,
           'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}
GAMME_SYNTAXE = re.compile(r'(do|re|mi|fa|sol|la|si|[a-g])(#|b|-?diese|-?bemol)?'
                           r'(?:-?(majeur|maj|major|mineur|min|minor|m))?')
GAMME_AUTO = {'auto', 'automatique', 'detectee'}
GAMME_CHROMATIQUE = {'chromatique', 'chromatic', 'aucune', 'toutes'}
GAMME_AIDE = ('auto (défaut : tonalité détectée sur la musique seule), chromatique (les 12 notes), ou une tonalité : '
              'tonique do ré mi fa sol la si (ou C D E F G A B), suivie de # ou b, puis -majeur ou -mineur '
              '(alias maj, min, major, minor, m ; majeur si omis). Ex. : la-mineur, do#-majeur, sib, Am, C#m, Eb-minor')
# Tonalité retenue si la corrélation au profil dépasse SEUIL_TONALITE et devance d'au moins SEUIL_ECART la meilleure
# tonalité d'une autre gamme (la relative, mêmes notes, ne compte pas) ; sinon, gamme chromatique
SEUIL_TONALITE = 0.6
SEUIL_ECART = 0.05


def borner_ports(ports):
    """Valeurs ramenées dans les bornes déclarées de fat1 (FAT1_BORNES)."""
    out = {}
    for k, v in ports.items():
        if k in FAT1_BORNES:
            lo, hi = FAT1_BORNES[k]
            v = min(max(v, lo), hi)
        out[k] = v
    return out


def ports_autotune(intensite):
    """Intensité (1 à 100) -> réglages de fat1, un dictionnaire par passe ([] à 0). Avec u = N/100 :
      corr   = min(1 ; 0,2 + u)     part de l'écart corrigée ;
      filter = 0,5 x 0,04^u        lissage de la correction tant que la note ne change pas, de 0,5 (lent, garde le
                                   vibrato) à 0,02 (son minimum : suit tout, effet robot) ; à un changement de note, fat1
                                   saute toujours d'un coup ;
      bias   = 1 - u               préférence pour la note en cours (bas : moins de sauts parasites ; haut : accroche
                                   la note la plus proche) ;
      fastmode 0 (le direct ne sert à rien hors temps réel ; la latence est compensée), mode 0 (auto : note la plus
      proche du masque), offset 0. Au-delà de 80, une deuxième passe en série (corr = (N - 80) / 20, autres ports
      identiques) : une passe à filter 0,02 laisse 40 % du vibrato, deux passes 17 % (correction quasi totale à 100).
    Mesures sur une voix de synthèse fausse de 29 cents (médiane), vibrato de 14 cents : README, rapport de la branche."""
    n = max(0, min(100, int(round(float(intensite)))))
    if not n:
        return []
    u = n / 100
    p = {'mode': 0, 'tuning': 440.0, 'bias': round(1 - u, 3), 'filter': round(0.5 * 0.04 ** u, 4),
         'corr': round(min(1.0, 0.2 + u), 3), 'offset': 0.0, 'fastmode': 0}
    passes = [p]
    if n > 80:
        passes.append({**p, 'corr': round((n - 80) / 20, 3)})
    return [borner_ports(q) for q in passes]


def intensite_autotune(valeur):
    """« 70 » -> 70 (entier de 0 à 100) ; oui -> AUTOTUNE_DEFAUT, non -> 0 ; ValueError sinon."""
    if isinstance(valeur, bool):
        return AUTOTUNE_DEFAUT if valeur else 0
    s = str(valeur).strip().lower()
    if s in OUI - {'1'}:
        return AUTOTUNE_DEFAUT
    if s in NON - {'0'}:
        return 0
    try:
        v = float(str(valeur).replace(',', '.'))
    except ValueError:
        raise ValueError(f'intensité de 0 à 100 attendue (reçu : {valeur})') from None
    if not (math.isfinite(v) and 0 <= v <= 100) or v != int(v):
        raise ValueError(f'intensité de 0 à 100 attendue, nombre entier (reçu : {valeur})')
    return int(v)


def _intensite_option(texte):
    try:
        return intensite_autotune(texte)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def autotune_config(conf):
    """Clé « autotune » de la configuration : intensité de 0 (désactivé, ou absente) à 100 ; illisible : 0, avec un avis."""
    v = valeur_config(conf, 'autotune')
    if v is None:
        return 0
    try:
        return intensite_autotune(v)
    except ValueError:
        dire(f'attention : « autotune » de {CONFIG} illisible ({v!r}) : auto-tune désactivé (doubler --config autotune 0-100)')
        return 0


def normaliser_gamme(texte):
    import unicodedata
    s = unicodedata.normalize('NFD', str(texte).strip().lower())
    s = ''.join(c for c in s if not unicodedata.combining(c)).replace('♯', '#').replace('♭', 'b')
    return re.sub(r'-+', '-', re.sub(r'[\s_]+', '-', s)).strip('-')


def lire_gamme(texte):
    """--autotune-gamme -> {'type': 'auto'}, {'type': 'chromatique'} ou {'type': 'tonalite', 'tonique': 0-11 (do = 0),
    'mode': 'majeur'|'mineur'} ; ValueError sinon (syntaxe : GAMME_AIDE). Accents, casse, espaces et ♯ ♭ indifférents."""
    s = normaliser_gamme(texte)
    if s in GAMME_AUTO:
        return {'type': 'auto'}
    if s in GAMME_CHROMATIQUE:
        return {'type': 'chromatique'}
    m = GAMME_SYNTAXE.fullmatch(s)
    if not m:
        raise ValueError(f'gamme illisible : {texte!r} ({GAMME_AIDE})')
    note, alt, mode = m.groups()
    pc = LETTRES[note] + ((1 if '#' in alt or 'diese' in alt else -1) if alt else 0)
    return {'type': 'tonalite', 'tonique': pc % 12,
            'mode': 'mineur' if mode in ('mineur', 'min', 'minor', 'm') else 'majeur'}


def _gamme_option(texte):
    try:
        lire_gamme(texte)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None
    return texte


def nom_tonalite(tonique, mode):
    """(9, 'mineur') -> ('la mineur', 'Am')."""
    return f'{TONIQUES[mode][tonique]} {mode}', TONIQUES_EN[mode][tonique] + ('m' if mode == 'mineur' else '')


def masque_gamme(tonique, mode):
    """Masque de 12 notes (do à si, 1 = note de la gamme) de fat1."""
    return [1 if (k - tonique) % 12 in GAMMES[mode] else 0 for k in range(12)]


def lire_blocs(fichier, sr, secondes=30.0, filtre=None):
    """Son mono à sr Hz, par blocs de `secondes` (float64), lu en continu par ffmpeg (jamais tout en mémoire)."""
    import numpy as np
    cmd = ['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-i', str(fichier), '-vn', '-ac', '1', '-ar', str(sr),
           *(['-af', filtre] if filtre else []), '-f', 'f32le', '-']
    taille = int(sr * secondes) * 4
    with tempfile.TemporaryFile() as erreurs:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=erreurs)
        fini, reste = False, b''
        try:
            while True:
                b = proc.stdout.read(taille)
                if not b:
                    break
                b = reste + b
                k = len(b) // 4 * 4
                reste = b[k:]
                yield np.frombuffer(b[:k], np.float32).astype(np.float64)
            fini = True
        finally:
            proc.stdout.close()
            if not fini:
                proc.kill()
            code = proc.wait()
        if fini and code:
            erreurs.seek(0)
            raise RuntimeError(f'lecture impossible : {fichier}\n{erreurs.read().decode(errors="replace")[-800:]}')


def chroma_musique(fichier, sr=11025, n_fft=8192, pas=4096, fmin=80.0, fmax=1200.0, fmax_accord=2500.0):
    """Profil des 12 notes (do = 0) de la musique et son accord, lus en continu. Chaque trame (743 ms, toutes les 371 ms ;
    trames de moins de -55 dBFS écartées) : puissance du spectre de 80 Hz à 1,2 kHz (fondamentales des accords et de la
    basse), rapportée au pic de la trame, répartie en 120 cases de 10 cents puis ramenée à une somme de 1 (un passage
    fort ne compte pas plus qu'un faible). La puissance, et non l'amplitude compressée, pour que les harmoniques (quinte,
    tierce majeure au-dessus de chaque note) ne fassent pas prendre un majeur pour le mineur de sa médiante (do majeur
    pris pour mi mineur ; essai du 04/11/2026 sur 7 tonalités de synthèse : 3 sur 7 en log, 7 sur 7 en puissance).
    Accord : écart des pics du spectre (150 Hz-2,5 kHz, à moins de 30 dB du plus fort, position affinée par
    interpolation) aux demi-tons du la 440, en moyenne circulaire pondérée ; les 120 cases sont ensuite regroupées par
    demi-ton autour de cet accord. Rend {chroma (12), accord_cents, accord_fiabilite (0-1), trames}."""
    import numpy as np
    k = np.arange(n_fft // 2 + 1)
    f = k * sr / n_fft
    bande = (f >= fmin) & (f <= fmax)
    fin = np.round((12 * np.log2(f[bande] / 440.0) + 69) * 10).astype(int) % 120
    fenetre = np.hanning(n_fft)
    seuil = 10 ** (-55 / 20)
    chroma_fin, S, W, trames = np.zeros(120), 0j, 0.0, 0
    buf = np.zeros(0)
    for bloc in lire_blocs(fichier, sr):
        buf = np.concatenate([buf, bloc])
        n = (len(buf) - n_fft) // pas + 1 if len(buf) >= n_fft else 0
        if n <= 0:
            continue
        idx = np.arange(n)[:, None] * pas + np.arange(n_fft)[None, :]
        x = buf[idx]
        buf = buf[n * pas:]
        x = x[np.sqrt((x ** 2).mean(1)) > seuil]
        if not len(x):
            continue
        X = np.abs(np.fft.rfft(x * fenetre, axis=1))
        mb = X[:, bande]
        c = (mb / (mb.max(1, keepdims=True) + 1e-12)) ** 2
        for ligne in c:
            cf = np.bincount(fin, weights=ligne, minlength=120)
            chroma_fin += cf / (cf.sum() + 1e-12)
        trames += len(x)
        # pics : maxima locaux à moins de 30 dB du plus fort de la trame (entre 150 Hz et fmax_accord)
        zone = (f >= 150) & (f <= fmax_accord)
        mx = X[:, zone].max(1, keepdims=True) + 1e-12
        L = np.log(X + 1e-12)
        centre = X[:, 1:-1]
        pic = (centre > X[:, :-2]) & (centre >= X[:, 2:]) & (centre > mx * 10 ** (-30 / 20))
        pic &= zone[1:-1][None, :]
        i, j = np.nonzero(pic)
        j = j + 1
        a, b, cc = L[i, j - 1], L[i, j], L[i, j + 1]
        den = a - 2 * b + cc
        d = np.where(np.abs(den) > 1e-12, 0.5 * (a - cc) / np.where(np.abs(den) > 1e-12, den, 1), 0.0)
        fp = (j + np.clip(d, -0.5, 0.5)) * sr / n_fft
        ecart = (1200 * np.log2(fp / 440.0) + 50) % 100 - 50
        w = X[i, j]
        S += (w * np.exp(2j * np.pi * ecart / 100)).sum()
        W += w.sum()
    if not trames:
        return {'chroma': None, 'accord_cents': 0.0, 'accord_fiabilite': 0.0, 'trames': 0}
    cents = float(np.angle(S) / (2 * np.pi) * 100) if W > 0 else 0.0
    fiab = float(abs(S) / W) if W > 0 else 0.0
    decal = int(round(cents / 10))
    chroma = np.array([sum(chroma_fin[(10 * n + decal + j) % 120] for j in range(-5, 5)) for n in range(12)]) / trames
    return {'chroma': chroma, 'accord_cents': cents, 'accord_fiabilite': fiab, 'trames': trames}


def tonalite_de(chroma):
    """Corrélation (Pearson) du profil des 12 notes aux 24 tonalités de Krumhansl-Kessler. Rend la meilleure tonalité,
    sa corrélation, l'écart à la meilleure tonalité d'une autre gamme (la relative, mêmes 7 notes, ne compte pas : la
    gamme donnée à fat1 est la même) et les trois premières."""
    import numpy as np
    c = np.asarray(chroma, float)
    cands = []
    for mode, prof in (('majeur', KK_MAJEUR), ('mineur', KK_MINEUR)):
        for t in range(12):
            r = float(np.corrcoef(c, np.roll(prof, t))[0, 1]) if c.std() > 0 else 0.0
            cands.append((r if math.isfinite(r) else 0.0, t, mode))
    cands.sort(key=lambda x: -x[0])
    r1, t1, m1 = cands[0]
    notes1 = {(t1 + i) % 12 for i in GAMMES[m1]}
    autre = next((r for r, t, m in cands[1:] if {(t + i) % 12 for i in GAMMES[m]} != notes1), 0.0)
    return {'tonique': t1, 'mode': m1, 'correlation': round(r1, 3), 'ecart': round(r1 - autre, 3),
            'candidates': [[nom_tonalite(t, m)[0], round(r, 3)] for r, t, m in cands[:3]]}


def choisir_gamme(texte, musique):
    """Gamme et accord donnés à fat1. Accord (port tuning) : celui de la musique seule s'il est fiable, sinon 440 Hz.
    auto : tonalité détectée sur la musique seule, plus les notes hors gamme aussi présentes que la plus faible de la
    gamme et qu'un quart de la plus forte (sensible d'un mineur harmonique, emprunts, tonalité voisine hésitante ; deux
    au plus : une note de trop corrige un peu moins, une note qui manque fausse le chant), et repli chromatique si la
    détection est peu sûre ;
    chromatique : les 12 notes ; une tonalité : exactement ses 7 notes."""
    demande = lire_gamme(texte or 'auto')
    try:
        ch = chroma_musique(musique)
    except Exception as e:  # noqa: BLE001 — sans musique lisible : accord 440, gamme chromatique en auto
        dire(f'attention : musique seule illisible pour la tonalité ({e})')
        ch = {'chroma': None, 'accord_cents': 0.0, 'accord_fiabilite': 0.0, 'trames': 0}
    fiable = ch['accord_fiabilite'] >= 0.2 and ch['trames'] >= 5
    cents = round(ch['accord_cents'], 1) if fiable else 0.0
    accord = round(min(max(440.0 * 2 ** (cents / 1200), FAT1_BORNES['tuning'][0]), FAT1_BORNES['tuning'][1]), 2)
    g = {'demandee': texte or 'auto', 'accord_hz': accord, 'accord_cents': cents,
         'accord_fiabilite': round(ch['accord_fiabilite'], 3), 'repli': None, 'notes_ajoutees': []}
    det = None
    if ch['chroma'] is not None:
        det = tonalite_de(ch['chroma'])
        det['tonalite'] = nom_tonalite(det['tonique'], det['mode'])[0]
        det['sure'] = det['correlation'] >= SEUIL_TONALITE and det['ecart'] >= SEUIL_ECART
        det['profil'] = [round(float(v) / float(max(ch['chroma'])), 3) for v in ch['chroma']]
    g['detection'] = det
    if demande['type'] == 'tonalite':
        t, m = demande['tonique'], demande['mode']
    elif demande['type'] == 'auto' and det and det['sure']:
        t, m = det['tonique'], det['mode']
    else:
        if demande['type'] == 'auto':
            g['repli'] = ('musique trop faible pour trouver la tonalité' if det is None else
                          f"tonalité peu sûre ({det['tonalite']} : corrélation {det['correlation']:.2f}, écart "
                          f"{det['ecart']:.2f} ; il faut {SEUIL_TONALITE} et {SEUIL_ECART}) : gamme chromatique")
        masque = [1] * 12
        return {**g, 'type': 'chromatique', 'tonalite': None, 'tonalite_en': None, 'tonique': None, 'mode': None,
                'masque': masque, 'notes': list(NOTES_FR)}
    masque = masque_gamme(t, m)
    if demande['type'] == 'auto':
        chroma = ch['chroma']
        plancher = max(min(chroma[k] for k in range(12) if masque[k]), 0.25 * max(chroma))
        ajout = sorted((k for k in range(12) if not masque[k] and chroma[k] >= plancher), key=lambda k: -chroma[k])[:2]
        for k in ajout:
            masque[k] = 1
        g['notes_ajoutees'] = [NOTES_FR[k] for k in sorted(ajout)]
    fr, en = nom_tonalite(t, m)
    return {**g, 'type': 'tonalite', 'tonalite': fr, 'tonalite_en': en, 'tonique': t, 'mode': m, 'masque': masque,
            'notes': [NOTES_FR[k] for k in range(12) if masque[k]]}


def trouver_fat1():
    """Dossier LV2 qui contient x42-autotune (fat1), cherché dans $LV2_PATH puis dans LV2_STANDARD ; None s'il manque."""
    import glob
    dossiers = [d for d in os.environ.get('LV2_PATH', '').split(':') if d]
    for motif in LV2_STANDARD:
        dossiers += sorted(glob.glob(os.path.expanduser(motif)))
    for d in dossiers:
        d = Path(d).expanduser()
        if (d / 'fat1.lv2' / 'manifest.ttl').is_file():
            return d
        for m in sorted(d.glob('*.lv2/manifest.ttl')) if d.is_dir() else ():
            try:
                if f'<{FAT1_URI}>' in m.read_text(errors='replace'):
                    return d
            except OSError:
                continue
    return None


def ffmpeg_lv2():
    """ffmpeg a-t-il le filtre lv2 (compilé avec lilv) ?"""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-filters'], capture_output=True, text=True)
    return bool(re.search(r'^\s*\S+\s+lv2\s', r.stdout, re.M))


def filtre_fat1(ports, masque):
    """Filtre lv2 de ffmpeg pour une passe de fat1 (URI et valeurs entre apostrophes : ni « : » ni « | » à échapper)."""
    c = '|'.join([f'{k}={v:.6g}' for k, v in ports.items()] + [f'm{k:02d}={int(v)}' for k, v in enumerate(masque)])
    return f"lv2=p='{FAT1_URI.replace(':', chr(92) + ':')}':c='{c}'"


_LATENCES = {}


def latence_fat1(dossier_lv2, sr=44100):
    """Latence de fat1 en échantillons, mesurée sur 0,6 s de bruit (correction nulle : sortie = entrée retardée), par
    corrélation ; FAT1_LATENCE si la mesure n'est pas nette. Une fois par dossier LV2."""
    import numpy as np
    cle = (str(dossier_lv2), sr)
    if cle in _LATENCES:
        return _LATENCES[cle]
    lat = FAT1_LATENCE
    try:
        x = np.random.default_rng(1056).standard_normal(int(0.6 * sr)).astype(np.float32) * 0.05
        x[:sr // 10] = 0
        r = subprocess.run(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-',
                            '-af', filtre_fat1({'mode': 0, 'corr': 0.0, 'fastmode': 0}, [1] * 12), '-f', 'f32le', '-'],
                           input=x.tobytes(), capture_output=True, env={**os.environ, 'LV2_PATH': str(dossier_lv2)},
                           timeout=60)
        y = np.frombuffer(r.stdout, np.float32).astype(np.float64)
        if not r.returncode and len(y) >= len(x):
            a = x[sr // 10:].astype(np.float64)
            c = np.correlate(y[sr // 10:], a[:len(a) - 4096], 'valid')
            k = int(np.argmax(np.abs(c)))
            if np.abs(c[k]) > 0.3 * (a[:len(a) - 4096] ** 2).sum():
                lat = k
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    _LATENCES[cle] = lat
    return lat


def appliquer_fat1(entree, sortie, passes, masque, dossier_lv2, latence):
    """entree (voix sèche stéréo, deux canaux identiques) -> sortie auto-tunée, même longueur à l'échantillon près et
    calée dessus : silence ajouté à la fin (apad), passes de fat1 en série (mono), début retiré de la latence totale
    (atrim), puis remise en stéréo."""
    total = latence * len(passes)
    chaine = ','.join(['pan=mono|c0=0.5*c0+0.5*c1', f'apad=pad_len={total}', *(filtre_fat1(p, masque) for p in passes),
                       f'atrim=start_sample={total}', 'asetpts=PTS-STARTPTS', 'pan=stereo|c0=c0|c1=c0'])
    ff('-i', entree, '-af', chaine, '-c:a', 'pcm_f32le', sortie, env={**os.environ, 'LV2_PATH': str(dossier_lv2)})


def f0_fichier(fichier, sr=16000, fmin=60, fmax=1100, seuil=0.15):
    """Hauteur YIN (Hz, 0 = non voisé) et niveau (dBFS) toutes les 10 ms, trame i centrée sur i x 10 ms (comme les
    courbes du noyau), lu en continu : len(son) // 160 trames."""
    import numpy as np
    W, H, tmax = 640, 160, int(sr / fmin)
    buf, n_son, f0s, niv = np.zeros(W // 2), 0, [], []
    for bloc in lire_blocs(fichier, sr):
        n_son += len(bloc)
        buf = np.concatenate([buf, bloc])
        n = (len(buf) - W - tmax) // H
        if n > 0:
            f, r = yin(buf[:n * H + W + tmax], sr, W, H, fmin, fmax, seuil)
            f0s.append(f)
            niv.append(r)
            buf = buf[n * H:]
    reste = n_son // H - sum(len(f) for f in f0s)
    if reste > 0:
        buf = np.concatenate([buf, np.zeros(reste * H + W + tmax)])
        f, r = yin(buf[:reste * H + W + tmax], sr, W, H, fmin, fmax, seuil)
        f0s.append(f)
        niv.append(r)
    f0 = np.concatenate(f0s)[:n_son // H] if f0s else np.zeros(0)
    return f0, (np.concatenate(niv)[:n_son // H] if niv else np.zeros(0))


def ecarts_gamme(f0, masque, accord_hz):
    """Écart (cents, 0 à 600) de chaque hauteur à la note du masque la plus proche, dans l'accord donné."""
    import numpy as np
    notes = np.array([k for k in range(12) if masque[k]], float)
    pc = (12 * np.log2(np.asarray(f0, float) / accord_hz) + 69) % 12
    d = np.abs(pc[:, None] - notes[None, :])
    return np.minimum(d, 12 - d).min(1) * 100


def mesurer_autotune(seche, seche_at, gamme):
    """Justesse de la voix sèche avant et après l'auto-tune : écart aux notes de la gamme (médiane, 90e centile, part
    à 10 cents près) sur les trames voisées des deux (YIN ; niveau à moins de 30 dB du haut de la voix, et au-dessus de
    -50 dBFS). Rend (mesures, hauteurs avant, hauteurs après) ; les hauteurs servent aussi à courbes.json."""
    import numpy as np
    fa, na = f0_fichier(seche)
    fb, nb = f0_fichier(seche_at)
    n = min(len(fa), len(fb))
    fa, na, fb, nb = fa[:n], na[:n], fb[:n], nb[:n]

    def voise(f, niv):
        haut = float(np.percentile(niv, 95)) if len(niv) else -120.0
        return (f > 0) & (niv > max(-50.0, haut - 30))
    commun = voise(fa, na) & voise(fb, nb)
    mes = {'trames_voisees': int(commun.sum()), 'secondes_voisees': round(float(commun.sum()) * 0.01, 1),
           'accord_hz': gamme['accord_hz'], 'gamme': gamme['tonalite'] or 'chromatique'}
    for nom, f in (('avant', fa), ('apres', fb)):
        e = ecarts_gamme(f[commun], gamme['masque'], gamme['accord_hz']) if commun.any() else np.zeros(0)
        mes[nom] = ({'ecart_median_cents': round(float(np.median(e)), 1),
                     'ecart_p90_cents': round(float(np.percentile(e, 90)), 1),
                     'part_a_10_cents': round(float((e < 10).mean()), 3)} if len(e) else None)
    return mes, fa, fb


def courbe_autotune(tv, fa, fb):
    """Ajoute autotune_hz à courbes.json (format 1 gardé ; clé ajoutée en dernier, les autres inchangées) : la mélodie
    convertie (convertie_hz, RMVPE du noyau) décalée, trame par trame (20 ms), de la correction mesurée (rapport des
    hauteurs YIN de la voix auto-tunée et de la voix sèche ; interpolée là où YIN ne trouve rien ; au-delà de 1,5
    demi-ton, erreur d'octave de YIN, écartée). 0 là où convertie_hz vaut 0. Rend le nombre de trames, ou None si
    courbes.json manque."""
    import numpy as np
    chemin = tv / 'courbes.json'
    try:
        d = json.loads(chemin.read_text())
        conv = np.asarray(d['convertie_hz'], float)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    pas = max(1, int(round(float(d.get('pas_s') or 0.02) / 0.01)))
    a, b = fa[::pas], fb[::pas]
    n = min(len(a), len(b))
    c = np.full(len(conv), np.nan)
    with np.errstate(divide='ignore', invalid='ignore'):
        r = 1200 * np.log2(b[:n] / a[:n])
    ok = (a[:n] > 0) & (b[:n] > 0) & np.isfinite(r) & (np.abs(r) <= 150)
    k = min(n, len(conv))
    c[:k] = np.where(ok[:k], r[:k], np.nan)
    v = np.nonzero(np.isfinite(c))[0]
    c = np.interp(np.arange(len(conv)), v, c[v]) if len(v) else np.zeros(len(conv))
    d['autotune_hz'] = [round(float(f * 2 ** (x / 1200)), 1) if f > 1 else 0 for f, x in zip(conv, c)]
    tmp = chemin.with_name(chemin.name + '.tmp')
    tmp.write_text(json.dumps(d, separators=(',', ':')))
    os.replace(tmp, chemin)
    return len(conv)


def retirer_courbe_autotune(tv):
    chemin = tv / 'courbes.json'
    try:
        d = json.loads(chemin.read_text())
    except (OSError, ValueError):
        return
    if isinstance(d, dict) and 'autotune_hz' in d:
        del d['autotune_hz']
        tmp = chemin.with_name(chemin.name + '.tmp')
        tmp.write_text(json.dumps(d, separators=(',', ':')))
        os.replace(tmp, chemin)


FICHIERS_AUTOTUNE_TRAVAIL = ('mix_autotune.wav', 'seche_voix_autotune.wav', 'reverb_voix_autotune.wav')


def base_autotune(base):
    return f'{base} (auto-tune)'


def corbeille(fichiers):
    """Fichiers mis à la corbeille du bureau (gio trash : récupérables), sinon effacés. Rend (à la corbeille, effacés)."""
    fichiers = [Path(f) for f in fichiers if Path(f).exists()]
    if fichiers and shutil.which('gio'):
        subprocess.run(['gio', 'trash', '--', *map(str, fichiers)], capture_output=True, text=True)
    jetes = [f for f in fichiers if not f.exists()]
    effaces = []
    for f in fichiers:
        if f.exists():
            f.unlink(missing_ok=True)
            effaces.append(f)
    return jetes, effaces


def retirer_autotune(tv, dossier, base):
    """--sans-autotune : la version auto-tune retirée. Vidéo, mp3 et .lrc « (auto-tune) » à la corbeille (récupérables ;
    effacés s'il n'y a pas de corbeille), fichiers de travail effacés (refaits par --remix --autotune N), autotune_hz
    retiré de courbes.json. Rend la section autotune du rapport."""
    b = base_autotune(base)
    sorties = [dossier / f'{b}{ext}' for ext in (*CONTENEURS, '.mp3', '.lrc')]
    jetes, effaces = corbeille(sorties)
    travail = [tv / n for n in FICHIERS_AUTOTUNE_TRAVAIL if (tv / n).exists()]
    for f in travail:
        f.unlink(missing_ok=True)
    retirer_courbe_autotune(tv)
    if jetes or effaces or travail:
        dire('version auto-tune retirée : ' + ', '.join(
            [f'{f.name} (corbeille)' for f in jetes] + [f'{f.name} (effacé, pas de corbeille)' for f in effaces]
            + [f'travail/{tv.name}/{f.name} (effacé)' for f in travail]))
    else:
        dire('--sans-autotune : pas de version auto-tune à retirer')
    return {'applique': False, 'intensite': 0, 'source': 'option --sans-autotune',
            'raison': 'version auto-tune retirée (--sans-autotune)',
            'retires': {'corbeille': [f.name for f in jetes], 'effaces': [f.name for f in effaces],
                        'travail': [f.name for f in travail]}}


def reglage_autotune(a, conf):
    """Intensité de l'auto-tune demandée : --sans-autotune l'emporte, puis --autotune [N], puis la clé « autotune » de la
    configuration (0 ou absente : désactivé). Rend {intensite, source, explicite, gamme, gamme_donnee, retirer}."""
    gamme = getattr(a, 'autotune_gamme', None)
    r = {'gamme': gamme or 'auto', 'gamme_donnee': gamme is not None, 'retirer': False, 'explicite': False}
    if getattr(a, 'sans_autotune', False):
        return {**r, 'intensite': 0, 'source': 'option --sans-autotune', 'retirer': True}
    if getattr(a, 'autotune', None) is not None:
        return {**r, 'intensite': int(a.autotune), 'source': 'option --autotune', 'explicite': True}
    return {**r, 'intensite': autotune_config(conf), 'source': 'configuration (clé autotune)'}


def reglage_pour(a, rapport):
    """Réglage de l'auto-tune pour ce doublage. Sans --autotune ni --sans-autotune, un doublage qui a déjà sa version
    auto-tune la garde à jour (--remix) : même intensité, même gamme demandée (sauf --autotune-gamme)."""
    r = getattr(a, 'autotune_reglage', None) or {'intensite': 0, 'source': 'défaut', 'explicite': False,
                                                 'gamme': 'auto', 'gamme_donnee': False, 'retirer': False}
    prec = rapport.get('autotune') if isinstance(rapport.get('autotune'), dict) else {}
    if r['retirer'] or r['explicite'] or not prec.get('applique') or not prec.get('intensite'):
        return r
    gamme = r['gamme'] if r['gamme_donnee'] else ((prec.get('gamme') or {}).get('demandee') or 'auto')
    try:
        lire_gamme(gamme)
    except ValueError:
        gamme = 'auto'
    return {**r, 'intensite': int(prec['intensite']), 'source': 'doublage précédent (version auto-tune gardée à jour)',
            'explicite': bool(prec.get('explicite')), 'gamme': gamme}


def faire_autotune(t, tv, dossier, base, mode, gains, reglage, musique=None):
    """Version auto-tune, après le mix normal : voix sèche passée dans fat1, reverb, mix aux gains du mix normal, mp3.
    N'échoue jamais : plugin absent, parole sans demande explicite ou erreur -> version normale seule, avec un message.
    Rend la section autotune du rapport ('applique' vrai si la version existe). musique : la musique seule du mix (la
    chanson transposée, s'il y en a une : la gamme se détecte dans la tonalité où chante la voix)."""
    musique = musique or t / 'instrumental.wav'
    n = reglage['intensite']
    info = {'applique': False, 'intensite': n, 'source': reglage['source'], 'explicite': reglage['explicite'],
            'moteur': 'x42-autotune (fat1, LV2)'}
    t0 = time.time()
    if mode == 'parole' and not reglage['explicite']:
        dire(f"auto-tune non appliqué : c'est de la parole ({reglage['source']}) ; --autotune {n} l'impose")
        return {**info, 'raison': 'parole : auto-tune seulement sur demande explicite (--autotune N)'}
    if mode == 'parole':
        dire(f'attention : auto-tune {n} sur de la parole, comme demandé : effet marqué (voix chantée artificielle)')
    plugin = trouver_fat1()
    if plugin is None or not ffmpeg_lv2():
        raison = ('x42-autotune absent : installez x42-plugins : sudo apt install x42-plugins' if plugin is None
                  else 'ffmpeg sans le filtre lv2 (compilé sans lilv)')
        dire(f'ATTENTION : auto-tune demandé, mais {raison} ; version normale seule')
        return {**info, 'raison': raison}
    seche, seche_at = tv / 'seche_voix_convertie.wav', tv / 'seche_voix_autotune.wav'
    b = base_autotune(base)
    mp3 = dossier / f'{b}.mp3'
    try:
        gamme = choisir_gamme(reglage['gamme'], musique)
        if gamme['repli']:
            dire(f"auto-tune : {gamme['repli']}")
        passes = [{**p, 'tuning': gamme['accord_hz']} for p in ports_autotune(n)]
        latence = latence_fat1(plugin)
        appliquer_fat1(seche, seche_at, passes, gamme['masque'], plugin, latence)
        rev = None
        if 'reverb' in gains:
            rev = reverb(tv, seche_at, 'reverb_voix_autotune.wav', duree_s(musique))
        else:
            (tv / 'reverb_voix_autotune.wav').unlink(missing_ok=True)
        assembler(t, seche_at, rev, gains, tv / 'mix_autotune.wav', fichier_musique=musique)
        ff('-i', tv / 'mix_autotune.wav', '-c:a', 'libmp3lame', '-b:a', '320k', *meta_ia(), mp3)
    except Exception as e:  # noqa: BLE001 — l'auto-tune ne fait jamais échouer le doublage
        for f in FICHIERS_AUTOTUNE_TRAVAIL:
            (tv / f).unlink(missing_ok=True)
        dire(f'ATTENTION : auto-tune impossible ({str(e).strip().splitlines()[0][:300]}) ; version normale seule')
        return {**info, 'raison': f'erreur : {str(e).strip()[:500]}'}
    info.update({'applique': True, 'gamme': gamme, 'passes': passes, 'latence_echantillons': latence,
                 'plugin': {'uri': FAT1_URI, 'dossier_lv2': str(plugin)},
                 'gains_db': {k: round(v, 2) for k, v in gains.items()},
                 'fichiers': {'mp3': mp3.name, 'mix': 'mix_autotune.wav', 'seche': seche_at.name,
                              'reverb': rev.name if rev else None}})
    try:
        mes, fa, fb = mesurer_autotune(seche, seche_at, gamme)
        info['mesures'] = mes
        trames = courbe_autotune(tv, fa, fb)
        info['courbe'] = {'fichier': 'courbes.json', 'cle': 'autotune_hz', 'trames': trames} if trames else None
    except Exception as e:  # noqa: BLE001 — mesures pour le rapport seulement
        info['mesures'] = {'erreur': str(e)[:300]}
    info['temps_s'] = round(time.time() - t0, 1)
    return info


RECUL_FFMPEG_S = 3 / 23   # ffmpeg recule de 3/23 s avant de chercher (formats sans recherche par pts, images B : mkv, webm)
# Conteneurs de sortie sans liste d'édition : rien n'y commence avant 0, le muxeur avance tous les temps (image, son,
# sous-titres) d'autant que la première image copiée d'un extrait est avant la coupe. En mp4, m4v et mov, une liste
# d'édition garde la coupe pour temps 0.
RECALES_SUR_L_IMAGE = ('.mkv', '.webm')


def premiere_image_copiee(video, info, fv, ss):
    """Instant (s, depuis le début du fichier) de la première image que « ffmpeg -ss ss -i vidéo -c copy » copiera."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{ss:.6f}', '-i', str(video), '-map', f"0:{fv['index']}", '-c', 'copy',
                        '-frames:v', '1', '-copyts', '-f', 'framecrc', '-'], capture_output=True, text=True)
    tb = re.search(r'#tb 0: (\d+)/(\d+)', r.stdout)
    lignes = [l for l in r.stdout.splitlines() if l and not l.startswith('#')]
    if r.returncode or not tb or not lignes:
        return None
    pts = int(lignes[0].split(',')[2])
    return pts * int(tb.group(1)) / int(tb.group(2)) - float(info['format'].get('start_time', 0) or 0)


def ajuster_coupe(video, info, fv, debut):
    """Valeur de -ss qui fait partir la copie de l'image sur l'image clé de l'extrait (debut - 0,001 s). En mp4, -ss debut
    y tombe ; en mkv ou webm, ffmpeg recule de 0,13 s avant de chercher et repartait de l'image clé précédente (1,9 s
    d'image sans son sur un épisode de série) : on cherche alors 0,1315 s plus loin. Rend (-ss, instant de la première
    image copiée depuis le début du fichier, None si ffmpeg ne l'a pas dit)."""
    p = premiere_image_copiee(video, info, fv, debut)
    if p is None or p >= debut - 0.02:
        return debut, p
    ss = debut + RECUL_FFMPEG_S + 0.001
    p2 = premiere_image_copiee(video, info, fv, ss)
    if p2 is not None and abs(p2 - (debut - 0.001)) < 0.02:
        return ss, p2
    dire(f'attention : la copie de l\'image commencera à {p:.3f} s au lieu de {debut:.3f} s (image sans son au début)')
    return debut, p


def plan_video(t):
    """Où et comment le mix sera remis sur la vidéo : conteneur de sortie, coupe de l'extrait (-ss/-t), décalage du mix
    donné à ffmpeg (decalage_son : -itsoffset, compté depuis la coupe ; 0 le plus souvent, -0,13 s pour un extrait mkv
    ou webm, le retard du flux audio d'origine pour une vidéo entière) et instant de la vidéo doublée où le mix commence
    vraiment (debut_son : celui des paroles, de paroles.json et des .srt).

    Les deux diffèrent pour un extrait mkv ou webm (RECALES_SUR_L_IMAGE) : le conteneur recale tous les temps sur la
    première image copiée, le mix commence donc avec elle (debut_son 0, pas -0,13 s), ou plus tard si la copie part d'une
    image clé antérieure à celle de l'extrait (debut - 0,001 s ; repli d'ajuster_coupe, image sans son au début). En mp4,
    m4v et mov, et pour une vidéo entière, ils sont égaux."""
    src = json.loads((t / 'source.json').read_text())
    video = Path(src['video'])
    if src.get('audio_seul'):   # son seul : rien à remettre sur une image
        return {'src': src, 'video': video, 'info': None, 'ext': None, 'fv': None, 'coupe': [], 'decalage_son': 0.0,
                'debut_son': 0.0, 'audio_seul': True}
    info = sonder(video)
    ext = video.suffix.lower()
    if ext not in CONTENEURS:
        ext = '.mkv'
    fv = flux_video(info)
    coupe, decalage_son = [], float(src.get('decalage_son') or 0)
    debut_son = decalage_son
    if 'debut' in src:
        ss, image = ajuster_coupe(video, info, fv, src['debut'])
        # la vidéo commence à ss, le son du mix à debut : le mix est décalé d'autant (négatif si ss > debut)
        coupe = ['-ss', f'{ss:.6f}', '-t', f"{src['debut'] + src['duree'] - ss:.6f}"]
        decalage_son += src['debut'] - ss
        debut_son = decalage_son
        if ext in RECALES_SUR_L_IMAGE and image is not None:
            debut_son = max(0.0, round(src['debut'] - 0.001 - image, 3))   # avance de la copie sur l'image clé (au ms)
    return {'src': src, 'video': video, 'info': info, 'ext': ext, 'fv': fv, 'coupe': coupe, 'decalage_son': decalage_son,
            'debut_son': debut_son, 'audio_seul': False}


SOUS_TITRES_NOUVEAUX = {'.mp4': 'mov_text', '.m4v': 'mov_text', '.mov': 'mov_text', '.mkv': 'srt', '.webm': 'webvtt'}
CONTENEURS_MP4 = ('.mp4', '.m4v', '.mov')   # titre des pistes lu dans handler_name (title n'y est pas gardé)


def echantillons(fichier):
    """(nombre d'échantillons, fréquence) du premier flux audio d'un fichier (exact pour un WAV)."""
    d = json.loads(lancer(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                           'stream=duration_ts,sample_rate', '-of', 'json', str(fichier)]))
    s = (d.get('streams') or [{}])[0]
    return int(s.get('duration_ts') or 0), int(s.get('sample_rate') or 0)


# Sons encodés à part avant la remise sur la vidéo, puis copiés tels quels dans la vidéo : un fichier audio seul dont le
# conteneur garde l'amorce du codec (essais du 06/11/2026) : la liste d'édition du m4a pour l'AAC (aussi pour un mkv :
# un .mka la perd, et le son y partait 23 ms trop tard), l'Ogg pour l'Opus (un .webm perdait 6,5 ms)
CONTENEURS_AUDIO_SEUL = {'.mp4': '.m4a', '.m4v': '.m4a', '.mov': '.m4a', '.mkv': '.m4a', '.webm': '.opus'}


class PistesEncodees:
    """Sons de la vidéo doublée encodés à l'avance, chacun dans son processus ffmpeg, en parallèle : même codec
    (CONTENEURS), mêmes filtres qu'avant (aresample, apad, atrim), donc le même son décodé au bit près, et les mêmes
    horodatages de paquets (amorce du codec comprise, CONTENEURS_AUDIO_SEUL) ; la remise sur la vidéo ne fait plus que
    multiplexer (-c:a copy). Seule différence, en mkv : le muxeur recale le fichier sur le premier paquet qu'il reçoit,
    désormais celui du son (amorce AAC de 23 ms) et non plus l'image : toute la vidéo (image, sons, sous-titres) glisse
    d'un bloc de 23 ms, sans rien changer à leur calage. Avant le 06/11/2026, les cinq pistes étaient encodées l'une après
    l'autre dans la commande de la remise (environ 1 min 50 pour une chanson). Les fichiers sont gardés le temps d'un
    mixage, dans un dossier caché de travail/ effacé à la fin (contexte) : la version auto-tune reprend l'original, le
    beat seul et la voix d'origine déjà encodés pour la version normale."""

    def __init__(self, dossier):
        self.dossier = Path(tempfile.mkdtemp(prefix='.pistes-', dir=dossier))
        self.faits = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        shutil.rmtree(self.dossier, ignore_errors=True)
        return False

    def encoder(self, sons, audio, ext):
        """sons : [(fichier, filtre ou None)] ; rend les fichiers encodés, dans le même ordre. Un même son déjà encodé
        avec le même filtre et le même codec (et pas modifié depuis) n'est pas réencodé."""
        from concurrent.futures import ThreadPoolExecutor
        cles = []
        for f, filtre in sons:
            st = Path(f).stat()
            cles.append((str(Path(f).resolve()), st.st_size, st.st_mtime_ns, filtre or '', tuple(audio)))
        a_faire = [c for c in dict.fromkeys(cles) if c not in self.faits]

        def encoder(cle):
            sortie = self.dossier / f'piste{len(self.faits) + a_faire.index(cle)}{CONTENEURS_AUDIO_SEUL.get(ext, ".mka")}'
            ff('-i', cle[0], *(['-af', cle[3]] if cle[3] else []), '-vn', *audio, sortie)
            return sortie
        if a_faire:
            with ThreadPoolExecutor(max_workers=min(len(a_faire), max(1, (os.cpu_count() or 2) // 2))) as ex:
                faits = list(ex.map(encoder, a_faire))
            self.faits.update(zip(a_faire, faits))
        return [self.faits[c] for c in cles]


def remettre_sur_video(t, mix, dossier, base, sous_titres=(), plan=None, pistes=(), titre=None, langue=None,
                       encodees=None):
    """Le mix remis sur la vidéo : image copiée sans réencodage, sous-titres d'origine gardés (ceux que le conteneur
    accepte tels quels), puis les pistes de sous_titres ajoutées ([{fichier (srt, au temps de la coupe, celui du
    décalage du mix decalage_son : le conteneur les recale avec l'image et le son), langue (ISO 639-2), titre}] :
    mov_text en mp4, srt en mkv, webvtt en webm), sans être affichées d'office.
    Le mix est la première piste audio et la seule par défaut (l'interface et les lecteurs prennent la piste 0) ; titre :
    son titre (défaut « voix <Nom> », d'après base). pistes : pistes audio en plus, après lui, dans l'ordre ([{fichier,
    titre}], sons de l'extrait comme le mix), calées exactement comme lui (même -itsoffset, même coupe de l'image) et
    ramenées à sa durée, à l'échantillon près. Toutes : codec de CONTENEURS, étiquette de langue langue (ISO 639-2/B ;
    défaut : celle de la source, quand elle est connue), titre aussi dans handler_name en mp4 ; en mp4, ffmpeg les met
    dans le même alternate_group (une seule jouée).
    Chaque son est encodé à part, en parallèle (PistesEncodees ; encodees : celles d'un mixage en cours, sinon un
    dossier pour cet appel seul), puis la commande finale multiplexe sans réencoder (-c:a copy)."""
    if encodees is None:
        with PistesEncodees(t) as e:
            return remettre_sur_video(t, mix, dossier, base, sous_titres, plan, pistes, titre, langue, e)
    p = plan or plan_video(t)
    src, video, info, ext, fv = p['src'], p['video'], p['info'], p['ext'], p['fv']
    audio, options, acceptes = CONTENEURS[ext]
    sortie = dossier / f'{base}{ext}'
    langue = langue or src.get('langue')
    decalage = ['-itsoffset', f"{p['decalage_son']:.6f}"] if abs(p['decalage_son']) > 1e-6 else []
    sons = [{'fichier': mix, 'titre': titre or base.split(' - ', 1)[-1]}, *pistes]
    # même durée que le mix : complétées de silence ou coupées à la fin, jamais décalées
    n, sr = echantillons(mix) if pistes else (0, 0)
    filtres = [f'aresample={sr},apad=whole_len={n},atrim=end_sample={n}' if k and n and sr else None
               for k in range(len(sons))]
    fichiers = encodees.encoder([(s['fichier'], f) for s, f in zip(sons, filtres)], audio, ext)
    entrees, cartes = [], ['-map', f"0:{fv['index']}"]
    for i, f in enumerate(fichiers):
        entrees += [*decalage, '-i', f]
        cartes += ['-map', f'{1 + i}:a:0']
    gardes, jetes = [], []
    for s in flux(info, 'subtitle'):
        (gardes if s.get('codec_name') in acceptes else jetes).append(s)
    for s in gardes:
        cartes += ['-map', f"0:{s['index']}"]
    codecs = []
    for j, st in enumerate(sous_titres):
        k = len(gardes) + j   # index de la piste parmi les sous-titres de sortie
        entrees += ['-i', st['fichier']]
        cartes += ['-map', f'{1 + len(sons) + j}:0']
        codecs += [f'-c:s:{k}', SOUS_TITRES_NOUVEAUX.get(ext, 'srt'), f'-metadata:s:s:{k}', f"language={st['langue']}",
                   f'-metadata:s:s:{k}', f"title={st['titre']}", f'-disposition:s:{k}', '0']
        if ext in CONTENEURS_MP4:
            codecs += [f'-metadata:s:s:{k}', f"handler_name={st['titre']}"]
    if ext == '.mkv':
        cartes += ['-map', '0:t?']   # polices jointes des sous-titres
        if sous_titres:
            options = [*options, '-default_mode', 'infer_no_subs']   # les paroles ne s'affichent pas d'office
    meta = meta_ia()   # voix d'une vidéo : « imitation par IA » dans le comment du fichier
    for k, s in enumerate(sons):
        meta += [f'-metadata:s:a:{k}', f"title={s['titre']}", f'-disposition:a:{k}', 'default' if k == 0 else '0']
        if langue:
            meta += [f'-metadata:s:a:{k}', f'language={langue}']
        if ext in CONTENEURS_MP4:
            meta += [f'-metadata:s:a:{k}', f"handler_name={s['titre']}"]
    ff(*p['coupe'], '-i', video, *entrees, *cartes, '-c:v', 'copy', '-c:s', 'copy', *codecs,
       '-c:t', 'copy', '-c:a', 'copy', *meta, *options, sortie)
    if ext in CONTENEURS_MP4 and (sous_titres or gardes):
        desactiver_sous_titres_mp4(sortie, any((s.get('disposition') or {}).get('default') for s in gardes))
    if jetes:
        dire(f"sous-titres non copiés ({', '.join(sorted({s.get('codec_name', '?') for s in jetes}))}) : le conteneur "
             f'{ext} ne les accepte pas tels quels')
    return sortie


def _boites_mp4(data, debut, fin):
    """(type, début du contenu, fin) des boîtes d'un mp4 entre debut et fin, sans descendre."""
    i = debut
    while i + 8 <= fin:
        taille, typ = struct.unpack('>I4s', data[i:i + 8])
        entete = 8
        if taille == 1:
            taille, entete = struct.unpack('>Q', data[i + 8:i + 16])[0], 16
        elif taille == 0:
            taille = fin - i
        if taille < entete:
            return
        yield typ, i + entete, min(i + taille, fin)
        i += taille


def desactiver_sous_titres_mp4(sortie, garde_un_defaut=False):
    """Efface le drapeau « enabled » (bit 0 des flags du tkhd) des pistes de sous-titres d'un mp4, sur place, sauf si une
    piste d'origine gardée a la disposition « default » (garde_un_defaut : on ne touche alors à rien). ffmpeg 6.1
    (movenc, enable_tracks) pose ce drapeau sur la première piste de sous-titres même quand aucune n'est « default », et
    mpv la sélectionne alors d'office, paroles comprises (essai du 09/11/2026) ; ffprobe lit ce drapeau comme « default »,
    la disposition du fichier fini ne dit donc rien. Les tailles ne changent pas. Rend le nombre de pistes désactivées."""
    if garde_un_defaut:
        return 0
    data = bytearray(Path(sortie).read_bytes())
    n = 0
    for typ, c, f in _boites_mp4(data, 0, len(data)):
        if typ != b'moov':
            continue
        for t2, c2, f2 in _boites_mp4(data, c, f):
            if t2 != b'trak':
                continue
            tkhd = handler = None
            for t3, c3, f3 in _boites_mp4(data, c2, f2):
                if t3 == b'tkhd':
                    tkhd = c3 + 3
                elif t3 == b'mdia':
                    for t4, c4, _ in _boites_mp4(data, c3, f3):
                        if t4 == b'hdlr':
                            handler = bytes(data[c4 + 8:c4 + 12])
            if tkhd is not None and handler in (b'sbtl', b'text', b'subt') and data[tkhd] & 1:
                data[tkhd] &= 0xFE
                n += 1
    if n:
        tmp = Path(sortie).with_name('.' + Path(sortie).name + '.tmp')
        tmp.write_bytes(bytes(data))
        os.replace(tmp, sortie)
    return n


def titres_pistes(voix, autotune=False):
    """Titres des pistes audio de la vidéo doublée, d'après la voix (« Jules », ou « Jules et Marie » avec une voix par
    chanteur) : Doublage (voix Jules), Original, Beat seul, Voix convertie seule (Jules), Voix d'origine seule."""
    nom, at = voix['affichage'], ' auto-tune' if autotune else ''
    convertie = 'Voix converties seules' if len(voix_membres(voix)) > 1 else 'Voix convertie seule'
    return {'doublage': f'Doublage{at} (voix {nom})', 'original': 'Original', 'beat': 'Beat seul',
            'voix': f'{convertie}{at} ({nom})', 'voix_origine': "Voix d'origine seule"}


def pistes_en_plus(t, tv, voix, gains, autotune=False, musique=None):
    """Pistes audio de la vidéo doublée après le doublage : original (travail/original.wav, JAMAIS transposé), beat seul
    (travail/instrumental.wav, celui de ce mixage ; musique : la musique transposée, avec une voix transposée), voix
    convertie seule, voix d'origine seule (travail/voix_source.wav, jamais transposée).
    La voix convertie seule est celle du mix, sans la musique : assembler() avec la voix sèche et la reverb de ce mixage
    (de la version auto-tune si autotune), aux mêmes gains, au même limiteur ; écrite dans travail/<voix>/.voix_seule*.wav,
    effacé après la vidéo. Sans elle (erreur), les trois autres pistes restent."""
    titres = titres_pistes(voix, autotune)
    nom = 'autotune' if autotune else 'convertie'
    rev = tv / f'reverb_voix_{nom}.wav' if 'reverb' in gains else None
    seule = tv / f".voix_seule{'_autotune' if autotune else ''}.wav"
    try:
        assembler(t, tv / f'seche_voix_{nom}.wav', rev, gains, seule, musique=False, fichier_musique=musique)
        voix_seule = [{'fichier': seule, 'titre': titres['voix']}]
    except Exception as e:  # noqa: BLE001 — une piste en moins, jamais de vidéo en moins
        seule.unlink(missing_ok=True)
        dire(f"ATTENTION : {titres['voix'].lower()} impossible ({str(e).strip().splitlines()[-1][:200]}) : "
             'vidéo sans cette piste')
        voix_seule = []
    return [{'fichier': t / 'original.wav', 'titre': titres['original']},
            {'fichier': musique or t / 'instrumental.wav', 'titre': titres['beat']}, *voix_seule,
            {'fichier': t / 'voix_source.wav', 'titre': titres['voix_origine']}]


def video_avec_repli(t, mix, dossier, base, pistes_st, pistes_a, plan, titre, langue=None, encodees=None):
    """remettre_sur_video (langue : étiquette des pistes audio ; encodees : PistesEncodees du mixage) ; refusée par
    ffmpeg, elle est refaite sans les pistes audio en plus, puis aussi sans les pistes de paroles : la vidéo doublée
    passe avant elles. Rend (vidéo, pistes de paroles gardées, pistes audio en plus gardées)."""
    essais = [(pistes_st, pistes_a)] + [(pistes_st, [])] * bool(pistes_a) + [([], [])] * bool(pistes_st)
    for i, (st, pa) in enumerate(essais):
        try:
            return remettre_sur_video(t, mix, dossier, base, st, plan, pa, titre, langue, encodees), st, pa
        except Exception as e:  # noqa: BLE001
            if i == len(essais) - 1:
                raise
            dire(f"ATTENTION : {'pistes audio en plus' if pa else 'pistes de paroles'} refusées par ffmpeg "
                 f'({str(e).strip().splitlines()[-1][:200]}) : vidéo sans elles')


# --- Paroles : paroles.json (noyau), calage sur la vidéo, .srt, .lrc --------------------------------------------------

# Langues de Whisper : code ISO 639-2/B (étiquette des pistes mp4 et mkv) et nom français (titre des pistes)
LANGUES = {
    'af': ('afr', 'afrikaans'), 'am': ('amh', 'amharique'), 'ar': ('ara', 'arabe'), 'az': ('aze', 'azéri'),
    'be': ('bel', 'biélorusse'), 'bg': ('bul', 'bulgare'), 'bn': ('ben', 'bengali'), 'br': ('bre', 'breton'),
    'bs': ('bos', 'bosnien'), 'ca': ('cat', 'catalan'), 'cs': ('cze', 'tchèque'), 'cy': ('wel', 'gallois'),
    'da': ('dan', 'danois'), 'de': ('ger', 'allemand'), 'el': ('gre', 'grec'), 'en': ('eng', 'anglais'),
    'es': ('spa', 'espagnol'), 'et': ('est', 'estonien'), 'eu': ('baq', 'basque'), 'fa': ('per', 'persan'),
    'fi': ('fin', 'finnois'), 'fr': ('fre', 'français'), 'gl': ('glg', 'galicien'), 'gu': ('guj', 'gujarati'),
    'ha': ('hau', 'haoussa'), 'haw': ('haw', 'hawaïen'), 'he': ('heb', 'hébreu'), 'hi': ('hin', 'hindi'),
    'hr': ('hrv', 'croate'), 'ht': ('hat', 'créole haïtien'), 'hu': ('hun', 'hongrois'), 'hy': ('arm', 'arménien'),
    'id': ('ind', 'indonésien'), 'is': ('ice', 'islandais'), 'it': ('ita', 'italien'), 'ja': ('jpn', 'japonais'),
    'jw': ('jav', 'javanais'), 'ka': ('geo', 'géorgien'), 'kk': ('kaz', 'kazakh'), 'km': ('khm', 'khmer'),
    'kn': ('kan', 'kannada'), 'ko': ('kor', 'coréen'), 'la': ('lat', 'latin'), 'lb': ('ltz', 'luxembourgeois'),
    'ln': ('lin', 'lingala'), 'lo': ('lao', 'lao'), 'lt': ('lit', 'lituanien'), 'lv': ('lav', 'letton'),
    'mg': ('mlg', 'malgache'), 'mi': ('mao', 'maori'), 'mk': ('mac', 'macédonien'), 'ml': ('mal', 'malayalam'),
    'mr': ('mar', 'marathi'), 'ms': ('may', 'malais'), 'mt': ('mlt', 'maltais'), 'my': ('bur', 'birman'),
    'ne': ('nep', 'népalais'), 'nl': ('dut', 'néerlandais'), 'nn': ('nno', 'norvégien nynorsk'),
    'no': ('nor', 'norvégien'), 'oc': ('oci', 'occitan'), 'pa': ('pan', 'pendjabi'), 'pl': ('pol', 'polonais'),
    'ps': ('pus', 'pachto'), 'pt': ('por', 'portugais'), 'ro': ('rum', 'roumain'), 'ru': ('rus', 'russe'),
    'sd': ('snd', 'sindhi'), 'si': ('sin', 'cingalais'), 'sk': ('slo', 'slovaque'), 'sl': ('slv', 'slovène'),
    'sn': ('sna', 'shona'), 'so': ('som', 'somali'), 'sq': ('alb', 'albanais'), 'sr': ('srp', 'serbe'),
    'su': ('sun', 'soundanais'), 'sv': ('swe', 'suédois'), 'sw': ('swa', 'swahili'), 'ta': ('tam', 'tamoul'),
    'te': ('tel', 'télougou'), 'tg': ('tgk', 'tadjik'), 'th': ('tha', 'thaï'), 'tk': ('tuk', 'turkmène'),
    'tl': ('tgl', 'tagalog'), 'tr': ('tur', 'turc'), 'tt': ('tat', 'tatar'), 'uk': ('ukr', 'ukrainien'),
    'ur': ('urd', 'ourdou'), 'uz': ('uzb', 'ouzbek'), 'vi': ('vie', 'vietnamien'), 'yi': ('yid', 'yiddish'),
    'yo': ('yor', 'yoruba'), 'yue': ('chi', 'cantonais'), 'zh': ('chi', 'chinois'),
}


def langue_piste(code):
    """(étiquette ISO 639-2, nom français) d'une langue de Whisper ; ('und', code) si elle est inconnue."""
    return LANGUES.get(code or '', ('und', code or 'langue inconnue'))


def langue_chantee(d):
    """Langue principale de paroles lues (lire_paroles) : celle chantée le plus longtemps, en additionnant la durée de
    ses lignes (fin - début, 0,01 s au moins), comme le noyau pour la langue de paroles.json. Une ligne sans langue
    compte pour celle du fichier ; à égalité, la langue du fichier l'emporte, sinon la première chantée. Rend (code
    Whisper ou None, {code: secondes chantées})."""
    secondes = {}
    for s in d.get('segments') or []:
        lg = s.get('langue') if isinstance(s.get('langue'), str) and s.get('langue') else d.get('langue')
        if lg:
            secondes[lg] = secondes.get(lg, 0.0) + max(s['fin'] - s['debut'], 0.01)
    secondes = {lg: round(x, 2) for lg, x in secondes.items()}
    if not secondes:
        return None, {}
    egales = [lg for lg, x in secondes.items() if x == max(secondes.values())]
    return (d['langue'] if d.get('langue') in egales else egales[0]), secondes


def langue_pistes_audio(chantee, info_paroles, src):
    """Étiquette de langue des pistes audio de la vidéo doublée, la même pour toutes (Original et Voix d'origine seule
    comprises : la langue chantée est la même) : la langue principale des paroles reconnues (chantee : {langue,
    secondes_par_langue} de preparer_paroles ; None sans paroles), sinon celle du son de la source (source.json : src),
    sinon aucune. info_paroles : demande (paroles demandées), raison (pourquoi il n'y en a pas). Rend le résumé de
    rapport.json (pistes_audio.langue) : etiquette (ISO 639-2/B, ou None), provenance (paroles, source ou None),
    source ; avec les paroles : paroles (code Whisper), nom, secondes_par_langue ; sinon raison."""
    source = src.get('langue') or None
    code = (chantee or {}).get('langue')
    if code in LANGUES:
        etiquette, nom = LANGUES[code]
        return {'etiquette': etiquette, 'provenance': 'paroles', 'paroles': code, 'nom': nom,
                'secondes_par_langue': chantee.get('secondes_par_langue') or {}, 'source': source}
    if not info_paroles.get('demande'):
        raison = 'sans paroles'
    elif code:
        raison = f'langue des paroles inconnue ({code})'
    elif chantee:
        raison = 'langue des paroles non indiquée'
    else:
        raison = info_paroles.get('raison') or 'pas de paroles'
    return {'etiquette': source, 'provenance': 'source' if source else None, 'source': source, 'raison': raison}


def _segments_propres(segments, cle='texte', mots=False):
    """Segments valides (temps finis, texte non vide), triés ; fin avant le début : remise au début."""
    out = []
    for s in segments if isinstance(segments, list) else []:
        if not isinstance(s, dict):
            continue
        try:
            a, b = float(s['debut']), float(s['fin'])
        except (KeyError, TypeError, ValueError):
            continue
        texte = re.sub(r'\s+', ' ', str(s.get(cle) or '')).strip()
        if not (math.isfinite(a) and math.isfinite(b)) or not texte:
            continue
        item = {**s, 'debut': a, 'fin': max(a, b), cle: texte}
        if mots:
            item['mots'] = _segments_propres(s.get('mots'), 'mot')
        out.append(item)
    return sorted(out, key=lambda s: (s['debut'], s['fin']))


def lire_paroles(chemin):
    """paroles.json (format 1) lu et vérifié ; les cas abîmés (absent, JSON illisible, format inattendu, segments sans
    temps ou sans texte, temps non finis, traductions mal formées) ne font jamais échouer la mise en vidéo. Rend
    (paroles nettoyées ou None, raison)."""
    try:
        d = json.loads(Path(chemin).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None, 'pas de paroles.json'
    except (OSError, ValueError) as e:
        return None, f'paroles.json illisible ({e})'
    if not isinstance(d, dict) or not isinstance(d.get('segments'), list):
        return None, 'paroles.json : format inattendu (segments manquants)'
    d['segments'] = _segments_propres(d['segments'], mots=True)
    trad = d.get('traductions') if isinstance(d.get('traductions'), dict) else {}
    d['traductions'] = {lg: {**t, 'segments': _segments_propres(t.get('segments'))} for lg, t in trad.items()
                        if isinstance(t, dict) and isinstance(t.get('segments'), list)}
    try:
        d['decalage_s'] = float(d.get('decalage_s') or 0.0)
    except (TypeError, ValueError):
        d['decalage_s'] = 0.0
    if not math.isfinite(d['decalage_s']):
        d['decalage_s'] = 0.0
    if not isinstance(d.get('langue'), str) or not d['langue']:
        d['langue'] = None
    return d, None


def caler_paroles(d, decalage):
    """Temps des paroles décalés de decalage s : le noyau les donne en temps du son doublé (decalage_s 0) ; pour
    paroles.json et les .srt, decalage est l'instant de la vidéo doublée où commence le mix (plan_video : debut_son).
    Idempotent (--remix) : decalage_s garde le décalage déjà appliqué, un ancien calage est donc corrigé. Ce qui
    tomberait avant 0 est rogné ou retiré."""
    delta = float(decalage) - float(d.get('decalage_s') or 0.0)

    def decaler(segs, cle='texte', mots=False):
        out = []
        for s in segs:
            a, b = s['debut'] + delta, s['fin'] + delta
            if b <= 0:
                continue
            item = {**s, 'debut': round(max(a, 0.0), 6), 'fin': round(b, 6)}
            if mots:
                item['mots'] = decaler(s.get('mots') or [], 'mot')
            out.append(item)
        return out
    d['segments'] = decaler(d['segments'], mots=True)
    for t in d['traductions'].values():
        t['segments'] = decaler(t['segments'])
    d['decalage_s'] = round(float(decalage), 6)
    return d


def temps_srt(t):
    ms = int(round(max(t, 0.0) * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def couper_ligne(texte, largeur=42):
    """Texte trop long pour une ligne de sous-titres : deux lignes, coupées à l'espace le plus proche du milieu."""
    if len(texte) <= largeur or ' ' not in texte:
        return texte
    milieu = len(texte) // 2
    i = min((i for i, c in enumerate(texte) if c == ' '), key=lambda i: abs(i - milieu))
    return texte[:i] + '\n' + texte[i + 1:]


def cues(segments, duree_max=None, lecture_min_s=1.0):
    """Segments -> [(début, fin, texte)] affichables : chaque ligne reste au moins lecture_min_s (sans empiéter sur la
    suivante), jamais deux à la fois, rien après duree_max (fin de la vidéo)."""
    segs = [s for s in segments if duree_max is None or s['debut'] < duree_max]
    out = []
    for i, s in enumerate(segs):
        suivant = segs[i + 1]['debut'] if i + 1 < len(segs) else None
        fin = max(s['fin'], s['debut'] + lecture_min_s)
        if suivant is not None:
            fin = min(fin, suivant - 0.001)
        if duree_max is not None:
            fin = min(fin, duree_max)
        if fin - s['debut'] < 0.05:
            fin = s['debut'] + 0.05
        out.append((s['debut'], fin, s['texte']))
    return out


def ecrire_srt(segments, chemin, duree_max=None):
    """Fichier .srt (UTF-8) ; rend le nombre de répliques."""
    c = cues(segments, duree_max)
    texte = ''.join(f'{i}\n{temps_srt(a)} --> {temps_srt(b)}\n{couper_ligne(t)}\n\n' for i, (a, b, t) in enumerate(c, 1))
    tmp = Path(str(chemin) + '.tmp')
    tmp.write_text(texte, encoding='utf-8')
    os.replace(tmp, chemin)
    return len(c)


def temps_lrc(t):
    cs = int(round(max(t, 0.0) * 100))
    return f'[{cs // 6000:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}]'


def ecrire_lrc(segments, chemin, decalage=0.0, titre=None, langue=None):
    """Fichier .lrc (UTF-8) synchronisé ligne à ligne pour les lecteurs de musique, en temps du mp3 (temps de la vidéo
    moins decalage) ; une ligne vide efface le texte aux silences de plus de 2 s. Rend le nombre de lignes."""
    entetes = [f'[ti:{titre}]'] if titre else []
    entetes += [f'[la:{langue}]'] if langue else []
    entetes += ['[re:Voix-là (Whisper large-v3)]']
    lignes, n = [], 0
    segs = [s for s in segments if s['fin'] - decalage > 0]
    for i, s in enumerate(segs):
        lignes.append(f"{temps_lrc(s['debut'] - decalage)}{s['texte']}")
        n += 1
        suivant = segs[i + 1]['debut'] if i + 1 < len(segs) else None
        if suivant is None or suivant - s['fin'] > 2.0:
            lignes.append(temps_lrc(s['fin'] - decalage))
    tmp = Path(str(chemin) + '.tmp')
    tmp.write_text('\n'.join(entetes + lignes) + '\n', encoding='utf-8')
    os.replace(tmp, chemin)
    return n


PISTES_PAROLES_TEMP = '.paroles_video_*.srt'   # dans travail/<voix>/ : pistes de paroles au temps de la coupe


def preparer_paroles(tv, dossier, base, decalage, duree_video=None, decalage_ffmpeg=None):
    """paroles.json calé sur la vidéo doublée (réécrit), puis <base>.<langue>.srt, <base>.fr.srt (traduction ; ou
    <base>.traduction.fr.srt si les paroles sont déjà en français) et <base>.lrc à côté des sorties. decalage :
    instant de la vidéo doublée où commence le mix (plan_video : debut_son) ; duree_video : sa fin, dans le même temps.
    decalage_ffmpeg : le décalage du mix donné à ffmpeg (plan_video : decalage_son), s'il diffère (extrait mkv ou webm) :
    les pistes de sous-titres pour remettre_sur_video, que le conteneur recale avec l'image et le son, sont alors
    écrites à ce décalage dans travail/<voix>/.paroles_video_<n>.srt (à effacer après la vidéo). Rend (pistes de
    sous-titres pour remettre_sur_video, fichiers écrits, résumé pour le rapport ; avec des paroles, langue_chantee y
    est en plus, pour langue_pistes_audio)."""
    chemin = tv / 'paroles.json'
    d, raison = lire_paroles(chemin)
    if d is None:
        return [], [], {'raison': raison}
    d = caler_paroles(d, decalage)
    tmp = chemin.with_name(chemin.name + '.tmp')
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, chemin)
    info = {'langue': d['langue'], 'lignes': len(d['segments']), 'decalage_s': d['decalage_s'],
            'traduction': bool((d['traductions'].get('fr') or {}).get('segments'))}
    if not d['segments']:
        return [], [], {**info, 'raison': 'aucune parole reconnue'}
    principale, secondes = langue_chantee(d)
    info['langue_chantee'] = {'langue': principale, 'secondes_par_langue': secondes}
    lg = d['langue'] or 'und'
    code, nom = langue_piste(d['langue'])
    a_ecrire = [(f'{base}.{lg}.srt', code, f'Paroles ({nom})', lambda x: x['segments'])]
    if info['traduction']:
        a_ecrire.append((f'{base}.fr.srt' if lg != 'fr' else f'{base}.traduction.fr.srt', 'fre',
                         'Paroles (français, traduction)', lambda x: x['traductions']['fr']['segments']))
    dv = fin_v = None
    if decalage_ffmpeg is not None and abs(float(decalage_ffmpeg) - float(decalage)) > 1e-6:
        dv = caler_paroles(json.loads(json.dumps(d)), decalage_ffmpeg)
        fin_v = None if duree_video is None else duree_video - float(decalage) + float(decalage_ffmpeg)
    pistes, fichiers = [], []
    (dossier / DOSSIER_PAROLES).mkdir(exist_ok=True)
    for n, (nom_f, code_f, titre, segments) in enumerate(a_ecrire):
        srt = dossier / DOSSIER_PAROLES / nom_f
        ecrire_srt(segments(d), srt, duree_video)
        fichiers.append(srt)
        if dv is not None:
            if not segments(dv):
                continue
            srt = tv / PISTES_PAROLES_TEMP.replace('*', str(n))
            ecrire_srt(segments(dv), srt, fin_v)
        pistes.append({'fichier': srt, 'langue': code_f, 'titre': titre})
    lrc = dossier / f'{base}.lrc'
    ecrire_lrc(d['segments'], lrc, decalage, base, d['langue'])
    fichiers.append(lrc)
    deplaces = ranger_anciens_srt(dossier, base)
    info.update({'fichiers': [f.relative_to(dossier).as_posix() for f in fichiers], 'nom_langue': nom})
    if deplaces:
        info['srt_deplaces'] = deplaces
    return pistes, fichiers, info


# Les .srt vont dans un sous-dossier de la sortie : à côté de la vidéo, VLC et mpv les chargent d'office comme
# sous-titres (depuis le 09/11/2026). Le .lrc reste à côté du mp3, pour les lecteurs de musique.
DOSSIER_PAROLES = 'paroles'


def ranger_anciens_srt(dossier, base):
    """Un doublage d'avant le 09/11/2026 a ses .srt à côté de la vidéo (<base>.<langue>.srt, .fr.srt,
    .traduction.fr.srt) : ils sont refaits dans paroles/ par preparer_paroles, ceux d'à côté sont retirés. Rend leurs
    noms."""
    anciens = sorted(f for f in dossier.iterdir()
                     if f.is_file() and f.name.startswith(base + '.') and f.suffix == '.srt'
                     and f.name.count('.') >= base.count('.') + 2)
    for f in anciens:
        f.unlink()
    return [f.name for f in anciens]


# --- Une vidéo -------------------------------------------------------------------------------------------------------

def fmt_t(t):
    return f'{int(t // 60)}m{t % 60:04.1f}'.replace('.', ',')


TEMPS = r'(?:\d+:)?\d+(?:[.,]\d+)?'
EXTRAIT = re.compile(rf'(?P<debut>{TEMPS})?(?:\+(?P<duree>{TEMPS}))?')


def secondes(texte):
    """« 70 », « 70,5 » ou « 1:10 » -> secondes."""
    m, _, sec = texte.replace(',', '.').rpartition(':')
    return float(sec) + 60 * (int(m) if m else 0)


def lire_video(arg, a):
    """« vidéo » ou « vidéo@DEBUT+DUREE » : extrait propre à cette vidéo (secondes ou m:ss ; « @60 » de 60 s à la fin,
    « @+40 » les 40 premières secondes), sinon --debut / --duree. Un fichier qui existe tel quel n'est jamais découpé.
    Rend (chemin, début, durée)."""
    arg = str(arg)
    chemin, _, spec = arg.rpartition('@')
    if '@' not in arg or Path(arg).expanduser().exists() or not spec:
        return arg, a.debut, a.duree
    m = EXTRAIT.fullmatch(spec)
    if not m or not (m['debut'] or m['duree']):
        return arg, a.debut, a.duree   # pas un extrait : « fichier introuvable » sera dit plus loin
    return chemin, secondes(m['debut']) if m['debut'] else None, secondes(m['duree']) if m['duree'] else None


def emplacements(video, debut, duree, a, voix):
    video = Path(video).expanduser().resolve()
    if not video.is_file():
        raise RuntimeError(f'fichier introuvable : {video}')
    nom = video.stem
    if debut is not None or duree is not None:
        nom += f" (extrait {fmt_t(debut or 0)}{'+' + fmt_t(duree) if duree else ''})"
    dossier = Path(a.sortie).expanduser().resolve() / nom
    return {'video': video, 'nom': nom, 'dossier': dossier, 'travail': dossier / 'travail',
            'tv': dossier / 'travail' / voix['id'], 'base': f"{video.stem} - voix {voix['affichage']}"}


# --- Une voix par chanteur : corriger à la main qui chante quoi (--remix --passage / --affectation) -------------------
#
# L'attribution automatique d'un passage à un chanteur se trompe parfois. Le noyau, avec versions_duo (travail/<a+b>/
# versions/), a converti chaque passage de chaque piste dans les deux voix cibles (ou les passages utiles) ; le remix
# recompose la voix convertie sur le PC, sans Kaggle, d'après l'affectation voulue : mêmes morceaux, mêmes fondus, même
# porte des silences, même mise au niveau de chaque piste, même garde-crête que le noyau. Sans correction, rien n'est
# recomposé : voix_convertie.flac reste celle du noyau, au bit près.
#
# Affectation gardée (travail/<a+b>/affectation.json) :
#   {"format": 1, "voix_cibles": ["jules", "marie"], "passages": {"12": "marie", "13": "deux"},
#    "pistes": {"14": {"choeurs_sec": "jules"}}}
# Valeurs : le nom d'une voix cible, ou « deux » (les deux voix ensemble, à puissance égale). « pistes » (une piste d'un
# passage) l'emporte sur « passages ». Un passage sans entrée garde la voix automatique de chaque piste.

AFFECTATION = 'affectation.json'
DOSSIER_VERSIONS = 'versions'
CHOIX_DEUX = ('deux', 'les-deux', 'lesdeux', 'both', 'ensemble')
CHOIX_AUTO = ('auto', 'automatique')
PISTES_NOMS = {'principale': 'lead_sec', 'lead': 'lead_sec', 'lead_sec': 'lead_sec', 'choeurs': 'choeurs_sec',
               'chœurs': 'choeurs_sec', 'choeurs_sec': 'choeurs_sec', 'secours': 'secours', 'voix': 'voix',
               'complete': 'voix'}
MESSAGE_SANS_VERSIONS = ("ce doublage n'a pas les deux versions de chaque passage ({detail}) : refaites-le (sans "
                         '--versions-duo non) pour pouvoir corriger qui chante quoi')
VOIX_SEULE_SANS_CHOIX = "ce doublage n'a pas une voix par chanteur : rien à corriger (--voix homme:A,femme:B)"


def charger_noyau():
    """Le noyau comme module, sans rien lancer : ses réglages (remplacés avant l'envoi) valent {}. Sert aux fonctions
    de numpy seul (enveloppes, passages par voix) que le PC refait comme lui."""
    import base64
    import types
    src = SCRIPT_NOYAU.read_text(encoding='utf-8').replace("'__REGLAGES__'", repr(base64.b64encode(b'{}').decode()))
    m = types.ModuleType('doubler_kaggle')
    m.__file__ = str(SCRIPT_NOYAU)
    exec(compile(src, str(SCRIPT_NOYAU), 'exec'), m.__dict__)
    return m


def lire_affectation(tv):
    """L'affectation gardée dans travail/<a+b>/, ou None (automatique)."""
    f = tv / AFFECTATION
    if not f.is_file():
        return None
    try:
        a = json.loads(f.read_text(encoding='utf-8'))
    except ValueError as e:
        raise RuntimeError(f'{f} illisible ({e}) : le corriger, ou le supprimer pour revenir à l\'automatique') from None
    return a if isinstance(a, dict) else None


def ecrire_affectation(tv, aff):
    """Garde l'affectation (écriture atomique) ; None : revient à l'automatique (fichier effacé)."""
    f = tv / AFFECTATION
    if not aff or not (aff.get('passages') or aff.get('pistes')):
        f.unlink(missing_ok=True)
        return
    tmp = f.with_name(f.name + '.tmp')
    tmp.write_text(json.dumps(aff, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    os.replace(tmp, f)


def nom_voix_choisie(texte, voix_cibles, cles):
    """« marie », « femme », « deux » ou « auto » -> un nom de voix cible, « deux » ou « auto » (ValueError sinon).
    cles : {clé (homme, femme, chanteur1…) -> nom de voix}."""
    t = str(texte).strip().lower()
    if t in CHOIX_AUTO:
        return 'auto'
    if t in CHOIX_DEUX:
        return 'deux'
    if '+' in t:   # plusieurs voix ensemble (plus de deux voix) : « jules+marie », dans l'ordre des voix du doublage
        choisies = [nom_voix_choisie(x, voix_cibles, cles) for x in t.split('+')]
        if any(c in ('auto', 'deux') or '+' in c for c in choisies):
            raise ValueError(f"« {texte} » : des noms de voix seulement entre les « + »")
        choisies = [v for v in voix_cibles if v in choisies]
        return choisies[0] if len(choisies) == 1 else '+'.join(choisies)
    if t in voix_cibles:
        return t
    if t.replace('-', '').replace('_', '').replace(' ', '') in cles:
        return cles[t.replace('-', '').replace('_', '').replace(' ', '')]
    raise ValueError(f"voix « {texte} » inconnue (voix de ce doublage : {', '.join(voix_cibles)} ; ou deux, auto)")


def lire_passage(texte, voix_cibles, cles):
    """« 12=marie », « 12-15=deux », « 12,14=jules », « 12/choeurs=jules » -> ([numéros], piste ou None, choix)."""
    m = re.fullmatch(r'\s*([\d,\- ]+?)\s*(?:/\s*([\w]+))?\s*=\s*(\S.*?)\s*', str(texte))
    if not m:
        raise ValueError(f'« {texte} » : N=voix attendu (12=marie, 12-15=deux, 12/choeurs=jules, 12=auto)')
    numeros = []
    for morceau in m.group(1).split(','):
        morceau = morceau.strip()
        if not morceau:
            continue
        borne = re.fullmatch(r'(\d+)\s*-\s*(\d+)', morceau)
        if borne:
            a, b = int(borne.group(1)), int(borne.group(2))
            if b < a:
                raise ValueError(f'« {morceau} » : plage à l\'envers')
            numeros += range(a, b + 1)
        elif morceau.isdigit():
            numeros.append(int(morceau))
        else:
            raise ValueError(f'« {morceau} » : numéro de passage attendu')
    piste = None
    if m.group(2):
        piste = PISTES_NOMS.get(m.group(2).lower())
        if piste is None:
            raise ValueError(f"piste « {m.group(2)} » inconnue (principale, choeurs, secours, voix)")
    return numeros, piste, nom_voix_choisie(m.group(3), voix_cibles, cles)


def affectation_demandee(a, tv, voix_cibles, cles):
    """L'affectation voulue : celle qui est gardée, remplacée par --affectation (fichier ou « auto »), puis complétée par
    chaque --passage. Rend (affectation ou None, modifiée : vrai si une option y a touché)."""
    aff = lire_affectation(tv)
    modifiee = False
    demande = getattr(a, 'affectation', None)
    if demande is not None:
        modifiee = True
        if str(demande).strip().lower() in CHOIX_AUTO:
            aff = None
        else:
            try:
                aff = json.loads(Path(demande).expanduser().read_text(encoding='utf-8'))
            except (OSError, ValueError) as e:
                raise RuntimeError(f'--affectation {demande} : {e}') from None
            if not isinstance(aff, dict):
                raise RuntimeError(f'--affectation {demande} : un objet JSON est attendu')
    aff = {'format': 1, 'voix_cibles': list(voix_cibles), 'passages': dict((aff or {}).get('passages') or {}),
           'pistes': {k: dict(v) for k, v in ((aff or {}).get('pistes') or {}).items()}}
    for texte in getattr(a, 'passage', None) or []:
        modifiee = True
        try:
            numeros, piste, choix = lire_passage(texte, voix_cibles, cles)
        except ValueError as e:
            raise RuntimeError(f'--passage {texte} : {e}') from None
        for i in numeros:
            k = str(i)
            if piste is None:   # un choix pour tout le passage remplace ses corrections piste par piste
                aff['pistes'].pop(k, None)
                if choix == 'auto':
                    aff['passages'].pop(k, None)
                else:
                    aff['passages'][k] = choix
            elif choix == 'auto':
                aff['pistes'].get(k, {}).pop(piste, None)
            else:
                aff['pistes'].setdefault(k, {})[piste] = choix
    # normalisation : des noms de voix de ce doublage, « deux »
    for k, v in list(aff['passages'].items()):
        try:
            aff['passages'][k] = nom_voix_choisie(v, voix_cibles, cles)
        except ValueError as e:
            raise RuntimeError(f'affectation, passage {k} : {e}') from None
    for k, d in list(aff['pistes'].items()):
        for piste, v in list(d.items()):
            if PISTES_NOMS.get(piste) is None:
                raise RuntimeError(f'affectation, passage {k} : piste « {piste} » inconnue')
            try:
                d[PISTES_NOMS[piste]] = nom_voix_choisie(v, voix_cibles, cles)
            except ValueError as e:
                raise RuntimeError(f'affectation, passage {k}/{piste} : {e}') from None
            if PISTES_NOMS[piste] != piste:
                del d[piste]
        if not d:
            del aff['pistes'][k]
    aff['passages'] = dict(sorted(((k, v) for k, v in aff['passages'].items() if v != 'auto'), key=lambda kv: int(kv[0])))
    aff['pistes'] = dict(sorted(((k, {p: v for p, v in d.items() if v != 'auto'}) for k, d in aff['pistes'].items()),
                                key=lambda kv: int(kv[0])))
    aff['pistes'] = {k: d for k, d in aff['pistes'].items() if d}
    if not aff['pistes']:
        del aff['pistes']
    if not aff['passages'] and not aff.get('pistes'):
        aff = None
    return aff, modifiee


def lire_stereo(fichier):
    """Un fichier audio lu par ffmpeg en flottant 32 bits, deux canaux, 44,1 kHz : tableau (n, 2)."""
    import numpy as np
    r = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(fichier), '-ac', '2', '-ar', '44100', '-f', 'f32le',
                        '-'], capture_output=True)
    if r.returncode:
        raise RuntimeError(f'son illisible : {fichier}\n{r.stderr.decode(errors="replace")[-300:]}')
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2)


def recette_versions(tv, rapport):
    """versions/versions.json du doublage (les deux versions de chaque passage), ou une erreur claire : un doublage plus
    ancien, fait avec --versions-duo non, ou dont les versions n'ont pas pu être écrites."""
    v = rapport.get('versions')
    f = tv / DOSSIER_VERSIONS / 'versions.json'
    if not isinstance(v, dict):
        raise RuntimeError(MESSAGE_SANS_VERSIONS.format(detail='doublage fait avant le 09/11/2026'))
    if v.get('mode') in (None, 'non'):
        raise RuntimeError(MESSAGE_SANS_VERSIONS.format(detail='fait avec --versions-duo non'))
    if v.get('erreur'):
        raise RuntimeError(MESSAGE_SANS_VERSIONS.format(detail=f"le noyau ne les a pas écrites : {v['erreur']}"))
    if not f.is_file():
        raise RuntimeError(MESSAGE_SANS_VERSIONS.format(detail=f'{f} manque'))
    return json.loads(f.read_text(encoding='utf-8'))


def voix_de_la_piste(aff, rec_piste, m, i, voix_cibles):
    """Indices des voix de la piste rec_piste sur le morceau m (liste de la recette) : l'affectation (la piste d'abord,
    puis le passage), sinon la voix automatique."""
    if aff:
        choix = ((aff.get('pistes') or {}).get(str(i)) or {}).get(rec_piste['nom']) or (aff.get('passages') or {}).get(str(i))
        if choix == 'deux':
            return list(range(len(voix_cibles)))
        if choix:
            return [voix_cibles.index(c) for c in choix.split('+')]
    return [m[5]]


def recomposer(tv, rec, aff, rapport):
    """La voix convertie de l'affectation aff d'après les deux versions de chaque passage (recette rec). Rend (voix
    convertie mono, code de la voix entendue à chaque trame de 10 ms, voix et décalage dominants, choix de chaque piste
    sur chaque passage {(piste, i): [voix]}, gains de mise au niveau {piste: gain}).
    Même assemblage que le noyau : chaque passage de chaque piste vient de la couche de sa voix (fondus et porte déjà
    appliqués) ; chaque piste nettoyée reprend le niveau de sa source, la piste de secours celui de la voix complète, puis
    les pistes s'additionnent et le garde-crête ramène la somme sous 0,99."""
    import numpy as np
    N = charger_noyau()
    n, pad, k10 = rec['echantillons'], rec['pad'], rec['trames']
    noms = rec['voix_cibles']
    nv = len(noms)
    total = np.zeros(n, np.float32)
    choix, gains = {}, {}
    present = np.zeros((nv, k10), bool)
    dom_v, dom_d, pris = np.full(k10, -1, np.int64), np.zeros(k10), np.zeros(k10, bool)
    pas = rec['trame_echantillons']
    voix_seule = None
    for p in rec['pistes']:
        couches = {}

        def couche(j, parite):
            if j not in couches:
                paire = lire_stereo(tv / DOSSIER_VERSIONS / p['fichiers'][j]) / np.float32(p['gains_fichiers'][j])
                couches[j] = paire[:n] if len(paire) >= n else np.vstack([paire, np.zeros((n - len(paire), 2), np.float32)])
            return couches[j][:, parite]
        y = np.zeros(n, np.float32)
        v_t, d_t, couvert = np.full(k10, -1, np.int64), np.zeros(k10), np.zeros(k10, bool)
        pour_trames = []
        for m in p['morceaux']:
            i, a, b, fa, fb, v, dec, dispo = m
            voix = voix_de_la_piste(aff, p, m, i, noms)
            choix[(p['nom'], i)] = voix
            manque = [noms[j] for j in voix if j not in dispo]
            if manque:
                raise RuntimeError(f"passage {i} (piste {p['nom']}) : pas de version dans la voix {', '.join(manque)} "
                                   f"(doublage fait avec --versions-duo {rec.get('mode')}) : choisir {noms[v]}, ou refaire "
                                   'le doublage avec --versions-duo toutes')
            lo, hi = max(0, a - pad), min(n, b + pad)
            poids = np.float32(1.0 if len(voix) == 1 else 1 / math.sqrt(len(voix)))
            for j in voix:
                y[lo:hi] += couche(j, i % 2)[lo:hi] * poids
            ta, tb = a // pas, min(-(-b // pas), k10)
            v_t[ta:tb], couvert[ta:tb] = voix[0], True
            d_t[ta:tb] = dec if voix[0] == v else rec['decalages'][voix[0]]
            pour_trames.append((ta, tb, voix))
        ouvert = np.zeros(k10, bool)
        for a_, b_ in p['ouvert']:
            ouvert[a_:b_] = True
        ouvert &= couvert
        for ta, tb, voix in pour_trames:
            for j in voix:
                present[j, ta:tb] |= ouvert[ta:tb]
        neuf = ouvert & ~pris
        dom_v[neuf], dom_d[neuf] = v_t[neuf], d_t[neuf]
        pris |= ouvert
        # mise au niveau de la piste, comme le noyau (voix principale, chœurs : leur source ; secours : la voix complète)
        niv, g = p['niveau'], 1.0
        if niv['type'] == 'source' and p['morceaux']:
            e = N.enveloppe_db(y)
            act = np.zeros(len(e), bool)
            for a_, b_ in niv['actif']:
                act[a_:b_] = True
            lm = min(len(e), len(act))
            ry = (float(np.sqrt(np.mean(10 ** (e[:lm][act[:lm]] / 10)))) + 1e-9 if act[:lm].any()
                  else float(np.sqrt(np.mean(y.astype(np.float64) ** 2))) + 1e-9)
            g = niv['rms_source'] / max(ry, 1e-9)
        elif niv['type'] == 'secours' and p['morceaux']:
            masque = np.zeros(n, bool)
            for a_, b_ in niv['porte']:
                masque[a_:b_] = True
            if masque.any():
                sy = float(np.sqrt(np.mean(y.astype(np.float64)[masque] ** 2)))
                g = (float(np.clip(niv['rms_source'] / sy, 10 ** (-niv['borne_db'] / 20), 10 ** (niv['borne_db'] / 20)))
                     if sy > 1e-9 and niv['rms_source'] > 1e-9 else 1.0)
        gains[p['nom']] = g
        total += (y * np.float32(g)).astype(np.float32)
    combien = present.sum(0)
    code = np.where(combien == 0, -1, np.where(combien >= 2, nv, np.argmax(present, axis=0)))
    crete = float(np.abs(total).max())
    if crete > 0.99:
        total *= np.float32(0.99 / crete)
    return total, code, (dom_v, dom_d), choix, gains


def ecrire_flac_mono(x, flac):
    """Voix convertie mono 24 bits (comme le noyau l'écrit)."""
    import numpy as np
    r = subprocess.run(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', '44100', '-ac', '1', '-i',
                        '-', '-c:a', 'flac', '-sample_fmt', 's32', '-bits_per_raw_sample', '24', '-compression_level', '8',
                        str(flac)], input=np.clip(x, -1, 1).astype(np.float32).tobytes(), capture_output=True)
    if r.returncode:
        raise RuntimeError(f'écriture de {flac} impossible : {r.stderr.decode(errors="replace")[-300:]}')


def sauver_automatique(tv, rapport):
    """Avant la première correction : garde ce que le noyau avait rendu (voix convertie, courbes, rapport), pour y revenir."""
    for nom, copie in (('voix_convertie.flac', 'voix_convertie_auto.flac'), ('courbes.json', 'courbes_auto.json')):
        if (tv / nom).exists() and not (tv / copie).exists():
            shutil.copyfile(tv / nom, tv / copie)
    aff = rapport.get('affectation') or {}
    if 'auto' not in aff:
        aff['auto'] = {k: aff.get(k) for k in ('passages', 'secondes_par_voix', 'morceaux_en_duo')}
        rapport['affectation'] = aff
    for m in rapport.get('morceaux') or []:
        if m.get('voix_pistes') is not None and 'voix_pistes_auto' not in m:
            m.update({'voix_pistes_auto': m['voix_pistes'], 'voix_cible_auto': m.get('voix_cible'),
                      'decalage_auto': m.get('decalage'), 'base_auto': m.get('base')})


def revenir_a_automatique(tv, rapport):
    """L'affectation automatique du noyau remise telle quelle (fichiers et rapport) ; vrai si une correction existait."""
    avait = (tv / 'voix_convertie_auto.flac').exists() or bool((rapport.get('affectation') or {}).get('manuelle'))
    for nom, copie in (('voix_convertie.flac', 'voix_convertie_auto.flac'), ('courbes.json', 'courbes_auto.json')):
        if (tv / copie).exists():
            os.replace(tv / copie, tv / nom)
    aff = rapport.get('affectation') or {}
    auto = aff.pop('auto', None)
    aff.pop('manuelle', None)
    if auto:
        aff.update({k: v for k, v in auto.items() if v is not None})
    for m in rapport.get('morceaux') or []:
        if 'voix_pistes_auto' in m:
            m['voix_pistes'], m['voix_cible'] = m.pop('voix_pistes_auto'), m.pop('voix_cible_auto')
            m['decalage'], m['base'] = m.pop('decalage_auto'), m.pop('base_auto')
        m.pop('corrige', None)
    return avait


def appliquer_affectation(tr, a, voix):
    """Remix d'une voix par chanteur : si l'affectation voulue (gardée, --affectation, --passage) corrige quelque chose,
    refait la voix convertie (voix_convertie.flac), les courbes et le rapport d'après les deux versions de chaque passage ;
    sinon, revient à l'automatique si une correction existait. Sans option ni correction gardée : rien. Doit passer
    avant la lecture du rapport par finir(). Rend la liste des passages corrigés (vide : automatique)."""
    tv = tr['tv']
    demande = getattr(a, 'affectation', None) is not None or bool(getattr(a, 'passage', None))
    membres = voix_membres(voix)
    if len(membres) < 2:
        if demande:
            raise RuntimeError(VOIX_SEULE_SANS_CHOIX)
        return []
    rapport = json.loads((tv / 'rapport.json').read_text())
    noms = [m['id'] for m in membres]
    cles = {m['cle']: m['id'] for m in membres if m.get('cle')}
    aff, modifiee = affectation_demandee(a, tv, noms, cles)
    if aff is None:
        if modifiee or (tv / AFFECTATION).exists():
            ecrire_affectation(tv, None)
        if revenir_a_automatique(tv, rapport):
            (tv / 'rapport.json').write_text(json.dumps(rapport, ensure_ascii=False, indent=1))
            dire('affectation automatique rétablie (voix convertie, courbes et rapport du noyau)')
        return []
    rec = recette_versions(tv, rapport)
    if rec['voix_cibles'] != noms:
        raise RuntimeError(f"voix du doublage {rec['voix_cibles']} et de --voix {noms} différentes")
    valides = {m[0] for p in rec['pistes'] for m in p['morceaux']}
    inconnus = sorted({int(k) for k in [*aff.get('passages', {}), *aff.get('pistes', {})] if int(k) not in valides})
    if inconnus:
        raise RuntimeError(f"passage(s) {', '.join(map(str, inconnus))} sans voix à corriger (muets, ou inexistants) ; "
                           f"passages chantés : {min(valides)} à {max(valides)}")
    t0 = time.time()
    sauver_automatique(tv, rapport)
    total, code, (dom_v, dom_d), choix, gains = recomposer(tv, rec, aff, rapport)
    ecrire_flac_mono(total, tv / 'voix_convertie.flac')
    ecrire_affectation(tv, aff)
    corriges = sorted({int(k) for k in [*aff.get('passages', {}), *aff.get('pistes', {})]})
    mettre_a_jour_rapport(tv, rapport, rec, aff, code, dom_v, dom_d, choix, corriges)
    mettre_a_jour_courbes(tv, rec, code, dom_v, dom_d)
    (tv / 'rapport.json').write_text(json.dumps(rapport, ensure_ascii=False, indent=1))
    dire(f"affectation corrigée à la main : {len(corriges)} passage(s) ({', '.join(map(str, corriges[:12]))}"
         f"{', …' if len(corriges) > 12 else ''}), voix convertie refaite depuis les deux versions en {time.time() - t0:.1f} s")
    return corriges


def mettre_a_jour_rapport(tv, rapport, rec, aff, code, dom_v, dom_d, choix, corriges):
    """rapport.json suit l'affectation : passages entendus de chaque voix, secondes par voix, passages en duo, chaque
    morceau (voix des pistes, voix et décalage du passage, « corrige »), et affectation.manuelle."""
    import numpy as np
    N = charger_noyau()
    noms = rec['voix_cibles']
    nv = len(noms)
    aff_r = rapport.setdefault('affectation', {})
    aff_r['passages'] = N.passages_voix(code, noms, 0.01, 0.2)
    aff_r['secondes_par_voix'] = {**{v: round(float((code == j).sum()) * 0.01, 1) for j, v in enumerate(noms)},
                                  'ensemble': round(float((code == nv).sum()) * 0.01, 1)}
    en_duo = 0
    for m in rapport.get('morceaux') or []:
        i = m.get('i')
        piste_voix = {p: v for (p, k), v in choix.items() if k == i}
        if not piste_voix or m.get('voix_pistes_auto') is None:
            continue
        vp = {p: (noms[v[0]] if len(v) == 1 else [noms[j] for j in v]) for p, v in piste_voix.items()}
        m['voix_pistes'] = vp
        tous = {noms[j] for v in piste_voix.values() for j in v}
        en_duo += len(tous) >= 2
        modifie = i in corriges and vp != m['voix_pistes_auto']
        m['corrige'] = bool(i in corriges)
        if modifie:
            principale = next(iter(vp.values()))
            premier = principale if isinstance(principale, str) else principale[0]
            m['voix_cible'] = premier
            m['decalage'] = next((mo[6] if noms.index(premier) == mo[5] else rec['decalages'][noms.index(premier)]
                                  for p in rec['pistes'] for mo in p['morceaux'] if mo[0] == i), m.get('decalage'))
            m['base'] = 'corrigé à la main : ' + ', '.join(f"{p} → {v if isinstance(v, str) else ' + '.join(v)}"
                                                           for p, v in vp.items())
        else:
            m['voix_cible'], m['decalage'], m['base'] = m['voix_cible_auto'], m['decalage_auto'], m['base_auto']
    aff_r['morceaux_en_duo'] = int(en_duo)
    aff_r['voix_utilisees'] = [v for v in noms if aff_r['secondes_par_voix'].get(v) or aff_r['secondes_par_voix']['ensemble']]
    aff_r['manuelle'] = {'fichier': AFFECTATION, 'passages': aff.get('passages', {}), 'pistes': aff.get('pistes', {}),
                         'corriges': corriges, 'voix_convertie': 'voix_convertie.flac',
                         'automatique': 'voix_convertie_auto.flac'}


def mettre_a_jour_courbes(tv, rec, code, dom_v, dom_d):
    """courbes.json suit l'affectation : voix entendue à chaque trame, décalage de la piste dominante, et mélodie de la
    voix convertie (celle de la voix entendue, d'après la mélodie de chaque voix sur toute la chanson)."""
    import numpy as np
    f = tv / 'courbes.json'
    if not f.is_file():
        return
    c = json.loads(f.read_text())
    n20 = len(c['source_hz'])
    N = charger_noyau()
    c20 = [int(v) for v in N.a_longueur(code, 2 * n20, -1)[::2][:n20]]
    dv = np.asarray(N.a_longueur(dom_v, 2 * n20, -1)[::2][:n20], np.int64)
    dd = N.a_longueur(dom_d, 2 * n20, 0.0)[::2][:n20]
    dec = np.asarray(c['decalage_dt'], np.float64)
    ent = np.asarray(c20) >= 0
    dec = np.where(ent, dd, dec)
    hz = np.zeros(n20)
    for j, f0 in enumerate(rec['f0_voix_hz']):
        f0 = np.asarray(N.a_longueur(f0, n20, 0.0))[:n20]
        sel = ent & (dv == j)
        hz[sel] = f0[sel]
    c.update({'voix_par_trame': c20, 'convertie_hz': [round(float(v), 1) if v > 1 else 0 for v in hz],
              'decalage_dt': [int(v) if float(v).is_integer() else round(float(v), 1) for v in dec]})
    f.write_text(json.dumps(c, separators=(',', ':')))


class _SansImage(Exception):
    """Son seul : pas de vidéo auto-tune à faire (sert à sauter ce bloc)."""


def finir(tr, a, voix, temps_local=None):
    """Mixage, MP3, remise sur la vidéo (et extraits de comparaison des pas de diffusion) depuis travail/."""
    t, tv, dossier, base = tr['travail'], tr['tv'], tr['dossier'], tr['base']
    for f in (t / 'original.wav', t / 'voix_source.wav', t / 'source.json', tv / 'voix_convertie.flac', tv / 'rapport.json'):
        if not f.exists():
            raise RuntimeError(f'travail incomplet ({f} manque) : relancer sans --remix')
    appliquer_affectation(tr, a, voix)   # une voix par chanteur : l'affectation corrigée à la main, si elle y est
    rapport = json.loads((tv / 'rapport.json').read_text())
    mentionner_imitation_ia(voix, rapport)   # voix d'une vidéo : « imitation par IA » dans le rapport et les fichiers
    mode = rapport['mode']
    voix_db = a.voix_db if a.voix_db is not None else (4.0 if mode == 'chant' else 0.0)
    version = 1 if a.mix_v1 else 2
    titre = tr['nom']
    debut = debut0 = time.time()
    info = {}
    reglage = reglage_pour(a, rapport)
    if not reglage['intensite'] and reglage['gamme_donnee'] and not reglage['retirer']:
        dire('--autotune-gamme sans effet : auto-tune désactivé (--autotune N, ou doubler --config autotune N)')
    info_at = None
    with Etape('mix', titre, f'mixage v{version} ({mode})'
               + (f", auto-tune {reglage['intensite']}" if reglage['intensite'] else '')):
        reste = calculer_reste(t)   # toujours recalculé et vérifié (jamais l'instrumental.wav d'une version précédente)
        # chanson transposée : la musique seule de musique_dt demi-tons (décision du noyau, rapport.json), si le mode est
        # le chant ; l'original et la voix d'origine ne le sont jamais
        dt_musique = int((rapport.get('transposition') or {}).get('musique_dt') or 0) if mode == 'chant' else 0
        avis = avis_remix_transposition(a, rapport)
        if avis:
            dire(avis)
        musique, info_transposition = musique_transposee(t, dt_musique)
        if dt_musique and info_transposition['applique']:
            dire(f"musique transposée de {dt_musique:+d} demi-tons (Rubber Band R3, "
                 + ('cache de travail/' if info_transposition.get('cache') else f"{info_transposition.get('secondes')} s")
                 + f") : {info_transposition['fichier']}")
        gains, cible = mixer(t, tv, mode, voix_db, a.reverb_db, tv / 'voix_convertie.flac', tv / 'mix.wav', version=version, info=info,
                             musique=musique)
        mp3 = dossier / f'{base}.mp3'
        ff('-i', tv / 'mix.wav', '-c:a', 'libmp3lame', '-b:a', '320k', *meta_ia(), mp3)
        nu = info.get('nuances', {})
        if version < 2:
            detail = ' (ancien mixage : ni nuances ni dé-esseur)'
        elif nu.get('appliquee'):
            detail = (f" ; nuances de la voix d'origine {nu['correction_p5_p95_db'][0]:+.1f} à "
                      f"{nu['correction_p5_p95_db'][1]:+.1f} dB (p5-p95), « s » adoucis")
        else:
            detail = ' ; « s » adoucis, nuances non suivies (trop peu de voix commune)'
        dire(f"mixage {mode} v{version} : voix source {cible:.1f} dB, voix {voix_db:+g} dB"
             + (f', reverb {a.reverb_db:+g} dB sous la voix' if mode == 'chant' else ', sans reverb, fond sonore gardé') + detail)
        comp = rapport.get('comparaison_pas')
        extraits = []
        if comp and (tv / comp['fichier']).exists():
            mixer(t, tv, mode, voix_db, a.reverb_db, tv / comp['fichier'], tv / 'mix_comparaison.wav', gains, version=version,
                  musique=musique)
            suffixe = '' if voix['id'] == VOIX_DEFAUT else f" (voix {voix['affichage']})"
            for pas, mix in zip(comp['pas'], (tv / 'mix.wav', tv / 'mix_comparaison.wav')):
                sortie = dossier / f'comparaison_{pas}pas{suffixe}.mp3'
                ff('-ss', f"{comp['debut_s']:.3f}", '-t', f"{comp['fin_s'] - comp['debut_s']:.3f}", '-i', mix,
                   '-af', 'afade=t=in:d=0.3', '-c:a', 'libmp3lame', '-b:a', '320k', *meta_ia(), sortie)
                extraits.append(sortie)
        # version auto-tune, en plus (la version normale ci-dessus ne dépend jamais de l'auto-tune)
        if reglage['intensite']:
            info_at = faire_autotune(t, tv, dossier, base, mode, gains, reglage, musique)
        elif reglage['retirer']:
            info_at = retirer_autotune(tv, dossier, base)
    mix_s = time.time() - debut
    debut = time.time()
    paroles_on = getattr(a, 'paroles', True)
    pistes_st, fichiers_paroles, info_paroles, chantee = [], [], {'demande': paroles_on}, None
    plan = plan_video(t)
    audio = plan['audio_seul']   # un son seul : le mp3 est la sortie, pas d'image ni de remise sur la vidéo
    with Etape('video', titre, ('son seul : pas d\'image, mp3 et paroles' if audio else
                                'son remis sur la vidéo (image copiée)' + (', paroles en sous-titres' if paroles_on else ''))), \
            PistesEncodees(t) as encodees:
        if paroles_on:
            try:   # paroles.json, .srt : temps de la vidéo doublée ; pistes de la vidéo : temps de la coupe
                pistes_st, fichiers_paroles, i_p = preparer_paroles(tv, dossier, base, plan['debut_son'],
                                                                    duree_s(tv / 'mix.wav') + plan['debut_son'],
                                                                    decalage_ffmpeg=plan['decalage_son'])
                chantee = i_p.pop('langue_chantee', None)
                info_paroles.update(i_p)
            except Exception as e:  # noqa: BLE001 — des paroles abîmées n'empêchent jamais la vidéo
                info_paroles['raison'] = f'paroles inutilisables : {e}'
        # pistes audio : le doublage (piste 0, seule par défaut), puis original, beat seul, voix convertie seule, voix
        # d'origine seule (sauf --pistes-audio doublage, ou la clé pistes_audio de la configuration) ; toutes étiquetées
        # de la langue des paroles, sinon de celle de la source
        toutes = getattr(a, 'pistes_audio', None) != 'doublage'
        langue_a = langue_pistes_audio(chantee, info_paroles, plan['src'])
        info_pistes = {'reglage': 'toutes' if toutes else 'doublage', 'langue': langue_a}
        if langue_a['provenance'] == 'paroles' and langue_a['etiquette'] != langue_a['source']:
            dire(f"pistes audio en {langue_a['nom']} ({langue_a['etiquette']}), la langue des paroles"
                 f" (son d'origine : {langue_a['source'] or 'sans langue'})")
        try:
            sortie_at = lrc_at = None
            if audio:
                sortie, pistes_st, pistes_a = None, [], []
                info_pistes['video'] = None
                info_paroles['pistes_video'] = []
            else:
                pistes_a = pistes_en_plus(t, tv, voix, gains, musique=musique) if toutes else []
                demandees = pistes_st
                sortie, pistes_st, pistes_a = video_avec_repli(t, tv / 'mix.wav', dossier, base, pistes_st, pistes_a,
                                                               plan, titres_pistes(voix)['doublage'],
                                                               langue_a['etiquette'], encodees)
                if demandees and not pistes_st:
                    info_paroles['raison'] = 'pistes de sous-titres refusées par ffmpeg (fichiers .srt et .lrc gardés)'
                info_pistes['video'] = [titres_pistes(voix)['doublage'], *(p['titre'] for p in pistes_a)]
                info_paroles['pistes_video'] = [st['titre'] for st in pistes_st]
            if info_at and info_at.get('applique'):
                b_at = base_autotune(base)
                try:   # mêmes pistes de paroles et sous-titres d'origine que la version normale, pistes audio auto-tune
                    if audio:
                        raise _SansImage
                    pistes_at = pistes_en_plus(t, tv, voix, gains, autotune=True, musique=musique) if toutes else []
                    sortie_at, _, pistes_at = video_avec_repli(t, tv / 'mix_autotune.wav', dossier, b_at, pistes_st,
                                                               pistes_at, plan, titres_pistes(voix, True)['doublage'],
                                                               langue_a['etiquette'], encodees)
                    info_at['fichiers']['video'] = sortie_at.name
                    info_pistes['video_autotune'] = [titres_pistes(voix, True)['doublage'],
                                                     *(p['titre'] for p in pistes_at)]
                except _SansImage:
                    info_at['fichiers']['video'] = None
                except Exception as e:  # noqa: BLE001 — le mp3 auto-tune reste
                    dire(f'ATTENTION : vidéo auto-tune impossible ({str(e).strip().splitlines()[-1][:200]}) : mp3 seul')
                    info_at['fichiers']['video'] = None
                    info_at['erreur_video'] = str(e).strip()[:500]
                lrc = next((f for f in fichiers_paroles if f.suffix == '.lrc'), None)
                if lrc is not None:
                    lrc_at = dossier / f'{b_at}.lrc'
                    shutil.copyfile(lrc, lrc_at)
                info_at['fichiers']['lrc'] = lrc_at.name if lrc_at else None
        finally:   # voix convertie seule, pistes de paroles au temps de la coupe : le temps de les mettre dans la vidéo
            for f in (tv / '.voix_seule.wav', tv / '.voix_seule_autotune.wav', *tv.glob(PISTES_PAROLES_TEMP)):
                f.unlink(missing_ok=True)
    video_s = time.time() - debut
    rapport['mix'] = {**info, 'transposition': info_transposition, 'musique_seule': reste, 'limite_dbtp': round(20 * math.log10(LIMITE), 2), 'voix_db': voix_db, 'reverb_db': a.reverb_db if mode == 'chant' else None,
                      'gains_db': {k: round(v, 2) for k, v in gains.items()}, 'voix_source_db': cible}
    rapport['paroles_sorties'] = info_paroles
    rapport['pistes_audio'] = info_pistes
    if info_at is not None:
        rapport['autotune'] = info_at
    if temps_local is not None:
        temps_local.update({'mix_local_s': round(mix_s, 1), 'remise_video_s': round(video_s, 1)})
        rapport['temps_local'] = temps_local
    (tv / 'rapport.json').write_text(json.dumps(rapport, ensure_ascii=False, indent=1))
    lrc = next((f for f in fichiers_paroles if f.suffix == '.lrc'), None)
    ev_at = None
    if info_at and info_at.get('applique'):
        g_at = info_at.get('gamme') or {}
        ev_at = {'mp4': str(sortie_at) if sortie_at else None, 'mp3': str(dossier / info_at['fichiers']['mp3']),
                 'lrc': str(lrc_at) if lrc_at else None, 'mix': str(tv / 'mix_autotune.wav'),
                 'seche': str(tv / 'seche_voix_autotune.wav'),
                 'reverb': str(tv / info_at['fichiers']['reverb']) if info_at['fichiers'].get('reverb') else None,
                 'intensite': info_at['intensite'], 'tonalite': g_at.get('tonalite'), 'gamme': g_at.get('type')}
    EV('sortie', titre, mp4=str(sortie) if sortie else None, mp3=str(mp3), rapport=str(tv / 'rapport.json'),
       comparaisons=[str(e) for e in extraits] or None,
       courbes=str(tv / 'courbes.json') if (tv / 'courbes.json').exists() else None,
       paroles=str(tv / 'paroles.json') if paroles_on and (tv / 'paroles.json').exists() else None,
       srt=[str(f) for f in fichiers_paroles if f.suffix == '.srt'] or None, lrc=str(lrc) if lrc else None,
       autotune=ev_at, voix=[v['id'] for v in voix_membres(voix)])
    m = rapport.get('mesures_musique', {})
    principale = rapport.get('variantes', {}).get('voix_convertie.flac', {})
    dire(f"mode {mode} ({'imposé' if rapport.get('mode_force') else 'détecté'} : musique sous la voix "
         f"{m.get('reste_sous_voix_db')} dB, tonalité {m.get('tonalite_reste')}, notes tenues {m.get('tenue')}) ; "
         f"modèle {rapport.get('modele')}, {principale.get('pas_diffusion')} pas")
    for ligne in lignes_voix_cibles(rapport):
        dire(ligne)
    ligne_t = ligne_transposition(rapport)
    if ligne_t:
        dire(ligne_t)
    net = rapport.get('nettoyage')
    if net is not None:   # rapports d'avant le 04/11/2026 : ni moteur ni nettoyage
        nom_moteur = {'yingmusic': 'YingMusic-SVC', 'seedvc': 'Seed-VC', 'elevenlabs': 'ElevenLabs'}.get(rapport.get('moteur'), rapport.get('moteur'))
        if net.get('applique'):
            niv = net.get('niveaux_db') or {}
            voix_txt = (f"voix nettoyée (voix principale {niv.get('lead_sec')} dB, chœurs {niv.get('choeurs_sec')} dB, "
                        f"reverb retirée {niv.get('reverb_jetee')} dB)")
        else:
            voix_txt = f"voix complète ({net.get('raison')})"
        dire(f'moteur {nom_moteur} ; {voix_txt}')
        for ligne in lignes_affinage(rapport):
            dire(ligne)
        if principale.get('repli'):
            dire(f"ATTENTION : YingMusic-SVC indisponible, repli sur Seed-VC 44 kHz ({principale['repli']})")
    sec = rapport.get('secours') or {}
    if sec.get('decision') == 'secours' and sec.get('zones'):
        dire(f"passages perdus au nettoyage repris de la voix complète : {len(sec['zones'])}, {sec.get('secondes', 0):.1f} s ("
             + ', '.join(f"{fmt_t(z['debut_s'])}–{fmt_t(z['fin_s'])}, écart {z['ecart_db']:.0f} dB" for z in sec['zones'][:6])
             + (', …' if len(sec['zones']) > 6 else '') + ')')
    if paroles_on:
        if fichiers_paroles:
            dire(f"paroles ({info_paroles.get('nom_langue')}, {info_paroles.get('lignes')} lignes"
                 f"{', traduction française' if info_paroles.get('traduction') else ''}) : "
                 + ', '.join(f.name for f in fichiers_paroles))
        else:
            kp = rapport.get('paroles') or {}
            dire(f"paroles : aucune ({kp.get('erreur') or info_paroles.get('raison') or 'rien de reconnu'})")
    if info_at and info_at.get('applique'):
        g_at, mes = info_at['gamme'], info_at.get('mesures') or {}
        det = g_at.get('detection') or {}
        if g_at['type'] == 'tonalite':
            gamme_txt = g_at['tonalite'] + (f" (détectée, corrélation {det.get('correlation')})"
                                            if lire_gamme(g_at['demandee'])['type'] == 'auto' else ' (imposée)')
            if g_at.get('notes_ajoutees'):
                gamme_txt += f", plus {', '.join(g_at['notes_ajoutees'])}"
        else:
            gamme_txt = 'chromatique'
        av, ap = mes.get('avant') or {}, mes.get('apres') or {}
        dire(f"auto-tune {info_at['intensite']} ({info_at['source']}) : gamme {gamme_txt}, accord {g_at['accord_hz']:g} Hz, "
             f"{len(info_at['passes'])} passe(s) ; écart médian aux notes {av.get('ecart_median_cents')} → "
             f"{ap.get('ecart_median_cents')} cents (90e centile {av.get('ecart_p90_cents')} → {ap.get('ecart_p90_cents')})")
    print('  hauteur par passage (dt = demi-tons) :', flush=True)
    for l in rapport.get('frise', []):
        print('   ', l, flush=True)
    if extraits:
        dire(f"comparaison {comp['pas'][0]} / {comp['pas'][1]} pas sur {fmt_t(comp['debut_s'])}–{fmt_t(comp['fin_s'])} : "
             + ', '.join(e.name for e in extraits))
    dire(f'fini : {sortie or mp3}' + (f'\n         {mp3}' if sortie else '') + ''.join(f'\n         {f}' for f in (sortie_at, ev_at and ev_at['mp3']) if f))
    EV('etape', titre, etape='fini', etat='fin', message=str(sortie or mp3), duree_s=round(time.time() - tr.get('debut_epoch', debut0), 1))
    return sortie or mp3


ETAT = Path.home() / '.local' / 'state' / 'voix-la'   # verrou Kaggle commun et session en cours (pour --reprendre)
SESSION = ETAT / 'session-en-cours.json'
DEFINITIF = re.compile(r'sans résultat|ACCÈS REFUSÉ|FICHIER ABSENT|noyau refusé')   # échecs que --reprendre ne rattrape pas


class Verrou:
    """Une seule session doubler à la fois sur le jeu de données et le noyau du compte : verrou commun (ETAT), plus
    l'ancien verrou du dossier de sorties (les doubler lancés avant le 04/11/2026 ne prennent que celui-là). Toujours
    dans le même ordre, donc sans interblocage. Événement « attente » si un autre doublage tient la place."""

    def __init__(self, kdir, videos=()):
        self.chemins, self.videos, self.fichiers = [ETAT / 'verrou-kaggle', kdir / 'verrou'], videos, []

    def __enter__(self):
        etape = None
        try:
            for c in self.chemins:
                c.parent.mkdir(parents=True, exist_ok=True)
                f = open(c, 'w')
                self.fichiers.append(f)
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    if etape is None:
                        dire('Kaggle : un autre doublage utilise la session, attente de son tour')
                        etape = Etape('attente', self.videos, 'un autre doublage utilise Kaggle : attente de son tour').__enter__()
                    fcntl.flock(f, fcntl.LOCK_EX)
        except BaseException as e:
            if etape:
                etape.finir(e)
            self.__exit__(None, None, None)
            raise
        if etape:
            etape.finir()
        return self

    def __exit__(self, *exc):
        for f in reversed(self.fichiers):
            f.close()
        self.fichiers = []
        return False


# --- Journal durable des sessions GPU --------------------------------------------------------------------------------
# sessions-gpu.jsonl, à côté de session-en-cours.json (ETAT), en ajout seul : une ligne « debut » dès qu'une session GPU
# part (Kaggle : noyau accepté ; Modal, Runpod : lancement), une ligne « fin » quand elle s'arrête. Les rapports, les
# journaux de travaux et les fichiers de session disparaissent avec le ménage ; ce journal reste, et l'interface le lit
# pour le quota hebdomadaire (voixla/quota.py). Aucun chemin ni nom de vidéo. Une écriture qui échoue est ignorée :
# elle ne fait jamais échouer un doublage.
JOURNAL_GPU = 'sessions-gpu.jsonl'


def journal_gpu(**champs):
    """Ajoute une ligne JSON au journal des sessions GPU ; jamais d'exception."""
    try:
        ETAT.mkdir(parents=True, exist_ok=True)
        ligne = json.dumps({'v': 1, **{k: v for k, v in champs.items() if v is not None}}, ensure_ascii=False,
                           separators=(',', ':'), default=str)
        with open(ETAT / JOURNAL_GPU, 'a', encoding='utf-8') as f:
            f.write(ligne + '\n')
    except Exception:  # noqa: BLE001  (disque plein, droits, état illisible… : le doublage continue)
        pass


def id_session_gpu(fournisseur, debut):
    """Identité d'une session GPU : le fournisseur et son heure de départ (refaite à l'identique par --reprendre)."""
    return f'{fournisseur}:{int(debut)}'


def journal_gpu_debut(fournisseur, nom, debut, commande, cartes=None, machine=None, version=None, estimation_s=None):
    """Début d'une session GPU. nom : le noyau Kaggle (sans le compte) ou le moyen de calcul ; machine : la machine
    Kaggle ou la carte demandée ; commande : doubler, comparer, affiner, outils…"""
    try:
        journal_gpu(evt='debut', id=id_session_gpu(fournisseur, debut), fournisseur=fournisseur,
                    nom=str(nom).split('/')[-1] if nom else None, debut=round(float(debut), 1), commande=commande,
                    cartes=cartes, machine=machine, version=version,
                    estimation_s=round(estimation_s) if estimation_s else None)
    except Exception:  # noqa: BLE001
        pass


def journal_gpu_fin(fournisseur, debut, statut, fin=None, nom=None):
    """Fin d'une session GPU : reussie, echouee, annulee ou abandonnee."""
    try:
        fin = time.time() if fin is None else fin
        journal_gpu(evt='fin', id=id_session_gpu(fournisseur, debut), fournisseur=fournisseur, nom=nom,
                    fin=round(float(fin), 1), duree_s=round(max(0.0, fin - debut), 1), statut=statut)
    except Exception:  # noqa: BLE001
        pass


def statut_gpu(erreur):
    """Statut d'une session que l'exception erreur a arrêtée : annulee (Ctrl-C, signal), abandonnee (Kaggle
    indisponible : le noyau peut finir seul), sinon echouee."""
    if isinstance(erreur, (KeyboardInterrupt, SystemExit)):
        return 'annulee'
    return 'abandonnee' if isinstance(erreur, KaggleIndisponible) else 'echouee'


CHAMPS_SESSION = ('id', 'nom', 'video', 'dossier', 'travail', 'tv', 'base', 'entree', 'gain_entree', 'taille_envoi', 'bits_envoi',
                  'duree_audio_s', 'extraction_s', 'debut_epoch', 'debut_demande', 'duree_demande')


def ecrire_session(contenu):
    ETAT.mkdir(parents=True, exist_ok=True)
    tmp = SESSION.with_name(SESSION.name + '.tmp')
    tmp.write_text(json.dumps(contenu, ensure_ascii=False, indent=1, default=str))
    os.replace(tmp, SESSION)


def clore_session(etat):
    """La session en cours devient la dernière session (gardée pour mémoire) ; plus rien à reprendre."""
    if SESSION.exists():
        try:
            contenu = json.loads(SESSION.read_text())
            contenu.update({'etat': etat, 'close_le': datetime.datetime.now().astimezone().isoformat(timespec='seconds')})
            (ETAT / 'session-precedente.json').write_text(json.dumps(contenu, ensure_ascii=False, indent=1, default=str))
        except (OSError, ValueError):
            pass
        SESSION.unlink(missing_ok=True)


def preparer_travaux(videos, a, voix):
    """Extraction du son de chaque vidéo (« vidéo » ou « vidéo@DEBUT+DUREE ») ; rend (travaux, échecs)."""
    travaux, echecs = [], []
    for i, v in enumerate(videos):
        titre = Path(str(v)).stem
        try:
            chemin, debut_v, duree_v = lire_video(v, a)
            tr = emplacements(chemin, debut_v, duree_v, a, voix)
            titre = tr['nom']
            tr.update({'debut_epoch': time.time(), 'debut_demande': debut_v, 'duree_demande': duree_v})
            dire(f"=== {tr['video'].name} → {tr['dossier']}")
            with Etape('extraction', titre, f"son de {tr['video'].name}"):
                debut = time.time()
                info = sonder(tr['video'])
                tr['travail'].mkdir(parents=True, exist_ok=True)
                tr['tv'].mkdir(parents=True, exist_ok=True)
                src = preparer_source(tr['video'], info, debut_v, duree_v, tr['travail'])
                if 'debut' in src:
                    dire(f"extrait : {src['debut']:.3f} s (image clé avant {src['debut_demande']:g} s), {src['duree']:.3f} s")
                tr['duree_audio_s'] = duree_s(tr['travail'] / 'original.wav')
                tr['extraction_s'] = round(time.time() - debut, 1)
            ident = hashlib.sha1(f"{tr['video']}|{src.get('debut')}|{src.get('duree')}|{time.time()}|{i}".encode()).hexdigest()[:10]
            tr.update({'id': f'v{i + 1}', 'entree': f'entree-{ident}.flac'})
            travaux.append(tr)
        except Exception as e:  # noqa: BLE001
            dire(f'ÉCHEC {v} : {e}')
            EV('erreur', titre, message=str(e))
            echecs.append(str(v))
    return travaux, echecs


def ranger_retour(travaux, retour, kdir, voix=None):
    """Sorties du noyau rangées dans travail/ et travail/<voix>/ (voix_convertie.flac, rapport.json, courbes.json…) ;
    la voix isolée revenue en FLAC (noyau récent) est décodée au niveau d'origine en voix_source.wav. Voix à comparer
    (voix['comparees']) : le noyau rend un sous-dossier par voix, rangé dans travail/<voix>/."""
    comparees = (voix or {}).get('comparees')
    for f in retour.glob('*.log'):
        shutil.copyfile(f, kdir / f.name)
    for tr in travaux:
        src = retour / tr['id']
        if not src.is_dir():
            continue
        # (dossier du noyau, travail/<voix>/ qui le reçoit) : un seul couple, ou un par voix comparée
        couples = ([(src / v['id'], sortie_de_voix(tr, v)['tv']) for v in comparees] if comparees else [(src, tr['tv'])])
        for _, tv in couples:
            tv.mkdir(parents=True, exist_ok=True)
            # un nouveau doublage remplace l'ancien : plus d'affectation corrigée, de copie de l'automatique ni de versions
            for ancien in (AFFECTATION, 'voix_convertie_auto.flac', 'courbes_auto.json'):
                (tv / ancien).unlink(missing_ok=True)
            shutil.rmtree(tv / DOSSIER_VERSIONS, ignore_errors=True)
        try:
            flac = src / 'voix_source.flac'
            if flac.exists():
                d0 = time.time()
                decoder_flac(flac, tr['travail'] / 'voix_source.wav')
                flac.unlink()
                Path(str(flac) + '.json').unlink(missing_ok=True)
                tr['decodage_retour_s'] = round(time.time() - d0, 1)
            elif (src / 'voix_source.wav').exists():
                shutil.move(str(src / 'voix_source.wav'), tr['travail'] / 'voix_source.wav', copy_function=shutil.copyfile)
        except Exception as e:  # noqa: BLE001 — finir() signalera la voix isolée manquante
            dire(f"ÉCHEC du décodage de la voix isolée ({tr['video'].name}) : {e}")
        for de, tv in couples:
            if not de.is_dir():
                continue
            for f in de.iterdir():
                shutil.move(str(f), tv / f.name, copy_function=shutil.copyfile)
            for f in kdir.glob('*.log'):
                shutil.copyfile(f, tv / f.name)
    shutil.rmtree(retour, ignore_errors=True)


def finir_travaux(travaux, a, voix, session, temps, envoi_s, estimation):
    """Après la session Kaggle : mixage et remise sur la vidéo de chaque vidéo (rapport.json complété). Voix à comparer :
    une sortie complète par voix, l'une après l'autre (la musique seule, calculée une fois, est vérifiée à chaque fois)."""
    echecs = []
    st = session.get('temps', {})
    attente = round(session['debut_epoch'] - temps['pousse_epoch'], 1) if session.get('debut_epoch') else None
    g = session.get('gpus') or {}
    if g:
        dire(f"GPU {NOMS_CALCUL[temps.get('calcul', 'kaggle')]} : {g.get('visibles')} carte(s) ({', '.join(g.get('noms') or []) or '?'}), {g.get('utilisees')} "
             'utilisée(s)' + (f" ; {g['repli']}" if g.get('repli') else ''))
    dire(f"GPU {NOMS_CALCUL[temps.get('calcul', 'kaggle')]} : {temps['noyau_depuis_envoi_s'] / 60:.1f} min depuis l'envoi (démarrage {attente} s, installation "
         f"{st.get('installation_s', 0):.0f} s, séparation {st.get('separation_totale_s', 0):.0f} s, modèles "
         f"{st.get('chargement_modeles_s', 0):.0f} s, noyau {st.get('total_s', 0) / 60:.1f} min ; estimé "
         f"{(estimation or 0) / 60:.1f} min) ; rapatriement {temps['rapatriement_s']:.0f} s")
    comparees = voix.get('comparees')
    for tr0 in travaux:
        if comparees:
            echecs_voix = []
            for v in comparees:
                dire(f"=== {tr0['video'].name}, voix {v['id']} ({comparees.index(v) + 1}/{len(comparees)})")
                echecs_voix += finir_une(sortie_de_voix(tr0, v), a, v, session, temps, envoi_s, estimation, st, attente,
                                         len(travaux), len(comparees))
            ecrire_comparaison(tr0, comparees)
            if echecs_voix:
                echecs.append(str(tr0['video']))
            continue
        echecs += finir_une(tr0, a, voix, session, temps, envoi_s, estimation, st, attente, len(travaux))
    return echecs


def finir_une(tr, a, voix, session, temps, envoi_s, estimation, st, attente, n_videos, n_voix=0):
    """finir() d'une sortie après la session Kaggle, avec les temps de la session dans son rapport ; rend [] ou
    [la vidéo] en échec."""
    echecs = []
    try:
        rapport = json.loads((tr['tv'] / 'rapport.json').read_text())
        if rapport.get('erreur'):
            raise RuntimeError('Kaggle : ' + rapport['erreur'])
        # la musique seule (original - voix isolée) est calculée et vérifiée par finir(), comme pour --remix
        temps_local = {'extraction_s': tr.get('extraction_s'), 'envoi_jeu_s': envoi_s,
                       'envoi_flac_mo': round(tr['taille_envoi'] / 1e6, 1) if tr.get('taille_envoi') else None,
                       'envoi_flac_bits': tr.get('bits_envoi'),
                       'gain_entree_db': round(20 * math.log10(tr['gain_entree']), 3) if tr.get('gain_entree') else None,
                       'attente_demarrage_noyau_s': attente, 'version_noyau': temps.get('version_noyau'),
                       'noyau_depuis_envoi_s': temps['noyau_depuis_envoi_s'], 'estimation_noyau_s': estimation,
                       'rapatriement_s': temps['rapatriement_s'], 'decodage_retour_s': tr.get('decodage_retour_s'),
                       'session_kaggle': st, 'videos_dans_la_session': n_videos,
                       'gpus': (session.get('gpus') or {}).get('utilisees', 1)}
        if temps.get('calcul') and temps['calcul'] != 'kaggle':   # Modal ou Runpod : l'estimation Kaggle ne s'en sert pas
            temps_local.update({'calcul': temps['calcul'], 'gpu_calcul': temps.get('gpu_calcul'),
                                'cout_estime_usd': temps.get('cout_estime_usd')})
        if n_voix > 1:
            temps_local['voix_comparees'] = n_voix   # la session a converti ces voix : l'estimation ne s'en sert pas
        if temps.get('reprise'):
            temps_local['reprise'] = temps['reprise']
        if not n_voix:
            dire(f"=== {tr['video'].name}")
        if getattr(a, 'elevenlabs', False):
            convertir_elevenlabs(tr, a, voix)
        finir(tr, a, voix, temps_local)
    except Exception as e:  # noqa: BLE001
        dire(f"ÉCHEC {tr['video']} : {e}")
        EV('erreur', tr['nom'], message=str(e))
        echecs.append(str(tr['video']))
    return echecs


def fichier_ancres():
    """Le premier fichier d'ancres de genre présent parmi ANCRES (~/.config/voix-la, puis le dépôt), ou None."""
    return next((f for f in ANCRES if f.is_file()), None)


def lire_ancres():
    """Ancres de genre {'homme': […], 'femme': […]} du premier fichier de ANCRES, telles quelles ; None si aucun
    n'existe ou s'il est illisible : en chant, l'octave se décide alors sans empreinte (hauteur, notes graves, sinon
    frontière d'octave de la hauteur seule) et sans recherche de duo."""
    sans = "en chant, l'octave sera décidée sans empreinte (hauteur, notes graves), sans recherche de duo"
    fichier = fichier_ancres()
    if fichier is None:
        dire(f"ancres de genre absentes ({' ou '.join(map(abrege, ANCRES))}, facultatif) : {sans}")
        return None
    try:
        ancres = json.loads(fichier.read_text())
        h, f = ancres['homme'], ancres['femme']
        if not (isinstance(h, list) and isinstance(f, list) and len(h) == len(f) == 192
                and all(isinstance(v, (int, float)) for v in h + f)):
            raise ValueError('« homme » et « femme » : 192 nombres chacun attendus')
    except (OSError, ValueError, KeyError, TypeError) as e:
        dire(f'ATTENTION : ancres de genre illisibles ({fichier} : {e}) : {sans}')
        return None
    return {'homme': h, 'femme': f}


def reglages_noyau(a, voix, ancres, travaux, kaggle=True):
    """Réglages du noyau (doubler_kaggle.py, REGLAGES) pour ces vidéos et cette voix. Une voix : ceux d'avant, tels quels.
    Plusieurs voix (voix combinée de charger_voix_spec) : « voix » est la première (analyse, parole), et voix_cibles les
    donne toutes, avec leur clé (homme, femme, chanteur1, chanteur2) et le mode (genre, ordre).
    gain_entree : gain appliqué avant le FLAC (crête à -1 dBFS), retiré par le noyau à la lecture ; retour_flac : la voix
    isolée revient en FLAC 24 bits (voix_source.flac et son gain dans voix_source.flac.json) ; moteur_chant, nettoyage :
    chaîne du chant (YingMusic-SVC sur la voix nettoyée par défaut) ; ancres : None sans fichier d'ancres (ANCRES ; le
    noyau décide alors l'octave sans empreinte) ; paroles : transcription (Whisper large-v3) et traduction française dans
    le noyau (paroles.json) ; gpus : cartes GPU à utiliser (auto, 1 ou 2 ; le noyau en prend au plus ce qu'il trouve)."""
    v0 = voix_membres(voix)[0]
    reglages = {**NOYAU_REGLAGES, 'pas': a.pas, 'ancres': ancres, 'paroles': bool(a.paroles),
                'moteur_chant': a.moteur, 'nettoyage': not a.sans_nettoyage,
                'gpus': 'auto' if getattr(a, 'gpu', None) in (None, 'auto') else int(a.gpu),
                'voix': {'nom': v0['id'], 'fichier': f"voix-{v0['id']}.wav", 'f0_parole_hz': v0['f0'],
                         'facteur_chant': FACTEUR_CHANT, 'zone': v0.get('zone')},
                'travaux': [{'id': tr['id'], 'entree': tr['entree'], 'mode': a.mode,
                             'octave': a.octave if a.octave == 'auto' else int(a.octave),
                             'transposer': transposition_demandee(a),
                             'comparer_modeles': bool(a.comparer_modeles), 'comparer_pas': a.comparer_pas,
                             'gain_entree': tr['gain_entree'], 'gain_entree_db': round(20 * math.log10(tr['gain_entree']), 3),
                             'retour_flac': True} for tr in travaux]}
    if voix.get('membres'):
        reglages['versions_duo'] = getattr(a, 'versions_duo', None) or VERSIONS_DUO_DEFAUT   # absent pour une seule voix
        reglages['voix_cibles'] = {'mode': voix['mode'], 'voix': [
            {'cle': m['cle'], 'nom': m['id'], 'fichier': f"voix-{m['id']}.wav", 'f0_parole_hz': m['f0'],
             'facteur_chant': FACTEUR_CHANT, 'affichage': m['affichage'], 'zone': m.get('zone')} for m in voix['membres']]}
    if voix.get('comparees'):   # le même extrait dans chaque voix (la première est « voix » : analyse)
        reglages['comparer'] = {'voix': [
            {'nom': m['id'], 'fichier': f"voix-{m['id']}.wav", 'f0_parole_hz': m['f0'], 'facteur_chant': FACTEUR_CHANT,
             'affichage': m['affichage'], 'zone': m.get('zone')} for m in voix['comparees']]}
    # voix affinée (choisir_affinage) : le point de contrôle de la voix est dans le jeu de données (Kaggle seulement)
    if any(m.get('affinage') for m in voix_membres(voix)) and not voix.get('comparees'):
        reglages['affinee'] = getattr(a, 'affinee', None) or AFFINEE_DEFAUT
        if kaggle:
            if reglage_affinage(v0):
                reglages['voix']['affinage'] = reglage_affinage(v0)
            for e, m in zip(reglages.get('voix_cibles', {}).get('voix', []), voix.get('membres') or []):
                if reglage_affinage(m):
                    e['affinage'] = reglage_affinage(m)
    if a.modele_parole:
        reglages['modele_parole'] = a.modele_parole
    return reglages


def fiche_outils(sortie):
    """outils.json des outils préparés sur Kaggle (doubler --preparer-outils), ou None. Ces outils sont ceux du compte
    Kaggle (noyau OUTILS), pas d'un dossier de sortie : la fiche est cherchée dans <sortie>/.kaggle/, puis dans ETAT
    (copie qu'y laisse --preparer-outils, retenue pour le même noyau OUTILS seulement), puis dans le dossier des sorties
    par défaut (<données>/sorties/.kaggle/, où --preparer-outils l'écrivait seul). Un doublage vers un dossier neuf
    (--sortie) monte ainsi les outils déjà préparés."""
    commune = ETAT / 'outils.json'
    for f in (Path(sortie).expanduser().resolve() / '.kaggle' / 'outils.json', commune,
              Path(SORTIES).expanduser().resolve() / '.kaggle' / 'outils.json'):
        if not f.is_file():
            continue
        if f == commune:
            try:
                if json.loads(f.read_text()).get('noyau') != OUTILS:
                    continue   # outils d'un autre compte ou d'un autre noyau (clés kaggle.* changées depuis)
            except (OSError, ValueError, AttributeError):
                continue
        return f
    return None


class _Abandon(Exception):
    """Une session ailleurs que sur Kaggle qui ne peut pas aller plus loin : le message dit pourquoi."""


def plan_calcul(a):
    """Les moyens à essayer, dans l'ordre : [choix] ; avec auto, Kaggle puis Modal (Modal seul si Kaggle n'est pas prêt :
    pas de jeton ou d'outil). Runpod, payant, n'est jamais dans un plan automatique."""
    choix = getattr(a, 'calcul', None) or CALCUL_DEFAUT
    if choix != 'auto':
        return [choix]
    ok, raison = moyen_pret('kaggle')
    if not ok:
        dire(f'calcul auto : Kaggle n\'est pas disponible ({raison}) : Modal')
        return ['modal']
    return ['kaggle', 'modal']


def basculer(motif, suivant):
    """Kaggle n'est pas disponible (calcul auto) : on le dit, et si un noyau y est resté en file, on donne le lien de son
    notebook à annuler sur le site (l'outil kaggle ne sait pas l'annuler ; jamais « kaggle kernels delete »)."""
    dire(f'calcul auto : Kaggle n\'est pas disponible ({motif}) : bascule sur {NOMS_CALCUL[suivant]}')
    if SESSION.exists():
        lien = charger_calcul().lien_noyau_kaggle(NOYAU)
        dire('La version Kaggle reste en file : elle peut encore démarrer et consommer du quota. L\'annuler sur le site, '
             f'dans la page du notebook : {lien} (l\'outil kaggle ne sait pas l\'annuler)')
        clore_session('basculée')


def session_ailleurs(nom, travaux, a, voix, kdir, titres, ancres, abandon, echecs):
    """La session sur Modal ou sur Runpod : le même noyau (kaggle/doubler_kaggle.py, chemins déplacés par
    DOUBLER_ENTREES et DOUBLER_SORTIE), le son et les références dans le conteneur ou le pod, les sorties rapatriées
    dans le même dossier retour que celui de Kaggle. Rend (session, temps, envoi_s, estimation) ; _Abandon sinon.
    La référence de la voix et le son ne sont gardés nulle part : effacés à la fin (volume éphémère, pod supprimé), et
    le dossier « jeu » local est effacé aussi."""
    calcul = charger_calcul()
    module = charger_calcul('calcul_' + nom)
    Nom = NOMS_CALCUL[nom]
    ok, raison = module.pret()
    if not ok:
        raise _Abandon(f'{Nom} n\'est pas disponible : {raison}')
    conf = lire_config()
    gpu = gpu_calcul_config(conf, nom)
    c = calcul.carte(gpu, nom)
    debut = time.time()
    try:
        with Etape('envoi', titres, f'son de {len(travaux)} vidéo(s) en FLAC pour {Nom}'):
            jeu, taille, taille_wav = preparer_jeu(travaux, voix, kdir, getattr(a, 'envoi_flac', 16))
    except Exception as e:  # noqa: BLE001
        raise _Abandon(f'de la préparation du son : {e}') from e
    envoi_s = round(time.time() - debut, 1)
    if any(m.get('affinage') for m in voix_membres(voix)):   # calcul auto : Kaggle n'a pas pu servir, le point ne part pas
        dire(f'voix affinée : Kaggle seulement pour l\'instant : poids de base sur {Nom}')
    reglages = reglages_noyau(a, voix, ancres, travaux, kaggle=False)
    estimation_kaggle = estimer_noyau_s([tr['duree_audio_s'] for tr in travaux], a.pas, [a.sortie, SORTIES],
                                        not a.sans_nettoyage, a.mode, a.moteur, a.paroles, len(voix_membres(voix)),
                                        calcul.cartes_t4_pour(c),
                                        getattr(a, 'versions_duo', 'non') if voix.get('membres') else 'non',
                                        len(voix.get('comparees') or ()) or 1, voix.get('mode') == 'personnes')
    estimation, cout = calcul.estimer_calcul(estimation_kaggle, nom, c)
    attente_maxi = max((30 + 20 * len(travaux)) * 60, 2 * estimation + 30 * 60)
    if nom == 'modal':   # durée du conteneur bornée par le plafond en dollars de la session (crédit mensuel)
        plafond = plafond_modal(conf, calcul)
        attente_maxi, tient = calcul.timeout_modal(attente_maxi, estimation, c, plafond)
        if not tient:
            raise _Abandon(f"Modal : session estimée à {calcul.dollars(cout)}, au-delà du plafond de "
                           f"{calcul.dollars(plafond)} (« modal.plafond_usd » de {CONFIG}) : relever le plafond, "
                           f"choisir une carte moins chère (« modal.gpu », par exemple A100-80GB) ou doubler moins de "
                           f"vidéos à la fois")
        dire(f"Modal : carte la plus rapide libre parmi {c['nom']} (facturée au prix de celle obtenue), conteneur "
             f"arrêté dès la fin et au plus tard après {attente_maxi // 60} min (plafond {calcul.dollars(plafond)})")
    duree_max_min = entier_config(conf, 'runpod.duree_max_min', None) or max(calcul.DUREE_MAX_RUNPOD_MIN,
                                                                             int(2.5 * estimation / 60) + 1)
    dire(f"chaîne : chant → {'voix nettoyée' if not a.sans_nettoyage else 'voix complète (sans nettoyage)'}, "
         f"{'YingMusic-SVC' if a.moteur == 'yingmusic' else 'Seed-VC 44 kHz'} ; parole → Seed-VC 22 kHz ; "
         f"paroles → {'Whisper large-v3 et traduction française' if a.paroles else 'non'}")
    dire(f"{Nom} : carte {c['nom']}{' x ' + str(c['cartes']) if c['cartes'] > 1 else ''}, session estimée à "
         f"{estimation / 60:.0f} min, coût estimé {calcul.dollars(cout)}"
         + ('' if c['connue'] else ' (carte inconnue de la table des prix)')
         + (f' ; pod supprimé seul après {duree_max_min} min au plus' if nom == 'runpod' else ''))
    if nom == 'modal':
        dire('outils : ceux du volume Modal « voix-la-modeles » s\'ils y sont (doubler --calcul modal --preparer-outils, '
             'une fois), sinon tout est téléchargé, environ 4 min de plus')
    script = kdir / f'noyau-{nom}.py'
    script.write_text(construire_script(reglages))
    retour = kdir / 'retour'
    shutil.rmtree(retour, ignore_errors=True)
    pousse = time.time()

    def noter(extra=None):
        ecrire_session({'calcul': nom, 'noyau': None, 'jeu': None, 'version_noyau': None, 'pousse_epoch': pousse,
                        'poussee_le': datetime.datetime.fromtimestamp(pousse).astimezone().isoformat(timespec='seconds'),
                        'voix': voix.get('spec') or voix['id'], 'sortie': str(Path(a.sortie).expanduser().resolve()),
                        **({'comparer': [m['id'] for m in voix['comparees']]} if voix.get('comparees') else {}),
                        'envoi_s': envoi_s, 'estimation_s': estimation, 'attente_maxi_s': attente_maxi, 'pas': a.pas,
                        'moteur': a.moteur, 'nettoyage': not a.sans_nettoyage, 'paroles': bool(a.paroles),
                        **elevenlabs_session(a),
                        'gpu': getattr(a, 'gpu', 'auto'), 'machine': None, 'gpu_calcul': gpu, 'cout_estime_usd': cout,
                        **(extra or {}), 'travaux': [{k: tr.get(k) for k in CHAMPS_SESSION} for tr in travaux]})

    def sur_etat(mot):
        for v in titres:
            EV('kaggle', v, statut=mot, depuis_s=round(time.time() - pousse), estimation_s=estimation,
               cout_estime_usd=cout, calcul=nom)
    noter()
    journal_gpu_debut(nom, nom, pousse, 'comparer' if voix.get('comparees') else 'doubler', cartes=c['cartes'],
                      machine=c['nom'], estimation_s=estimation)
    etape = Etape('kaggle', titres, f'{Nom}, carte {c["nom"]}, environ {estimation / 60:.0f} min, '
                                    f'{calcul.dollars(cout)}').__enter__()
    ctx = {'script': script, 'jeu': jeu, 'retour': retour, 'gpu': gpu, 'cartes': c['cartes'], 'timeout_s': attente_maxi,
           'mode': 'doublage', 'duree_max_min': duree_max_min}
    try:
        res = (module.lancer(ctx, dire, sur_etat) if nom == 'modal'
               else module.lancer(ctx, dire, sur_etat, apres_creation=noter))
    except BaseException as e:
        etape.finir(e)
        journal_gpu_fin(nom, pousse, statut_gpu(e))
        shutil.rmtree(jeu, ignore_errors=True)
        clore_session('interrompue' if isinstance(e, KeyboardInterrupt) else 'échec')
        if isinstance(e, Exception):
            raise _Abandon(f'de la session {Nom} : {e}') from e
        raise
    fin = time.time()
    journal_gpu_fin(nom, pousse, 'reussie' if res['code'] == 0 else 'echouee', fin)
    shutil.rmtree(jeu, ignore_errors=True)
    erreur = erreur_sortie(retour, 'COMPLETE' if res['code'] == 0 else 'ERROR', 'session.json', Nom)
    if erreur:
        etape.finir(str(erreur).splitlines()[0])
        clore_session('échec')
        raise _Abandon(str(erreur))
    etape.finir()
    session = json.loads((retour / 'session.json').read_text())
    ranger_retour(travaux, retour, kdir, voix)
    clore_session('rapatriée')
    script.unlink(missing_ok=True)
    temps = {'pousse_epoch': pousse, 'version_noyau': None, 'noyau_depuis_envoi_s': round(fin - pousse, 1),
             'rapatriement_s': 0.0, 'calcul': nom, 'cout_estime_usd': cout, 'gpu_calcul': gpu}
    return session, temps, envoi_s, estimation


def traiter_lot(videos, a, voix):
    """Toutes les vidéos dans une seule session Kaggle, puis le mixage de chacune sur le PC."""
    if SESSION.exists():   # vérifié de nouveau sous le verrou ; ici, pour ne pas extraire le son pour rien
        raise SystemExit(f'une session Kaggle précédente n\'est pas finie ({SESSION}) : « doubler --reprendre » la termine '
                         '(sans repasser sur le GPU) ; effacer ce fichier pour l\'abandonner')
    travaux, echecs = preparer_travaux(videos, a, voix)
    if not travaux:
        return echecs
    titres = [tr['nom'] for tr in travaux]
    kdir = Path(a.sortie).expanduser().resolve() / '.kaggle'
    kdir.mkdir(parents=True, exist_ok=True)
    ancres = lire_ancres()

    def abandon(message):
        dire('ÉCHEC ' + message)
        for t in titres:
            EV('erreur', t, message=message)
        return echecs + [str(tr['video']) for tr in travaux]
    with Verrou(kdir, titres):
        if SESSION.exists():
            # un nouveau noyau effacerait la sortie de la session précédente, peut-être finie sur Kaggle sans le PC
            return abandon(f'une session Kaggle précédente n\'est pas finie ({SESSION}) : « doubler --reprendre » la '
                           'termine (sans repasser sur le GPU) ; effacer ce fichier pour l\'abandonner')
        plan = plan_calcul(a)
        auto = len(plan) > 1   # Kaggle d'abord ; son indisponibilité (KaggleIndisponible) fait passer à Modal

        def session_kaggle():
            """La session sur Kaggle : rend (session, temps, envoi_s, estimation), ou la liste des échecs (abandon)."""
            cartes = cartes_prevues(getattr(a, 'gpu', 'auto'), MACHINE)
            # historique : les rapports de ce dossier de sortie, et ceux du dossier par défaut (un dossier neuf n'en a pas)
            estimation = estimer_noyau_s([tr['duree_audio_s'] for tr in travaux], a.pas, [a.sortie, SORTIES],
                                         not a.sans_nettoyage, a.mode, a.moteur, a.paroles, len(voix_membres(voix)), cartes,
                                         getattr(a, 'versions_duo', 'non') if voix.get('membres') else 'non',
                                         len(voix.get('comparees') or ()) or 1, voix.get('mode') == 'personnes')
            # quota lu avant tout envoi : en auto, un quota trop bas laisse la place à Modal sans envoyer le son
            quota_kaggle_avant_poussee(estimation, auto, getattr(a, 'sans_quota', False))
            debut = time.time()
            try:
                with Etape('envoi', titres, f'son de {len(travaux)} vidéo(s) en FLAC vers le jeu privé {JEU}'):
                    envoyer_jeu(travaux, voix, kdir, getattr(a, 'envoi_flac', 16))
            except Exception as e:  # noqa: BLE001
                if auto and isinstance(e, KaggleIndisponible):
                    raise
                return abandon(f'de l\'envoi sur Kaggle : {e}')
            envoi_s = round(time.time() - debut, 1)
            # réglages du noyau (reglages_noyau) ; voix_cibles seulement avec plusieurs voix (sinon ceux d'avant, tels quels)
            reglages = reglages_noyau(a, voix, ancres, travaux)
            retour = kdir / 'retour'
            outils = fiche_outils(a.sortie)
            sources = [OUTILS] if outils else []
            # limite du suivi : au moins le double de l'estimation (le nettoyage allonge beaucoup une longue chanson)
            attente_maxi = max((30 + 20 * len(travaux)) * 60, 2 * estimation + 30 * 60)
            dire(f"chaîne : chant → {'voix nettoyée' if not a.sans_nettoyage else 'voix complète (sans nettoyage)'}, "
                 f"{'YingMusic-SVC' if a.moteur == 'yingmusic' else 'Seed-VC 44 kHz'} ; parole → Seed-VC 22 kHz ; "
                 f"paroles → {'Whisper large-v3 et traduction française' if a.paroles else 'non'} ; "
                 f"{'deux cartes T4' if cartes == 2 else 'une carte'} (machine {MACHINE}) ; "
                 f"session estimée à {estimation / 60:.0f} min")
            if not outils:
                dire('outils non préparés sur Kaggle : la session télécharge paquets et modèles, environ 4 min de plus '
                     '(doubler --preparer-outils, une fois)')
            if voix.get('comparees'):
                dire(f"comparaison de {len(voix['comparees'])} voix en une session : "
                     + ', '.join(m['id'] for m in voix['comparees'])
                     + ' ; séparation, nettoyage et paroles une fois, conversion pour chaque voix')
            if voix.get('membres'):
                nb = len(voix['membres'])
                if voix['mode'] == 'personnes':
                    dire(f"{nb} voix, une par personne ({decrire_voix(voix)}) : en parole, qui parle et quand est repéré "
                         "(empreintes de voix), chaque personne prend sa voix ; en chant, une voix par chanteur, dans "
                         "l'ordre d'apparition")
                else:
                    dire(f"une voix par chanteur ({'duo mixte' if voix['mode'] == 'genre' else f'{nb} chanteurs dans l’ordre d’apparition'}) : "
                         f"{decrire_voix(voix)} ; en parole, {voix['membres'][0]['id']} seule (personne1:…,personne2:… "
                         'pour une voix par personne)')

            def noter(pousse, version):
                # voix : la spécification de --voix (homme:a,femme:b) avec plusieurs voix, pour que --reprendre la retrouve
                ecrire_session({'calcul': 'kaggle', 'noyau': NOYAU, 'jeu': JEU, 'version_noyau': version, 'pousse_epoch': pousse,
                                'poussee_le': datetime.datetime.fromtimestamp(pousse).astimezone().isoformat(timespec='seconds'),
                                'voix': voix.get('spec') or voix['id'], 'sortie': str(Path(a.sortie).expanduser().resolve()),
                                **({'comparer': [m['id'] for m in voix['comparees']]} if voix.get('comparees') else {}),
                                'envoi_s': envoi_s,
                                'estimation_s': estimation, 'attente_maxi_s': attente_maxi, 'pas': a.pas,
                                'moteur': a.moteur, 'nettoyage': not a.sans_nettoyage, 'paroles': bool(a.paroles),
                                **elevenlabs_session(a),
                                'gpu': getattr(a, 'gpu', 'auto'), 'machine': MACHINE,
                                'travaux': [{k: tr.get(k) for k in CHAMPS_SESSION} for tr in travaux]})
            etapes = {}
            try:
                temps = lancer_noyau(reglages, kdir, retour, attente_maxi, sources=sources, videos=titres,
                                     estimation_s=estimation, etapes=etapes, apres_poussee=noter, cartes=cartes,
                                     commande='comparer' if voix.get('comparees') else 'doubler',
                                     **({'file_maxi_s': entier_config(lire_config(), 'kaggle.attente_file_min',
                                                                      ATTENTE_FILE_MIN_DEFAUT) * 60} if auto else {}))
            except Exception as e:  # noqa: BLE001
                if auto and isinstance(e, KaggleIndisponible):
                    raise
                if SESSION.exists() and not DEFINITIF.search(str(e)):
                    # noyau poussé : il a pu continuer (ou finir) sur Kaggle ; --reprendre le retrouvera
                    return abandon(f'de la session Kaggle : {e}' + ('' if 'reprendre' in str(e) else
                                   ' ; le noyau continue peut-être sur Kaggle : « doubler --reprendre » le finira'))
                clore_session('échec')
                return abandon(f'de la session Kaggle : {e}')
            session = json.loads((retour / 'session.json').read_text())
            ranger_retour(travaux, retour, kdir, voix)
            clore_session('rapatriée')
            if etapes.get('rapatriement'):
                etapes['rapatriement'].finir()
            return session, temps, envoi_s, estimation

        resultat = None
        for rang, nom in enumerate(plan):
            try:
                resultat = session_kaggle() if nom == 'kaggle' else session_ailleurs(
                    nom, travaux, a, voix, kdir, titres, ancres, abandon, echecs)
            except KaggleIndisponible as e:
                # rang 0 seulement (auto) : la version Kaggle peut rester en file ; son notebook est à annuler à la main
                if rang + 1 >= len(plan):
                    return abandon(str(e))
                basculer(e, plan[rang + 1])
                continue
            except _Abandon as e:
                return abandon(str(e))
            break
        if isinstance(resultat, list):   # abandon() : la liste des échecs
            return resultat
        if resultat is None:
            return abandon(f"{' puis '.join(NOMS_CALCUL[p] for p in plan)} : aucun moyen de calcul disponible")
    session, temps, envoi_s, estimation = resultat
    return echecs + finir_travaux(travaux, a, voix, session, temps, envoi_s, estimation)


def session_ailleurs_notee():
    """Vrai si la session en cours (SESSION) a tourné sur Modal ou Runpod : --reprendre n'a alors pas besoin de Kaggle."""
    try:
        return json.loads(SESSION.read_text()).get('calcul', 'kaggle') != 'kaggle'
    except (OSError, ValueError, AttributeError):
        return False


def configurer_kaggle_si_possible(conf, facultatif):
    """configurer_kaggle ; sans compte Kaggle configuré, Modal et Runpod marchent quand même (facultatif)."""
    try:
        configurer_kaggle(conf)
    except SystemExit:
        if not facultatif:
            raise


def preparer_outils_modal(a, conf):
    """Prépare une fois, dans le volume Modal « voix-la-modeles » (modèles PUBLICS seulement : wheels, Seed-VC, YingMusic-SVC,
    poids), ce que prépare --preparer-outils sur Kaggle : le même noyau en mode « outils », dont DOUBLER_SORTIE est le
    volume. Les doublages suivants sur Modal le montent. Coût : environ 10 à 15 min de carte (Modal)."""
    kdir = Path(a.sortie).expanduser().resolve() / '.kaggle'
    kdir.mkdir(parents=True, exist_ok=True)
    calcul = charger_calcul()
    module = charger_calcul('calcul_modal')
    ok, raison = module.pret()
    if not ok:
        sys.exit('Modal : ' + raison)
    gpu = calcul.GPU_MODAL_OUTILS   # téléchargements seulement : une petite carte suffit
    c = calcul.carte(gpu, 'modal')
    script = kdir / 'noyau-modal-outils.py'
    script.write_text(construire_script({'outils': True}))
    retour = kdir / 'retour-outils-modal'
    shutil.rmtree(retour, ignore_errors=True)
    dire(f"Modal : préparation des outils dans le volume des modèles publics, carte {c['nom']}, environ 15 min "
         f"({calcul.dollars(calcul.estimer_calcul(900, 'modal', c)[1])})")
    debut_gpu = time.time()
    journal_gpu_debut('modal', 'modal', debut_gpu, 'outils', cartes=c['cartes'], machine=c['nom'], estimation_s=900)
    try:
        res = module.lancer({'script': script, 'jeu': None, 'retour': retour, 'gpu': gpu, 'timeout_s': 3600,
                             'mode': 'outils'}, dire)
    except BaseException as e:
        journal_gpu_fin('modal', debut_gpu, statut_gpu(e))
        raise
    finally:
        script.unlink(missing_ok=True)
    journal_gpu_fin('modal', debut_gpu, 'reussie' if res['code'] == 0 else 'echouee')
    if res['code'] != 0 or not (retour / 'outils.json').exists():
        raise SystemExit('Modal : préparation des outils en échec ; fin du journal :\n' + '\n'.join(res['journal'][-20:]))
    fiche = json.loads((retour / 'outils.json').read_text())
    shutil.rmtree(retour, ignore_errors=True)
    dire(f"outils prêts sur Modal : Seed-VC {fiche['commit'][:10]}, YingMusic-SVC "
         f"{str((fiche.get('yingmusic') or {}).get('commit'))[:10]}, tailles {fiche.get('tailles_mo')} Mo")


def reprendre_ailleurs(a, s, travaux, titres, voix, kdir):
    """--reprendre d'une session Modal ou Runpod. Modal : l'application éphémère s'arrête avec le PC, donc le calcul et
    le son envoyé aussi (rien ne reste ouvert ni facturé) : la session est close et il faut refaire le doublage.
    Runpod : le pod vit encore tant que sa minuterie n'a pas sonné : on le suit, rapatrie ses sorties, puis on le
    supprime ; s'il n'existe plus, ou si la session n'a pas noté de pod, les pods « voix-la-… » restants sont supprimés
    et la session close."""
    nom = s['calcul']
    Nom = NOMS_CALCUL.get(nom, nom)
    if nom == 'modal':
        journal_gpu_fin(nom, s['pousse_epoch'], 'abandonnee')
        clore_session('perdue')
        raise SystemExit('session Modal interrompue : son application éphémère s\'est arrêtée avec le PC (rien ne reste '
                         'ouvert ni facturé, le son envoyé est effacé). La session est close : refaire le doublage.')
    module = charger_calcul('calcul_runpod')
    if not s.get('pod_id'):
        module.nettoyer(dire)
        journal_gpu_fin(nom, s['pousse_epoch'], 'abandonnee')
        clore_session('perdue')
        raise SystemExit('session Runpod sans pod noté (interrompue avant sa création) : les pods voix-la-… restants '
                         'ont été supprimés, la session est close : refaire le doublage.')
    with Verrou(kdir, titres):
        if not SESSION.exists():
            raise SystemExit('la session a été finie par un autre doubler pendant l\'attente')
        dire(f"reprise de la session du {s.get('poussee_le')} : pod Runpod {s['pod_id']}, {len(travaux)} vidéo(s) : "
             f"{', '.join(titres)}")
        retour = kdir / 'retour'
        etape = Etape('kaggle', titres, f'{Nom}, reprise du pod {s["pod_id"]}').__enter__()
        try:
            res = module.reprendre({k: s[k] for k in ('pod_id', 'hote', 'port', 'duree_max_s', 'cree_epoch')}, retour, dire)
        except Exception as e:  # noqa: BLE001
            etape.finir(e)
            journal_gpu_fin(nom, s['pousse_epoch'], 'echouee')
            module.nettoyer(dire)   # le pod est déjà supprimé ou l'a été ; les restes de ce nom aussi
            clore_session('échec')
            raise SystemExit(f'{Nom} : {e}') from e
        fin = time.time()
        journal_gpu_fin(nom, s['pousse_epoch'], 'reussie' if res['code'] == 0 else 'echouee', fin)
        erreur = erreur_sortie(retour, 'COMPLETE' if res['code'] == 0 else 'ERROR', 'session.json', Nom)
        if erreur:
            etape.finir(str(erreur).splitlines()[0])
            clore_session('échec')
            raise SystemExit(str(erreur))
        etape.finir()
        session = json.loads((retour / 'session.json').read_text())
        ranger_retour(travaux, retour, kdir, voix)
        clore_session('reprise')
    temps = {'pousse_epoch': s['pousse_epoch'], 'version_noyau': None, 'calcul': nom, 'gpu_calcul': s.get('gpu_calcul'),
             'cout_estime_usd': s.get('cout_estime_usd'), 'noyau_depuis_envoi_s': round(fin - s['pousse_epoch'], 1),
             'rapatriement_s': 0.0, 'reprise': datetime.datetime.now().astimezone().isoformat(timespec='seconds')}
    return finir_travaux(travaux, a, voix, session, temps, s.get('envoi_s'), s.get('estimation_s'))


def reprendre(a):
    """Finit la session Kaggle notée dans SESSION (noyau poussé puis suivi interrompu : coupure, PC éteint…) : suit le
    noyau s'il tourne encore, rapatrie sa sortie (si c'est bien celle de cette session), puis range, mixe et remet sur
    chaque vidéo, sans repasser sur le GPU. Rend la liste des échecs."""
    if not SESSION.exists():
        raise SystemExit(f'rien à reprendre : pas de session en cours ({SESSION}). Session non notée : récupérer la '
                         'sortie avec « kaggle kernels output <compte>/<noyau> », puis « doubler --remix ».')
    s = json.loads(SESSION.read_text())
    a.elevenlabs = bool(s.get('elevenlabs'))   # la voix ElevenLabs se fait à la fin, depuis cet ordinateur
    a.elevenlabs_modele = s.get('elevenlabs_modele') or a.elevenlabs_modele
    travaux = []
    for t in s['travaux']:
        tr = dict(t)
        for k in ('video', 'dossier', 'travail', 'tv'):
            tr[k] = Path(tr[k])
        travaux.append(tr)
    titres = [tr['nom'] for tr in travaux]
    # un nom, la spécification homme:a,femme:b, ou les voix comparées
    voix = charger_voix_comparees(','.join(s['comparer'])) if s.get('comparer') else charger_voix_spec(s['voix'])
    kdir = Path(s['sortie']) / '.kaggle'
    kdir.mkdir(parents=True, exist_ok=True)
    if s.get('calcul', 'kaggle') != 'kaggle':
        return reprendre_ailleurs(a, s, travaux, titres, voix, kdir)
    noyau = s['noyau']
    with Verrou(kdir, titres):
        if not SESSION.exists():
            raise SystemExit('la session a été finie par un autre doubler pendant l\'attente')
        dire(f"reprise de la session du {s.get('poussee_le')} : noyau {noyau} (version {s.get('version_noyau')}), "
             f"{len(travaux)} vidéo(s) : {', '.join(titres)}")
        try:
            etat = suivre_noyau(noyau, s['pousse_epoch'], s.get('attente_maxi_s', 3600), titres, s.get('estimation_s'),
                                origine_limite=time.time())
        except BaseException as e:
            journal_gpu_fin('kaggle', s['pousse_epoch'], statut_gpu(e))
            raise
        fin = time.time()
        journal_gpu_fin('kaggle', s['pousse_epoch'], 'reussie' if etat == 'COMPLETE' else 'echouee', fin)
        retour = kdir / 'retour'
        etapes = {}
        try:
            rapatriement_s = rapatrier_noyau(noyau, retour, etat, videos=titres, etapes=etapes)
        except Exception as e:
            if DEFINITIF.search(str(e)):
                clore_session('échec')   # rien à reprendre : le noyau a échoué
            raise
        # la sortie est-elle celle de cette session ? (le noyau a pu être renvoyé depuis : sa sortie serait autre)
        autres = []
        for tr in travaux:
            r = retour / tr['id'] / (voix['id'] if voix.get('comparees') else '') / 'rapport.json'
            entree = (json.loads(r.read_text()).get('travail') or {}).get('entree') if r.exists() else None
            if entree and entree != tr['entree']:
                autres.append(f"{tr['id']} : {entree} au lieu de {tr['entree']}")
        if autres:
            etapes['rapatriement'].finir('sortie d\'une autre session')
            shutil.rmtree(retour, ignore_errors=True)
            raise SystemExit('la sortie du noyau sur Kaggle n\'est pas celle de cette session (noyau renvoyé depuis ?) : '
                             + ' ; '.join(autres) + f'. Effacer {SESSION} pour abandonner cette session.')
        session = json.loads((retour / 'session.json').read_text())
        ranger_retour(travaux, retour, kdir, voix)
        clore_session('reprise')
        etapes['rapatriement'].finir()
    temps = {'pousse_epoch': s['pousse_epoch'], 'version_noyau': s.get('version_noyau'),
             'noyau_depuis_envoi_s': round(fin - s['pousse_epoch'], 1), 'rapatriement_s': rapatriement_s,
             'reprise': datetime.datetime.now().astimezone().isoformat(timespec='seconds')}
    return finir_travaux(travaux, a, voix, session, temps, s.get('envoi_s'), s.get('estimation_s'))


def preparer_outils(a):
    """Lance une fois le noyau « outils » : il dépose sur Kaggle (sortie privée de noyau) les wheels pip, Seed-VC au commit
    figé et les poids des modèles ; les doublages suivants le montent (kernel_sources) au lieu de tout retélécharger.
    Rien ne part du PC à part ce script, et seuls outils.json et le journal reviennent. La fiche est gardée dans
    <sortie>/.kaggle/ et, avec le nom du noyau, dans ETAT : tout dossier de sortie la retrouve (fiche_outils)."""
    kdir = Path(a.sortie).expanduser().resolve() / '.kaggle'
    kdir.mkdir(parents=True, exist_ok=True)
    retour = kdir / 'retour-outils'
    # autre noyau, aucun jeu de données : peut tourner en même temps qu'un doublage (deux sessions GPU permises)
    temps = lancer_noyau({'outils': True}, kdir, retour, 60 * 60, noyau=OUTILS, jeux=(), motif=r'(outils\.json|\.log)$', commande='outils',
                         attendu='outils.json')
    fiche = json.loads((retour / 'outils.json').read_text())
    (kdir / 'outils.json').write_text(json.dumps(fiche, ensure_ascii=False, indent=1))
    ETAT.mkdir(parents=True, exist_ok=True)
    (ETAT / 'outils.json').write_text(json.dumps({**fiche, 'noyau': OUTILS}, ensure_ascii=False, indent=1))
    shutil.rmtree(retour, ignore_errors=True)
    ying = fiche.get('yingmusic') or {}
    dire(f"outils prêts sur Kaggle ({OUTILS}) en {temps['noyau_depuis_envoi_s'] / 60:.1f} min : Seed-VC {fiche['commit'][:10]}, "
         f"YingMusic-SVC {str(ying.get('commit'))[:10]}, {len(fiche['wheels'])} wheels, Python {fiche['python']}, "
         f"modèles de séparation {', '.join(fiche.get('modeles_sep') or [])}, tailles {fiche['tailles_mo']} Mo")
    if (ying.get('essai') or {}).get('erreur'):
        dire(f"ATTENTION : YingMusic-SVC ne se charge pas sur Kaggle ({ying['essai']['erreur']}) : les doublages en chant "
             'se replieront sur Seed-VC 44 kHz')
    par = fiche.get('paroles') or {}
    essai = par.get('essai') or {}
    manque = [n for n in ('whisper', 'traducteur') if not par.get(n)]
    dire(f"paroles : Whisper large-v3 {'monté' if par.get('whisper') else 'absent (téléchargé à chaque doublage)'}"
         f" ({par.get('whisper_mo', '?')} Mo), traducteur NLLB-200 {'monté' if par.get('traducteur') else 'absent'}"
         f" ({par.get('traducteur_mo', '?')} Mo) ; essai : chargements {essai.get('chargements_s')}, temps {essai.get('temps')}"
         + (f", ERREUR {essai.get('erreur') or essai.get('erreur_traduction')}"
            if essai.get('erreur') or essai.get('erreur_traduction') else ''))
    if manque or essai.get('erreur'):
        dire('ATTENTION : paroles incomplètes dans les outils : les doublages les téléchargeront, ou se passeront de paroles')


def arguments_autotune(argv):
    """« --autotune clip.mp4 » : la vidéo n'est pas une intensité. « --autotune » suivi d'autre chose qu'une intensité
    devient « --autotune=70 » (argparse prendrait sinon la vidéo pour la valeur et refuserait la commande)."""
    out = list(argv)
    for i, x in enumerate(out):
        if x == '--':
            break
        if x == '--autotune' and i + 1 < len(out):
            try:
                intensite_autotune(out[i + 1])
            except ValueError:
                out[i] = f'--autotune={AUTOTUNE_DEFAUT}'
    return out


def main():
    p = argparse.ArgumentParser(prog='doubler', description=__doc__.split('\n')[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split('\n', 1)[1])
    p.add_argument('videos', nargs='*', help='vidéo(s) mp4, mkv, webm, mov…, ou fichier(s) audio seul mp3, wav, flac, '
                                              'm4a, ogg, opus (sortie : mp3, sans image) ; « vidéo@60+40 » : extrait propre à '
                                              'cette vidéo (début+durée en s ou m:ss ; @60 jusqu\'à la fin, @+40 le début)')
    p.add_argument('--voix', default=None, metavar='NOM',
                   help='voix cible : un dossier de <données>/voix (défaut : clé « voix » de la configuration, '
                        'sinon la seule voix présente) ; une voix par chanteur : homme:NOM,femme:NOM (duo mixte) ou '
                        'chanteur1:NOM,chanteur2:NOM[,chanteur3:NOM…, jusqu\'à chanteur6] (chanteurs de même genre, dans '
                        'l\'ordre d\'apparition) ; une voix par personne : personne1:NOM,personne2:NOM[,…, jusqu\'à '
                        'personne6] (en parole, qui parle et quand est repéré ; en chant, comme chanteurN) : sorties « voix '
                        'A et B » (« A, B et C »), dossier travail/A+B ; moins de voix trouvées dans la vidéo que données : '
                        'seules les voix trouvées servent (une seule : tout dans la voix de sa classe, sinon la première)')
    p.add_argument('--comparer', default=None, metavar='A,B[,C…]',
                   help=f'comparer des voix : le même extrait (--debut/--duree) doublé dans chaque voix, en une seule '
                        f'session Kaggle (envoi, démarrage, séparation, nettoyage et paroles payés une fois ; seule la '
                        f'conversion est refaite pour chaque voix, sur les deux GPU). Deux à {COMPARER_MAXI} voix de '
                        f'<données>/voix. Une sortie complète par voix dans le dossier de la vidéo (<titre> - voix A.<ext>, '
                        f'travail/A/…) et comparaison.json ; --remix refait chacune. Remplace --voix ; pas de voix par '
                        f'chanteur')
    p.add_argument('--mode', choices=['auto', 'chant', 'parole'], default='auto')
    p.add_argument('--octave', choices=['auto', '0', '-12', '+12', '12'], default='auto',
                   help="auto : en chant, un seul décalage par chanteur, choisi d'après la hauteur (avec les ancres de "
                        "genre, facultatives, l'empreinte de la voix départage les cas ambigus et repère les duos) ; un "
                        'duo, retenu à quatre conditions, a un décalage par voix ; 0, -12 ou +12 : imposé partout')
    p.add_argument('--transposer', type=_option_transposer, default=None, metavar='auto|non|N',
                   help="chant : transposer la chanson ENTIÈRE, musique comprise (comme un changement de tonalité au "
                        "karaoké), d'un nombre entier de demi-tons pour que la voix convertie chante dans la tessiture de "
                        "la voix cible, où ses proches la reconnaissent. auto (défaut) : le noyau choisit le plus petit "
                        "décalage, au plus ±5, qui range la voix convertie dans sa zone (tessiture.json de la voix, sinon "
                        "2 x sa hauteur de parole ±4 demi-tons) ; en duo, un seul décalage pour les deux voix ; non : "
                        "octave seule, musique intacte (comme avant) ; N : décalage imposé (-3, +2…). La musique est "
                        "transposée sur le PC par Rubber Band R3 (paquet librubberband2 ; sans lui, avertissement et "
                        "octave seule). Parole : jamais. Défaut lu dans la configuration (clé « transposer »). --octave "
                        "garde son sens (il force l'octave de la voix, la transposition s'y ajoute). Avec --remix : la "
                        "décision déjà prise (rapport.json) est suivie ; changer la voix demande de reconvertir")
    p.add_argument('--pas', type=int, default=30, help='pas de diffusion (défaut 30 ; 50 : ~40 %% de GPU de conversion en plus ; '
                                                       'au banc d\'essai, aucun écart mesurable et l\'oreille partagée)')
    p.add_argument('--moteur', choices=list(MOTEURS_TOUS), default=None,
                   help='moteur de conversion du chant : yingmusic (YingMusic-SVC, défaut), seedvc (Seed-VC 44 kHz) ou '
                        'elevenlabs (API speech-to-speech depuis cet ordinateur, crédits vérifiés avant chaque travail, '
                        'voix au consentement confirmé seulement) ; '
                        'défaut lu dans la configuration (clé « moteur »). La parole passe toujours par Seed-VC 22 kHz')
    p.add_argument('--affinee', choices=list(AFFINEES), default=None,
                   help="voix affinée sur le chant (commande affiner) : le chant de la voix qui a un affinage passe par "
                        "Seed-VC 44 kHz chargé avec son point de contrôle affiné, à la place des poids de base (Kaggle "
                        "seulement). auto (défaut) : seulement si « affinage_pret » est vrai dans la configuration, c'est-à-dire "
                        "si l'affinage a été jugé bon ; oui : toute voix qui en a un, prêt ou non ; non : poids de base. "
                        "Avec plusieurs voix, chaque voix choisit seule. Défaut lu dans la configuration (clé « affinee »)")
    p.add_argument('--sans-nettoyage', action='store_true',
                   help='chant : convertir la voix isolée complète, sans séparer voix principale et chœurs ni retirer la '
                        'reverb (chaîne d\'avant, plus rapide)')
    p.add_argument('--sans-paroles', action='store_true',
                   help='ni transcription ni traduction des paroles, ni sous-titres, .srt ou .lrc (défaut : clé « paroles » '
                        'de la configuration, oui sinon ; avec --remix : la vidéo refaite sans les paroles)')
    p.add_argument('--pistes-audio', choices=list(PISTES_AUDIO), default=None,
                   help='pistes audio de la vidéo doublée : toutes (défaut : le doublage, en premier et seul par défaut, '
                        'puis original, beat seul, voix convertie seule, voix d\'origine seule) ou doublage (lui seul). '
                        'Défaut lu dans la configuration (clé « pistes_audio ») ; avec --remix : la vidéo refaite ainsi')
    p.add_argument('--gpu', choices=list(GPU_CHOIX), default=None,
                   help="cartes GPU du noyau : auto (défaut : les deux T4 de la machine Kaggle, une seule si elle n'en a "
                        "qu'une), 1 (une carte, comme avant) ou 2 ; même résultat, plus vite à deux. Défaut lu dans la "
                        'configuration (clé « gpu »)')
    p.add_argument('--calcul', choices=list(CALCULS), default=None,
                   help='où tourne le GPU : kaggle (défaut, gratuit), modal (crédit gratuit mensuel ; carte « modal.gpu », '
                        'L4 par défaut), runpod (RTX 4090 PAYANTE : seulement sur demande, jamais automatique ; le pod est '
                        'toujours supprimé à la fin) ou auto (Kaggle d\'abord, puis Modal si Kaggle n\'est pas disponible : '
                        'pas de jeton, refus, quota épuisé, ou « queued » au-delà de « kaggle.attente_file_min », 20 min). '
                        'Défaut lu dans la configuration (clé « calcul »). N\'a rien à voir avec --gpu, qui compte les cartes')
    p.add_argument('--sans-quota', action='store_true',
                   help='avec --calcul auto : ne pas passer à Modal quand le quota Kaggle est épuisé ou trop bas (le quota '
                        'est lu et affiché dans tous les cas avant de pousser un noyau Kaggle)')
    p.add_argument('--nettoyer-runpod', action='store_true',
                   help='supprime les pods Runpod « voix-la-… » restants (jamais les autres) puis quitte')
    p.add_argument('--voix-db', type=float, default=None, help='voix par rapport à celle de la vidéo (défaut +4 en chant, 0 en parole)')
    p.add_argument('--reverb-db', type=float, default=-13, help='reverb sous la voix sèche, en chant (défaut -13)')
    p.add_argument('--mix-v1', action='store_true',
                   help="ancien mixage : sans suivi des nuances de la voix d'origine ni dé-esseur (défaut : mixage v2)")
    p.add_argument('--autotune', nargs='?', type=_intensite_option, const=AUTOTUNE_DEFAUT, default=None, metavar='N',
                   help=f'auto-tune de la voix, intensité N de 0 à 100 ({AUTOTUNE_DEFAUT} sans valeur ; 0 : désactivé) : '
                        'bas, notes juste rendues plus justes ; haut, effet robotique, sauts de note francs. Version '
                        '« (auto-tune) » de la vidéo, du mp3 et du .lrc en plus de la version normale, faite sur le PC par '
                        'x42-autotune (paquet x42-plugins). Défaut : clé « autotune » de la configuration (0 sinon). En '
                        'parole, seulement avec --autotune. Avec --remix, sans --autotune ni --sans-autotune, une version '
                        'auto-tune existante est refaite à la même intensité')
    p.add_argument('--sans-autotune', action='store_true',
                   help="pas d'auto-tune (l'emporte sur --autotune et la configuration) ; avec --remix : version auto-tune "
                        'retirée (vidéo, mp3 et .lrc à la corbeille)')
    p.add_argument('--autotune-gamme', type=_gamme_option, default=None, metavar='GAMME',
                   help=f'gamme de l\'auto-tune : {GAMME_AIDE}')
    p.add_argument('--versions-duo', choices=VERSIONS_DUO, default=None,
                   help='une voix par chanteur : convertir chaque passage chanté dans les autres voix cibles, pour corriger '
                        "ensuite qui chante quoi au remix (--passage, --affectation), sans Kaggle : toutes (défaut en duo : "
                        "tous les passages dans les deux voix ; avec N voix, N fois la conversion), utiles (passages "
                        "incertains, de hauteur ambiguë, voisins d'un changement de voix, chantés ensemble : moins de GPU ; "
                        'défaut avec plus de deux voix) ou non (comme avant). Défaut lu dans la configuration (clé '
                        '« versions_duo »)')
    p.add_argument('--passage', action='append', default=None, metavar='N=VOIX',
                   help='avec --remix et une voix par chanteur : corriger qui chante le passage N (numéros de la frise et '
                        'de rapport.json) : VOIX est une voix du doublage, sa clé (homme, femme, chanteur1…), deux (toutes '
                        'ensemble), A+B (plusieurs voix ensemble) ou auto ; N-M une plage, N,M plusieurs, N/principale|choeurs|secours=VOIX une seule '
                        "piste du passage. Répétable ; s'ajoute à l'affectation gardée (travail/A+B/affectation.json)")
    p.add_argument('--affectation', default=None, metavar='FICHIER|auto',
                   help="avec --remix et une voix par chanteur : l'affectation corrigée voulue en entier (fichier JSON, "
                        'format de travail/A+B/affectation.json), ou auto pour revenir à l\'automatique. Un remix sans '
                        "option garde l'affectation gardée")
    p.add_argument('--debut', type=float, default=None, help="début de l'extrait (s), pour un essai")
    p.add_argument('--duree', type=float, default=None, help="durée de l'extrait (s)")
    p.add_argument('--remix', action='store_true', help='refaire seulement le mixage et la vidéo depuis travail/ (sans Kaggle)')
    p.add_argument('--reprendre', action='store_true',
                   help='finir la dernière session Kaggle interrompue (coupure, PC éteint) : suivi, rapatriement, mixage et '
                        'vidéo, sans repasser sur le GPU')
    p.add_argument('--donnees', default=None, metavar='DIR',
                   help=f'dossier des données voix/ et sorties/ (défaut : $VOIXLA_DONNEES, sinon « donnees » de '
                        f'{abrege(CONFIG)}, sinon {abrege(DONNEES_DEFAUT)})')
    p.add_argument('--sortie', default=None, help='dossier des sorties (défaut <données>/sorties)')
    p.add_argument('--evenements', default=None, metavar='FICHIER',
                   help='écrit l\'avancement en JSON, un événement par ligne (pour une interface)')
    p.add_argument('--comparer-pas', type=int, default=None, metavar='N',
                   help='convertit aussi ~30 s en N pas : comparaison_<pas>pas.mp3 et comparaison_<N>pas.mp3')
    p.add_argument('--ajouter-voix', nargs=2, metavar=('NOM', 'ENREGISTREMENT'), help='ajoute une voix depuis un enregistrement')
    p.add_argument('--voix-depuis', nargs=2, metavar=('DOUBLAGE', 'NOM'),
                   help="garde comme voix cible la voix d'un chanteur d'un doublage fini (son dossier de résultat, ou la vidéo "
                        "doublée) : ses meilleurs passages de chant seul, 15 à 30 s, sans GPU. Voix d'artiste : imitation "
                        "par IA, usage privé seulement ; les doublages faits avec elle le portent dans leurs fichiers")
    p.add_argument('--chanteur', default=None, metavar='N',
                   help='avec --voix-depuis : le chanteur à garder, N (1 = le premier à chanter) ou sa clé (homme, femme, '
                        'chanteur2…) ; obligatoire quand le doublage a plusieurs voix')
    p.add_argument('--voix-liste', action='store_true', help='affiche les voix disponibles')
    p.add_argument('--elevenlabs-modele', default=None, metavar='M',
                   help='modèle speech-to-speech d\'ElevenLabs : eleven_multilingual_sts_v2 (défaut) ou eleven_english_sts_v2')
    p.add_argument('--elevenlabs-credits', action='store_true',
                   help='ElevenLabs : offre, crédits restants du mois et date de remise à zéro, puis quitte')
    p.add_argument('--confirmer-consentement', default=None, metavar='VOIX',
                   help='note dans voix.json (champ daté) que la personne est d\'accord pour être clonée par un service '
                        'tiers (ElevenLabs) ; jamais pour une voix d\'artiste')
    p.add_argument('--voix-retirer-elevenlabs', default=None, metavar='VOIX',
                   help='supprime chez ElevenLabs le clone de cette voix et l\'oublie')
    p.add_argument('--json', action='store_true', help='avec --voix-liste ou --config : sortie en JSON')
    p.add_argument('--config', nargs='*', default=None, metavar='CLE VALEUR',
                   help=f"sans argument : affiche la configuration ({abrege(CONFIG)}) ; avec CLE VALEUR : l'écrit "
                        f"(clés : {', '.join(CLES_CONFIG)})")
    p.add_argument('--modele-parole', choices=['parole22k', 'chant44k'], default=None, help=argparse.SUPPRESS)
    p.add_argument('--comparer-modeles', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--preparer-outils', action='store_true',
                   help='prépare une fois sur Kaggle les paquets et les modèles (installation plus rapide ensuite)')
    p.add_argument('--version', action='version', version=f'doubler (Voix-là) {VERSION}',
                   help='affiche la version et quitte')
    a = p.parse_args(arguments_autotune(sys.argv[1:]))
    EV.ouvrir(a.evenements)
    code = 1
    try:
        code = executer(p, a)
        return code
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if not isinstance(e.code, (int, type(None))):
            EV('erreur', None, message=str(e.code))
        raise
    except KeyboardInterrupt:
        code = 130
        EV('erreur', None, message='interrompu')
        raise
    except BaseException as e:
        EV('erreur', None, message=f'{type(e).__name__} : {e}')
        raise
    finally:
        EV('fin', None, code=code)


def executer(p, a):
    if a.config is not None:
        if len(a.config) not in (0, 2):
            p.error('--config : aucun argument (afficher) ou CLE VALEUR (écrire)')
        if a.config:
            configurer(a)   # dossier des voix : pour signaler une voix par défaut encore absente
            ecrire_config(*a.config)
            return 0
        configurer(a)
        afficher_config(a, a.json)
        return 0
    conf = configurer(a)
    if a.nettoyer_runpod:
        charger_calcul('calcul_runpod').nettoyer(dire)
        return 0
    a.calcul = a.calcul or calcul_config(conf)
    if a.preparer_outils:
        if a.calcul == 'runpod':
            sys.exit('--preparer-outils : sur Runpod, le pod est supprimé à chaque session, les outils ne s\'y gardent pas '
                     '(utiliser kaggle ou modal)')
        if a.calcul in ('modal', 'auto'):
            preparer_outils_modal(a, conf)
            return 0
        configurer_kaggle(conf)
        preparer_outils(a)
        return 0
    if a.voix_liste:
        liste_voix(a.json)
        return 0
    if a.elevenlabs_credits:
        afficher_credits_elevenlabs(a.json)
        return 0
    if a.confirmer_consentement:
        confirmer_consentement(a.confirmer_consentement)
        return 0
    if a.voix_retirer_elevenlabs:
        retirer_clone_elevenlabs(a.voix_retirer_elevenlabs)
        return 0
    if a.ajouter_voix:
        ajouter_voix(*a.ajouter_voix)
        return 0
    if a.voix_depuis:
        voix_depuis(*a.voix_depuis, chanteur=a.chanteur)
        return 0
    if a.chanteur is not None:
        sys.exit('--chanteur va avec --voix-depuis')
    a.pistes_audio = a.pistes_audio or pistes_audio_config(conf)
    if a.reprendre:
        ailleurs = session_ailleurs_notee()
        if not ailleurs and (not KAGGLE.exists() or not JETON.exists()):
            sys.exit(f'Kaggle : commande ({KAGGLE}) ou clé (~/.kaggle/access_token) absente')
        a.paroles = not a.sans_paroles and paroles_config(conf)
        a.autotune_reglage = reglage_autotune(a, conf)
        configurer_kaggle_si_possible(conf, ailleurs)
        echecs = reprendre(a)
        if echecs:
            sys.exit(f"{len(echecs)} vidéo(s) en échec : {', '.join(map(str, echecs))}")
        return 0
    if not a.videos:
        p.error('aucune vidéo ni aucun fichier audio')
    if a.octave == '12':
        a.octave = '+12'
    moteur_conf = valeur_config(conf, 'moteur')
    if moteur_conf is not None and moteur_conf not in MOTEURS_TOUS:
        raise SystemExit(f'{CONFIG} : moteur inconnu « {moteur_conf} » (moteurs : {", ".join(MOTEURS_TOUS)})')
    moteur_donne = a.moteur is not None
    a.moteur = a.moteur or moteur_conf or MOTEUR_DEFAUT
    a.elevenlabs = a.moteur == 'elevenlabs' and not a.remix
    if a.moteur == 'elevenlabs':
        a.moteur = 'yingmusic'   # le noyau convertit en yingmusic ; ElevenLabs remplace ensuite la voix depuis l'hôte
    if a.elevenlabs_modele is not None:
        el = charger_elevenlabs()
        if a.elevenlabs_modele not in el.MODELES:
            p.error(f'--elevenlabs-modele : {", ".join(el.MODELES)} attendu')
        if not a.elevenlabs:
            p.error('--elevenlabs-modele va avec --moteur elevenlabs')
    if a.elevenlabs:
        a.elevenlabs_modele = a.elevenlabs_modele or charger_elevenlabs().MODELE_DEFAUT
        if a.comparer is not None:
            p.error('--moteur elevenlabs ne va pas avec --comparer (une seule voix)')
        if a.affinee == 'oui':
            p.error('--moteur elevenlabs ne va pas avec --affinee oui')
        a.affinee = 'non'
    a.gpu = a.gpu or gpu_config(conf)
    a.affinee = a.affinee or affinee_config(conf)
    a.transposer_donne = a.transposer is not None
    a.transposer = a.transposer if a.transposer is not None else transposer_config(conf)
    a.envoi_flac = envoi_flac_config(conf)
    versions_explicites = a.versions_duo is not None or valeur_config(conf, 'versions_duo') is not None
    a.versions_duo = a.versions_duo or versions_duo_config(conf)
    if (a.passage or a.affectation is not None) and not a.remix:
        p.error('--passage et --affectation corrigent un doublage déjà fait : ils vont avec --remix')
    a.paroles = not a.sans_paroles and paroles_config(conf)
    a.autotune_reglage = reglage_autotune(a, conf)
    if a.comparer is not None:
        if a.voix is not None:
            p.error('--comparer remplace --voix : les voix à comparer sont toutes dans --comparer A,B,C')
        if a.passage or a.affectation is not None:
            p.error('--passage et --affectation corrigent un duo (une voix par chanteur) : ils ne vont pas avec --comparer')
        voix = charger_voix_comparees(a.comparer)   # voix entières, chacune chante toute la chanson
    else:
        if a.voix is None:
            a.voix = exiger_voix_defaut()
        voix = charger_voix_spec(a.voix)   # une voix, ou une par chanteur (homme:a,femme:b, chanteur1:a,chanteur2:b,…)
        if len(voix_membres(voix)) > 2 and not versions_explicites:
            a.versions_duo = VERSIONS_PLUSIEURS_DEFAUT   # N > 2 : « toutes » ferait N fois la conversion
    if a.remix:
        if moteur_donne or a.sans_nettoyage:
            dire('--moteur et --sans-nettoyage sont sans effet avec --remix (le mixage repart de la voix déjà convertie)')
        echecs = []
        for v in a.videos:
            titre = Path(str(v)).stem
            try:
                chemin, debut_v, duree_v = lire_video(v, a)
                tr = emplacements(chemin, debut_v, duree_v, a, voix)
                titre = tr['nom']
                tr['debut_epoch'] = time.time()
                if voix.get('comparees'):   # chaque sortie de la comparaison, l'une après l'autre
                    manques = []
                    for vj in voix['comparees']:
                        dire(f"=== {tr['video'].name} (remix, voix {vj['id']})")
                        try:
                            tr_j = sortie_de_voix(tr, vj)
                            tr_j['debut_epoch'] = time.time()
                            finir(tr_j, a, vj)
                        except Exception as e:  # noqa: BLE001 — une voix sans travail n'empêche pas les autres
                            dire(f"ÉCHEC {v}, voix {vj['id']} : {e}")
                            manques.append(vj['id'])
                    ecrire_comparaison(tr, voix['comparees'])
                    if manques:
                        raise RuntimeError('voix sans travail à remixer : ' + ', '.join(manques))
                    continue
                dire(f"=== {tr['video'].name} (remix, voix {decrire_voix(voix)})")
                finir(tr, a, voix)
            except Exception as e:  # noqa: BLE001
                dire(f'ÉCHEC {v} : {e}')
                EV('erreur', titre, message=str(e))
                echecs.append(v)
    else:
        if a.calcul == 'kaggle' and (not KAGGLE.exists() or not JETON.exists()):
            sys.exit(f'Kaggle : commande ({KAGGLE}) ou clé (~/.kaggle/access_token) absente '
                     '(--calcul modal ou auto : doubler sur Modal)')
        ok_c, raison_c = (True, '') if a.calcul in ('kaggle', 'auto') else moyen_pret(a.calcul)
        if not ok_c:
            sys.exit(f'{NOMS_CALCUL[a.calcul]} : {raison_c}')
        configurer_kaggle_si_possible(conf, a.calcul != 'kaggle')
        choisir_affinage(a, conf, voix)
        if a.elevenlabs:
            preparer_elevenlabs(a, voix)
        echecs = traiter_lot(a.videos, a, voix)
    if echecs:
        sys.exit(f"{len(echecs)} vidéo(s) en échec : {', '.join(map(str, echecs))}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
