"""Assistant de création de voix : page, comptines et envoi guidé."""
import io
import math
import struct
import wave

from test_web import _connecte, csrf, env  # noqa: F401  (env : fixture partagée)


def _wav(secondes=1.0, frequence=220):
    tampon = io.BytesIO()
    with wave.open(tampon, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        n = int(16000 * secondes)
        w.writeframes(b''.join(struct.pack('<h', int(8000 * math.sin(2 * math.pi * frequence * i / 16000)))
                               for i in range(n)))
    return tampon.getvalue()


def _envoyer(cl, nom='ma-voix', jeton=None, chants=(), ids=()):
    fichiers = [('parole', ('p1.wav', _wav(), 'audio/wav')), ('parole', ('p2.wav', _wav(0.5, 330), 'audio/wav'))]
    fichiers += [('chant', (f'c{i}.wav', _wav(0.5, 440), 'audio/wav')) for i in range(chants)] if chants else []
    donnees = {'nom': nom, 'csrf': jeton if jeton is not None else csrf(cl, '/voix/nouvelle')}
    if ids:
        donnees['chant_chanson'] = list(ids)
    return cl.post('/voix/assistant', data=donnees, files=fichiers)


def test_page_nouvelle_voix(env):
    cl, _, _ = env
    assert cl.get('/voix/nouvelle').headers['location'] == '/connexion'
    cl, _, _ = _connecte(env)
    r = cl.get('/voix/nouvelle')
    assert r.status_code == 200 and 'name="csrf"' in r.text


def test_chansons_json(env):
    cl, _, _ = env
    chansons = cl.get('/assistant/chansons.json').json()['chansons']
    assert len(chansons) >= 6
    assert {'frere-jacques', 'joyeux-anniversaire'} <= {c['id'] for c in chansons}
    for c in chansons:
        assert c['id'] and c['titre'] and c['emoji'] and c['tempo'] > 0 and c['lignes']
        for ligne in c['lignes']:
            assert len(ligne['notes']) == len(ligne['syllabes'])
            assert all(57 <= h <= 74 and d > 0 for h, d in ligne['notes'])


def test_envoi_assistant(env):
    cl, app, _ = _connecte(env)
    r = _envoyer(cl)
    assert r.status_code == 200
    assert r.json() == {'ok': True, 'message': 'Voix ma-voix en préparation.', 'redirection': '/tableau'}
    v = app.state.base.un("SELECT * FROM voix WHERE nom = 'ma-voix'")
    assert v['etat'] == 'en_file'
    enr = app.state.travaux.dossier_compte(v['compte']) / 'enregistrements' / f"{v['id']}.wav"
    with wave.open(str(enr)) as w:  # les deux prises de parole mises bout à bout
        assert w.getnchannels() == 1 and abs(w.getnframes() / w.getframerate() - 1.5) < 0.1
    assert not list((app.state.travaux.conf.donnees / 'envois' / str(v['compte'])).iterdir())   # envois sur le disque local


def test_envoi_assistant_refus(env):
    cl, _, _ = _connecte(env)
    r = _envoyer(cl, jeton='faux')
    assert r.status_code == 400 and r.json()['ok'] is False and 'rechargez' in r.json()['erreur']
    assert _envoyer(cl).json()['ok']
    r = _envoyer(cl)
    assert r.status_code == 400 and r.json() == {'ok': False, 'erreur': 'La voix ma-voix existe déjà.'}
    r = cl.post('/voix/assistant', data={'nom': 'autre', 'csrf': csrf(cl, '/voix/nouvelle')},
                files=[('parole', ('p.exe', b'xx', 'application/octet-stream'))])
    assert r.status_code == 400 and 'Enregistrement' in r.json()['erreur']


def test_prises_chantees_rangees(env, monkeypatch):
    cl, app, _ = _connecte(env)
    assert _envoyer(cl, chants=2, ids=['frere-jacques', 'inconnue']).json()['ok']
    v = app.state.base.un("SELECT * FROM voix WHERE nom = 'ma-voix'")
    dc = app.state.travaux.dossier_compte(v['compte'])
    garde = dc / 'enregistrements' / f"{v['id']}-chant"
    assert sorted(f.name for f in garde.iterdir()) == ['4-chanson-frere-jacques-1.wav', '4-chanson-libre-2.wav']

    class Fini:
        def wait(self):
            return 0

    monkeypatch.setattr(app.state.travaux, '_lancer', lambda *a: Fini())
    app.state.travaux._voix(v['id'])
    assert app.state.base.un('SELECT etat FROM voix WHERE id = ?', v['id'])['etat'] == 'prete'
    chant = dc / 'donnees' / 'voix' / 'ma-voix' / 'chant'
    assert sorted(f.name for f in chant.iterdir()) == ['4-chanson-frere-jacques-1.wav', '4-chanson-libre-2.wav']
    assert not garde.exists()
