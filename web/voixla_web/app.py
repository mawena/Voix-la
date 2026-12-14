"""Application FastAPI de voix-la.mawena.cloud : comptes, voix, doublages, administration."""
import json
import re
import secrets
import unicodedata
import shutil
import subprocess
import time
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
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
APPLI = 'voixla://connexion'
ETAPES = {'attente': 'Attente du calcul', 'envoi': 'Envoi au calcul', 'extraction': 'Extraction du son',
          'kaggle': 'Calcul (séparation et voix)', 'rapatriement': 'Récupération', 'mix': 'Mixage',
          'video': 'Montage vidéo'}


def duree_lisible(s):
    """312 → « 5 min 12 s », 3720 → « 1 h 02 min »."""
    if s is None:
        return ''
    s = int(round(s))
    if s < 60:
        return f'{s} s'
    if s < 3600:
        return f'{s // 60} min {s % 60:02d} s'
    return f'{s // 3600} h {s % 3600 // 60:02d} min'
   # retour vers l'appli Android après Google ou Portier
# Pages publiques indexables (les autres reçoivent noindex) et en-têtes de sécurité
INDEXABLES = ('/', '/connexion', '/inscription', '/mentions-legales', '/confidentialite', '/cgu')
PREFIXES_INDEXABLES = ('/statique/', '/robots.txt', '/sitemap.xml', '/site.webmanifest', '/favicon.ico',
                       '/apple-touch-icon.png')
STATS = 'https://stats.mawena.cloud'
CSP = ("default-src 'self'; script-src 'self' " + STATS + "; style-src 'self'; style-src-attr 'unsafe-inline'; "
       "img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self'; connect-src 'self' " + STATS + "; "
       "manifest-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'self'; "
       "form-action 'self'; object-src 'none'")
ENTETES = {'Content-Security-Policy': CSP, 'X-Content-Type-Options': 'nosniff',
           'Referrer-Policy': 'strict-origin-when-cross-origin', 'X-Frame-Options': 'DENY',
           'Permissions-Policy': 'camera=(), microphone=(self), geolocation=(), interest-cohort=()'}
# Limitation de débit par IP : (nombre d'essais, fenêtre en secondes)
LIMITES = {'connexion': (10, 15 * 60), 'inscription': (5, 3600), 'oubli': (5, 3600)}


class Limiteur:
    """Compteur glissant en mémoire, par (type, IP). Suffit pour un seul processus uvicorn."""
    def __init__(self, limites):
        self.limites, self.essais = limites, defaultdict(deque)

    def attente(self, type_, ip):
        """0 si l'essai est permis (et compté), sinon le nombre de secondes à attendre."""
        n, fenetre = self.limites[type_]
        maintenant = time.monotonic()
        q = self.essais[(type_, ip)]
        while q and q[0] <= maintenant - fenetre:
            q.popleft()
        if len(q) >= n:
            return int(q[0] + fenetre - maintenant) + 1
        q.append(maintenant)
        if len(self.essais) > 10000:   # ménage des IP silencieuses
            for k in [k for k, v in self.essais.items() if not v]:
                del self.essais[k]
        return 0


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
    limiteur = Limiteur(LIMITES)

    @app.middleware('http')
    async def entetes(req, appel):
        rep = await appel(req)
        for k, v in ENTETES.items():
            rep.headers.setdefault(k, v)
        chemin = req.url.path
        if chemin not in INDEXABLES and not chemin.startswith(PREFIXES_INDEXABLES):
            rep.headers['X-Robots-Tag'] = 'noindex, nofollow'
        return rep
    gabarits = Jinja2Templates(directory=ICI / 'gabarits')
    gabarits.env.globals.update(etats=ETATS, fournisseurs=conf.fournisseurs, inscription=conf.inscription)
    gabarits.env.filters['date'] = lambda t: time.strftime('%d/%m/%Y %H:%M', time.localtime(t)) if t else ''
    gabarits.env.filters['duree'] = duree_lisible
    gabarits.env.filters['etape'] = lambda n: ETAPES.get(n, n)
    gabarits.env.filters['dollars'] = lambda x: f'{x or 0:.2f} $'.replace('.', ',')
    app.state.conf, app.state.base, app.state.travaux = conf, base, travaux

    # --- Outils ---
    def moi(req):
        entete = req.headers.get('authorization', '')
        bearer = entete[:7].lower() == 'bearer '
        if bearer or req.url.path.startswith('/api/'):   # appli : jeton seul, sans cookie ni CSRF
            req.state.api = True
            req.state.jeton = entete[7:].strip() if bearer else ''
            c = base.compte_par_jeton_api(req.state.jeton) if req.state.jeton else None
            return None if c and c['bloque'] else c
        cid = req.session.get('compte')
        c = base.compte(cid) if cid else None
        if c and c['bloque']:
            req.session.clear()
            return None
        return c

    def page(req, gabarit, code=200, **ctx):
        return gabarits.TemplateResponse(req, gabarit, {'moi': moi(req), 'csrf': s.jeton_csrf(req.session),
                                                    'message': req.session.pop('message', None),
                                                    'apk': apk_android().is_file(),
                                                    'indexable': code == 200 and req.url.path in INDEXABLES, **ctx},
                                         status_code=code)

    def trop_vite(req, type_):
        """Réponse 429 si l'IP dépasse la limite de ce type d'essai, sinon None."""
        attente = limiteur.attente(type_, req.client.host if req.client else '?')
        if not attente:
            return None
        texte = 'Trop d’essais depuis cette adresse : réessayez dans quelques minutes.'
        if req.url.path.startswith('/api/'):
            r = JSONResponse({'erreur': texte}, 429)
        else:
            r = page(req, 'erreur.html', 429, titre='Trop d’essais', texte=texte, code_erreur=429)
        r.headers['Retry-After'] = str(attente)
        return r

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

    def par_api(req):
        return getattr(req.state, 'api', False)

    def csrf_ok(req, csrf):
        # avec un jeton Bearer, pas de cookie : une autre page ne peut pas agir à la place de l'utilisateur
        return par_api(req) or s.csrf_ok(req.session, csrf)

    TITRES = {400: 'Demande invalide', 401: 'Connexion requise', 403: 'Accès refusé', 404: 'Page introuvable',
              405: 'Action impossible', 413: 'Fichier trop lourd', 429: 'Trop d’essais', 500: 'Erreur du serveur'}

    def refus(req, texte, code):
        if par_api(req):
            return JSONResponse({'erreur': texte}, code)
        return page(req, 'erreur.html', code, titre=TITRES.get(code, 'Erreur'), texte=texte, code_erreur=code)

    @app.exception_handler(StarletteHTTPException)
    async def _http(req, e):
        texte = {404: 'Cette page n’existe pas ou a été déplacée.',
                 405: 'Cette action n’est pas possible à cette adresse.'}.get(e.status_code, str(e.detail))
        if req.url.path.startswith('/api/') or req.url.path.startswith('/statique/'):
            r = JSONResponse({'erreur': texte}, e.status_code) if req.url.path.startswith('/api/') \
                else Response(texte, e.status_code, media_type='text/plain; charset=utf-8')
        else:
            r = page(req, 'erreur.html', e.status_code, titre=TITRES.get(e.status_code, 'Erreur'), texte=texte,
                     code_erreur=e.status_code)
        for k, v in (e.headers or {}).items():
            r.headers[k] = v
        return r

    @app.exception_handler(Exception)
    async def _erreur(req, e):
        texte = 'Un problème est survenu de notre côté. Réessayez dans un instant.'
        if req.url.path.startswith('/api/'):
            return JSONResponse({'erreur': texte}, 500)
        try:
            return page(req, 'erreur.html', 500, titre='Erreur du serveur', texte=texte, code_erreur=500)
        except Exception:
            return HTMLResponse(texte, 500)

    # --- Pages légales, robots, plan du site, icônes ---
    @app.get('/mentions-legales', response_class=HTMLResponse)
    def mentions_legales(req: Request):
        return page(req, 'mentions-legales.html')

    @app.get('/confidentialite', response_class=HTMLResponse)
    def confidentialite(req: Request):
        return page(req, 'confidentialite.html')

    @app.get('/cgu', response_class=HTMLResponse)
    def cgu(req: Request):
        return page(req, 'cgu.html')

    @app.get('/robots.txt')
    def robots():
        texte = ('User-agent: *\nAllow: /$\nAllow: /connexion\nAllow: /inscription\nAllow: /mentions-legales\n'
                 'Allow: /confidentialite\nAllow: /cgu\nAllow: /statique/\nAllow: /sitemap.xml\nDisallow: /\n\n'
                 f'Sitemap: {conf.url}/sitemap.xml\n')
        return Response(texte, media_type='text/plain; charset=utf-8')

    @app.get('/sitemap.xml')
    def sitemap():
        urls = ''.join(f'<url><loc>{conf.url}{c}</loc></url>' for c in INDEXABLES)
        return Response('<?xml version="1.0" encoding="UTF-8"?>'
                        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                        media_type='application/xml')

    for chemin, fichier, type_ in (('/site.webmanifest', 'site.webmanifest', 'application/manifest+json'),
                                   ('/favicon.ico', 'favicon.ico', 'image/x-icon'),
                                   ('/apple-touch-icon.png', 'apple-touch-icon.png', 'image/png')):
        def servir(fichier=fichier, type_=type_):
            return FileResponse(ICI / 'statique' / fichier, media_type=type_,
                                headers={'Cache-Control': 'public, max-age=604800'})
        app.add_api_route(chemin, servir, methods=['GET', 'HEAD'], include_in_schema=False)

    def exiger(req, admin=False, csrf=None):
        c = moi(req)
        if not c:
            raise Refus(JSONResponse({'erreur': 'Connexion expirée : reconnectez-vous.'}, 401) if par_api(req)
                        else aller('/connexion'))
        if admin and not c['admin']:
            raise Refus(refus(req, 'Réservé aux administrateurs.', 403))
        if csrf is not None and not csrf_ok(req, csrf):
            raise Refus(refus(req, 'Jeton de formulaire expiré : rechargez la page.', 400))
        return c

    def verifier_csrf(req, csrf):
        if not csrf_ok(req, csrf):
            raise Refus(refus(req, 'Jeton de formulaire expiré : rechargez la page.', 400))

    # --- Pages publiques ---
    def apk_android():
        return conf.donnees / 'android' / 'voix-la.apk'

    @app.get('/android')
    def android(req: Request):
        """APK de l'appli Android (déposé dans <données>/android/voix-la.apk à chaque release)."""
        f = apk_android()
        if not f.is_file():
            return page(req, 'erreur.html', 404, titre='Appli Android', code_erreur=404,
                        texte='L’appli Android n’est pas encore disponible.')
        return FileResponse(f, media_type='application/vnd.android.package-archive', filename='voix-la.apk',
                            headers={'Cache-Control': 'no-cache'})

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
                         csrf: str = Form(''), site_web: str = Form('')):
        verifier_csrf(req, csrf)
        email = email.strip().lower()
        if site_web:   # pot de miel rempli : un robot ; on fait semblant de réussir
            return page(req, 'info.html', titre='Vérifiez vos courriels',
                        texte=f'Un lien de confirmation a été envoyé à {email}. Ouvrez-le pour activer votre compte.')
        if (r := trop_vite(req, 'inscription')):
            return r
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
    def connexion_post(req: Request, email: str = Form(''), mot_de_passe: str = Form(''), csrf: str = Form(''),
                       site_web: str = Form('')):
        verifier_csrf(req, csrf)
        if site_web:   # pot de miel : un robot
            return page(req, 'connexion.html', 401, erreur='Adresse ou mot de passe incorrect.', email=email)
        if (r := trop_vite(req, 'connexion')):
            return r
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
    def oubli_post(req: Request, email: str = Form(''), csrf: str = Form(''), site_web: str = Form('')):
        verifier_csrf(req, csrf)
        if not site_web and (r := trop_vite(req, 'oubli')):
            return r
        c = base.compte_par_email(email) if s.email_valide(email) and not site_web else None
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
        req.session.pop('api_appareil', None)
        return RedirectResponse(s.debut_oidc(f, f'{conf.url}/auth/{nom}/retour', req.session), status_code=303)

    @app.get('/auth/{nom}/retour')
    async def auth_retour(req: Request, nom: str, code: str = '', state: str = ''):
        f = conf.fournisseurs.get(nom)
        if not f:
            return aller('/connexion')
        appareil = req.session.pop('api_appareil', None)   # connexion demandée par l'appli

        def echec(code, erreur):
            if appareil is not None:
                return RedirectResponse(f'{APPLI}?{urlencode({"erreur": erreur})}', status_code=303)
            return page(req, 'connexion.html', code, erreur=erreur)

        try:
            p = await s.fin_oidc(f, f'{conf.url}/auth/{nom}/retour', req.session, code, state)
        except (ValueError, OSError) as e:
            return echec(400, f'Connexion par {nom.capitalize()} impossible : {e}.')
        email = p['email'].strip().lower()
        sure = p.get('email_verified', nom == 'portier') in (True, 'true', 1)
        c = base.un(f'SELECT * FROM comptes WHERE {nom} = ?', p['sub'])
        if not c:
            c = base.compte_par_email(email)
            if c:
                if not sure:
                    return echec(400, 'Adresse non vérifiée par le fournisseur.')
                base.modifier_compte(c['id'], **{nom: p['sub']}, email_valide=1)   # lie le compte existant
            else:
                if conf.inscription != 'libre' and not admin_auto(email):
                    return echec(403, 'Les inscriptions sont fermées.')
                base.creer_compte(email, p.get('name') or '', email_valide=sure, admin=admin_auto(email),
                                  **{nom: p['sub']})
            c = base.un(f'SELECT * FROM comptes WHERE {nom} = ?', p['sub'])
        if c['bloque']:
            return echec(403, 'Ce compte est bloqué.')
        if appareil is not None:
            jeton = base.nouveau_jeton_api(c['id'], appareil or nom)
            base.modifier_compte(c['id'], vu_le=time.time())
            return RedirectResponse(f'{APPLI}?{urlencode({"jeton": jeton})}', status_code=303)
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
                    positions={d['id']: travaux.position(d['id']) for d in doublages},
                    etapes={d['id']: etapes_de(d['id']) for d in doublages},
                    durees={d['id']: duree_de(d) for d in doublages},
                    restes={d['id']: reste_de(d) for d in doublages})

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
        """Range la vidéo reçue (source), vérifie sa durée et met le doublage en file.
        Renvoie (message, id du doublage ou None s'il est refusé)."""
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
            return ('Fichier illisible.' if not duree else f'Trop long : {conf.duree_max_s // 60} min au plus.'), None
        base.faire("UPDATE doublages SET etat = 'en_file' WHERE id = ?", did)
        travaux.ajouter_doublage(did)
        return f'« {titre} » est dans la file.', did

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

        if not csrf_ok(req, csrf):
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

    @app.get('/voix/{vid}/reference')
    def voix_reference(req: Request, vid: int):
        c = exiger(req)
        v = base.un('SELECT * FROM voix WHERE id = ? AND compte = ?', vid, c['id'])
        f = travaux.dossier_compte(c['id']) / 'donnees' / 'voix' / v['nom'] / 'reference.wav' if v else None
        if not f or not f.is_file():
            return Response(status_code=404)
        return FileResponse(f, media_type='audio/wav', content_disposition_type='inline')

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
        return aller('/tableau', _finir_doublage(c, voix, mode, media.filename, tmp)[0], req)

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
        did = None
        try:
            if meta['sorte'] == 'voix':
                non = _refus_voix(c, meta['nom'], meta['nom_fichier'])
                message = non or _finir_voix(c, meta['nom'], meta['nom_fichier'], dossier / 'donnees')
            else:
                non = _refus_doublage(c, meta['voix'], meta['nom_fichier'])
                message, did = (non, None) if non else _finir_doublage(c, meta['voix'], meta['mode'],
                                                                       meta['nom_fichier'], dossier / 'donnees')
                non = non or (message if did is None else None)
        finally:
            shutil.rmtree(dossier, ignore_errors=True)
        if not par_api(req):
            req.session['message'] = message
        return JSONResponse({'ok': not non, 'message': message, 'doublage': did, 'aller': '/tableau'},
                            400 if non and par_api(req) else 200)

    @app.delete('/envois/{jeton}')
    def envoi_annuler(req: Request, jeton: str):
        _, dossier, _ = _envoi(req, jeton)
        shutil.rmtree(dossier, ignore_errors=True)
        return JSONResponse({'ok': True})

    def _mien(req, did):
        c = exiger(req)
        d = base.un('SELECT * FROM doublages WHERE id = ?', did)
        if not d or (d['compte'] != c['id'] and not c['admin']):
            raise Refus(refus(req, 'Introuvable.', 404))
        return d

    def fichiers_resultat(d):
        """Fichiers rendus à côté du résultat principal (même nom) : mp4, mp3, paroles lrc."""
        if d['etat'] != 'fini' or not d['sortie']:
            return {}
        dossier = travaux.dossier_doublage(d).resolve()
        base_ = (dossier / d['sortie']).resolve().with_suffix('')
        if not base_.is_relative_to(dossier):
            return {}
        return {ext: f for ext in ('mp4', 'mp3', 'lrc') if (f := base_.with_name(base_.name + '.' + ext)).is_file()}

    PISTES = {'original': 'Original', 'beat': 'Beat seul', 'voix': 'Ma voix seule', 'voix_origine': "Voix d'origine"}

    def pistes_resultat(d):
        """Pistes séparées laissées par doubler.py dans travail/ : original, beat, voix convertie, voix d'origine."""
        f = next(iter(fichiers_resultat(d).values()), None)
        if not f:
            return {}
        t = f.parent / 'travail'
        if not t.is_dir():
            return {}
        convertie = None
        for sous in sorted(x for x in t.iterdir() if x.is_dir()):
            convertie = next((c for c in (sous / 'reverb_voix_convertie.wav', sous / 'voix_convertie.wav') if c.is_file()), None)
            if convertie:
                break
        pistes = {'original': t / 'original.wav', 'beat': t / 'instrumental.wav', 'voix': convertie,
                  'voix_origine': t / 'voix_source.wav'}
        return {n: c for n, c in pistes.items() if c and c.is_file()}

    @app.get('/doublages/{did}/piste/{nom}')
    def doublage_piste(req: Request, did: int, nom: str, telecharger: int = 0):
        d = _mien(req, did)
        f = pistes_resultat(d).get(nom)
        if not f:
            return refus(req, 'Introuvable.', 404)
        return FileResponse(f, media_type='audio/wav', filename=f'{d["titre"]} - {PISTES[nom]}.wav',
                            content_disposition_type='attachment' if telecharger else 'inline')

    @app.get('/doublages/{did}', response_class=HTMLResponse)
    def doublage_page(req: Request, did: int):
        d = _mien(req, did)
        fichiers = fichiers_resultat(d)
        journal = ''
        j = travaux.dossier_doublage(d) / 'journal.txt'
        if j.is_file():
            with open(j, 'rb') as f:
                f.seek(max(0, j.stat().st_size - 20000))
                journal = f.read().decode('utf-8', 'replace')
        return page(req, 'doublage.html', d=d, fichiers=fichiers, pistes={n: PISTES[n] for n in pistes_resultat(d)},
                    etapes=etapes_de(did), duree=duree_de(d), reste=reste_de(d),
                    journal=journal, relancable=relancable(d), position=travaux.position(did) if d['etat'] == 'en_file' else None)

    @app.get('/doublages/{did}/fichier/{ext}')
    def doublage_fichier_sorte(req: Request, did: int, ext: str):
        d = _mien(req, did)
        f = fichiers_resultat(d).get(ext)
        if not f:
            return refus(req, 'Introuvable.', 404)
        if ext == 'lrc':
            return FileResponse(f, media_type='text/plain; charset=utf-8', filename=f'{d["titre"]} ({d["voix"]}).lrc',
                                content_disposition_type='inline')
        return FileResponse(f, filename=f'{d["titre"]} ({d["voix"]}).{ext}')

    @app.get('/doublages/{did}/etat')
    def doublage_etat(req: Request, did: int):
        d = _mien(req, did)
        etapes = etapes_de(did)
        courante = next((e for e in reversed(etapes) if e['fin'] is None), None)
        return JSONResponse({'etat': d['etat'], 'libelle': ETATS.get(d['etat'], d['etat']), 'message': d['message'],
                             'cout_usd': d['cout_usd'], 'position': travaux.position(did), 'duree_s': duree_de(d),
                             'reste_s': reste_de(d), 'etape': ETAPES.get(courante['nom'], courante['nom']) if courante else None,
                             'etape_s': courante['duree_s'] if courante else None})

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

    def relancable(d):
        """Un doublage en erreur ou annulé peut repartir tant que sa vidéo d'origine est là."""
        return (d['etat'] in ('erreur', 'annule') and not d['supprime_le']
                and (travaux.dossier_doublage(d) / d['fichier']).is_file())

    @app.post('/doublages/{did}/relancer')
    def doublage_relancer(req: Request, did: int, csrf: str = Form('')):
        c = exiger(req, csrf=csrf)
        d = _mien(req, did)
        if not relancable(d):
            return refus(req, 'Ce doublage ne peut pas être relancé (vidéo d’origine absente ?).', 409)
        if non := _refus_doublage(c, d['voix'], d['fichier']):
            return refus(req, non, 400)
        base.faire("DELETE FROM etapes WHERE doublage = ?", did)
        base.faire("UPDATE doublages SET etat = 'en_file', message = NULL, debut = NULL, fin = NULL, cout_usd = NULL "
                   "WHERE id = ?", did)
        travaux.ajouter_doublage(did)
        return aller(f'/doublages/{did}', 'Doublage relancé.', req)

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

    # --- API de l'appli Android (docs/api.md) ---
    def compte_json(c):
        return {'id': c['id'], 'email': c['email'], 'nom': c['nom'] or '', 'admin': bool(c['admin'])}

    def etapes_de(did):
        maintenant = time.time()
        return [{'nom': e['nom'], 'debut': e['debut'], 'fin': e['fin'],
                 'duree_s': round((e['fin'] or maintenant) - e['debut'], 1)}
                for e in base.tous('SELECT * FROM etapes WHERE doublage = ? ORDER BY rowid', did)]

    def duree_de(d):
        return round((d['fin'] or time.time()) - d['debut'], 1) if d['debut'] else None

    def reste_de(d):
        """Temps restant estimé (s) d'un doublage en file ou en cours : durée attendue, d'après le rapport
        durée / coût estimé des 20 derniers doublages finis (la durée suit la longueur de la vidéo), moins le temps écoulé."""
        if d['etat'] not in ('en_file', 'en_cours') or not d['cout_estime_usd']:
            return None
        rapports = sorted(r['duree'] / r['cout'] for r in base.tous(
            "SELECT fin - debut AS duree, cout_estime_usd AS cout FROM doublages WHERE etat = 'fini' AND debut IS NOT NULL"
            " AND fin IS NOT NULL AND cout_estime_usd > 0 ORDER BY id DESC LIMIT 20"))
        if len(rapports) < 3:
            return None
        attendu = rapports[len(rapports) // 2] * d['cout_estime_usd']
        return round(max(0.0, attendu - (duree_de(d) or 0)), 0)

    def doublage_json(d):
        duree = duree_de(d)
        pret = d['etat'] == 'fini' and bool(d['sortie'])
        return {'id': d['id'], 'titre': d['titre'], 'voix': d['voix'], 'mode': d['mode'], 'etat': d['etat'],
                'libelle': ETATS.get(d['etat'], d['etat']), 'message': d['message'],
                'position': travaux.position(d['id']) if d['etat'] == 'en_file' else None,
                'cout_estime_usd': d['cout_estime_usd'], 'cout_usd': d['cout_usd'], 'cree_le': d['cree_le'],
                'debut': d['debut'], 'fin': d['fin'], 'duree_s': duree, 'reste_s': reste_de(d), 'etapes': etapes_de(d['id']),
                'pret': pret, 'fichier': f'/doublages/{d["id"]}/fichier' if pret else None,
                'extension': Path(d['sortie']).suffix if pret else None}

    def api_erreur(texte, code=400):
        return JSONResponse({'erreur': texte}, code)

    @app.post('/api/v1/connexion')
    async def api_connexion(req: Request):
        if (r := trop_vite(req, 'connexion')):
            return r
        try:
            m = await req.json()
            email, mdp, appareil = str(m['email']).strip().lower(), str(m['mot_de_passe']), str(m.get('appareil', ''))
        except (ValueError, KeyError, TypeError):
            return api_erreur('Demande invalide.')
        c = base.compte_par_email(email) if s.email_valide(email) else None
        if not c or not c['mot_de_passe'] or not s.verifier(mdp, c['mot_de_passe']):
            if not c:
                s.verifier(mdp, None)
            return api_erreur('Adresse ou mot de passe incorrect.', 401)
        if c['bloque']:
            return api_erreur('Ce compte est bloqué.', 403)
        if not c['email_valide']:
            envoyer_validation(c)
            return api_erreur(f'Adresse à confirmer : un lien vient d’être envoyé à {c["email"]}.', 403)
        base.modifier_compte(c['id'], vu_le=time.time())
        return {'jeton': base.nouveau_jeton_api(c['id'], appareil), 'compte': compte_json(c)}

    @app.get('/api/v1/auth/{nom}')
    def api_auth(req: Request, nom: str, appareil: str = ''):
        f = conf.fournisseurs.get(nom)
        if not f:
            return RedirectResponse(f'{APPLI}?{urlencode({"erreur": "Fournisseur inconnu."})}', status_code=303)
        req.session['api_appareil'] = appareil[:60]
        return RedirectResponse(s.debut_oidc(f, f'{conf.url}/auth/{nom}/retour', req.session), status_code=303)

    @app.post('/api/v1/deconnexion')
    def api_deconnexion(req: Request):
        exiger(req)
        if par_api(req):
            base.revoquer_jeton_api(req.state.jeton)
        return {'ok': True}

    @app.get('/api/v1/moi')
    def api_moi(req: Request):
        c = exiger(req)
        return {'compte': compte_json(c),
                'budget': {'restant': travaux.budget_restant(c['id']), 'plafond': travaux.plafond_compte(c['id']),
                           'depense': base.depense_du_mois(c['id'])},
                'limites': {'taille_max_mo': conf.taille_max_mo, 'duree_max_s': conf.duree_max_s,
                            'morceau': TAILLE_MORCEAU, 'max_voix': 10, 'max_attente': 3, 'max_voix_mo': MAX_VOIX_MO},
                'fournisseurs': list(conf.fournisseurs)}

    @app.get('/api/v1/voix')
    def api_voix(req: Request):
        c = exiger(req)
        return {'voix': [{'id': v['id'], 'nom': v['nom'], 'etat': v['etat'], 'libelle': ETATS.get(v['etat'], v['etat']),
                          'message': v['message'], 'cree_le': v['cree_le']}
                         for v in base.tous('SELECT * FROM voix WHERE compte = ? ORDER BY id DESC', c['id'])]}

    @app.delete('/api/v1/voix/{vid}')
    def api_voix_supprimer(req: Request, vid: int):
        c = exiger(req)
        v = base.un('SELECT * FROM voix WHERE id = ? AND compte = ?', vid, c['id'])
        if not v:
            return api_erreur('Introuvable.', 404)
        if v['etat'] == 'en_cours':
            return api_erreur('Voix en préparation : attendez la fin.', 409)
        voix_supprimer(req, vid)
        return {'ok': True}

    @app.get('/api/v1/doublages')
    def api_doublages(req: Request):
        c = exiger(req)
        return {'doublages': [doublage_json(d) for d in base.tous(
            'SELECT * FROM doublages WHERE compte = ? AND supprime_le IS NULL ORDER BY id DESC LIMIT 50', c['id'])]}

    @app.get('/api/v1/doublages/{did}')
    def api_doublage(req: Request, did: int):
        d = _mien(req, did)
        if d['supprime_le']:
            return api_erreur('Introuvable.', 404)
        return doublage_json(d)

    @app.post('/api/v1/doublages/{did}/annuler')
    def api_annuler(req: Request, did: int):
        doublage_annuler(req, did)
        return {'ok': True}

    @app.post('/api/v1/doublages/{did}/relancer')
    def api_relancer(req: Request, did: int):
        r = doublage_relancer(req, did)
        return r if r.status_code >= 400 else {'ok': True}

    @app.delete('/api/v1/doublages/{did}')
    def api_supprimer(req: Request, did: int):
        doublage_supprimer(req, did)
        return {'ok': True}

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
