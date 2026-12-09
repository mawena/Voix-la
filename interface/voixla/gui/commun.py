"""Éléments partagés par les pages : styles, travail hors du fil de l'interface, dialogues, petites briques."""

import threading
import types
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk

CSS = b"""
.badge { font-size: 0.75em; font-weight: bold; padding: 2px 8px; border-radius: 99px; }
.badge.accent { background: @accent_bg_color; color: @accent_fg_color; }
.badge.neutre { background: alpha(currentColor, 0.1); }
.badge.succes { background: alpha(@success_color, 0.18); color: @success_color; }
.badge.alerte { background: alpha(@warning_color, 0.2); color: @warning_color; }
.badge.erreur { background: alpha(@error_color, 0.18); color: @error_color; }
.carte-travail { padding: 16px; }
.chiffres { font-feature-settings: "tnum"; }
.journal { font-family: monospace; font-size: 0.85em; }
.journal text { background: transparent; }
.zone-depot { border: 2px dashed alpha(currentColor, 0.25); border-radius: 12px; padding: 18px; }
.zone-depot.survol { border-color: @accent_color; background: alpha(@accent_bg_color, 0.12); }
.lettre { font-size: 1.5em; font-weight: 800; min-width: 1.6em; }
.etoile { padding: 2px 3px; min-width: 22px; min-height: 22px; }
.etoile.allumee { color: @warning_color; }
.compte-rebours { font-size: 4.5em; font-weight: 800; }
.texte-a-lire { font-size: 1.12em; }
.ecran-media { background: black; border-radius: 8px; }
.bandeau-ecran { padding: 4px 10px; border-radius: 6px; }
.pastille { min-width: 12px; min-height: 12px; border-radius: 99px; }
.etape-icone { min-width: 16px; }
.barre-lecture-progres trough, .barre-lecture-progres trough > progress { min-height: 3px; border-radius: 0; }
.barre-lecture-progres trough { background: alpha(currentColor, 0.08); }
.barre-lecture-image { border-radius: 6px; background: alpha(currentColor, 0.08); }
.barre-lecture-retour { padding: 4px 6px; }
.commandes-lecteur .bouton-lecture { min-width: 38px; min-height: 38px; }
.commandes-lecteur .position-lecture { padding-top: 2px; padding-bottom: 2px; }
.bouton-boucle { font-weight: bold; font-feature-settings: "tnum"; min-width: 34px; }
.plein-ecran { background: black; color: white; }
.plein-ecran-texte { color: white; }
.plein-ecran-tete { padding: 14px 22px; border-radius: 0;
                    background: rgba(0, 0, 0, 0.6); color: white; }
.commandes-plein-ecran { padding: 10px 16px 8px 16px; border-radius: 16px; background: rgba(0, 0, 0, 0.66);
                         color: white; }
"""


# Charte « Graphite » : gris neutres, accent = encre, couleur réservée aux états.
GRAPHITE = {
    False: {  # clair
        "accent_bg_color": "#18181b", "accent_fg_color": "#ffffff", "accent_color": "#18181b",
        "window_bg_color": "#f7f7f8", "window_fg_color": "#18181b",
        "view_bg_color": "#ffffff", "view_fg_color": "#18181b",
        "headerbar_bg_color": "#f7f7f8", "headerbar_fg_color": "#18181b",
        "sidebar_bg_color": "#efeff1", "sidebar_fg_color": "#18181b",
        "card_bg_color": "#ffffff", "card_fg_color": "#18181b",
        "popover_bg_color": "#ffffff", "popover_fg_color": "#18181b",
        "dialog_bg_color": "#ffffff", "dialog_fg_color": "#18181b",
        "success_bg_color": "#2f7d4f", "success_fg_color": "#ffffff", "success_color": "#2f7d4f",
        "warning_bg_color": "#b26b00", "warning_fg_color": "#ffffff", "warning_color": "#b26b00",
        "error_bg_color": "#c0392b", "error_fg_color": "#ffffff", "error_color": "#c0392b",
        "destructive_bg_color": "#c0392b", "destructive_fg_color": "#ffffff", "destructive_color": "#c0392b",
    },
    True: {  # sombre
        "accent_bg_color": "#ececee", "accent_fg_color": "#111113", "accent_color": "#ececee",
        "window_bg_color": "#0e0e10", "window_fg_color": "#ececee",
        "view_bg_color": "#161618", "view_fg_color": "#ececee",
        "headerbar_bg_color": "#0e0e10", "headerbar_fg_color": "#ececee",
        "sidebar_bg_color": "#161618", "sidebar_fg_color": "#ececee",
        "card_bg_color": "#161618", "card_fg_color": "#ececee",
        "popover_bg_color": "#1c1c1f", "popover_fg_color": "#ececee",
        "dialog_bg_color": "#161618", "dialog_fg_color": "#ececee",
        "success_bg_color": "#4caf7a", "success_fg_color": "#111113", "success_color": "#4caf7a",
        "warning_bg_color": "#d9a03f", "warning_fg_color": "#111113", "warning_color": "#d9a03f",
        "error_bg_color": "#e5685c", "error_fg_color": "#111113", "error_color": "#e5685c",
        "destructive_bg_color": "#e5685c", "destructive_fg_color": "#111113", "destructive_color": "#e5685c",
    },
}


def css_graphite(sombre):
    """CSS des couleurs Graphite : @define-color (libadwaita ≤ 1.5) et variables CSS (GTK ≥ 4.16, libadwaita ≥ 1.6)."""
    couleurs = GRAPHITE[bool(sombre)]
    lignes = [f"@define-color {nom} {val};" for nom, val in couleurs.items()]
    if (Gtk.get_major_version(), Gtk.get_minor_version()) >= (4, 16):
        lignes.append(":root { " + " ".join(f"--{nom.replace('_', '-')}: {val};"
                                             for nom, val in couleurs.items()) + " }")
    return "\n".join(lignes).encode()


def installer_css():
    affichage = Gdk.Display.get_default()
    fournisseur = Gtk.CssProvider()
    fournisseur.load_from_data(CSS, -1)
    Gtk.StyleContext.add_provider_for_display(affichage, fournisseur, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    # Couleurs Graphite, rechargées quand le système passe du clair au sombre.
    couleurs = Gtk.CssProvider()
    gestionnaire = Adw.StyleManager.get_default()

    def appliquer(*_):
        couleurs.load_from_data(css_graphite(gestionnaire.get_dark()), -1)

    appliquer()
    Gtk.StyleContext.add_provider_for_display(affichage, couleurs, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    gestionnaire.connect("notify::dark", appliquer)


def en_fil(travail, fini=None, erreur=None):
    """Exécute travail() dans un fil à part, puis fini(résultat) (ou erreur(exception)) dans le fil de l'interface."""
    def lancer():
        try:
            r = travail()
        except Exception as e:  # noqa: BLE001 — remonté à l'interface
            if erreur:
                # e est effacé à la sortie du except : on le fige dans un argument par défaut
                GLib.idle_add(lambda x=e: (erreur(x), False)[1])
            else:
                import traceback
                traceback.print_exc()
            return
        if fini:
            GLib.idle_add(lambda x=r: (fini(x), False)[1])
    threading.Thread(target=lancer, daemon=True).start()


def vider(boite):
    while (enfant := boite.get_first_child()) is not None:
        boite.remove(enfant)


# Les signaux branchés depuis Python (connect, connect_after), par objet : ce que demonter() débranche, et rien d'autre.
# Les signaux que GTK branche lui-même (ajustements des échelles, défilements…) ne sont jamais touchés : les couper
# faisait échouer GTK à sa propre fermeture (avertissements, puis plantage).
# Clé : l'adresse de l'objet GObject (hash), pas son enveloppe Python, qui peut disparaître alors que l'objet vit
# (`widget.add_controller(Gtk.EventControllerKey())` : l'enveloppe du contrôleur est jetée aussitôt). L'entrée part
# avec l'objet (weak_ref de GObject).
_branches = {}


def _oublier_branches(cle):
    _branches.pop(cle, None)


def _suivre_connexions():
    objet = GObject.Object
    if getattr(objet.connect, "_suivi", False):
        return

    def envelopper(original):
        def connect(self, *args, **kw):
            ident = original(self, *args, **kw)
            cle = hash(self)
            liste = _branches.get(cle)
            if liste is None:
                liste = _branches[cle] = []
                self.weak_ref(_oublier_branches, cle)
            liste.append(ident)
            return ident
        connect._suivi = True
        return connect
    objet.connect = envelopper(objet.connect)
    objet.connect_after = envelopper(objet.connect_after)


_suivre_connexions()


def _debrancher(objet):
    """Débranche les signaux que Python a branchés sur objet."""
    for ident in _branches.pop(hash(objet), ()):
        if GObject.signal_handler_is_connected(objet, ident):
            objet.disconnect(ident)


def _retient(v, page):
    """v désigne la page : elle-même, une de ses méthodes, ou une fonction (fermeture sur la page)."""
    return v is page or isinstance(v, types.FunctionType) or (isinstance(v, types.MethodType) and v.__self__ is page)


def demonter(widget, page=None):
    """Défait les liens qui gardent une page en mémoire quand on ne la montrera plus.

    Pourquoi : un widget GTK relié à une méthode de sa page (`b.connect("clicked", lambda *_: self.f())`) et un widget
    dont l'attribut garde la page (`lecteur.proprietaire = page`) forment une boucle page → enfants → page. Les widgets
    d'un arbre GTK sont tenus par leur parent (côté C), donc vivants pour le ramasse-miettes de Python, qui ne peut plus
    rien libérer : chaque page quittée restait en mémoire pour toujours, avec ses tableaux (un résultat ouvert :
    ~20 Mo). On coupe donc, dans tout l'arbre de widget : les signaux branchés depuis Python (sur les widgets, leurs
    contrôleurs, leurs ajustements et les actions de leurs groupes), les raccourcis, la fonction de dessin, et, si page
    est donnée, les attributs qui la désignent (elle, ses méthodes, les fonctions)."""
    enfant = widget.get_first_child()
    while enfant is not None:
        demonter(enfant, page)
        enfant = enfant.get_next_sibling()
    _debrancher(widget)
    if isinstance(widget, Gtk.DrawingArea):
        widget.set_draw_func(None)            # la fonction de dessin (méthode de la page, ou fermeture) est tenue par GTK
    liste = widget.observe_controllers()
    for c in [liste.get_item(i) for i in range(liste.get_n_items())]:
        if c is None:
            continue
        _debrancher(c)
        if isinstance(c, Gtk.ShortcutController):
            widget.remove_controller(c)       # ses raccourcis sont des fermetures qui ne passent pas par les signaux
    if isinstance(widget, Gtk.Range):
        _debrancher(widget.get_adjustment())
    elif isinstance(widget, Gtk.ScrolledWindow):
        _debrancher(widget.get_hadjustment())
        _debrancher(widget.get_vadjustment())
    for nom, v in list(vars(widget).items()):
        if isinstance(v, Gio.ActionGroup):
            for action in v.list_actions():
                a = v.lookup_action(action)
                if a is not None:
                    _debrancher(a)
        elif page is not None and widget is not page:
            if _retient(v, page):
                setattr(widget, nom, None)
            elif hasattr(v, "__dict__") and not isinstance(v, (type, types.ModuleType)):
                # un objet de la page (animateur, suivi…) qui garde une méthode de la page : un niveau suffit
                for k, x in list(vars(v).items()):
                    if _retient(x, page):
                        setattr(v, k, None)


def legende(texte, erreur=False, selectionnable=False):
    return Gtk.Label(label=texte, xalign=0, wrap=True, selectable=selectionnable,
                     css_classes=["caption", "error" if erreur else "dim-label"])


def badge(texte, style="neutre"):
    return Gtk.Label(label=texte, css_classes=["badge", style], valign=Gtk.Align.CENTER)


def echapper(texte):
    return GLib.markup_escape_text(str(texte))


def bouton(libelle=None, icone=None, infobulle=None, styles=(), clic=None, **k):
    b = Gtk.Button(**({"label": libelle} if libelle else {}), **({"icon_name": icone} if icone and not libelle else {}),
                   tooltip_text=infobulle, css_classes=list(styles), **k)
    if libelle and icone:
        contenu = Adw.ButtonContent(label=libelle, icon_name=icone)
        b.set_child(contenu)
    if clic:
        b.connect("clicked", lambda *_: clic())
    return b


def confirmer(parent, titre, corps, libelle, rappel, destructif=True, libelle_annuler="Annuler"):
    d = Adw.AlertDialog(heading=titre, body=corps)
    d.add_response("annuler", libelle_annuler)
    d.add_response("ok", libelle)
    d.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE if destructif
                              else Adw.ResponseAppearance.SUGGESTED)
    d.set_default_response("annuler" if destructif else "ok")
    d.set_close_response("annuler")
    d.connect("response", lambda _d, r: r == "ok" and rappel())
    d.present(parent)
    return d


def informer(parent, titre, corps):
    d = Adw.AlertDialog(heading=titre, body=corps)
    d.add_response("ok", "Fermer")
    d.present(parent)
    return d


def ouvrir_dossier(parent, chemin):
    """Ouvre un dossier dans le gestionnaire de fichiers."""
    Gtk.FileLauncher.new(Gio.File.new_for_path(str(chemin))).launch(parent, None, None, None)


def montrer_fichier(parent, chemin):
    """Ouvre le dossier qui contient ce fichier, fichier sélectionné."""
    Gtk.FileLauncher.new(Gio.File.new_for_path(str(chemin))).open_containing_folder(parent, None, None, None)


def corbeille(chemin, fini):
    """Met un fichier ou un dossier à la corbeille (Gio.File.trash), puis fini(ok, message)."""
    f = Gio.File.new_for_path(str(chemin))

    def termine(fichier, resultat):
        try:
            fichier.trash_finish(resultat)
            fini(True, "")
        except GLib.Error as e:
            fini(False, e.message)
    f.trash_async(GLib.PRIORITY_DEFAULT, None, termine)


def ligne(titre, sous_titre=None, icone=None, activable=False):
    r = Adw.ActionRow(title=echapper(titre), activatable=activable)
    if sous_titre:
        r.set_subtitle(echapper(sous_titre))
    if icone:
        r.add_prefix(Gtk.Image(icon_name=icone))
    return r


def ligne_valeur(titre, valeur, sous_titre=None):
    """Ligne « titre … valeur » (valeur à droite, en chiffres alignés)."""
    r = ligne(titre, sous_titre)
    r.add_suffix(Gtk.Label(label=str(valeur), css_classes=["dim-label", "chiffres"], valign=Gtk.Align.CENTER,
                           selectable=True))
    return r


def page_vide(icone, titre, description, *boutons):
    p = Adw.StatusPage(icon_name=icone, title=titre, description=description, vexpand=True)
    if boutons:
        b = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        for x in boutons:
            b.append(x)
        p.set_child(b)
    return p


def defile(enfant, largeur=760):
    """Contenu centré, limité en largeur, dans une zone qui défile verticalement."""
    clamp = Adw.Clamp(maximum_size=largeur, tightening_threshold=int(largeur * 0.8), child=enfant)
    return Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=clamp)


def boite(vertical=True, espace=12, marges=0, **k):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=espace, **k)
    if marges:
        for cote in ("top", "bottom", "start", "end"):
            getattr(b, f"set_margin_{cote}")(marges)
    return b


def filtre_fichiers(nom, types_mime=(), motifs=()):
    f = Gtk.FileFilter(name=nom)
    for t in types_mime:
        f.add_mime_type(t)
    for m in motifs:
        f.add_pattern(m)
    return f


def liste_filtres(*filtres):
    s = Gio.ListStore.new(Gtk.FileFilter)
    for f in filtres:
        s.append(f)
    return s


FILTRE_VIDEOS = ("Vidéos", ("video/*",), ("*.mp4", "*.mkv", "*.webm", "*.mov", "*.m4v"))
FILTRE_AUDIO = ("Sons et vidéos", ("audio/*", "video/*"), ("*.wav", "*.mp3", "*.ogg", "*.opus", "*.m4a", "*.flac"))


def chemin_de(gfile):
    p = gfile.get_path() if gfile else None
    return Path(p) if p else None


class Page(Adw.NavigationPage):
    """Page racine d'une section : en-tête propre (boutons de la page) et contenu. La fenêtre appelle montrer()
    quand la page devient visible et cacher() quand on la quitte."""

    def __init__(self, fenetre, titre, tag):
        super().__init__(title=titre, tag=tag)
        self.fenetre = fenetre
        self.entete = Adw.HeaderBar()
        self.vue = Adw.ToolbarView()
        self.vue.add_top_bar(self.entete)
        self.set_child(self.vue)
        self.visible_ = False

    def contenu(self, widget):
        self.vue.set_content(widget)

    def montrer(self):
        self.visible_ = True

    def cacher(self):
        self.visible_ = False


class PageProvisoire(Page):
    def __init__(self, fenetre, titre, tag, raison=""):
        super().__init__(fenetre, titre, tag)
        self.contenu(page_vide("dialog-warning-symbolic", f"{titre} indisponible",
                               "Cette page n’a pas pu être chargée." + (f"\n{raison}" if raison else "")))
