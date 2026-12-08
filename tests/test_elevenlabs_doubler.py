"""Moteur ElevenLabs côté doubler.py : consentement daté, voix d'artiste refusée, crédits vérifiés avant le lot et
avant chaque conversion (refus qui propose un autre moteur), clone réutilisé tant que la référence ne change pas,
pas de double conversion (donc pas de double paiement), options incompatibles refusées, champs de session. Client
simulé : aucun réseau, aucune clé lue."""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

DEPOT = Path(__file__).resolve().parent.parent


def charger_doubler(home):
    with mock.patch.dict(os.environ, {'HOME': str(home)}):
        for v in ('VOIXLA_KAGGLE', 'VOIXLA_DONNEES', 'DOUBLER_VOIX', 'ELEVENLABS_API_KEY'):
            os.environ.pop(v, None)
        spec = importlib.util.spec_from_file_location('doubler_essai_elevenlabs', DEPOT / 'doubler.py')
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    return m


class FauxClient:
    def __init__(self, restant=40000, clonage=True, emplacements=(0, 10)):
        self.abo = {'restant': restant, 'remise': '2027-01-08', 'tier': 'starter', 'character_limit': 40000,
                    'character_count': 40000 - restant, 'can_use_instant_voice_cloning': clonage,
                    'voice_slots_used': emplacements[0], 'voice_limit': emplacements[1]}
        self.clones, self.supprimees = [], []

    def abonnement(self):
        return dict(self.abo)

    def cloner(self, nom, fichiers, description=''):
        self.clones.append(nom)
        return f'vid{len(self.clones)}'

    def supprimer_voix(self, vid):
        self.supprimees.append(vid)


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory(prefix='voixla-essai-')
        self.addCleanup(self._t.cleanup)
        self.home = Path(self._t.name)
        self.d = charger_doubler(self.home)
        self.el = self.d.charger_elevenlabs()
        self.d.dire = lambda *a: None

    def voix(self, nom='marie', **champs):
        dossier = self.d.VOIX / nom
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / 'reference.wav').write_bytes(b'RIFF-essai')
        fiche = {'nom': nom.capitalize(), 'hauteur_parole_mediane_hz': 200.0, **champs}
        (dossier / 'voix.json').write_text(json.dumps(fiche))
        return {'id': nom, 'affichage': nom.capitalize(), 'reference': dossier / 'reference.wav', 'f0': 200.0,
                'fiche': fiche}

    def fiche(self, nom='marie'):
        return json.loads((self.d.VOIX / nom / 'voix.json').read_text())


class Consentement(Base):
    def test_confirmer_date_la_fiche(self):
        self.voix()
        with contextlib.redirect_stdout(io.StringIO()):
            self.d.confirmer_consentement('marie')
        f = self.fiche()
        self.assertTrue(f['consentement_confirme'].startswith('20'))
        self.assertIn('confirmé', f['consentement'])

    def test_voix_artiste_jamais(self):
        self.voix('chanteur', origine='video')
        with self.assertRaises(SystemExit):
            self.d.confirmer_consentement('chanteur')
        self.assertNotIn('consentement_confirme', self.fiche('chanteur'))

    def test_voix_inconnue(self):
        with self.assertRaises(SystemExit):
            self.d.confirmer_consentement('personne')

    def test_sans_consentement_refusee(self):
        with self.assertRaises(SystemExit) as e:
            self.d.verifier_voix_elevenlabs(self.voix())
        self.assertIn('--confirmer-consentement marie', str(e.exception))

    def test_artiste_refusee_meme_avec_consentement(self):
        v = self.voix('chanteur', imitation_ia=True, consentement_confirme='2026-12-08T10:00:00')
        with self.assertRaises(SystemExit) as e:
            self.d.verifier_voix_elevenlabs(v)
        self.assertIn('artiste', str(e.exception))


class Clone(Base):
    def test_clone_cree_puis_reutilise(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        c = FauxClient()
        self.assertEqual(self.d.clone_elevenlabs(c, v, c.abonnement()), 'vid1')
        self.assertEqual(self.fiche()['elevenlabs']['voice_id'], 'vid1')
        self.assertEqual(self.d.clone_elevenlabs(c, v, c.abonnement()), 'vid1')
        self.assertEqual(c.clones, ['voixla-marie'])

    def test_nouvelle_reference_reclone_et_supprime_l_ancien(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        c = FauxClient()
        self.d.clone_elevenlabs(c, v, c.abonnement())
        v['reference'].write_bytes(b'RIFF-autre')
        self.assertEqual(self.d.clone_elevenlabs(c, v, c.abonnement()), 'vid2')
        self.assertEqual(c.supprimees, ['vid1'])

    def test_emplacements_pleins(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        c = FauxClient(emplacements=(10, 10))
        with self.assertRaises(self.el.ErreurElevenLabs):
            self.d.clone_elevenlabs(c, v, c.abonnement())
        self.assertEqual(c.clones, [])

    def test_retirer_clone(self):
        self.voix(consentement_confirme='2026-12-08T10:00:00', elevenlabs={'voice_id': 'vid9'})
        c = FauxClient()
        with mock.patch.object(self.d, 'client_elevenlabs', return_value=c), \
                contextlib.redirect_stdout(io.StringIO()):
            self.d.retirer_clone_elevenlabs('marie')
        self.assertEqual(c.supprimees, ['vid9'])
        self.assertNotIn('elevenlabs', self.fiche())


class Budget(Base):
    def args(self, videos):
        return argparse.Namespace(videos=videos, elevenlabs_modele='eleven_multilingual_sts_v2')

    def test_refus_si_credits_insuffisants(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        with mock.patch.object(self.d, 'client_elevenlabs', return_value=FauxClient(restant=500)), \
                mock.patch.object(self.d, 'duree_prevue', return_value=120.0):
            with self.assertRaises(SystemExit) as e:
                self.d.preparer_elevenlabs(self.args(['a.mp4']), v)
        self.assertIn('Autre moteur', str(e.exception))

    def test_accepte_si_credits_suffisants(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        with mock.patch.object(self.d, 'client_elevenlabs', return_value=FauxClient()), \
                mock.patch.object(self.d, 'duree_prevue', return_value=120.0):
            self.d.preparer_elevenlabs(self.args(['a.mp4']), v)

    def test_duree_inconnue_exige_un_reste(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        with mock.patch.object(self.d, 'client_elevenlabs', return_value=FauxClient(restant=0)), \
                mock.patch.object(self.d, 'duree_prevue', return_value=None):
            with self.assertRaises(SystemExit):
                self.d.preparer_elevenlabs(self.args(['https://exemple.org/v']), v)

    def test_plusieurs_voix_refusees(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        with self.assertRaises(SystemExit):
            self.d.preparer_elevenlabs(self.args(['a.mp4']), {**v, 'comparees': [v, v]})


class Conversion(Base):
    def travail(self, rapport):
        tr = {'travail': self.home / 'travail', 'tv': self.home / 'tv'}
        tr['travail'].mkdir()
        tr['tv'].mkdir()
        (tr['travail'] / 'voix_source.wav').write_bytes(b'RIFF')
        (tr['tv'] / 'rapport.json').write_text(json.dumps(rapport))
        return tr

    def test_convertit_et_note_le_rapport(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        tr = self.travail({'moteur': 'yingmusic'})
        c = FauxClient()
        a = argparse.Namespace(elevenlabs_modele=None, moteur='yingmusic')
        rendu = {'morceaux': 1, 'duree_s': 60.0, 'credits_estimes': 1050}
        with mock.patch.object(self.d, 'client_elevenlabs', return_value=c), \
                mock.patch.object(self.el, 'duree_echantillons', return_value=60 * self.el.SR), \
                mock.patch.object(self.el, 'convertir_fichier', return_value=rendu) as conv:
            self.d.convertir_elevenlabs(tr, a, v)
        self.assertEqual(conv.call_args.args[3], tr['tv'] / 'voix_convertie.flac')
        r = json.loads((tr['tv'] / 'rapport.json').read_text())
        self.assertEqual((r['moteur'], r['moteur_noyau']), ('elevenlabs', 'yingmusic'))
        self.assertEqual(r['elevenlabs']['voice_id'], 'vid1')
        self.assertEqual(r['moteur_info']['utilise'], 'elevenlabs')

    def test_pas_de_double_conversion(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        tr = self.travail({'moteur': 'elevenlabs'})
        with mock.patch.object(self.d, 'client_elevenlabs') as cl, \
                mock.patch.object(self.el, 'convertir_fichier') as conv:
            self.d.convertir_elevenlabs(tr, argparse.Namespace(elevenlabs_modele=None, moteur='yingmusic'), v)
        cl.assert_not_called()
        conv.assert_not_called()

    def test_credits_revérifies_juste_avant(self):
        v = self.voix(consentement_confirme='2026-12-08T10:00:00')
        tr = self.travail({'moteur': 'yingmusic'})
        with mock.patch.object(self.d, 'client_elevenlabs', return_value=FauxClient(restant=100)), \
                mock.patch.object(self.el, 'duree_echantillons', return_value=60 * self.el.SR), \
                mock.patch.object(self.el, 'convertir_fichier') as conv:
            with self.assertRaises(self.el.CreditsInsuffisants):
                self.d.convertir_elevenlabs(tr, argparse.Namespace(elevenlabs_modele=None, moteur='yingmusic'), v)
        conv.assert_not_called()


class Session(Base):
    def test_champs_de_session(self):
        a = argparse.Namespace(elevenlabs=True, elevenlabs_modele='eleven_english_sts_v2')
        self.assertEqual(self.d.elevenlabs_session(a),
                         {'elevenlabs': True, 'elevenlabs_modele': 'eleven_english_sts_v2'})
        self.assertEqual(self.d.elevenlabs_session(argparse.Namespace()), {})


class Options(unittest.TestCase):
    def lancer(self, *args):
        with tempfile.TemporaryDirectory() as h:
            env = {**os.environ, 'HOME': h}
            env.pop('ELEVENLABS_API_KEY', None)
            import subprocess
            return subprocess.run([sys.executable, str(DEPOT / 'doubler.py'), *args], env=env,
                                  capture_output=True, text=True, timeout=60)

    def test_comparer_refuse(self):
        r = self.lancer('--moteur', 'elevenlabs', '--comparer', 'a,b', 'x.mp4')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--comparer', r.stderr)

    def test_modele_sans_elevenlabs_refuse(self):
        r = self.lancer('--elevenlabs-modele', 'eleven_english_sts_v2', 'x.mp4')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--moteur elevenlabs', r.stderr)

    def test_aide_cite_elevenlabs(self):
        self.assertIn('elevenlabs', self.lancer('--help').stdout)


if __name__ == '__main__':
    unittest.main()
