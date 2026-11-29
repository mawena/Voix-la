"""Application FastAPI de voix-la.mawena.cloud : comptes, voix, doublages, administration."""
import json
import re
import secrets
import unicodedata
import shutil
import subprocess
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import ClientDisconnect

from . import config as configuration
from . import securite as s
from .base import Base
from .chansons import CHANSONS, IDS as IDS_CHANSONS
from .travaux import COUT_PAR_DEFAUT, Travaux

ICI = Path(__file__).parent
NOM_VOIX = re.compile(r'^[a-z0-9][a-z0-9_-]{1,29}$')   # comme doubler.py (nom de dossier)


def nom_voix(texte):
    """« Charles Gamligo » → « charles-gamligo » : minuscules, sans accents, espaces en tirets."""
    t = unicodedata.normalize('NFKD', texte.strip().lower())
    t = ''.join(ch for ch in t if not unicodedata.combining(ch))
    return re.sub(r'\s+', '-', t)
EXT_MEDIA = {'.mp4', '.mkv', '.webm', '.mov', '.avi', '.mp3', '.wav', '.flac', '.m4a', '.ogg', '.opus'}
EXT_SON = {'.mp3', '.wav', '.flac', '.m4a', '.ogg', '.opus', '.webm', '.mp4'}
MAX_VOIX_MO = 50
# formats de prise chantée lus tels quels par affiner.py ; les autres (webm, mp4…) passent en wav
EXT_CHANT = {'.wav', '.flac', '.m4a', '.mp3', '.ogg', '.opus'}
TAILLE_MORCEAU = 8 * 1024 * 1024   # sous le client_max_body_size de nginx
ETATS = {'en_file': 'en file', 'en_cours': 'en cours', 'fini': 'fini', 'erreur': 'erreur', 'annule': 'annulé',
         'prete': 'prête'}


def creer(conf=None):
    conf = conf or configuration.charger()
    base = Base(conf.donnees / 'voix-la.sqlite')
    travaux = Travaux(conf, base)
    app = FastAPI(title='Voix-là', docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(SessionMiddleware, secret_key=conf.secret_session, session_cookie='voixla',
                       max_age=30 * 86400, same_site='lax', https_only=conf.url.startswith('https'))
    app.mount('/statique', StaticFiles(directory=ICI / 'statique'), name='statique')
    gabarits = Jinja2Templates(directory=ICI / 'gabarits')
    gabarits.env.globals.update(etats=ETATS, fournisseurs=conf.fournisseurs, inscription=conf.inscription)
    gabarits.env.filters['date'] = lambda t: time.strftime('%d/%m/%Y %H:%M', time.localtime(t)) if t else ''
    gabarits.env.filters['dollars'] = lambda x: f'{x or 0:.2f} $'.replace('.', ',')
    app.state.conf, app.state.base, app.state.travaux = conf, base, travaux

    # --- Outils ---
    def moi(req):
        cid = req.session.get('compte')
        c = base.compte(cid) if cid else None
        if c and c['bloque']:
            req.session.clear()
            return None
        return c

    def page(req, gabarit, code=200, **ctx):
        return gabarits.TemplateResponse(req, gabarit, {'moi': moi(req), 'csrf': s.jeton_csrf(req.session),
                                                    'message': req.session.pop('message', None), **ctx},
                                         status_code=code)

    def aller(url, message=None, req=None):
        if message and req is not None:
            req.session['message'] = message
        return RedirectResponse(url, status_code=303)

    def ouvrir_session(req, c):
        req.session.clear()
        req.session['compte'] = c['id']
        base.modifier_compte(c['id'], vu_le=time.time())

    def admin_auto(email):
        return email.lower() in conf.admins

    def envoyer_validation(c):
        j = base.nouveau_jeton(c['id'], 'valider', 3 * 86400)
        s.envoyer(conf, c['email'], 'Voix-là : confirmez votre adresse',
                  f"Bonjour,\n\nPour confirmer votre adresse et activer votre compte Voix-là, ouvrez ce lien "
                  f"(valable 3 jours) :\n\n{conf.url}/valider/{j}\n\nSi vous n'avez rien demandé, ignorez ce message.\n")

    class Refus(Exception):
        def __init__(self, reponse):
            self.reponse = reponse

    @app.exception_handler(Refus)
    async def _refus(req, e):
        return e.reponse

    def exiger(req, admin=False, csrf=None):
        c = moi(req)
        if not c:
            raise Refus(aller('/connexion'))
        if admin and not c['admin']:
            raise Refus(HTMLResponse('Réservé aux administrateurs.', 403))
        if csrf is not None and not s.csrf_ok(req.session, csrf):
            raise Refus(HTMLResponse('Jeton de formulaire expiré : rechargez la page.', 400))
        return c

    def verifier_csrf(req, csrf):
        if not s.csrf_ok(req.session, csrf):
            raise Refus(HTMLResponse('Jeton de formulaire expiré : rechargez la page.', 400))

    # --- Pages publiques ---
    @app.get('/', response_class=HTMLResponse)
    def accueil(req: Request):
        if moi(req):
            return aller('/tableau')
        return page(req, 'accueil.html')

    @app.get('/inscription', response_class=HTMLResponse)
    def inscription(req: Request):
        return page(req, 'inscription.html')

    @app.post('/inscription')
    def inscription_post(req: Request, email: str = Form(''), nom: str = Form(''), mot_de_passe: str = Form(''),
                         csrf: str = Form('')):
        verifier_csrf(req, csrf)
        email = email.strip().lower()
        if conf.inscription != 'libre' and not admin_auto(email):
            return page(req, 'inscription.html', 403, erreur='Les inscriptions sont fermées.')
        if not s.email_valide(email):
            return page(req, 'inscription.html', 400, erreur='Adresse e-mail invalide.', email=email, nom=nom)
        if len(mot_de_passe) < s.MDP_MIN:
            return page(req, 'inscription.html', 400, erreur=f'Mot de passe : {s.MDP_MIN} caractères au moins.',
                        email=email, nom=nom)
        c = base.compte_par_email(email)
        if c:
            # même réponse que pour une nouvelle adresse : on ne révèle pas qu'elle existe
            s.envoyer(conf, email, 'Voix-là : vous avez déjà un compte',
                      f"Bonjour,\n\nUn compte Voix-là existe déjà pour cette adresse. Connectez-vous sur {conf.url}/connexion"
                      f" ou choisissez « mot de passe oublié ».\n")
        else:
            cid = base.creer_compte(email, nom, s.hacher(mot_de_passe), admin=admin_auto(email))
            envoyer_validation(base.compte(cid))
        return page(req, 'info.html', titre='Vérifiez vos courriels',
                    texte=f'Un lien de confirmation a été envoyé à {email}. Ouvrez-le pour activer votre compte.')

    @app.get('/valider/{jeton}')
    def valider(req: Request, jeton: str):
        cid = base.prendre_jeton(jeton, 'valider')
        if not cid:
            return page(req, 'info.html', 400, titre='Lien expiré', texte='Ce lien n’est plus valable. Connectez-vous '
                        'pour en recevoir un nouveau.')
        base.modifier_compte(cid, email_valide=1)
        ouvrir_session(req, base.compte(cid))
        return aller('/tableau', 'Adresse confirmée : bienvenue sur Voix-là.', req)

    @app.get('/connexion', response_class=HTMLResponse)
    def connexion(req: Request):
        return page(req, 'connexion.html')

    @app.post('/connexion')
    def connexion_post(req: Request, email: str = Form(''), mot_de_passe: str = Form(''), csrf: str = Form('')):
        verifier_csrf(req, csrf)
        c = base.compte_par_email(email) if s.email_valide(email) else None
        if not c or not c['mot_de_passe'] or not s.verifier(mot_de_passe, c['mot_de_passe']):
            if not c:
                s.verifier(mot_de_passe, None)
            return page(req, 'connexion.html', 401, erreur='Adresse ou mot de passe incorrect.', email=email)
        if c['bloque']:
            return page(req, 'connexion.html', 403, erreur='Ce compte est bloqué.', email=email)
        if not c['email_valide']:
            envoyer_validation(c)
            return page(req, 'info.html', titre='Adresse à confirmer',
                        texte=f'Un nouveau lien de confirmation a été envoyé à {c["email"]}.')
        ouvrir_session(req, c)
        return aller('/tableau')

    @app.post('/deconnexion')
    def deconnexion(req: Request, csrf: str = Form('')):
        verifier_csrf(req, csrf)
        req.session.clear()
        return aller('/')

    @app.get('/oubli', response_class=HTMLResponse)
    def oubli(req: Request):
        return page(req, 'oubli.html')

    @app.post('/oubli')
    def oubli_post(req: Request, email: str = Form(''), csrf: str = Form('')):
        verifier_csrf(req, csrf)
        c = base.compte_par_email(email) if s.email_valide(email) else None
        if c and not c['bloque']:
            j = base.nouveau_jeton(c['id'], 'reinitialiser', 3600)
            s.envoyer(conf, c['email'], 'Voix-là : nouveau mot de passe',
                      f"Bonjour,\n\nPour choisir un nouveau mot de passe, ouvrez ce lien (valable 1 heure) :\n\n"
                      f"{conf.url}/reinitialiser/{j}\n\nSi vous n'avez rien demandé, ignorez ce message.\n")
        return page(req, 'info.html', titre='Vérifiez vos courriels',
                    texte='Si un compte existe pour cette adresse, un lien vient de lui être envoyé.')

    @app.get('/reinitialiser/{jeton}', response_class=HTMLResponse)
    def reinitialiser(req: Request, jeton: str):
        return page(req, 'reinitialiser.html', jeton=jeton)

    @app.post('/reinitialiser/{jeton}')
    def reinitialiser_post(req: Request, jeton: str, mot_de_passe: str = Form(''), csrf: str = Form('')):
        verifier_csrf(req, csrf)
        if len(mot_de_passe) < s.MDP_MIN:
            return page(req, 'reinitialiser.html', 400, jeton=jeton, erreur=f'{s.MDP_MIN} caractères au moins.')
        cid = base.prendre_jeton(jeton, 'reinitialiser')
        if not cid:
            return page(req, 'info.html', 400, titre='Lien expiré', texte='Demandez un nouveau lien.')
        base.modifier_compte(cid, mot_de_passe=s.hacher(mot_de_passe), email_valide=1)
        ouvrir_session(req, base.compte(cid))
        return aller('/tableau', 'Mot de passe changé.', req)

    # --- Google, Portier ---
    @app.get('/auth/{nom}')
    def auth(req: Request, nom: str):
        f = conf.fournisseurs.get(nom)
        if not f:
            return aller('/connexion')
        return RedirectResponse(s.debut_oidc(f, f'{conf.url}/auth/{nom}/retour', req.session), status_code=303)

    @app.get('/auth/{nom}/retour')
    async def auth_retour(req: Request, nom: str, code: str = '', state: str = ''):
        f = conf.fournisseurs.get(nom)
        if not f:
            return aller('/connexion')
        try:
            p = await s.fin_oidc(f, f'{conf.url}/auth/{nom}/retour', req.session, code, state)
        except (ValueError, OSError) as e:
            return page(req, 'connexion.html', 400, erreur=f'Connexion par {nom.capitalize()} impossible : {e}.')
        email = p['email'].strip().lower()
        sure = p.get('email_verified', nom == 'portier') in (True, 'true', 1)
        c = base.un(f'SELECT * FROM comptes WHERE {nom} = ?', p['sub'])
        if not c:
            c = base.compte_par_email(email)
            if c:
                if not sure:
                    return page(req, 'connexion.html', 400, erreur='Adresse non vérifiée par le fournisseur.')
                base.modifier_compte(c['id'], **{nom: p['sub']}, email_valide=1)   # lie le compte existant
            else:
                if conf.inscription != 'libre' and not admin_auto(email):
                    return page(req, 'connexion.html', 403, erreur='Les inscriptions sont fermées.')
                base.creer_compte(email, p.get('name') or '', email_valide=sure, admin=admin_auto(email),
                                  **{nom: p['sub']})
            c = base.un(f'SELECT * FROM comptes WHERE {nom} = ?', p['sub'])
        if c['bloque']:
            return page(req, 'connexion.html', 403, erreur='Ce compte est bloqué.')
        ouvrir_session(req, c)
        return aller('/tableau')

    # --- Tableau de bord ---
    @app.get('/tableau', response_class=HTMLResponse)
    def tableau(req: Request):
        c = exiger(req)
        voix = base.tous('SELECT * FROM voix WHERE compte = ? ORDER BY nom', c['id'])
        doublages = base.tous('SELECT * FROM doublages WHERE compte = ? AND supprime_le IS NULL ORDER BY id DESC LIMIT 50', c['id'])
        return page(req, 'tableau.html', voix=voix, doublages=doublages, restant=travaux.budget_restant(c['id']),
                    plafond=travaux.plafond_compte(c['id']),
                    depense=base.depense_du_mois(c['id']), taille_max=conf.taille_max_mo, duree_max=conf.duree_max_s,
                    positions={d['id']: travaux.position(d['id']) for d in doublages})

    @app.post('/compte')
    def compte_post(req: Request, nom: str = Form(''), mot_de_passe: str = Form(''), csrf: str = Form('')):
        c = exiger(req, csrf=csrf)
        champs = {'nom': nom.strip()[:80]}
        if mot_de_passe:
            if len(mot_de_passe) < s.MDP_MIN:
                return aller('/tableau', f'Mot de passe : {s.MDP_MIN} caractères au moins.', req)
            champs['mot_de_passe'] = s.hacher(mot_de_passe)
        base.modifier_compte(c['id'], **champs)
        return aller('/tableau', 'Compte mis à jour.', req)

    # --- Envois : contrôles et finalisation partagés par l'envoi classique et l'envoi par morceaux ---
    def _refus_voix(c, nom, nom_fichier):
        """Message d'erreur, ou None si la voix peut être créée."""
        if not NOM_VOIX.match(nom):
            return 'Nom de voix : 2 à 30 lettres, chiffres, - ou _ (sans accents ni majuscules).'
        if Path(nom_fichier or '').suffix.lower() not in EXT_SON:
            return 'Enregistrement : mp3, wav, flac, m4a, ogg, opus ou webm.'
        if base.un('SELECT 1 FROM voix WHERE compte = ? AND nom = ?', c['id'], nom):
            return f'La voix {nom} existe déjà.'
        if base.un('SELECT COUNT(*) FROM voix WHERE compte = ?', c['id'])[0] >= 10:
            return '10 voix au plus par compte.'
        return None

    def _refus_doublage(c, voix, nom_fichier):
        if not c['email_valide']:
            return 'Confirmez d’abord votre adresse e-mail.'
        if not base.un("SELECT 1 FROM voix WHERE compte = ? AND nom = ? AND etat = 'prete'", c['id'], voix):
            return 'Choisissez une de vos voix prêtes.'
        if Path(nom_fichier or '').suffix.lower() not in EXT_MEDIA:
            return 'Fichier : vidéo (mp4, mkv, webm, mov) ou son (mp3, wav, flac, m4a…).'
        if base.un("SELECT COUNT(*) FROM doublages WHERE compte = ? AND etat IN ('en_file', 'en_cours')",
                   c['id'])[0] >= 3:
            return '3 doublages au plus en attente par compte.'
        if travaux.budget_restant(c['id']) < COUT_PAR_DEFAUT:
            return 'Budget du mois atteint : réessayez le mois prochain.'
        return None

    def _finir_voix(c, nom, nom_fichier, source, chants=()):
        """Range l'enregistrement reçu (source) et les prises chantées éventuelles, puis met la voix en file.
        Renvoie le message pour l'utilisateur."""
        vid = base.faire("INSERT INTO voix (compte, nom, etat, cree_le) VALUES (?, ?, 'en_file', ?)", c['id'], nom,
                         time.time())
        dest = travaux.dossier_compte(c['id']) / 'enregistrements' / f'{vid}{Path(nom_fichier).suffix.lower()}'
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, dest, copy_function=shutil.copyfile)
        if chants:  # gardées jusqu'à ce que la voix soit prête (voir Travaux._voix)
            garde = dest.parent / f'{vid}-chant'
            garde.mkdir(exist_ok=True)
            for p in chants:
                shutil.move(p, garde / Path(p).name, copy_function=shutil.copyfile)
        travaux.ajouter_voix(vid)
        return f'Voix {nom} en préparation.'

    def _finir_doublage(c, voix, mode, nom_fichier, source):
        """Range la vidéo reçue (source), vérifie sa durée et met le doublage en file. Renvoie le message."""
        if mode not in ('auto', 'chant', 'parole'):
            mode = 'auto'
        ext = Path(nom_fichier).suffix.lower()
        titre = re.sub(r'[^\w .()-]', '_', Path(nom_fichier).stem)[:80] or 'video'
        did = base.faire('INSERT INTO doublages (compte, titre, fichier, voix, mode, etat, cout_estime_usd, cree_le) '
                         "VALUES (?, ?, ?, ?, ?, 'reception', ?, ?)", c['id'], titre, titre + ext, voix, mode,
                         COUT_PAR_DEFAUT, time.time())
        d = base.un('SELECT * FROM doublages WHERE id = ?', did)
        dd = travaux.dossier_doublage(d)
        dd.mkdir(parents=True, exist_ok=True)
        shutil.move(source, dd / d['fichier'], copy_function=shutil.copyfile)
        duree = _duree(dd / d['fichier'])
        if not duree or duree > conf.duree_max_s:
            shutil.rmtree(dd, ignore_errors=True)
            base.faire('DELETE FROM doublages WHERE id = ?', did)
            return 'Fichier illisible.' if not duree else f'Trop long : {conf.duree_max_s // 60} min au plus.'
        base.faire("UPDATE doublages SET etat = 'en_file' WHERE id = ?", did)
        travaux.ajouter_doublage(did)
        return f'« {titre} » est dans la file.'

    def _dossier_envois(c):
        # sur le disque local : le dossier des comptes peut être un stockage rclone, où chaque ajout
        # d'un morceau retélécharge et renvoie tout le fichier (envoi de plus en plus lent)
        d = conf.donnees / 'envois' / str(c['id'])
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _temporaire(c):
        return _dossier_envois(c) / f'direct-{secrets.token_hex(8)}'

    @app.post('/voix')
    async def voix_post(req: Request, nom: str = Form(''), enregistrement: UploadFile = File(...), csrf: str = Form('')):
        c = exiger(req, csrf=csrf)
        nom = nom_voix(nom)
        if refus := _refus_voix(c, nom, enregistrement.filename):
            return aller('/tableau', refus, req)
        tmp = _temporaire(c)
        if not await _recevoir(enregistrement, tmp, MAX_VOIX_MO):
            return aller('/tableau', f'Enregistrement trop lourd ({MAX_VOIX_MO} Mo au plus).', req)
        return aller('/tableau', _finir_voix(c, nom, enregistrement.filename, tmp), req)

    # --- Assistant de création de voix (parole guidée + prises chantées) ---
    @app.get('/voix/nouvelle', response_class=HTMLResponse)
    def voix_nouvelle(req: Request):
        exiger(req)
        return page(req, 'assistant.html', chansons=CHANSONS)

    @app.get('/assistant/chansons.json')
    def assistant_chansons():
        return {'chansons': CHANSONS}

    @app.post('/voix/assistant')
    async def voix_assistant(req: Request, nom: str = Form(''), csrf: str = Form(''),
                             parole: list[UploadFile] = File([]), chant: list[UploadFile] = File([]),
                             chant_chanson: list[str] = Form([])):
        c = exiger(req)

        def erreur(texte):
            return JSONResponse({'ok': False, 'erreur': texte}, 400)

        if not s.csrf_ok(req.session, csrf):
            return erreur('Jeton de formulaire expiré : rechargez la page.')
        nom = nom_voix(nom)
        if not parole:
            return erreur('Aucun enregistrement de parole reçu.')
        for f in [*parole, *chant]:
            if refus := _refus_voix(c, nom, f.filename or 'son.webm'):
                return erreur(refus)
        dossier = _dossier_envois(c) / f'assistant-{secrets.token_hex(8)}'
        dossier.mkdir(parents=True)
        try:
            reste = MAX_VOIX_MO * 2
            recus = []
            for i, f in enumerate([*parole, *chant]):
                dest = dossier / f'{i}{Path(f.filename or "son.webm").suffix.lower()}'
                if not await _recevoir(f, dest, reste):
                    return erreur(f'Enregistrements trop lourds ({MAX_VOIX_MO * 2} Mo au plus en tout).')
                reste -= dest.stat().st_size / (1024 * 1024)
                recus.append(dest)
            paroles, chants = recus[:len(parole)], recus[len(parole):]
            # toutes les prises de parole en un seul wav mono
            voix_wav = dossier / 'parole.wav'
            if not _vers_wav(paroles, voix_wav):
                return erreur('Enregistrement de parole illisible : réessayez.')
            # prises chantées : converties si affiner ne sait pas les lire, rangées à côté de l'enregistrement
            prises = []
            for n, src in enumerate(chants, 1):
                ident = chant_chanson[n - 1] if n <= len(chant_chanson) else ''
                ident = ident if ident in IDS_CHANSONS else 'libre'
                cible = dossier / f'4-chanson-{ident}-{n}{src.suffix if src.suffix in EXT_CHANT else ".wav"}'
                if src.suffix in EXT_CHANT:
                    src.rename(cible)
                elif not _vers_wav([src], cible):
                    continue
                prises.append(cible)
            message = _finir_voix(c, nom, 'assistant.wav', voix_wav, prises)
            return {'ok': True, 'message': message, 'redirection': '/tableau'}
        finally:
            shutil.rmtree(dossier, ignore_errors=True)

    @app.post('/voix/{vid}/supprimer')
    def voix_supprimer(req: Request, vid: int, csrf: str = Form('')):
        c = exiger(req, csrf=csrf)
        v = base.un('SELECT * FROM voix WHERE id = ? AND compte = ?', vid, c['id'])
        if v and v['etat'] != 'en_cours':
            base.faire('DELETE FROM voix WHERE id = ?', vid)
            shutil.rmtree(travaux.dossier_compte(c['id']) / 'donnees' / 'voix' / v['nom'], ignore_errors=True)
            shutil.rmtree(travaux.dossier_compte(c['id']) / 'enregistrements' / f'{vid}-chant', ignore_errors=True)
        return aller('/tableau')

    @app.post('/doublages')
    async def doublage_post(req: Request, voix: str = Form(''), mode: str = Form('auto'), media: UploadFile = File(...),
                            csrf: str = Form('')):
        c = exiger(req, csrf=csrf)
        if refus := _refus_doublage(c, voix, media.filename):
            return aller('/tableau', refus, req)
        tmp = _temporaire(c)
        if not await _recevoir(media, tmp, conf.taille_max_mo):
            return aller('/tableau', f'Fichier trop lourd ({conf.taille_max_mo} Mo au plus).', req)
        return aller('/tableau', _finir_doublage(c, voix, mode, media.filename, tmp), req)

    # --- Envoi par morceaux (avancement en temps réel, reprise après coupure) ---
    def _envoi(req, jeton):
        c = exiger(req)
        verifier_csrf(req, req.headers.get('x-csrf', ''))
        if not re.fullmatch(r'[0-9a-f]{32}', jeton):
            raise Refus(JSONResponse({'erreur': 'Envoi introuvable.'}, 404))
        dossier = _dossier_envois(c) / jeton
        try:
            meta = json.loads((dossier / 'meta.json').read_text())
        except (OSError, ValueError):
            raise Refus(JSONResponse({'erreur': 'Envoi introuvable ou expiré : recommencez.'}, 404))
        return c, dossier, meta

    def _recu(dossier):
        f = dossier / 'donnees'
        return f.stat().st_size if f.exists() else 0

    @app.post('/envois')
    async def envoi_debut(req: Request):
        c = exiger(req)
        verifier_csrf(req, req.headers.get('x-csrf', ''))
        try:
            m = await req.json()
            sorte, nom_fichier, taille = m['sorte'], str(m['nom_fichier'])[:255], int(m['taille'])
        except (ValueError, KeyError, TypeError):
            return JSONResponse({'erreur': 'Demande invalide.'}, 400)
        if sorte == 'voix':
            meta = {'nom': nom_voix(str(m.get('nom', '')))}
            refus, max_mo = _refus_voix(c, meta['nom'], nom_fichier), MAX_VOIX_MO
            trop = f'Enregistrement trop lourd ({MAX_VOIX_MO} Mo au plus).'
        elif sorte == 'doublage':
            meta = {'voix': str(m.get('voix', '')), 'mode': str(m.get('mode', 'auto'))}
            refus, max_mo = _refus_doublage(c, meta['voix'], nom_fichier), conf.taille_max_mo
            trop = f'Fichier trop lourd ({conf.taille_max_mo} Mo au plus).'
        else:
            return JSONResponse({'erreur': 'Demande invalide.'}, 400)
        if not refus and not 0 < taille <= max_mo * 1024 * 1024:
            refus = trop if taille > 0 else 'Fichier vide.'
        if refus:
            return JSONResponse({'erreur': refus}, 400)
        racine = _dossier_envois(c)
        for vieux in racine.iterdir():   # envois abandonnés depuis plus d'un jour
            if vieux.stat().st_mtime < time.time() - 86400:
                shutil.rmtree(vieux, ignore_errors=True) if vieux.is_dir() else vieux.unlink(missing_ok=True)
        jeton = secrets.token_hex(16)
        (racine / jeton).mkdir()
        meta.update(sorte=sorte, nom_fichier=nom_fichier, taille=taille)
        (racine / jeton / 'meta.json').write_text(json.dumps(meta))
        return JSONResponse({'jeton': jeton, 'morceau': TAILLE_MORCEAU})

    @app.get('/envois/{jeton}')
    def envoi_etat(req: Request, jeton: str):
        _, dossier, meta = _envoi(req, jeton)
        return JSONResponse({'recu': _recu(dossier), 'taille': meta['taille']})

    @app.put('/envois/{jeton}')
    async def envoi_morceau(req: Request, jeton: str):
        """Ajoute un morceau à partir de l'octet X-Debut ; 409 avec la position réelle si elle diffère."""
        _, dossier, meta = _envoi(req, jeton)
        try:
            debut = int(req.headers.get('x-debut', ''))
        except ValueError:
            return JSONResponse({'erreur': 'X-Debut manquant.'}, 400)
        recu = _recu(dossier)
        if debut != recu:
            return JSONResponse({'recu': recu}, 409)
        morceau = bytearray()
        try:
            async for bout in req.stream():   # morceau entier en mémoire, écrit seulement s'il est arrivé complet
                morceau += bout
                if len(morceau) > TAILLE_MORCEAU or recu + len(morceau) > meta['taille']:
                    return JSONResponse({'erreur': 'Morceau trop gros.'}, 413)
        except ClientDisconnect:   # connexion coupée : rien n'est écrit, le navigateur reprendra
            return Response(status_code=499)
        with open(dossier / 'donnees', 'ab') as f:
            f.write(morceau)
        return JSONResponse({'recu': recu + len(morceau)})

    @app.post('/envois/{jeton}/fin')
    def envoi_fin(req: Request, jeton: str):
        c, dossier, meta = _envoi(req, jeton)
        if _recu(dossier) != meta['taille']:
            return JSONResponse({'erreur': 'Envoi incomplet.', 'recu': _recu(dossier)}, 409)
        try:
            if meta['sorte'] == 'voix':
                refus = _refus_voix(c, meta['nom'], meta['nom_fichier'])
                message = refus or _finir_voix(c, meta['nom'], meta['nom_fichier'], dossier / 'donnees')
            else:
                refus = _refus_doublage(c, meta['voix'], meta['nom_fichier'])
                message = refus or _finir_doublage(c, meta['voix'], meta['mode'], meta['nom_fichier'],
                                                   dossier / 'donnees')
        finally:
            shutil.rmtree(dossier, ignore_errors=True)
        req.session['message'] = message
        return JSONResponse({'aller': '/tableau'})

    @app.delete('/envois/{jeton}')
    def envoi_annuler(req: Request, jeton: str):
        _, dossier, _ = _envoi(req, jeton)
        shutil.rmtree(dossier, ignore_errors=True)
        return JSONResponse({'ok': True})

    def _mien(req, did):
        c = exiger(req)
        d = base.un('SELECT * FROM doublages WHERE id = ?', did)
        if not d or (d['compte'] != c['id'] and not c['admin']):
            raise Refus(HTMLResponse('Introuvable.', 404))
        return d

    @app.get('/doublages/{did}/etat')
    def doublage_etat(req: Request, did: int):
        d = _mien(req, did)
        return JSONResponse({'etat': d['etat'], 'libelle': ETATS.get(d['etat'], d['etat']), 'message': d['message'],
                             'cout_usd': d['cout_usd'], 'position': travaux.position(did)})

    @app.get('/doublages/{did}/fichier')
    def doublage_fichier(req: Request, did: int):
        d = _mien(req, did)
        if d['etat'] != 'fini' or not d['sortie']:
            return HTMLResponse('Pas encore prêt.', 404)
        f = (travaux.dossier_doublage(d) / d['sortie']).resolve()
        if not f.is_relative_to(travaux.dossier_doublage(d).resolve()) or not f.is_file():
            return HTMLResponse('Introuvable.', 404)
        return FileResponse(f, filename=f'{d["titre"]} ({d["voix"]}){f.suffix}')

    @app.post('/doublages/{did}/annuler')
    def doublage_annuler(req: Request, did: int, csrf: str = Form('')):
        exiger(req, csrf=csrf)
        _mien(req, did)
        travaux.annuler(did)
        return aller('/tableau')

    @app.post('/doublages/{did}/supprimer')
    def doublage_supprimer(req: Request, did: int, csrf: str = Form('')):
        exiger(req, csrf=csrf)
        d = _mien(req, did)
        if d['etat'] in ('en_file', 'en_cours'):
            travaux.annuler(did)
        shutil.rmtree(travaux.dossier_doublage(d), ignore_errors=True)
        # la ligne reste (coût du mois) mais sans fichier
        base.faire("UPDATE doublages SET etat = CASE WHEN etat IN ('en_file', 'en_cours') THEN 'annule' ELSE etat END, "
                   "sortie = NULL, message = 'supprimé', supprime_le = ? WHERE id = ?", time.time(), did)
        return aller('/tableau')

    # --- Administration ---
    @app.get('/admin', response_class=HTMLResponse)
    def admin(req: Request):
        exiger(req, admin=True)
        comptes = base.tous('SELECT c.*, (SELECT COUNT(*) FROM doublages d WHERE d.compte = c.id) AS n FROM comptes c '
                            'ORDER BY c.id DESC')
        depenses = {c['id']: base.depense_du_mois(c['id']) for c in comptes}
        doublages = base.tous('SELECT d.*, c.email FROM doublages d JOIN comptes c ON c.id = d.compte '
                              'ORDER BY d.id DESC LIMIT 100')
        return page(req, 'admin.html', comptes=comptes, depenses=depenses, doublages=doublages,
                    total=base.depense_du_mois(), budget=conf.budget_mensuel_usd, budget_compte=conf.budget_compte_usd)

    @app.post('/admin/comptes/{cid}')
    def admin_compte(req: Request, cid: int, action: str = Form(''), budget: str = Form(''), csrf: str = Form('')):
        moi_ = exiger(req, admin=True, csrf=csrf)
        if cid == moi_['id'] and action in ('bloquer', 'retirer_admin', 'supprimer'):
            return aller('/admin', 'Pas sur votre propre compte.', req)
        if action == 'bloquer':
            base.modifier_compte(cid, bloque=1)
        elif action == 'debloquer':
            base.modifier_compte(cid, bloque=0)
        elif action == 'admin':
            base.modifier_compte(cid, admin=1)
        elif action == 'retirer_admin':
            base.modifier_compte(cid, admin=0)
        elif action == 'valider':
            base.modifier_compte(cid, email_valide=1)
        elif action == 'budget':
            try:
                base.modifier_compte(cid, budget_usd=float(budget.replace(',', '.')) if budget.strip() else None)
            except ValueError:
                return aller('/admin', 'Budget invalide.', req)
        elif action == 'supprimer':
            for d in base.tous("SELECT id FROM doublages WHERE compte = ? AND etat IN ('en_file', 'en_cours')", cid):
                travaux.annuler(d['id'])
            base.faire('DELETE FROM comptes WHERE id = ?', cid)
            shutil.rmtree(conf.donnees / 'comptes' / str(cid), ignore_errors=True)
            shutil.rmtree(conf.donnees / 'envois' / str(cid), ignore_errors=True)
        return aller('/admin')

    return app


async def _recevoir(fichier, dest, max_mo):
    """Copie l'envoi par morceaux ; False (et rien sur le disque) s'il dépasse max_mo."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    n, limite = 0, max_mo * 1024 * 1024
    with open(dest, 'wb') as f:
        while morceau := await fichier.read(1024 * 1024):
            n += len(morceau)
            if n > limite:
                f.close()
                dest.unlink(missing_ok=True)
                return False
            f.write(morceau)
    return True


def _vers_wav(sources, dest):
    """Met bout à bout les sources (n'importe quel format lu par ffmpeg) en un wav mono 44,1 kHz."""
    entrees = [a for src in sources for a in ('-i', str(src))]
    filtre = ''.join(f'[{i}:a]' for i in range(len(sources))) + f'concat=n={len(sources)}:v=0:a=1[s]'
    try:
        r = subprocess.run(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-y', *entrees, '-filter_complex', filtre,
                            '-map', '[s]', '-ac', '1', '-ar', '44100', str(dest)],
                           capture_output=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and dest.exists() and dest.stat().st_size > 44


def _duree(chemin):
    try:
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', str(chemin)],
                           capture_output=True, text=True, timeout=30)
        return float(json.loads(r.stdout)['format']['duration'])
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return None
