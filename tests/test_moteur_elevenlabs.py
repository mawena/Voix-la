"""Moteur ElevenLabs (moteur_elevenlabs.py) : clé, client HTTP avec un transport simulé (aucun réseau), crédits,
découpage en morceaux et conversion d'un fichier par ffmpeg avec un faux client. Bibliothèque standard seulement
(ni numpy ni soundfile) ; les essais de conversion demandent ffmpeg et ffprobe."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

DEPOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DEPOT))
import moteur_elevenlabs as me  # noqa: E402

CLE = 'sk_cle_secrete_0123456789'
FFMPEG = bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def env_sans_cle(**k):
    """Environnement isolé : ni ELEVENLABS_API_KEY ni VOIXLA_ELEVENLABS_CLE_FICHIER, sauf ceux donnés."""
    env = {c: v for c, v in os.environ.items() if c not in ('ELEVENLABS_API_KEY', 'VOIXLA_ELEVENLABS_CLE_FICHIER')}
    env.update(k)
    return mock.patch.dict(os.environ, env, clear=True)


class Transport:
    """Transport simulé : enregistre les appels et rend les réponses prévues (statut, octets) ou lève une exception."""

    def __init__(self, *reponses):
        self.reponses = list(reponses)
        self.appels = []

    def __call__(self, methode, url, entetes, corps=None):
        self.appels.append({'methode': methode, 'url': url, 'entetes': dict(entetes), 'corps': corps})
        r = self.reponses.pop(0) if len(self.reponses) > 1 else self.reponses[0]
        if isinstance(r, BaseException):
            raise r
        return r


def ok(d):
    return 200, json.dumps(d).encode()


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.attentes = []

    def client(self, *reponses):
        t = Transport(*reponses)
        return me.Client(cle=CLE, transport=t, attendre=self.attentes.append), t


# ---------------------------------------------------------------- clé

class TestCle(Base):
    def test_variable_prioritaire(self):
        f = self.tmp / 'cle'
        f.write_text('cle-du-fichier\n')
        with env_sans_cle(ELEVENLABS_API_KEY='  cle-env  ', VOIXLA_ELEVENLABS_CLE_FICHIER=str(f)):
            self.assertEqual(me.lire_cle(), 'cle-env')
            self.assertEqual(me.pret(), (True, ''))

    def test_fichier(self):
        f = self.tmp / 'cle'
        f.write_text('cle-du-fichier\n')
        with env_sans_cle(VOIXLA_ELEVENLABS_CLE_FICHIER=str(f)):
            self.assertEqual(me.lire_cle(), 'cle-du-fichier')

    def test_absente(self):
        with env_sans_cle(VOIXLA_ELEVENLABS_CLE_FICHIER=str(self.tmp / 'absent')):
            self.assertIsNone(me.lire_cle())
            pret, raison = me.pret()
            self.assertFalse(pret)
            self.assertIn('ELEVENLABS_API_KEY', raison)
            with self.assertRaises(me.ErreurElevenLabs):
                me.Client(transport=Transport(ok({})))

    def test_fichier_vide(self):
        f = self.tmp / 'cle'
        f.write_text('  \n')
        with env_sans_cle(VOIXLA_ELEVENLABS_CLE_FICHIER=str(f)):
            self.assertIsNone(me.lire_cle())

    def test_raison_sans_cle(self):
        # Une variable vide ne compte pas ; la raison ne cite jamais le contenu d'un fichier de clé.
        f = self.tmp / 'cle'
        f.write_text('')
        with env_sans_cle(ELEVENLABS_API_KEY='', VOIXLA_ELEVENLABS_CLE_FICHIER=str(f)):
            pret, raison = me.pret()
        self.assertFalse(pret)
        self.assertNotIn(CLE, raison)


# ---------------------------------------------------------------- client

class TestClient(Base):
    def test_entete_et_repr(self):
        c, t = self.client(ok({'character_limit': 10000, 'character_count': 2500,
                               'next_character_count_reset_unix': 1767225600}))
        self.assertNotIn(CLE, repr(c))
        self.assertNotIn(CLE, str(c))
        d = c.abonnement()
        self.assertEqual(t.appels[0]['entetes']['xi-api-key'], CLE)
        self.assertEqual(t.appels[0]['methode'], 'GET')
        self.assertEqual(t.appels[0]['url'], me.API + '/v1/user/subscription')
        self.assertEqual(d['restant'], 7500)
        self.assertRegex(d['remise'], r'^(2025-12-31|2026-01-01)$')

    def test_abonnement_sans_remise_et_depasse(self):
        c, _ = self.client(ok({'character_limit': 100, 'character_count': 150}))
        d = c.abonnement()
        self.assertEqual(d['restant'], 0)
        self.assertIsNone(d['remise'])

    def test_401(self):
        c, _ = self.client((401, json.dumps({'detail': {'status': 'invalid_api_key',
                                                        'message': 'Invalid API key'}}).encode()))
        with self.assertRaises(me.ErreurElevenLabs) as e:
            c.abonnement()
        self.assertNotIsInstance(e.exception, me.CreditsInsuffisants)
        self.assertEqual(e.exception.statut, 401)
        self.assertIn('401', str(e.exception))
        self.assertIn('Invalid API key', str(e.exception))
        self.assertNotIn(CLE, str(e.exception))
        self.assertEqual(self.attentes, [])

    def test_402(self):
        c, _ = self.client((402, b'{"detail": {"message": "plus de credits"}}'))
        with self.assertRaises(me.CreditsInsuffisants) as e:
            c.abonnement()
        self.assertIn('yingmusic', str(e.exception))
        self.assertNotIn(CLE, str(e.exception))

    def test_quota_depasse_par_code(self):
        c, _ = self.client((400, b'{"detail": {"status": "quota_exceeded", "message": "quota"}}'))
        with self.assertRaises(me.CreditsInsuffisants):
            c.abonnement()

    def test_422_liste(self):
        corps = {'detail': [{'loc': ['body', 'name'], 'msg': 'champ requis'}, {'msg': 'fichier manquant'}]}
        c, _ = self.client((422, json.dumps(corps).encode()))
        with self.assertRaises(me.ErreurElevenLabs) as e:
            c.cloner('jules', [])
        m = str(e.exception)
        self.assertIn('champ requis; fichier manquant', m)
        self.assertIn('HTTP 422', m)
        self.assertEqual(e.exception.code, 'validation')

    def test_erreur_sans_json(self):
        self.assertEqual(me.message_erreur(418, b'<html>'), ('réponse HTTP 418', None))
        self.assertEqual(me.message_erreur(400, b'{"detail": "mauvais"}'), ('mauvais', None))

    def test_chemin_sans_parametres_dans_erreur(self):
        c, _ = self.client((404, b'{"detail": "voix inconnue"}'))
        with self.assertRaises(me.ErreurElevenLabs) as e:
            c.convertir('v1', b'son')
        self.assertIn('/v1/voice-changer/v1', str(e.exception))
        self.assertNotIn('output_format', str(e.exception))

    def test_429_puis_200(self):
        c, t = self.client((429, b'{"detail": "trop vite"}'), ok({'character_limit': 5, 'character_count': 1}))
        self.assertEqual(c.abonnement()['restant'], 4)
        self.assertEqual(len(t.appels), 2)
        self.assertEqual(self.attentes, [2])

    def test_500_repete(self):
        c, t = self.client((500, b'{"detail": "panne"}'))
        with self.assertRaises(me.ErreurElevenLabs) as e:
            c.abonnement()
        self.assertEqual(len(t.appels), me.ESSAIS)
        self.assertEqual(e.exception.statut, 500)
        self.assertEqual(self.attentes, [2, 4, 8])

    def test_reseau_puis_succes(self):
        c, t = self.client(OSError('coupure'), ok({'character_limit': 3, 'character_count': 0}))
        self.assertEqual(c.abonnement()['restant'], 3)
        self.assertEqual(len(t.appels), 2)

    def test_reseau_toujours(self):
        c, t = self.client(OSError('coupure'))
        with self.assertRaises(me.ErreurElevenLabs) as e:
            c.abonnement()
        self.assertIn('injoignable', str(e.exception))
        self.assertNotIn(CLE, str(e.exception))
        self.assertEqual(len(t.appels), me.ESSAIS)
        self.assertEqual(len(self.attentes), me.ESSAIS - 1)

    def test_cloner(self):
        ref = self.tmp / 'voix-jules.wav'
        ref.write_bytes(b'RIFF-REFERENCE-DE-LA-VOIX')
        c, t = self.client(ok({'voice_id': 'abc123'}))
        self.assertEqual(c.cloner('Jules', [ref], description='essai'), 'abc123')
        a = t.appels[0]
        self.assertEqual((a['methode'], a['url']), ('POST', me.API + '/v1/voices/add'))
        self.assertTrue(a['entetes']['Content-Type'].startswith('multipart/form-data; boundary='))
        self.assertIn(b'name="name"\r\n\r\nJules\r\n', a['corps'])
        self.assertIn(b'name="description"\r\n\r\nessai\r\n', a['corps'])
        self.assertIn(b'name="files"; filename="voix-jules.wav"', a['corps'])
        self.assertIn(b'Content-Type: audio/wav', a['corps'])
        self.assertIn(b'RIFF-REFERENCE-DE-LA-VOIX', a['corps'])

    def test_cloner_sans_voice_id(self):
        c, _ = self.client(ok({'requires_verification': False}))
        with self.assertRaises(me.ErreurElevenLabs):
            c.cloner('Jules', [])

    def test_supprimer_voix(self):
        c, t = self.client((200, b''))
        c.supprimer_voix('abc123')
        self.assertEqual((t.appels[0]['methode'], t.appels[0]['url']), ('DELETE', me.API + '/v1/voices/abc123'))

    def test_convertir(self):
        c, t = self.client((200, b'ID3-MP3-BRUT'))
        self.assertEqual(c.convertir('abc123', b'FLAC-ENTREE', 'morceau.flac', graine=7), b'ID3-MP3-BRUT')
        a = t.appels[0]
        self.assertEqual(a['methode'], 'POST')
        self.assertEqual(a['url'], me.API + '/v1/voice-changer/abc123?output_format=mp3_44100_128')
        self.assertEqual(a['entetes']['Accept'], '*/*')
        self.assertIn(b'name="model_id"\r\n\r\neleven_multilingual_sts_v2\r\n', a['corps'])
        self.assertIn(b'name="remove_background_noise"\r\n\r\nfalse\r\n', a['corps'])
        self.assertIn(b'name="seed"\r\n\r\n7\r\n', a['corps'])
        self.assertIn(b'name="audio"; filename="morceau.flac"', a['corps'])
        self.assertIn(b'Content-Type: audio/flac', a['corps'])
        self.assertIn(b'FLAC-ENTREE', a['corps'])


# ---------------------------------------------------------------- crédits

class TestCredits(unittest.TestCase):
    def test_estimer(self):
        self.assertEqual(me.estimer_credits(0), 0)
        self.assertEqual(me.estimer_credits(-3), 0)
        self.assertEqual(me.estimer_credits(60), 1050)
        # 500 s : 3 morceaux, donc 2 recouvrements de 0,5 s comptés en plus.
        attendu = int(-(-(500 + 2 * me.RECOUVREMENT_S) / 60 * 1000 * 1.05 // 1))
        self.assertEqual(me.estimer_credits(500), attendu)
        self.assertGreater(me.estimer_credits(500), int(500 / 60 * 1000 * 1.05) + 1)

    def test_budget_suffit(self):
        self.assertEqual(me.verifier_budget({'restant': 5000}, 1050), 5000)
        self.assertEqual(me.verifier_budget({'restant': 1050}, 1050), 1050)

    def test_budget_insuffisant(self):
        with self.assertRaises(me.CreditsInsuffisants) as e:
            me.verifier_budget({'restant': 100, 'remise': '2027-01-01'}, 1050)
        m = str(e.exception)
        self.assertIn('yingmusic', m)
        self.assertIn('seedvc', m)
        self.assertIn('2027-01-01', m)
        self.assertIn('1050', m)
        with self.assertRaises(me.CreditsInsuffisants):
            me.verifier_budget({}, 1)

    def test_clonage(self):
        with self.assertRaises(me.ErreurElevenLabs) as e:
            me.verifier_clonage({'can_use_instant_voice_cloning': False})
        self.assertIn('seedvc', str(e.exception))
        with self.assertRaises(me.ErreurElevenLabs) as e:
            me.verifier_clonage({'voice_limit': 3, 'voice_slots_used': 3})
        self.assertIn('emplacements', str(e.exception))
        me.verifier_clonage({'voice_limit': 3, 'voice_slots_used': 3}, deja_clonee=True)
        me.verifier_clonage({'voice_limit': 3, 'voice_slots_used': 2, 'can_use_instant_voice_cloning': True})
        me.verifier_clonage({})


# ---------------------------------------------------------------- morceaux

class TestBornes(unittest.TestCase):
    def test_un_morceau(self):
        self.assertEqual(me.bornes_morceaux(100), [(0, 100)])
        self.assertEqual(me.bornes_morceaux(240), [(0, 240)])

    def test_trois_morceaux(self):
        b = me.bornes_morceaux(500)
        self.assertEqual(len(b), 3)
        for k, (debut, d) in enumerate(b[:-1]):
            self.assertEqual(debut, k * me.MORCEAU_S)
            self.assertAlmostEqual(d, me.MORCEAU_S + me.RECOUVREMENT_S)
        debut, d = b[-1]
        self.assertAlmostEqual(debut + d, 500)
        for (d1, l1), (d2, _) in zip(b, b[1:]):
            self.assertGreater(d1 + l1, d2)      # recouvrement : aucun trou
        self.assertLessEqual(max(d for _, d in b), 300)   # sous les 5 min par requête


# ---------------------------------------------------------------- conversion d'un fichier

class FauxClient:
    """convertir() rend un MP3 44,1 kHz encodé par ffmpeg à partir des octets reçus (passe-plat)."""

    def __init__(self, dossier):
        self.dossier = Path(dossier)
        self.appels = []

    def convertir(self, voice_id, octets, nom_fichier='morceau.flac', modele=me.MODELE_DEFAUT):
        self.appels.append((voice_id, nom_fichier, modele, len(octets)))
        e = self.dossier / f'faux_{len(self.appels)}_{nom_fichier}'
        s = e.with_suffix('.mp3')
        e.write_bytes(octets)
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(e), '-ar', '44100',
                        '-ac', '1', '-c:a', 'libmp3lame', '-b:a', '128k', str(s)], check=True,
                       stdin=subprocess.DEVNULL)
        return s.read_bytes()


@unittest.skipUnless(FFMPEG, 'ffmpeg et ffprobe absents')
class TestConvertirFichier(Base):
    def setUp(self):
        super().setUp()
        self.entree = self.tmp / 'entree.wav'
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                        'sine=frequency=440:sample_rate=44100:duration=3.1', '-ac', '1', str(self.entree)],
                       check=True, stdin=subprocess.DEVNULL)
        self.n = me.duree_echantillons(self.entree)
        self.faux_dir = self.tmp / 'faux'
        self.faux_dir.mkdir()

    def test_duree_entree(self):
        self.assertEqual(self.n, round(3.1 * 44100))

    def lancer(self):
        c = FauxClient(self.faux_dir)
        sortie = self.tmp / 'sortie.flac'
        r = me.convertir_fichier(c, 'abc123', self.entree, sortie, self.tmp / 'travail', ff=None,
                                 dire=lambda *a: None)
        self.assertTrue(sortie.exists())
        self.assertEqual(me.duree_echantillons(sortie), self.n)
        info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                                          'stream=codec_name,sample_rate,channels', '-of', 'json', str(sortie)],
                                         check=True, capture_output=True, text=True).stdout)['streams'][0]
        self.assertEqual((info['codec_name'], info['sample_rate'], info['channels']), ('flac', '44100', 1))
        return r, c

    def test_un_morceau(self):
        r, c = self.lancer()
        self.assertEqual(r['morceaux'], 1)
        self.assertEqual(len(c.appels), 1)
        self.assertEqual(c.appels[0][:3], ('abc123', 'elevenlabs_entree_00.flac', me.MODELE_DEFAUT))
        self.assertAlmostEqual(r['duree_s'], 3.1, places=2)
        self.assertEqual(r['credits_estimes'], me.estimer_credits(self.n / me.SR))

    def test_plusieurs_morceaux(self):
        # MORCEAU_S est lu à l'appel par estimer_credits comme par bornes_morceaux.
        with mock.patch.object(me, 'MORCEAU_S', 1.0):
            r, c = self.lancer()
        self.assertEqual(r['morceaux'], 4)
        self.assertEqual(len(c.appels), 4)
        self.assertEqual([a[1] for a in c.appels], [f'elevenlabs_entree_{k:02d}.flac' for k in range(4)])


if __name__ == '__main__':
    unittest.main()
