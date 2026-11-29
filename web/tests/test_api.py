"""Essais de l'API de l'appli Android (docs/api.md)."""
import time

from test_web import csrf, env, inscrire  # noqa: F401  (fixture)


def _jeton(env):
    cl, app, courriels = env
    cl.get(f'/valider/{inscrire(cl, courriels)}')
    cl.cookies.clear()
    r = cl.post('/api/v1/connexion', json={'email': 'A@ex.fr', 'mot_de_passe': 'motdepasse-long', 'appareil': 'Pixel'})
    assert r.status_code == 200, r.text
    assert r.json()['compte']['email'] == 'a@ex.fr'
    return cl, app, {'Authorization': 'Bearer ' + r.json()['jeton']}


def test_connexion_refusee(env):
    cl, _, courriels = env
    inscrire(cl, courriels)
    cl.cookies.clear()
    r = cl.post('/api/v1/connexion', json={'email': 'a@ex.fr', 'mot_de_passe': 'motdepasse-long'})
    assert r.status_code == 403 and 'confirmer' in r.json()['erreur']
    r = cl.post('/api/v1/connexion', json={'email': 'a@ex.fr', 'mot_de_passe': 'faux-faux-faux'})
    assert r.status_code == 401
    assert cl.post('/api/v1/connexion', content=b'nul').status_code == 400
    assert cl.get('/api/v1/moi').status_code == 401
    assert cl.get('/api/v1/moi', headers={'Authorization': 'Bearer faux'}).status_code == 401


def test_moi_voix_et_deconnexion(env):
    cl, app, h = _jeton(env)
    m = cl.get('/api/v1/moi', headers=h).json()
    assert m['compte']['email'] == 'a@ex.fr' and m['limites']['morceau'] > 0
    assert cl.get('/api/v1/voix', headers=h).json() == {'voix': []}
    assert cl.get('/api/v1/doublages', headers=h).json() == {'doublages': []}
    assert cl.get('/api/v1/doublages/99', headers=h).status_code == 404
    assert cl.post('/api/v1/deconnexion', headers=h).json() == {'ok': True}
    assert cl.get('/api/v1/moi', headers=h).status_code == 401


def test_envoi_sans_csrf_et_etapes(env, monkeypatch):
    cl, app, h = _jeton(env)
    import voixla_web.app as module
    monkeypatch.setattr(module, '_duree', lambda chemin: 30.0)
    base, travaux = app.state.base, app.state.travaux
    j = cl.post('/envois', headers=h, json={'sorte': 'voix', 'nom_fichier': 'v.wav', 'taille': 4, 'nom': 'moi'}).json()['jeton']
    cl.put(f'/envois/{j}', headers={**h, 'X-Debut': '0'}, content=b'RIFF')
    assert cl.post(f'/envois/{j}/fin', headers=h).json()['ok'] is True
    assert cl.get('/api/v1/voix', headers=h).json()['voix'][0]['nom'] == 'moi'
    base.faire("UPDATE voix SET etat = 'prete'")
    demande = {'sorte': 'doublage', 'nom_fichier': 'clip.mp4', 'taille': 3, 'voix': 'moi', 'mode': 'auto'}
    j = cl.post('/envois', headers=h, json=demande).json()['jeton']
    cl.put(f'/envois/{j}', headers={**h, 'X-Debut': '0'}, content=b'abc')
    r = cl.post(f'/envois/{j}/fin', headers=h).json()
    did = r['doublage']
    assert r['ok'] and did
    d = cl.get(f'/api/v1/doublages/{did}', headers=h).json()
    assert d['etat'] == 'en_file' and d['pret'] is False and d['etapes'] == []
    # étapes suivies depuis les événements de doubler.py
    t = time.time()
    iso = lambda x: time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime(x))  # noqa: E731
    travaux._etape(did, {'t': iso(t - 10), 'type': 'etape', 'etape': 'separation', 'etat': 'debut'})
    travaux._etape(did, {'t': iso(t - 4), 'type': 'etape', 'etape': 'separation', 'etat': 'fin', 'duree_s': 6})
    travaux._etape(did, {'t': iso(t - 3), 'type': 'etape', 'etape': 'conversion', 'etat': 'debut'})
    e = cl.get(f'/api/v1/doublages/{did}', headers=h).json()['etapes']
    assert [x['nom'] for x in e] == ['separation', 'conversion']
    assert e[0]['duree_s'] == 6 and e[1]['fin'] is None
    # temps pris : total, étape courante en direct, détail dans le tableau
    travaux.base.faire("UPDATE doublages SET etat = 'en_cours', debut = ? WHERE id = ?", t - 312, did)
    et = cl.get(f'/doublages/{did}/etat', headers=h).json()
    assert 311 <= et['duree_s'] <= 330 and et['etape'] == 'conversion' and et['etape_s'] >= 3
    assert et['reste_s'] is None  # pas encore assez de doublages finis pour estimer
    for i in range(3):
        travaux.base.faire("INSERT INTO doublages (compte, voix, fichier, titre, mode, etat, cout_estime_usd, cree_le, debut, fin)"
                           " SELECT compte, voix, fichier, titre, mode, 'fini', 1.0, ?, ?, ? FROM doublages WHERE id = ?",
                           t, t - 1000, t, did)
    travaux.base.faire("UPDATE doublages SET cout_estime_usd = 1.0 WHERE id = ?", did)
    et = cl.get(f'/doublages/{did}/etat', headers=h).json()
    assert 670 <= et['reste_s'] <= 690
    assert 'restantes' in cl.get(f'/doublages/{did}', headers=h).text
    travaux.base.faire("DELETE FROM doublages WHERE id != ?", did)
    page = cl.get('/tableau', headers=h).text
    assert 'class="temps"' in page and '5 min 1' in page and 'separation' in page and '6 s' in page
    # page de détail : lecteur, paroles, étapes, fichiers rendus
    assert cl.get(f'/doublages/{did}', headers=h).status_code == 200
    travaux.base.faire("UPDATE doublages SET etat = 'fini', fin = ?, sortie = ? WHERE id = ?",
                       t, 'sortie/clip/clip - voix moi.mp3', did)
    d = travaux.base.un('SELECT * FROM doublages WHERE id = ?', did)
    rep = travaux.dossier_doublage(d) / 'sortie' / 'clip'
    rep.mkdir(parents=True, exist_ok=True)
    (rep / 'clip - voix moi.mp3').write_bytes(b'ID3son')
    (rep / 'clip - voix moi.lrc').write_text('[ti:clip]\n[00:01.50]Bonjour\n', encoding='utf-8')
    page = cl.get(f'/doublages/{did}', headers=h).text
    assert '<audio id="media"' in page and 'id="paroles"' in page and '/fichier/lrc' in page and '<video' not in page
    lrc = cl.get(f'/doublages/{did}/fichier/lrc', headers=h)
    assert lrc.status_code == 200 and 'Bonjour' in lrc.text and lrc.headers['content-type'].startswith('text/plain')
    mp3 = cl.get(f'/doublages/{did}/fichier/mp3', headers=h)
    assert mp3.content == b'ID3son' and 'attachment' in mp3.headers['content-disposition']
    assert cl.get(f'/doublages/{did}/fichier/mp4', headers=h).status_code == 404
    assert f'href="/doublages/{did}"' in cl.get('/tableau', headers=h).text
    # pistes séparées laissées dans travail/
    assert 'data-piste=' not in page
    (rep / 'travail' / 'moi').mkdir(parents=True)
    (rep / 'travail' / 'instrumental.wav').write_bytes(b'RIFFbeat')
    (rep / 'travail' / 'moi' / 'reverb_voix_convertie.wav').write_bytes(b'RIFFvoix')
    page = cl.get(f'/doublages/{did}', headers=h).text
    assert 'data-piste="beat"' in page and 'data-piste="voix"' in page and 'data-piste="original"' not in page
    beat = cl.get(f'/doublages/{did}/piste/beat', headers=h)
    assert beat.content == b'RIFFbeat' and beat.headers['content-disposition'].startswith('inline')
    voix = cl.get(f'/doublages/{did}/piste/voix?telecharger=1', headers=h)
    assert voix.content == b'RIFFvoix' and 'attachment' in voix.headers['content-disposition']
    assert cl.get(f'/doublages/{did}/piste/original', headers=h).status_code == 404
    assert cl.get(f'/doublages/{did}/piste/inconnue', headers=h).status_code == 404
    # relancer : refusé tant que fini, accepté après une erreur si la vidéo d'origine est là
    assert cl.post(f'/api/v1/doublages/{did}/relancer', headers=h).status_code == 409
    travaux.base.faire("UPDATE doublages SET etat = 'erreur', message = 'panne' WHERE id = ?", did)
    assert (travaux.dossier_doublage(d) / d['fichier']).is_file()
    assert 'Relancer le doublage' in cl.get(f'/doublages/{did}', headers=h).text
    monkeypatch.setattr(travaux, 'ajouter_doublage', lambda i: None)
    assert cl.post(f'/api/v1/doublages/{did}/relancer', headers=h).json() == {'ok': True}
    d2 = travaux.base.un('SELECT * FROM doublages WHERE id = ?', did)
    assert d2['etat'] == 'en_file' and d2['message'] is None
    assert cl.get(f'/api/v1/doublages/{did}', headers=h).json()['etapes'] == []
    # les doublages d'un autre compte restent invisibles
    assert cl.get(f'/api/v1/doublages/{did}').status_code in (303, 401)
    assert cl.delete(f'/api/v1/doublages/{did}', headers=h).json() == {'ok': True}
    assert cl.get('/api/v1/doublages', headers=h).json() == {'doublages': []}


def test_apk_android(env, tmp_path):
    cl, _, _ = env
    assert cl.get('/android').status_code == 404
    assert 'Appli Android' not in cl.get('/').text
    (tmp_path / 'android').mkdir()
    (tmp_path / 'android' / 'voix-la.apk').write_bytes(b'PKapk')
    r = cl.get('/android')
    assert r.content == b'PKapk' and r.headers['content-type'] == 'application/vnd.android.package-archive'
    assert 'href="/android"' in cl.get('/').text


def test_ecouter_voix(env):
    cl, app, h = _jeton(env)
    base, travaux = app.state.base, app.state.travaux
    cid = base.un('SELECT id FROM comptes')['id']
    base.faire("INSERT INTO voix (compte, nom, etat, cree_le) VALUES (?, 'moi', 'prete', 0)", cid)
    vid = base.un('SELECT id FROM voix')['id']
    assert cl.get(f'/voix/{vid}/reference', headers=h).status_code == 404
    d = travaux.dossier_compte(cid) / 'donnees' / 'voix' / 'moi'
    d.mkdir(parents=True)
    (d / 'reference.wav').write_bytes(b'RIFFref')
    r = cl.get(f'/voix/{vid}/reference', headers=h)
    assert r.content == b'RIFFref' and r.headers['content-type'] == 'audio/wav'
    assert f'data-src="/voix/{vid}/reference"' in cl.get('/tableau', headers=h).text
    assert cl.get(f'/voix/{vid}/reference').status_code in (303, 401)
