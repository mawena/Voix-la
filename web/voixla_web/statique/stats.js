// Mesure d'audience Umami (stats.mawena.cloud) : sans cookie, et sans aucun identifiant personnel.
// Les identifiants de doublage, de voix et les jetons de lien sont remplacés avant l'envoi.
window.voixlaStats = function (type, charge) {
  if (charge && typeof charge.url === 'string') {
    charge.url = charge.url.split(/[?#]/)[0]
      .replace(/^\/(valider|reinitialiser|envois)\/[^/]+/, '/$1/:jeton')
      .replace(/^\/(doublages|voix)\/\d+/, '/$1/:id')
      .replace(/^\/admin\/comptes\/\d+/, '/admin/comptes/:id')
      .replace(/^\/auth\/([^/]+)\/retour.*/, '/auth/$1/retour');
    charge.title = 'Voix-là';
    // référent : seulement le site d'origine, jamais l'adresse complète
    try { const r = new URL(charge.referrer); charge.referrer = r.origin === location.origin ? '' : r.origin + '/'; }
    catch (_) { charge.referrer = ''; }
  }
  return charge;
};
