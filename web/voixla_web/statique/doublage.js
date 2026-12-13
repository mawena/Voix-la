// Page d'un doublage : suivi en direct, Media Session, choix de la piste, paroles.
(function () {
  const carte = document.getElementById('doublage');
  const media = document.getElementById('media');
  function lisible(s) {
    s = Math.round(s || 0);
    const z = n => String(n).padStart(2, '0');
    if (s < 60) return s + ' s';
    if (s < 3600) return Math.floor(s / 60) + ' min ' + z(s % 60) + ' s';
    return Math.floor(s / 3600) + ' h ' + z(Math.floor(s % 3600 / 60)) + ' min';
  }
  // Suivi en direct tant que le doublage n'est pas fini.
  if (['en_file', 'en_cours'].includes(carte.dataset.etat)) {
    (async function suivre() {
      try {
        const r = await fetch('/doublages/' + carte.dataset.id + '/etat', {credentials: 'same-origin'});
        if (r.ok) {
          const e = await r.json();
          if (e.etat !== carte.dataset.etat) { location.reload(); return; }
          document.querySelectorAll('.duree').forEach(x => { if (e.duree_s != null) x.textContent = lisible(e.duree_s); });
          const reste = carte.querySelector('.reste');
          if (reste && e.reste_s != null) reste.textContent = e.reste_s > 30 ? '≈ ' + lisible(e.reste_s) + ' restantes' : 'bientôt fini';
          const info = carte.querySelector('.info');
          info.textContent = e.etat === 'en_file' && e.position ? 'Rang ' + e.position + ' dans la file'
            : (e.etape ? e.etape + ' (' + lisible(e.etape_s) + ')' : '') + (e.message ? (e.etape ? ' — ' : '') + e.message : '');
          const courante = document.querySelector('.etapes-liste li.en-cours .chiffre');
          if (courante && e.etape_s != null) courante.textContent = 'en cours, ' + lisible(e.etape_s);
        }
      } catch (_) {}
      setTimeout(suivre, 5000);
    })();
  }
  if (!media) return;
  // Écran verrouillé et notification du téléphone (Media Session).
  if ('mediaSession' in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({title: carte.dataset.titre, artist: 'Voix ' + carte.dataset.voix, album: 'Voix-là',
      artwork: [{src: '/statique/favicon.svg', sizes: 'any', type: 'image/svg+xml'}]});
    const pas = s => () => { media.currentTime = Math.max(0, Math.min(media.duration || 0, media.currentTime + s)); };
    for (const [a, f] of [['play', () => media.play()], ['pause', () => media.pause()], ['seekbackward', pas(-10)], ['seekforward', pas(10)],
                          ['seekto', e => { media.currentTime = e.seekTime; }]]) {
      try { navigator.mediaSession.setActionHandler(a, f); } catch (_) {}
    }
  }
  // Choix de l'écoute : le média principal garde la main (temps, lecture), la piste choisie le suit.
  const piste = document.getElementById('piste');
  if (piste) {
    let choisie = '';
    const caler = () => { if (choisie && Math.abs(piste.currentTime - media.currentTime) > 0.25) piste.currentTime = media.currentTime; };
    media.addEventListener('play', () => { if (choisie) { caler(); piste.play().catch(() => {}); } });
    media.addEventListener('pause', () => piste.pause());
    media.addEventListener('seeked', caler);
    media.addEventListener('timeupdate', caler);
    media.addEventListener('ratechange', () => { piste.playbackRate = media.playbackRate; });
    media.addEventListener('volumechange', () => { if (choisie) piste.volume = media.volume; });
    document.querySelectorAll('.ecoute .puce').forEach(b => b.addEventListener('click', () => {
      document.querySelectorAll('.ecoute .puce').forEach(x => { x.classList.toggle('active', x === b); x.setAttribute('aria-pressed', x === b); });
      choisie = b.dataset.piste;
      if (!choisie) { piste.pause(); piste.removeAttribute('src'); piste.load(); media.muted = false; return; }
      piste.src = '/doublages/' + carte.dataset.id + '/piste/' + choisie;
      piste.volume = media.volume;
      media.muted = true;
      piste.addEventListener('loadedmetadata', () => { piste.currentTime = media.currentTime; if (!media.paused) piste.play().catch(() => {}); }, {once: true});
    }));
  }
  // Paroles synchronisées (fichier lrc rendu avec le doublage).
  const zone = document.getElementById('paroles');
  if (!zone) return;
  fetch('/doublages/' + carte.dataset.id + '/fichier/lrc', {credentials: 'same-origin'}).then(r => r.ok ? r.text() : '').then(texte => {
    const lignes = [];
    for (const l of texte.split(/\r?\n/)) {
      const m = l.match(/^\[(\d+):(\d+(?:\.\d+)?)\](.*)$/);
      if (m && m[3].trim()) lignes.push({t: +m[1] * 60 + +m[2], texte: m[3].trim()});
    }
    if (!lignes.length) return;
    zone.hidden = false;
    const els = lignes.map(l => {
      const p = document.createElement('p');
      p.textContent = l.texte;
      p.addEventListener('click', () => { media.currentTime = l.t; media.play(); });
      zone.appendChild(p);
      return p;
    });
    let active = -1;
    media.addEventListener('timeupdate', () => {
      let i = -1;
      while (i + 1 < lignes.length && lignes[i + 1].t <= media.currentTime + 0.15) i++;
      if (i === active) return;
      if (active >= 0) els[active].classList.remove('active');
      active = i;
      if (i >= 0) {
        els[i].classList.add('active');
        zone.scrollTo({top: els[i].offsetTop - zone.clientHeight / 2 + els[i].clientHeight / 2, behavior: 'smooth'});
      }
    });
  });
})();
