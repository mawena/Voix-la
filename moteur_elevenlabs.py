"""Moteur facultatif ElevenLabs de Voix-là : changement de voix (speech-to-speech), côté hôte seulement.

La clé API se lit dans ELEVENLABS_API_KEY ou dans ~/.config/elevenlabs/cle (chemin surchargeable par
VOIXLA_ELEVENLABS_CLE_FICHIER, pour les tests). Elle n'est jamais affichée, jamais écrite dans un journal ni un
rapport, et jamais envoyée à Kaggle, Modal ou Runpod : tout l'échange avec ElevenLabs part de cette machine.

Choix mesuré : POST /v1/voice-changer/{voice_id} (modèle eleven_multilingual_sts_v2, 1 000 crédits par minute,
5 min au plus par requête). L'API de doublage (/v1/dubbing) traduit forcément et ne laisse pas choisir la voix :
elle ne convient pas. Les modèles eleven_multilingual_v2, eleven_v3 et eleven_flash_v2_5 sont des modèles de
synthèse (texte vers parole), sans changement de voix.

Bibliothèque standard et ffmpeg seulement ; le transport HTTP est injectable (tests sans réseau).
"""
import json
import math
import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

API = 'https://api.elevenlabs.io'
MODELE_DEFAUT = 'eleven_multilingual_sts_v2'
MODELES = ('eleven_multilingual_sts_v2', 'eleven_english_sts_v2')
CREDITS_PAR_MINUTE = 1000
MARGE = 0.05                 # marge de l'estimation (arrondis de facturation, recouvrements)
MORCEAU_S = 240.0            # sous la limite de 5 min par requête
RECOUVREMENT_S = 0.5         # recouvrement entre morceaux, fondu enchaîné
FORMAT_SORTIE = 'mp3_44100_128'   # le PCM 44,1 kHz exige l'offre Pro
SR = 44100
ESSAIS = 4
AUTRES_MOTEURS = '--moteur yingmusic ou --moteur seedvc (calcul GPU local, Kaggle, Modal ou Runpod)'


class ErreurElevenLabs(RuntimeError):
    """Erreur de l'API ou de la configuration, message en français, sans jamais la clé."""

    def __init__(self, message, statut=None, code=None):
        super().__init__(message)
        self.statut = statut
        self.code = code


class CreditsInsuffisants(ErreurElevenLabs):
    pass


# ---------------------------------------------------------------- clé

def chemin_cle():
    return Path(os.environ.get('VOIXLA_ELEVENLABS_CLE_FICHIER') or Path.home() / '.config' / 'elevenlabs' / 'cle')


def lire_cle():
    """La clé (chaîne) ou None. Jamais affichée."""
    cle = (os.environ.get('ELEVENLABS_API_KEY') or '').strip()
    if cle:
        return cle
    try:
        cle = chemin_cle().read_text(encoding='utf-8').strip()
    except OSError:
        return None
    return cle or None


def pret():
    """(vrai, '') si une clé est disponible, sinon (faux, raison)."""
    if lire_cle():
        return True, ''
    return False, (f'clé ElevenLabs absente : définir ELEVENLABS_API_KEY ou écrire la clé dans {chemin_cle()} '
                   '(chmod 600)')


# ---------------------------------------------------------------- transport HTTP

def transport_urllib(methode, url, entetes, corps=None, delai=600):
    """Rend (statut, octets). Les erreurs HTTP sont rendues, pas levées ; les erreurs réseau lèvent OSError."""
    req = urllib.request.Request(url, data=corps, headers=entetes, method=methode)
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def multipart(champs, fichiers):
    """champs : {nom: texte} ; fichiers : [(nom_du_champ, nom_de_fichier, octets, type)]. Rend (corps, type)."""
    borne = 'voixla' + uuid.uuid4().hex
    parties = []
    for nom, valeur in champs.items():
        parties.append(f'--{borne}\r\nContent-Disposition: form-data; name="{nom}"\r\n\r\n{valeur}\r\n'.encode())
    for nom, fichier, octets, type_ in fichiers:
        parties.append(f'--{borne}\r\nContent-Disposition: form-data; name="{nom}"; filename="{fichier}"\r\n'
                       f'Content-Type: {type_}\r\n\r\n'.encode() + octets + b'\r\n')
    parties.append(f'--{borne}--\r\n'.encode())
    return b''.join(parties), f'multipart/form-data; boundary={borne}'


def message_erreur(statut, octets):
    """Le message lisible d'une réponse d'erreur ({"detail": {...}} ou {"detail": [...]}), et son code."""
    try:
        d = json.loads(octets.decode('utf-8', 'replace')).get('detail')
    except (ValueError, AttributeError):
        d = None
    if isinstance(d, dict):
        return str(d.get('message') or d.get('status') or d), d.get('code') or d.get('status')
    if isinstance(d, list):
        return '; '.join(str(x.get('msg', x)) if isinstance(x, dict) else str(x) for x in d), 'validation'
    if isinstance(d, str):
        return d, None
    return f'réponse HTTP {statut}', None


# ---------------------------------------------------------------- client

class Client:
    def __init__(self, cle=None, transport=None, attendre=time.sleep, essais=ESSAIS):
        self._cle = cle or lire_cle()
        if not self._cle:
            raise ErreurElevenLabs(pret()[1])
        self._transport = transport or transport_urllib
        self._attendre = attendre
        self._essais = essais

    def __repr__(self):  # jamais la clé
        return 'Client(ElevenLabs)'

    def requete(self, methode, chemin, corps=None, type_=None, brut=False):
        entetes = {'xi-api-key': self._cle, 'Accept': '*/*' if brut else 'application/json'}
        if type_:
            entetes['Content-Type'] = type_
        for essai in range(self._essais):
            try:
                statut, octets = self._transport(methode, API + chemin, entetes, corps)
            except OSError as e:
                if essai + 1 >= self._essais:
                    raise ErreurElevenLabs(f'ElevenLabs injoignable : {e}') from None
                self._attendre(2 ** (essai + 1))
                continue
            if 200 <= statut < 300:
                if brut:
                    return octets
                return json.loads(octets.decode('utf-8')) if octets else {}
            msg, code = message_erreur(statut, octets)
            if (statut == 429 or statut >= 500) and essai + 1 < self._essais:
                self._attendre(2 ** (essai + 1))
                continue
            if statut == 401:
                raise ErreurElevenLabs(f'clé ElevenLabs refusée (401) : {msg}', statut, code)
            if statut == 402 or code in ('quota_exceeded', 'insufficient_credits'):
                raise CreditsInsuffisants(f'crédits ElevenLabs insuffisants ({statut}) : {msg}. Autre moteur : '
                                          + AUTRES_MOTEURS, statut, code)
            raise ErreurElevenLabs(f'ElevenLabs {methode} {chemin.split("?")[0]} : HTTP {statut} : {msg}', statut, code)
        raise ErreurElevenLabs('ElevenLabs : trop d\'essais')  # pragma: no cover

    def abonnement(self):
        """L'abonnement, avec en plus 'restant' (crédits du mois) et 'remise' (date ISO de la remise à zéro)."""
        d = self.requete('GET', '/v1/user/subscription')
        limite, utilises = int(d.get('character_limit') or 0), int(d.get('character_count') or 0)
        d['restant'] = max(0, limite - utilises)
        r = d.get('next_character_count_reset_unix')
        d['remise'] = time.strftime('%Y-%m-%d', time.localtime(int(r))) if r else None
        return d

    def cloner(self, nom, fichiers, description=''):
        """Clonage instantané : fichiers = [chemins]. Rend le voice_id."""
        champs = {'name': nom}
        if description:
            champs['description'] = description
        parts = [('files', Path(f).name, Path(f).read_bytes(), type_audio(f)) for f in fichiers]
        corps, type_ = multipart(champs, parts)
        d = self.requete('POST', '/v1/voices/add', corps, type_)
        if not d.get('voice_id'):
            raise ErreurElevenLabs('ElevenLabs : clonage sans voice_id')
        return d['voice_id']

    def supprimer_voix(self, voice_id):
        self.requete('DELETE', f'/v1/voices/{voice_id}')

    def convertir(self, voice_id, octets, nom_fichier='morceau.flac', modele=MODELE_DEFAUT,
                  retirer_bruit=False, graine=None):
        """Un morceau (≤ 5 min) converti vers voice_id ; rend les octets MP3 44,1 kHz."""
        champs = {'model_id': modele, 'remove_background_noise': 'true' if retirer_bruit else 'false'}
        if graine is not None:
            champs['seed'] = str(int(graine))
        corps, type_ = multipart(champs, [('audio', nom_fichier, octets, type_audio(nom_fichier))])
        return self.requete('POST', f'/v1/voice-changer/{voice_id}?output_format={FORMAT_SORTIE}', corps, type_,
                            brut=True)


def type_audio(fichier):
    return {'.flac': 'audio/flac', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg',
            '.m4a': 'audio/mp4'}.get(Path(str(fichier)).suffix.lower(), 'application/octet-stream')


# ---------------------------------------------------------------- crédits

def estimer_credits(duree_s):
    """Crédits estimés pour convertir duree_s secondes (1 000 par minute, marge comprise)."""
    if duree_s <= 0:
        return 0
    n = max(1, math.ceil(duree_s / MORCEAU_S))
    return int(math.ceil((duree_s + (n - 1) * RECOUVREMENT_S) / 60.0 * CREDITS_PAR_MINUTE * (1 + MARGE)))


def verifier_budget(abonnement, credits):
    """Lève CreditsInsuffisants (en proposant un autre moteur) si le reste du mois ne couvre pas `credits`."""
    restant = int(abonnement.get('restant') or 0)
    if credits > restant:
        remise = abonnement.get('remise')
        raise CreditsInsuffisants(
            f'ElevenLabs : il faut environ {credits} crédits et il en reste {restant} ce mois-ci'
            + (f' (remise à zéro le {remise})' if remise else '') + f'. Autre moteur : {AUTRES_MOTEURS}.')
    return restant


def verifier_clonage(abonnement, deja_clonee=False):
    """Lève ErreurElevenLabs si l'offre n'autorise pas le clonage instantané ou s'il ne reste aucun emplacement."""
    if abonnement.get('can_use_instant_voice_cloning') is False:
        raise ErreurElevenLabs('ElevenLabs : cette offre n\'autorise pas le clonage instantané. Autre moteur : '
                               + AUTRES_MOTEURS)
    lim, pris = abonnement.get('voice_limit'), abonnement.get('voice_slots_used')
    if not deja_clonee and lim is not None and pris is not None and int(pris) >= int(lim):
        raise ErreurElevenLabs(f'ElevenLabs : les {lim} emplacements de voix sont pris ; en libérer un '
                               '(doubler --voix-retirer-elevenlabs VOIX, ou depuis le site ElevenLabs)')


# ---------------------------------------------------------------- conversion d'un fichier par morceaux

def _ff(*args):
    subprocess.run(['nice', '-n', '10', 'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *map(str, args)],
                   check=True, stdin=subprocess.DEVNULL)


def duree_echantillons(fichier, sr=SR):
    """Nombre d'échantillons à sr de l'audio (lu par ffprobe)."""
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                          'stream=duration_ts,sample_rate,duration', '-of', 'json', str(fichier)],
                         check=True, capture_output=True, text=True).stdout
    s = (json.loads(out).get('streams') or [{}])[0]
    n, f = int(s.get('duration_ts') or 0), int(s.get('sample_rate') or 0)
    if n and f:
        return int(round(n * sr / f))
    return int(round(float(s.get('duration') or 0) * sr))


def bornes_morceaux(duree_s, morceau_s=None, recouvrement_s=None):
    """[(début, durée)] : morceaux de morceau_s secondes, chacun prolongé de recouvrement_s sauf le dernier."""
    morceau_s = morceau_s or MORCEAU_S
    recouvrement_s = RECOUVREMENT_S if recouvrement_s is None else recouvrement_s
    n = max(1, math.ceil(duree_s / morceau_s - 1e-9))
    out = []
    for k in range(n):
        debut = k * morceau_s
        fin = min(duree_s, (k + 1) * morceau_s + (recouvrement_s if k + 1 < n else 0))
        out.append((debut, fin - debut))
    return out


def convertir_fichier(client, voice_id, entree, sortie, dossier, modele=MODELE_DEFAUT, ff=None, dire=print,
                      n_echantillons=None):
    """entree (audio) -> sortie (FLAC mono 44,1 kHz, même nombre d'échantillons), converti par ElevenLabs morceau
    par morceau (fondu enchaîné aux jointures). Rend {'morceaux', 'duree_s', 'credits_estimes'}."""
    ff = ff or _ff
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    n = n_echantillons or duree_echantillons(entree)
    duree = n / SR
    bornes = bornes_morceaux(duree)
    sorties = []
    for k, (debut, d) in enumerate(bornes):
        morceau = dossier / f'elevenlabs_entree_{k:02d}.flac'
        ff('-ss', f'{debut:.3f}', '-t', f'{d:.3f}', '-i', entree, '-ac', '1', '-ar', SR, '-c:a', 'flac', morceau)
        dire(f'ElevenLabs : morceau {k + 1}/{len(bornes)} ({d:.0f} s)')
        mp3 = client.convertir(voice_id, morceau.read_bytes(), morceau.name, modele)
        s = dossier / f'elevenlabs_sortie_{k:02d}.mp3'
        s.write_bytes(mp3)
        sorties.append(s)
    entrees = [a for s in sorties for a in ('-i', s)]
    fin = f'aresample={SR},aformat=channel_layouts=mono,apad=whole_len={n},atrim=end_sample={n}'
    if len(sorties) == 1:
        ff(*entrees, '-af', fin, '-ac', '1', '-c:a', 'flac', sortie)
    else:
        chaine, prec = [], '[0:a]'
        for k in range(1, len(sorties)):
            nom = f'[x{k}]'
            chaine.append(f'{prec}[{k}:a]acrossfade=d={RECOUVREMENT_S}:c1=tri:c2=tri{nom}')
            prec = nom
        chaine.append(f'{prec}{fin}[out]')
        ff(*entrees, '-filter_complex', ';'.join(chaine), '-map', '[out]', '-ac', '1', '-c:a', 'flac', sortie)
    return {'morceaux': len(bornes), 'duree_s': round(duree, 2), 'credits_estimes': estimer_credits(duree)}
