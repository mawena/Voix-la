"""Mise en ligne : en-têtes de sécurité, pages d'erreur, pages légales, robots, limitation, pot de miel."""
from test_web import csrf, env, inscrire  # noqa: F401


def test_entetes_de_securite(env):
    cl, _, _ = env
    r = cl.get('/')
    csp = r.headers['content-security-policy']
    assert "default-src 'self'" in csp and 'stats.mawena.cloud' in csp and "frame-ancestors 'none'" in csp
    assert r.headers['x-content-type-options'] == 'nosniff'
    assert 'referrer-policy' in r.headers and 'permissions-policy' in r.headers
    assert 'x-robots-tag' not in r.headers                     # accueil indexable
    assert 'noindex' in cl.get('/tableau').headers['x-robots-tag']
    assert '<script>' not in r.text                            # aucun script en ligne
    assert 'og:image' in r.text and 'rel="canonical"' in r.text


def test_pages_erreur(env):
    cl, _, _ = env
    r = cl.get('/nexiste-pas')
    assert r.status_code == 404 and 'text/html' in r.headers['content-type'] and 'Erreur 404' in r.text
    assert 'noindex' in r.text
    r = cl.get('/api/nexiste-pas')
    assert r.status_code == 404 and r.headers['content-type'].startswith('application/json')
    assert cl.get('/statique/nexiste.css').status_code == 404


def test_pages_legales_et_seo(env):
    cl, _, _ = env
    for url, mot in (('/mentions-legales', 'Contabo'), ('/confidentialite', 'Do Not Track'), ('/cgu', 'consentement')):
        r = cl.get(url)
        assert r.status_code == 200 and mot in r.text and 'Mise à jour' in r.text
    assert 'Charles Gamligo' in cl.get('/mentions-legales').text
    assert '25 mois' in cl.get('/confidentialite').text
    assert '/confidentialite' in cl.get('/').text and '/mentions-legales' in cl.get('/inscription').text
    r = cl.get('/robots.txt')
    assert r.status_code == 200 and 'Sitemap:' in r.text and 'Disallow: /' in r.text
    assert 'Allow: /sitemap.xml' in r.text                     # Google doit pouvoir lire le sitemap
    r = cl.get('/sitemap.xml')
    assert r.status_code == 200 and '<loc>http://essai/</loc>' in r.text and '/tableau' not in r.text
    for url in ('/site.webmanifest', '/favicon.ico', '/apple-touch-icon.png'):
        assert cl.get(url).status_code == 200


def test_limitation_connexion(env):
    cl, _, _ = env
    jeton = csrf(cl)
    codes = [cl.post('/connexion', data={'email': 'x@ex.fr', 'mot_de_passe': 'faux-faux-faux', 'csrf': jeton}).status_code
             for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429
    r = cl.post('/connexion', data={'email': 'x@ex.fr', 'mot_de_passe': 'faux', 'csrf': jeton})
    assert r.status_code == 429 and int(r.headers['retry-after']) > 0


def test_pot_de_miel(env):
    cl, _, courriels = env
    r = cl.post('/inscription', data={'email': 'robot@ex.fr', 'mot_de_passe': 'motdepasse-long', 'nom': 'R',
                                      'site_web': 'http://spam', 'csrf': csrf(cl, '/inscription')})
    assert r.status_code == 200 and courriels == []           # fausse réussite, aucun courriel
    inscrire(cl, courriels)                                    # un humain passe toujours
    assert len(courriels) == 1
