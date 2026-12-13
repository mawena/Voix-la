// Tableau : écoute des voix, filtre des doublages, suivi des doublages en cours.
(function () {
  const lecteur = document.getElementById('ecoute-voix');
  let actif = null;
  const PLAY = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4l14 8-14 8z"/></svg>', PAUSE = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg>', ERREUR = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>';
  const remettre = () => { if (actif) { actif.innerHTML = PLAY; actif = null; } };
  lecteur.addEventListener('ended', remettre);
  document.querySelectorAll('.ecouter-voix').forEach(b => b.addEventListener('click', () => {
    const meme = actif === b;
    lecteur.pause(); remettre();
    if (meme) return;
    lecteur.src = b.dataset.src;
    lecteur.play().then(() => { actif = b; b.innerHTML = PAUSE; }).catch(() => { b.innerHTML = ERREUR; });
  }));
})();
(function () {
  const q = document.getElementById('cherche-doublage'), f = document.getElementById('filtre-etat');
  if (!q) return;
  const lignes = [...document.querySelectorAll('#liste-doublages tbody tr')];
  const sans = t => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  function filtrer() {
    const m = sans(q.value.trim()), e = f.value;
    let n = 0;
    for (const tr of lignes) {
      const ok = (!e || tr.dataset.etat === e) && (!m || sans(tr.cells[0].textContent + ' ' + tr.cells[1].textContent).includes(m));
      tr.hidden = !ok; if (ok) n++;
    }
    document.getElementById('aucun-doublage').hidden = n > 0;
  }
  q.addEventListener('input', filtrer); f.addEventListener('change', filtrer);
})();
// Suivi des doublages en cours : recharge la page quand un état change.
(function () {
  const lignes = [...document.querySelectorAll('tr[data-id]')].filter(l => ['en_file', 'en_cours', 'reception'].includes(l.dataset.etat));
  if (!lignes.length) return;
  function lisible(s) {
    s = Math.round(s || 0);
    const d = n => String(n).padStart(2, '0');
    if (s < 60) return s + ' s';
    if (s < 3600) return Math.floor(s / 60) + ' min ' + d(s % 60) + ' s';
    return Math.floor(s / 3600) + ' h ' + d(Math.floor(s % 3600 / 60)) + ' min';
  }
  async function suivre() {
    for (const l of lignes) {
      try {
        const r = await fetch('/doublages/' + l.dataset.id + '/etat', {credentials: 'same-origin'});
        if (!r.ok) continue;
        const e = await r.json();
        if (e.etat !== l.dataset.etat && !window.envoiEnCours) { location.reload(); return; }
        const info = l.querySelector('.info');
        info.textContent = e.etat === 'en_file' && e.position ? 'rang ' + e.position + ' dans la file' : (e.message || '');
        const duree = l.querySelector('.duree');
        if (duree && e.duree_s != null) duree.textContent = lisible(e.duree_s);
        const reste = l.querySelector('.reste');
        if (reste && e.reste_s != null) reste.textContent = e.reste_s > 30 ? '≈ ' + lisible(e.reste_s) + ' restantes' : 'bientôt fini';
        if (e.etape) info.textContent = e.etape + ' (' + lisible(e.etape_s) + ')' + (e.message ? ' — ' + e.message : '');
      } catch (_) {}
    }
    setTimeout(suivre, 5000);
  }
  setTimeout(suivre, 5000);
})();
