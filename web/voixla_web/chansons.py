"""Comptines du domaine public chantées par l'assistant de création de voix.

Premier couplet (et refrain) seulement, dans une tessiture d'enfant (do4 = 60 à ré5 = 74).
Mélodies relevées sur les partitions de Wikipédia et sur interface/voixla/seance_chansons.py.

Chaque ligne s'écrit « note durée, note durée, … » (durée en temps, la noire = 1, « ½ » accepté)
et ses syllabes séparées par « / » ; une syllabe par note.
"""
import re

_NOTES = {'do': 0, 'ré': 2, 're': 2, 'mi': 4, 'fa': 5, 'sol': 7, 'la': 9, 'si': 11}
_NOTE = re.compile(r'^(do|ré|re|mi|fa|sol|la|si)(#|b)?(\d)\s+([\d.½]+)$')


def _midi(texte, transposition=0):
    m = _NOTE.match(texte.strip())
    if not m:
        raise ValueError(f'note illisible : {texte!r}')
    nom, alt, octave, duree = m.groups()
    hauteur = 12 * (int(octave) + 1) + _NOTES[nom] + {'#': 1, 'b': -1}.get(alt, 0) + transposition
    duree = float(duree.replace('½', '0.5'))
    return [hauteur, int(duree) if duree.is_integer() else duree]


def _syllabes(texte):
    """« Au/ clair/ de/ la » → ['Au ', 'clair ', 'de ', 'la'] : les espaces passent en fin de syllabe."""
    morceaux = texte.split('/')
    sortie = []
    for i, m in enumerate(morceaux):
        if i and m[:len(m) - len(m.lstrip())]:
            sortie[-1] += ' '
        sortie.append(m.strip())
    return sortie


def _ligne(notes, syllabes, transposition=0):
    n = [_midi(x, transposition) for x in notes.split(',')]
    s = _syllabes(syllabes)
    if len(n) != len(s):
        raise ValueError(f'{len(n)} notes pour {len(s)} syllabes : {syllabes!r}')
    return {'notes': n, 'syllabes': s}


def _chanson(id_, titre, emoji, tempo, lignes, transposition=0):
    return {'id': id_, 'titre': titre, 'emoji': emoji, 'tempo': tempo,
            'lignes': [_ligne(n, s, transposition) for n, s in lignes]}


# Au clair de la lune : A A B A, écrite en do puis montée en fa (+5).
_CLAIR_A = 'do4 1, do4 1, do4 1, ré4 1, mi4 2, ré4 2, do4 1, mi4 1, ré4 1, ré4 1, do4 4'
_CLAIR_B = 'ré4 1, ré4 1, ré4 1, ré4 1, la3 2, la3 2, ré4 1, do4 1, si3 1, la3 1, sol3 4'

# Frère Jacques : chaque groupe deux fois, écrit en do puis monté en fa (+5).
_JACQUES = [('do4 1, ré4 1, mi4 1, do4 1', 'Frè/re/ Jac/ques,'),
            ('mi4 1, fa4 1, sol4 2', 'Dor/mez-/vous ?'),
            ('sol4 ½, la4 ½, sol4 ½, fa4 ½, mi4 1, do4 1', 'Son/nez/ les/ ma/ti/nes,'),
            ('do4 1, sol3 1, do4 2', 'Ding,/ dang,/ dong.')]

# Ah ! vous dirai-je, maman (air de « Ah ! vous dirai-je, maman », en do).
_MAMAN_A = 'do4 1, do4 1, sol4 1, sol4 1, la4 1, la4 1, sol4 2, fa4 1, fa4 1, mi4 1, mi4 1, ré4 1, ré4 1, do4 2'
_MAMAN_B = 'sol4 1, sol4 1, fa4 1, fa4 1, mi4 1, mi4 1, mi4 1, ré4 1'

# Une souris verte (en sol).
_SOURIS_A = 'sol4 ½, sol4 ½, sol4 ½, la4 ½, sol4 1, ré4 1'
_SOURIS_B = 'do5 ½, si4 ½, la4 ½, si4 ½, do5 ½, si4 ½, la4 1'

# Sur le pont d'Avignon, refrain (en fa).
_AVIGNON_1 = ('fa4 ½, fa4 ½, fa4 1, sol4 ½, sol4 ½, sol4 1, la4 ½, sib4 ½, '
              'do5 ½, fa4 ½, mi4 ½, fa4 ½, sol4 ½, do4 ½')
_AVIGNON_2 = 'fa4 ½, fa4 ½, fa4 1, sol4 ½, sol4 ½, sol4 1, la4 ½, sib4 ½, do5 ½, fa4 ½, sol4 ½, mi4 ½, fa4 2'

CHANSONS = [
    _chanson('au-clair-de-la-lune', 'Au clair de la lune', '🌙', 96, [
        (_CLAIR_A, 'Au/ clair/ de/ la/ lu/ne,/ mon/ a/mi/ Pier/rot,'),
        (_CLAIR_A, 'Prê/te-/moi/ ta/ plu/me/ pour/ é/cri/re un/ mot.'),
        (_CLAIR_B, 'Ma/ chan/del/le est/ mor/te,/ je/ n\'ai/ plus/ de/ feu.'),
        (_CLAIR_A, 'Ou/vre-/moi/ ta/ por/te/ pour/ l\'a/mour/ de/ Dieu.'),
    ], transposition=5),
    _chanson('frere-jacques', 'Frère Jacques', '🔔', 88,
             [ligne for ligne in _JACQUES for _ in range(2)], transposition=5),
    _chanson('ah-vous-dirai-je-maman', 'Ah ! vous dirai-je, maman', '⭐', 100, [
        (_MAMAN_A, 'Ah !/ vous/ di/rai/-je,/ ma/man,/ Ce/ qui/ cau/se/ mon/ tour/ment ?'),
        (_MAMAN_B, 'Pa/pa/ veut/ que/ je/ rai/son/ne'),
        (_MAMAN_B, 'Com/me u/ne/ gran/de/ per/son/ne.'),
        (_MAMAN_A, 'Moi,/ je/ dis/ que/ les/ bon/bons/ Va/lent/ mieux/ que/ la/ rai/son.'),
    ]),
    _chanson('une-souris-verte', 'Une souris verte', '🐭', 78, [
        (_SOURIS_A, 'U/ne/ sou/ris/ ver/te'),
        (_SOURIS_A, 'Qui/ cou/rait/ dans/ l\'her/be,'),
        (_SOURIS_B, 'Je/ l\'at/tra/pe/ par/ la/ queue,'),
        (_SOURIS_B, 'Je/ la/ mon/tre à/ ces/ mes/sieurs.'),
        (_SOURIS_A, 'Ces/ mes/sieurs/ me/ di/sent :'),
        (_SOURIS_A, 'Trem/pez-/la/ dans/ l\'hui/le,'),
        ('sol4 ½, sol4 ½, sol4 ½, sol4 ½, la4 1', 'Trem/pez-/la/ dans/ l\'eau,'),
        ('sol4 ½, sol4 ½, la4 ½, sol4 ½, la4 ½, ré5 ½, sol4 1, ré5 1, sol4 2',
         'Ça/ fe/ra/ un/ es/car/got/ tout/ chaud.'),
    ]),
    _chanson('sur-le-pont-d-avignon', 'Sur le pont d\'Avignon', '🌉', 120, [
        (_AVIGNON_1, 'Sur/ le/ pont/ d\'A/vi/gnon,/ on/ y/ dan/se,/ on/ y/ dan/se,'),
        (_AVIGNON_2, 'Sur/ le/ pont/ d\'A/vi/gnon,/ on/ y/ dan/se/ tous/ en/ rond.'),
    ]),
    _chanson('fais-dodo', 'Fais dodo, Colas', '😴', 80, [
        ('fa#4 1, mi4 ½, ré4 1, ré4 ½, mi4 ½, ré4 ½, mi4 ½, fa#4 1, ré4 ½',
         'Fais/ do/do,/ Co/las,/ mon/ p\'tit/ frè/re,'),
        ('fa#4 1, mi4 ½, ré4 1, ré4 ½, mi4 ½, fa#4 ½, mi4 ½, ré4 2',
         'Fais/ do/do,/ t\'au/ras/ du/ lo/lo.'),
    ]),
]

IDS = {c['id'] for c in CHANSONS}
