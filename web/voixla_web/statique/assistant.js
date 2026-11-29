// Assistant d'ajout de voix pas à pas : préparation, nom, test du micro, phrases lues à voix haute,
// airs connus chantés sur une musique, puis envoi.
// Aucune bibliothèque : Web Audio, MediaRecorder, speechSynthesis (exemple de lecture seulement),
// IndexedDB (prises gardées jusqu'à l'envoi, même si la page est rechargée).
(function () {
  'use strict';
  const racine = document.getElementById('ast');
  if (!racine) return;
  racine.hidden = false;

  const $ = (s, el) => (el || racine).querySelector(s);
  const $$ = (s, el) => Array.from((el || racine).querySelectorAll(s));
  const ecrans = $$('.ast-ecran');
  const ecran = n => ecrans[n];
  const csrf = racine.dataset.csrf || '';
  const reduit = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  const ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const pluriel = (n, mot) => n + ' ' + mot + (n > 1 ? 's' : '');

  // Phrases variées, riches en sons du français (voyelles nasales, r, ch/j, s/z, liaisons).
  const PHRASES = [
    {t: 'Le vent du nord souffle sur les toits gris de la ville.'},
    {t: 'Pourriez-vous me dire à quelle heure part le prochain train ?'},
    {t: 'J’ai acheté du pain, des fruits et un bouquet de fleurs jaunes.'},
    {t: 'Chaque matin, je bois un café bien chaud avant de partir.'},
    {t: 'Quelle belle surprise ! Je ne m’attendais pas du tout à vous voir ici.'},
    {t: 'La rivière traverse doucement la vallée, entre les champs de blé.'},
    {t: 'Il faut absolument que je pense à rappeler ma sœur ce soir.'},
    {t: 'Six chaussettes sèches attendent sagement sur le séchoir.'}
  ];
  const PHRASES_BASE = 6, PAROLE_VISEE = 28; // secondes : on ajoute des phrases en dessous
  const TONS = [-12, -5, 0, 5, 12];

  const etat = {
    etape: 0, accord: false, prenom: '',
    paroles: [],          // index de phrase -> {blob, type, duree}
    nbPhrases: PHRASES_BASE, phrase: 0,
    chansons: [], choisies: [], file: [], enCours: null,
    chants: {},           // id de chanson -> {blob, type, duree}
    ton: 2, occupe: false, envoye: false
  };

  /* ---------- Mémoire locale (IndexedDB) : les prises survivent à un rechargement ---------- */
  const memoire = (function () {
    let bd = null;
    function ouvrir() {
      if (bd) return bd;
      bd = new Promise((ok, ko) => {
        if (!window.indexedDB) return ko(new Error('pas d’IndexedDB'));
        const r = indexedDB.open('voixla-assistant', 1);
        r.onupgradeneeded = () => r.result.createObjectStore('prises');
        r.onsuccess = () => ok(r.result);
        r.onerror = () => ko(r.error);
      });
      return bd;
    }
    function operation(mode, f) {
      return ouvrir().then(b => new Promise((ok, ko) => {
        const t = b.transaction('prises', mode); const res = f(t.objectStore('prises'));
        t.oncomplete = () => ok(res && res.result); t.onerror = () => ko(t.error);
      })).catch(() => null);
    }
    return {
      mettre: (cle, val) => operation('readwrite', s => s.put(val, cle)),
      oter: cle => operation('readwrite', s => s.delete(cle)),
      vider: () => operation('readwrite', s => s.clear()),
      tout: () => ouvrir().then(b => new Promise(ok => {
        const sortie = {}; const t = b.transaction('prises', 'readonly');
        const c = t.objectStore('prises').openCursor();
        c.onsuccess = () => { const k = c.result; if (k) { sortie[k.key] = k.value; k.continue(); } };
        t.oncomplete = () => ok(sortie); t.onerror = () => ok({});
      })).catch(() => ({}))
    };
  })();
  function garderMeta() { memoire.mettre('meta', {prenom: etat.prenom, nbPhrases: etat.nbPhrases}); }

  /* ---------- Son : un seul AudioContext, créé au premier geste (iOS) ---------- */
  let ac = null;
  function audio() {
    if (!ac) {
      const C = window.AudioContext || window.webkitAudioContext;
      if (!C) return null;
      ac = new C();
      try { // débloque la sortie sur iOS
        const b = ac.createBuffer(1, 1, 22050), s = ac.createBufferSource();
        s.buffer = b; s.connect(ac.destination); s.start(0);
      } catch (_) {}
    }
    if (ac.state === 'suspended') ac.resume().catch(() => {});
    return ac;
  }
  ['pointerdown', 'keydown', 'touchend'].forEach(t => document.addEventListener(t, audio, {capture: true, passive: true}));

  const hz = m => 440 * Math.pow(2, (m - 69) / 12);
  // Note douce, proche du piano : fondamentale + octave + éclat aigu bref.
  function note(sortie, m, t, d, vol) {
    const c = ac, f = hz(m), fin = t + Math.max(0.45, Math.min(d * 0.95, 1.8));
    const g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol, t + 0.012);
    g.gain.exponentialRampToValueAtTime(vol * 0.35, t + 0.25);
    g.gain.exponentialRampToValueAtTime(0.0001, fin);
    g.connect(sortie);
    [[f, 'sine', 1], [f * 2, 'sine', 0.25], [f * 4, 'triangle', 0.08]].forEach(([fr, type, a], k) => {
      const o = c.createOscillator(), go = c.createGain();
      o.type = type; o.frequency.value = fr; go.gain.value = a;
      if (k === 2) { go.gain.setValueAtTime(a, t); go.gain.exponentialRampToValueAtTime(0.0001, t + 0.15); }
      o.connect(go); go.connect(g); o.start(t); o.stop(fin + 0.05);
    });
  }
  function bip(sortie, t, aigu) {
    const c = ac, o = c.createOscillator(), g = c.createGain();
    o.type = 'sine'; o.frequency.value = aigu ? 1320 : 880;
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.2, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.15);
    o.connect(g); g.connect(sortie); o.start(t); o.stop(t + 0.2);
  }

  // Joue une chanson. Renvoie {t0, fin, notes:[{t,d,l,i}], arreter}.
  function jouer(chanson, opt) {
    opt = opt || {};
    const c = audio(); if (!c) return null;
    const temps = 60 / (chanson.tempo || 90), decal = opt.decalage || 0, compte = opt.compte || 0;
    const sortie = c.createGain(); sortie.gain.value = 0.7; sortie.connect(c.destination);
    const t0 = c.currentTime + 0.15 + compte * temps;
    for (let k = compte; k >= 1; k--) bip(sortie, t0 - k * temps, k === 1);
    const notes = []; let pos = 0;
    const lignes = chanson.lignes.slice(0, opt.lignes || chanson.lignes.length);
    lignes.forEach((ligne, l) => ligne.notes.forEach(([m, d], i) => {
      const t = t0 + pos * temps, duree = d * temps;
      if (!opt.limite || pos * temps < opt.limite) {
        note(sortie, m + decal, t, duree, 0.22);
        if (i === 0 && opt.basse !== false) note(sortie, m + decal - 12, t, duree * 2, 0.10);
        notes.push({t: t, d: duree, l: l, i: i});
      }
      pos += d;
    }));
    const dernier = notes[notes.length - 1];
    return {
      t0: t0, temps: temps, notes: notes, fin: dernier ? dernier.t + dernier.d : t0,
      arreter() {
        try { sortie.gain.setTargetAtTime(0, c.currentTime, 0.03); setTimeout(() => sortie.disconnect(), 300); } catch (_) {}
      }
    };
  }
  let apercu = null;
  function arreterApercu() { if (apercu) { apercu.arreter(); apercu = null; } }

  /* ---------- Consignes écrites, voix du navigateur pour l'exemple seulement ---------- */
  const synthese = 'speechSynthesis' in window ? window.speechSynthesis : null;
  let voixFr = null, enonce = null;
  function choisirVoix() {
    const v = synthese.getVoices();
    const fr = v.filter(x => /^fr[-_]FR/i.test(x.lang));
    voixFr = fr.find(x => /Amélie|Audrey|Marie|Google|Denise|Hortense/i.test(x.name)) || fr[0] || v.find(x => /^fr/i.test(x.lang)) || null;
  }
  if (synthese) { choisirVoix(); if (synthese.addEventListener) synthese.addEventListener('voiceschanged', choisirVoix); }
  const annonce = $('#ast-annonce');
  // Annonce une consigne aux lecteurs d'écran (rien n'est lu à voix haute).
  function signaler(texte) { annonce.textContent = texte; }
  // Lit un exemple à voix haute.
  function dire(texte) {
    return new Promise(fini => {
      if (!synthese) return fini();
      synthese.cancel();
      enonce = new SpeechSynthesisUtterance(texte); // gardé en mémoire (bogue de Chrome)
      enonce.lang = 'fr-FR'; if (voixFr) enonce.voice = voixFr;
      enonce.rate = 1; enonce.pitch = 1;
      let fait = false;
      const fin = () => { if (fait) return; fait = true; clearTimeout(garde); fini(); };
      const garde = setTimeout(fin, 2000 + texte.length * 110);
      enonce.onend = fin; enonce.onerror = fin;
      synthese.speak(enonce);
    });
  }
  function taire() { if (synthese) synthese.cancel(); }

  /* ---------- Micro ---------- */
  let flux = null, analyseur = null, tampon = null;
  async function micro() {
    if (flux && flux.getAudioTracks().some(p => p.readyState === 'live')) return flux;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { const e = new Error('absent'); e.name = 'Absent'; throw e; }
    const brut = {echoCancellation: false, noiseSuppression: false, autoGainControl: false};
    try { flux = await navigator.mediaDevices.getUserMedia({audio: brut}); }
    catch (e) {
      if (e.name !== 'OverconstrainedError' && e.name !== 'TypeError') throw e;
      flux = await navigator.mediaDevices.getUserMedia({audio: true});
    }
    // Sur iOS, un contexte créé avant l'ouverture du micro reste muet (bascule en mode
    // enregistrement, fréquence d'échantillonnage changée) : on le recrée maintenant.
    await brancher(true);
    return flux;
  }
  // Relie le micro à l'analyseur. neuf = recréer le contexte audio.
  async function brancher(neuf) {
    if (neuf && ac) { try { ac.close(); } catch (_) {} ac = null; }
    const c = audio();
    if (!c || !flux) { analyseur = null; return; }
    const source = c.createMediaStreamSource(flux);
    analyseur = c.createAnalyser(); analyseur.fftSize = 1024;
    tampon = analyseur.getFloatTimeDomainData ? new Float32Array(1024) : new Uint8Array(1024);
    source.connect(analyseur);
    // Safari n'alimente pas un nœud qui n'aboutit pas à la sortie : on le relie par un gain nul.
    const muet = c.createGain(); muet.gain.value = 0;
    analyseur.connect(muet); muet.connect(c.destination);
    if (c.state !== 'running') { try { await c.resume(); } catch (_) {} }
  }
  function diagnostic() {
    const p = flux && flux.getAudioTracks()[0];
    return 'audio : ' + (ac ? ac.state + ', ' + ac.sampleRate + ' Hz' : 'aucun') +
      ' · micro : ' + (p ? p.readyState + (p.muted ? ', coupé' : '') + (p.enabled ? '' : ', désactivé') : 'aucun');
  }
  function volume() {
    if (!analyseur) return 0;
    if (ac && ac.state === 'suspended') ac.resume().catch(() => {});
    let s = 0;
    if (tampon instanceof Float32Array) { analyseur.getFloatTimeDomainData(tampon); for (let k = 0; k < tampon.length; k++) s += tampon[k] * tampon[k]; }
    else { analyseur.getByteTimeDomainData(tampon); for (let k = 0; k < tampon.length; k++) { const v = (tampon[k] - 128) / 128; s += v * v; } }
    return Math.sqrt(s / tampon.length);
  }
  function messageMicro(e) {
    if (!window.isSecureContext) return 'Le micro ne marche que sur une adresse en https.';
    if (!window.MediaRecorder && e.name !== 'NotAllowedError') return ios ? 'Mettez l’iPhone à jour (iOS 14.3 ou plus) et ouvrez la page dans Safari.' : 'Ce navigateur ne sait pas enregistrer. Essayez Chrome, Firefox ou Safari.';
    switch (e.name) {
      case 'Absent': return ios ? 'Ouvrez cette page dans Safari pour utiliser le micro.' : 'Ce navigateur ne sait pas utiliser le micro. Essayez Chrome, Firefox ou Safari.';
      case 'NotAllowedError': case 'SecurityError': case 'PermissionDeniedError':
        return ios ? 'Le micro est bloqué. Touchez « aA » dans la barre d’adresse › Réglages du site web › Micro › Autoriser (ou Réglages › Safari › Micro), puis rechargez la page.'
          : 'Le micro est bloqué. Touchez le cadenas à côté de l’adresse, autorisez le micro, puis rechargez la page.';
      case 'NotFoundError': case 'DevicesNotFoundError': return 'Aucun micro trouvé. Branchez un micro ou des écouteurs avec micro.';
      case 'NotReadableError': case 'AbortError': return 'Le micro est déjà pris par une autre application. Fermez-la et réessayez.';
      default: return 'Le micro ne répond pas (' + (e.name || e.message) + '). Réessayez.';
    }
  }

  /* ---------- Enregistrement ---------- */
  const TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'];
  function typeEnr() {
    if (!window.MediaRecorder) return null;
    if (!MediaRecorder.isTypeSupported) return '';
    return TYPES.find(t => MediaRecorder.isTypeSupported(t)) || '';
  }
  const extension = t => /mp4|aac|m4a/.test(t) ? 'm4a' : /ogg/.test(t) ? 'ogg' : /wav/.test(t) ? 'wav' : 'webm';

  // Démarre une prise. opt.surVolume(v), opt.auto (arrêt après un silence), opt.max (s).
  function enregistrer(opt) {
    const type = typeEnr();
    if (type === null) { const e = new Error('pas de MediaRecorder'); e.name = 'Absent'; throw e; }
    const mr = new MediaRecorder(flux, type ? {mimeType: type} : undefined);
    const morceaux = [], mesures = [];
    let plancher = 1, voix = 0, silence = 0, arrete = false;
    const debut = performance.now();
    const fini = new Promise(ok => {
      mr.onstop = () => {
        const t = mr.mimeType || type || 'audio/webm';
        ok({blob: new Blob(morceaux, {type: t}), type: t, duree: (performance.now() - debut) / 1000, mesures: mesures});
      };
    });
    mr.ondataavailable = e => { if (e.data && e.data.size) morceaux.push(e.data); };
    mr.start(250);
    const minuteur = setInterval(() => {
      const v = volume(); mesures.push(v);
      plancher = Math.min(plancher * 1.002 + 0.00002, Math.max(v, 0.0005));
      const parle = v > Math.max(0.015, plancher * 3);
      if (parle) { voix += 0.05; silence = 0; } else silence += 0.05;
      if (opt.surVolume) opt.surVolume(v, parle);
      const ecoule = (performance.now() - debut) / 1000;
      if ((opt.auto && voix > 0.5 && silence > 1.7) || (opt.max && ecoule > opt.max)) arreter();
    }, 50);
    function arreter() {
      if (arrete) return fini; arrete = true;
      clearInterval(minuteur);
      try { mr.requestData(); } catch (_) {}
      try { mr.stop(); } catch (_) {}
      return fini;
    }
    return {arreter: arreter, fini: fini};
  }
  // Prise valable ? Assez de voix au-dessus du bruit de fond.
  function analyser(prise, minVoix) {
    const m = prise.mesures.slice().sort((a, b) => a - b);
    if (!m.length || !prise.blob.size) return false;
    // Analyseur aveugle (certains iPhone) : on ne peut pas juger, on garde la prise si elle a du contenu.
    if (m[m.length - 1] === 0) return prise.blob.size > 4000;
    const fond = m[Math.floor(m.length * 0.1)], seuil = Math.max(0.006, fond * 2.5);
    const voix = prise.mesures.filter(v => v > seuil).length * 0.05;
    return voix >= minVoix && m[m.length - 1] > 0.03;
  }
  let lecture = null;
  function ecouter(prise) {
    arreterLecture(); taire();
    const url = URL.createObjectURL(prise.blob);
    lecture = new Audio(url);
    lecture.onended = () => URL.revokeObjectURL(url);
    lecture.play().catch(() => {});
  }
  function arreterLecture() { if (lecture) { lecture.pause(); lecture = null; } }
  /* ---------- Navigation ---------- */
  const points = $$('.ast-points li');
  const retour = $('.ast-retour');
  const compteur = $('.ast-compteur');
  function aller(n) {
    quitter();
    etat.etape = n;
    ecrans.forEach((e, k) => { e.hidden = k !== n; });
    points.forEach((p, k) => { p.classList.toggle('fait', k < n); if (k === n) p.setAttribute('aria-current', 'step'); else p.removeAttribute('aria-current'); });
    compteur.textContent = 'Étape ' + (n + 1) + ' sur ' + ecrans.length;
    retour.disabled = n === 0 || etat.envoye;
    racine.dataset.etape = n;
    window.scrollTo({top: Math.max(0, racine.getBoundingClientRect().top + window.scrollY - 8), behavior: reduit ? 'auto' : 'smooth'});
    const titre = $('[tabindex="-1"]', ecran(n)); if (titre) titre.focus({preventScroll: true});
    entrer[n]();
  }
  function quitter() {
    taire(); arreterLecture(); arreterApercu();
    if (enCours) enCours.annuler();
    clearInterval(miroirMinuteur);
  }
  retour.addEventListener('click', () => { if (!etat.occupe && etat.etape > 0) aller(etat.etape - 1); });
  $$('.ast-suivant').forEach(b => b.addEventListener('click', () => aller(+b.dataset.vers)));
  let enCours = null; // prise ou karaoké en cours, avec annuler()

  const entrer = [
    function () { signaler('Étape 1 : préparation. Lisez les conseils et cochez la case pour commencer.'); },
    function () { signaler('Étape 2 : donnez un nom à cette voix.'); champPrenom.focus({preventScroll: true}); },
    entrerMiroir, entrerPhrase, entrerChant, entrerBravo
  ];

  /* ---------- 0. Accord ---------- */
  const accord = $('.ast-accord');
  accord.addEventListener('change', () => { etat.accord = accord.checked; $('.ast-suivant', ecran(0)).disabled = !accord.checked; });

  /* ---------- 1. Nom ---------- */
  const champPrenom = $('#ast-prenom');
  function prenomValide() { return champPrenom.value.trim().length >= 2; }
  champPrenom.addEventListener('input', () => { etat.prenom = champPrenom.value.trim(); $('.ast-suivant', ecran(1)).disabled = !prenomValide(); garderMeta(); });
  champPrenom.addEventListener('keydown', e => { if (e.key === 'Enter' && prenomValide()) { e.preventDefault(); aller(2); } });

  /* ---------- 2. Test du micro ---------- */
  let miroirMinuteur = null;
  const barres = $$('.ast-barres i');
  function entrerMiroir() {
    const e2 = ecran(2), err = $('.ast-erreur', e2);
    err.hidden = true;
    if (flux && analyseur) { lancerMiroir(); return; }
    $('.ast-allumer', e2).hidden = false; $('.ast-suivant', e2).hidden = true;
    $('.ast-bulle', e2).hidden = false;
    $('.ast-bulle', e2).textContent = 'Le navigateur va vous demander l’accès au micro : acceptez-le.';
    signaler('Étape 3 : test du micro. Activez le micro.');
  }
  $('.ast-allumer').addEventListener('click', async () => {
    const e2 = ecran(2), err = $('.ast-erreur', e2), b = $('.ast-allumer', e2);
    audio(); taire(); err.hidden = true; b.disabled = true;
    try { await micro(); if (typeEnr() === null) { const e = new Error(); e.name = 'Absent'; throw e; } lancerMiroir(); }
    catch (e) {
      err.textContent = messageMicro(e); err.hidden = false;
      b.textContent = 'Réessayer';
    }
    b.disabled = false;
  });
  function lancerMiroir() {
    const e2 = ecran(2), suivant = $('.ast-suivant', e2), bulle = $('.ast-bulle', e2), visage = $('.ast-visage', e2);
    $('.ast-allumer', e2).hidden = true; suivant.hidden = false; bulle.hidden = false;
    bulle.textContent = 'Dites quelques mots à voix normale.';
    signaler('Micro activé. Dites quelques mots.');
    let entendu = 0, ecoule = 0, plancher = 1, lisse = 0, reussi = !suivant.disabled;
    let muet = 0, toucher = false, essais = 0;
    // Secours : un toucher sur l'icône recrée l'écoute dans un vrai geste (iOS).
    visage.onclick = async () => {
      if (!toucher) return;
      toucher = false; muet = 0; essais++;
      visage.classList.remove('touche'); visage.tabIndex = -1;
      bulle.textContent = 'Dites quelques mots à voix normale.';
      await brancher(true);
    };
    clearInterval(miroirMinuteur);
    miroirMinuteur = setInterval(() => {
      const v = volume(); ecoule += 0.05;
      // Rien du tout (pas même le souffle du micro) : l'écoute est coupée, pas trop faible.
      muet = v === 0 || !ac || ac.state !== 'running' ? muet + 0.05 : 0;
      if (!reussi && muet > 1.5 && !toucher) {
        toucher = true; visage.classList.add('touche'); visage.tabIndex = 0;
        if (essais < 2) bulle.textContent = 'Aucun son ne parvient. Touchez l’icône du micro pour relancer l’écoute.';
        else {
          bulle.textContent = 'Le son du micro ne parvient pas à la page (' + diagnostic() + '). Vous pouvez continuer : les enregistrements seront vérifiés à chaque étape.';
          reussi = true; suivant.disabled = false;
        }
        signaler(bulle.textContent);
      }
      plancher = Math.min(plancher * 1.003 + 0.00002, Math.max(v, 0.0005));
      lisse = lisse * 0.6 + v * 0.4;
      const n = Math.max(0, Math.min(1, (Math.log10(Math.max(lisse, 1e-4)) + 3) / 2.3)); // -60 dB → 0, ~-7 dB → 1
      visage.style.transform = 'scale(' + (1 + n * 0.12).toFixed(3) + ')';
      barres.forEach((b, k) => { const p = Math.max(0.08, Math.min(1, n * (1.3 - Math.abs(k - 3) * 0.22) + Math.random() * 0.05 * n)); b.style.transform = 'scaleY(' + p.toFixed(3) + ')'; });
      if (v > Math.max(0.006, plancher * 2.5)) entendu += 0.05;
      if (!reussi && entendu > 0.4) {
        reussi = true; suivant.disabled = false; bulle.textContent = 'Votre voix est bien captée. Vous pouvez continuer.';
        bulle.classList.add('ok'); signaler(bulle.textContent);
      } else if (!reussi && ecoule > 9 && !toucher && muet === 0) {
        reussi = true; suivant.disabled = false; bulle.textContent = 'Le son est faible : rapprochez-vous un peu du micro.';
        signaler(bulle.textContent);
      }
    }, 50);
  }

  /* ---------- 3. Lecture de phrases ---------- */
  const e3 = ecran(3);
  const boutonEnr = $('.ast-enregistrer', e3), texteEnr = $('.ast-enr-texte', e3);
  function etatBouton(actif) {
    boutonEnr.classList.toggle('actif', actif);
    texteEnr.textContent = actif ? 'Arrêter' : 'Enregistrer';
    if (!actif) boutonEnr.style.setProperty('--v', 0);
  }
  function dessinerEtoiles() {
    const zone = $('.ast-etoiles', e3); zone.textContent = '';
    const fait = etat.paroles.filter(Boolean).length;
    const titre = document.createElement('p'); titre.className = 'ast-etape-phrase';
    titre.textContent = 'Phrase ' + (etat.phrase + 1) + ' sur ' + etat.nbPhrases + ' · ' + pluriel(fait, 'enregistrée');
    const segs = document.createElement('div'); segs.className = 'ast-segments';
    for (let k = 0; k < etat.nbPhrases; k++) {
      const s = document.createElement('span');
      s.className = 'ast-etoile' + (etat.paroles[k] ? ' pleine' : '') + (k === etat.phrase ? ' ici' : '');
      segs.appendChild(s);
    }
    zone.append(titre, segs);
  }
  function dureeParole() { return etat.paroles.reduce((s, p) => s + (p ? p.duree : 0), 0); }
  function entrerPhrase() {
    if (!flux) { aller(2); return; }
    const k = Math.min(etat.phrase, etat.nbPhrases - 1); etat.phrase = k;
    const p = PHRASES[k];
    $('.ast-texte', e3).textContent = p.t;
    $('.ast-erreur', e3).hidden = true;
    $('.ast-apres', e3).hidden = !etat.paroles[k];
    $('.ast-dire', e3).hidden = !synthese;
    etatBouton(false); boutonEnr.disabled = false;
    dessinerEtoiles();
    signaler('Phrase ' + (k + 1) + ' sur ' + etat.nbPhrases + ' : ' + p.t + '. Lisez-la à voix haute après avoir touché Enregistrer.');
  }
  $('.ast-dire', e3).addEventListener('click', () => { if (!etat.occupe) { arreterLecture(); dire(PHRASES[etat.phrase].t); } });
  boutonEnr.addEventListener('click', async () => {
    if (etat.occupe && enCours && enCours.arreter) { enCours.arreter(); return; }
    if (etat.occupe) return;
    taire(); arreterLecture();
    const err = $('.ast-erreur', e3); err.hidden = true;
    try { await micro(); } catch (e) { err.textContent = messageMicro(e); err.hidden = false; return; }
    etat.occupe = true; retour.disabled = true;
    etatBouton(true);
    $('.ast-apres', e3).hidden = true;
    let prise;
    try {
      prise = enregistrer({auto: true, max: 12, surVolume: v => boutonEnr.style.setProperty('--v', Math.min(1, v * 8).toFixed(3))});
    } catch (e) { etat.occupe = false; retour.disabled = false; etatBouton(false); err.textContent = messageMicro(e); err.hidden = false; return; }
    let annule = false;
    enCours = {arreter: () => prise.arreter(), annuler: () => { annule = true; prise.arreter(); }};
    const r = await prise.fini;
    enCours = null; etat.occupe = false; retour.disabled = false;
    etatBouton(false);
    if (annule || etat.etape !== 3) return;
    const k = etat.phrase;
    if (!analyser(r, 0.6)) {
      $('.ast-apres', e3).hidden = !etat.paroles[k];
      err.textContent = 'La voix était trop faible ou absente. Parlez un peu plus fort, puis recommencez.';
      err.hidden = false;
      return;
    }
    etat.paroles[k] = {blob: r.blob, type: r.type, duree: r.duree};
    memoire.mettre('parole-' + k, etat.paroles[k]);
    if (k === etat.nbPhrases - 1 && etat.nbPhrases < PHRASES.length && dureeParole() < PAROLE_VISEE && etat.paroles.filter(Boolean).length >= etat.nbPhrases) {
      etat.nbPhrases++; garderMeta();
    }
    dessinerEtoiles();
    $('.ast-apres', e3).hidden = false;
    signaler('Phrase enregistrée.');
    $('.ast-phrase-suivante', e3).focus({preventScroll: true});
  });
  $('.ast-ecouter-prise', e3).addEventListener('click', () => { const p = etat.paroles[etat.phrase]; if (p) ecouter(p); });
  $('.ast-refaire', e3).addEventListener('click', () => { arreterLecture(); entrerPhrase(); });
  function phraseSuivante() {
    const vide = [];
    for (let k = 0; k < etat.nbPhrases; k++) if (!etat.paroles[k]) vide.push(k);
    const apres = vide.find(k => k > etat.phrase);
    if (apres !== undefined) { etat.phrase = apres; entrerPhrase(); }
    else if (etat.phrase < etat.nbPhrases - 1) { etat.phrase++; entrerPhrase(); }
    else aller(4);
  }
  $('.ast-phrase-suivante', e3).addEventListener('click', () => { arreterLecture(); phraseSuivante(); });
  $('.ast-passer', e3).addEventListener('click', () => { if (etat.occupe) return; arreterLecture(); phraseSuivante(); });

  /* ---------- 4. Chant ---------- */
  const e4 = ecran(4), vueChoix = $('.ast-choix', e4), vueKaraoke = $('.ast-karaoke', e4);
  let chargement = null;
  function chargerChansons() {
    if (!chargement) {
      chargement = fetch(racine.dataset.chansons, {credentials: 'same-origin'})
        .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(d => { etat.chansons = (d.chansons || []).filter(c => c && c.id && c.lignes && c.lignes.length); return etat.chansons; })
        .catch(e => { chargement = null; throw e; });
    }
    return chargement;
  }
  chargerChansons().catch(() => {});
  const chanson = id => etat.chansons.find(c => c.id === id);

  function entrerChant() {
    vueChoix.hidden = false; vueKaraoke.hidden = true;
    const err = $('.ast-erreur', vueChoix); err.hidden = true;
    chargerChansons().then(dessinerCartes, () => {
      err.textContent = '';
      err.append('Impossible de charger la liste des airs. ');
      const b = document.createElement('button'); b.type = 'button'; b.className = 'ast-lien'; b.textContent = 'Réessayer';
      b.addEventListener('click', entrerChant); err.append(b); err.hidden = false;
    });
    const nb = Object.keys(etat.chants).length;
    signaler(nb ? pluriel(nb, 'air') + ' déjà ' + (nb > 1 ? 'enregistrés' : 'enregistré') + '. Choisissez-en d’autres ou terminez.' : 'Étape 5 : chant. Choisissez deux ou trois airs.');
  }
  function dessinerCartes() {
    const zone = $('.ast-chansons', e4); zone.textContent = '';
    etat.chansons.forEach(c => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'ast-carte';
      b.setAttribute('aria-pressed', String(etat.choisies.includes(c.id)));
      const ti = document.createElement('span'); ti.className = 'ast-carte-titre'; ti.textContent = c.titre;
      b.append(ti);
      if (etat.chants[c.id]) { const ok = document.createElement('span'); ok.className = 'ast-carte-faite'; ok.textContent = 'Enregistré'; b.append(ok); }
      b.addEventListener('click', () => {
        const i = etat.choisies.indexOf(c.id);
        if (i >= 0) { etat.choisies.splice(i, 1); arreterApercu(); }
        else {
          etat.choisies.push(c.id);
          taire(); arreterApercu();
          apercu = jouer(c, {decalage: TONS[etat.ton], limite: 7, basse: true});
        }
        b.setAttribute('aria-pressed', String(i < 0));
        majChoix();
      });
      zone.appendChild(b);
    });
    majChoix();
  }
  function majChoix() {
    const n = etat.choisies.length, chanter = $('.ast-chanter', e4);
    chanter.disabled = !n;
    chanter.textContent = n ? 'Chanter (' + n + ')' : 'Chanter';
    $('.ast-vers-bravo', e4).hidden = !Object.keys(etat.chants).length;
  }
  $('.ast-chanter', e4).addEventListener('click', () => {
    arreterApercu();
    etat.file = etat.choisies.slice();
    if (etat.file.length) ouvrirKaraoke(etat.file[0]);
  });
  $('.ast-vers-bravo', e4).addEventListener('click', () => aller(5));
  $('.ast-autres', e4).addEventListener('click', () => { if (!etat.occupe) { quitter(); entrerChant(); } });

  // Karaoké
  const zoneSyll = $('.ast-syllabes', e4), balle = $('.ast-balle', e4), suivanteK = $('.ast-ligne-suivante', e4), decompte = $('.ast-decompte', e4);
  let ligneAffichee = -1, spans = [];
  function afficherLigne(c, l) {
    ligneAffichee = l; zoneSyll.textContent = ''; spans = [];
    const ligne = c.lignes[l];
    if (!ligne) return;
    ligne.syllabes.forEach(s => { const sp = document.createElement('span'); sp.textContent = s; zoneSyll.appendChild(sp); spans.push(sp); });
    const suiv = c.lignes[l + 1];
    suivanteK.textContent = suiv ? suiv.syllabes.join('') : '';
    zoneSyll.classList.remove('entre'); void zoneSyll.offsetWidth; zoneSyll.classList.add('entre');
  }
  function placerBalle(i, frac) {
    const a = spans[i]; if (!a) return;
    const b = spans[i + 1] || a;
    const xa = a.offsetLeft + a.offsetWidth / 2 - (a.textContent.endsWith(' ') ? 6 : 0), xb = b.offsetLeft + b.offsetWidth / 2 - (b.textContent.endsWith(' ') ? 6 : 0);
    const ya = a.offsetTop, yb = b.offsetTop;
    const f = Math.max(0, Math.min(1, frac));
    const x = xa + (xb - xa) * f, y = ya + (yb - ya) * f - (reduit ? 0 : Math.sin(Math.PI * f) * 14);
    balle.style.transform = 'translate(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px)';
  }
  function majTon() {
    const d = TONS[etat.ton];
    $('.ast-ton-niveau', e4).textContent = d === 0 ? 'Ton d’origine' : d > 0 ? (d > 6 ? 'Beaucoup plus aigu' : 'Plus aigu') : (d < -6 ? 'Beaucoup plus grave' : 'Plus grave');
    $('.ast-grave', e4).disabled = etat.ton === 0; $('.ast-aigu', e4).disabled = etat.ton === TONS.length - 1;
  }
  function essaiTon() { const c = chanson(etat.enCours); arreterApercu(); if (c) apercu = jouer(c, {decalage: TONS[etat.ton], lignes: 1}); }
  $('.ast-grave', e4).addEventListener('click', () => { if (etat.ton > 0 && !etat.occupe) { etat.ton--; majTon(); essaiTon(); } });
  $('.ast-aigu', e4).addEventListener('click', () => { if (etat.ton < TONS.length - 1 && !etat.occupe) { etat.ton++; majTon(); essaiTon(); } });

  function ouvrirKaraoke(id) {
    const c = chanson(id); if (!c) return;
    etat.enCours = id;
    vueChoix.hidden = true; vueKaraoke.hidden = false;
    const rang = etat.file.indexOf(id);
    $('.ast-k-titre', e4).textContent = c.titre + (etat.file.length > 1 ? ' · air ' + (rang + 1) + ' sur ' + etat.file.length : '');
    $('.ast-erreur', vueKaraoke).hidden = true;
    $('.ast-commencer', e4).hidden = !!etat.chants[id]; $('.ast-stop', e4).hidden = true; $('.ast-ton', e4).hidden = false;
    $('.ast-apres', vueKaraoke).hidden = !etat.chants[id];
    const restantes = etat.file.slice(rang + 1);
    $('.ast-chanson-suivante', e4).textContent = restantes.length ? 'Air suivant' : 'Terminer';
    decompte.hidden = true;
    afficherLigne(c, 0); requestAnimationFrame(() => placerBalle(0, 0));
    majTon();
    signaler(c.titre + '. Touchez Commencer : quatre bips, puis chantez avec la musique en suivant le texte.');
  }
  $('.ast-commencer', e4).addEventListener('click', lancerKaraoke);
  $('.ast-stop', e4).addEventListener('click', () => { if (enCours && enCours.arreter) enCours.arreter(); });
  async function lancerKaraoke() {
    const c = chanson(etat.enCours); if (!c || etat.occupe) return;
    const err = $('.ast-erreur', vueKaraoke); err.hidden = true;
    taire(); arreterApercu(); arreterLecture();
    if (!audio()) { err.textContent = 'Ce navigateur ne sait pas jouer la musique.'; err.hidden = false; return; }
    try { await micro(); } catch (e) { err.textContent = messageMicro(e); err.hidden = false; return; }
    etat.occupe = true; retour.disabled = true;
    $('.ast-commencer', e4).hidden = true; $('.ast-ton', e4).hidden = true; $('.ast-apres', vueKaraoke).hidden = true;
    $('.ast-stop', e4).hidden = false; $('.ast-autres', e4).hidden = true;
    let prise;
    try { prise = enregistrer({max: 240}); }
    catch (e) { etat.occupe = false; retour.disabled = false; err.textContent = messageMicro(e); err.hidden = false; $('.ast-commencer', e4).hidden = false; $('.ast-stop', e4).hidden = true; $('.ast-autres', e4).hidden = false; return; }
    const jeu = jouer(c, {decalage: TONS[etat.ton], compte: 4});
    let fini = false, annule = false, image = 0;
    const terminer = () => { if (fini) return; fini = true; cancelAnimationFrame(image); jeu.arreter(); decompte.hidden = true; };
    enCours = {
      arreter: () => { terminer(); prise.arreter(); },
      annuler: () => { annule = true; terminer(); prise.arreter(); }
    };
    afficherLigne(c, 0);
    let dernierChiffre = 0;
    (function animer() {
      if (fini) return;
      const t = ac.currentTime;
      if (t < jeu.t0) {
        const k = Math.ceil((jeu.t0 - t) / jeu.temps);
        if (k !== dernierChiffre && k >= 1 && k <= 4) {
          dernierChiffre = k; decompte.hidden = false; decompte.textContent = k;
          decompte.classList.remove('pop'); void decompte.offsetWidth; decompte.classList.add('pop');
        }
        placerBalle(0, 0);
      } else {
        decompte.hidden = true;
        let n = 0; while (n + 1 < jeu.notes.length && jeu.notes[n + 1].t <= t) n++;
        const no = jeu.notes[n];
        if (no.l !== ligneAffichee) afficherLigne(c, no.l);
        spans.forEach((s, k) => { s.classList.toggle('chante', k < no.i); s.classList.toggle('ici', k === no.i); });
        const suiv = jeu.notes[n + 1];
        const memeLigne = suiv && suiv.l === no.l;
        placerBalle(no.i, memeLigne ? (t - no.t) / (suiv.t - no.t) : 0);
        if (t > jeu.fin + 0.6) { enCours.arreter(); return; }
      }
      image = requestAnimationFrame(animer);
    })();
    const r = await prise.fini;
    enCours = null; etat.occupe = false; retour.disabled = false;
    $('.ast-stop', e4).hidden = true; $('.ast-commencer', e4).hidden = false; $('.ast-ton', e4).hidden = false; $('.ast-autres', e4).hidden = false;
    spans.forEach(s => s.classList.remove('ici', 'chante'));
    if (annule || etat.etape !== 4) return;
    afficherLigne(c, 0); placerBalle(0, 0);
    if (r.duree < 6 || !analyser(r, 2)) {
      $('.ast-apres', vueKaraoke).hidden = !etat.chants[c.id];
      err.textContent = r.duree < 6 ? 'Enregistrement trop court. Touchez Commencer pour reprendre.' : 'La voix était trop faible. Chantez un peu plus fort, puis recommencez.';
      err.hidden = false;
      return;
    }
    etat.chants[c.id] = {blob: r.blob, type: r.type, duree: r.duree};
    memoire.mettre('chant-' + c.id, etat.chants[c.id]);
    $('.ast-apres', vueKaraoke).hidden = false;
    $('.ast-commencer', e4).hidden = true;
    signaler('Air enregistré.');
    $('.ast-chanson-suivante', e4).focus({preventScroll: true});
  }
  $('.ast-ecouter-chant', e4).addEventListener('click', () => { const p = etat.chants[etat.enCours]; if (p) ecouter(p); });
  $('.ast-refaire-chant', e4).addEventListener('click', () => { arreterLecture(); $('.ast-apres', vueKaraoke).hidden = true; $('.ast-commencer', e4).hidden = false; $('.ast-commencer', e4).focus(); });
  $('.ast-chanson-suivante', e4).addEventListener('click', () => {
    arreterLecture();
    const i = etat.file.indexOf(etat.enCours);
    if (i >= 0 && i + 1 < etat.file.length) ouvrirKaraoke(etat.file[i + 1]);
    else aller(5);
  });

  /* ---------- 5. Envoi ---------- */
  const e5 = ecran(5);
  function entrerBravo() {
    const nbP = etat.paroles.filter(Boolean).length, nbC = Object.keys(etat.chants).length;
    const bilan = $('.ast-bilan', e5); bilan.textContent = '';
    const liste = document.createElement('dl'); liste.className = 'ast-recap';
    [['Nom', etat.prenom || '—'], ['Lecture', pluriel(nbP, 'phrase') + ' (' + Math.round(dureeParole()) + ' s)'], ['Chant', pluriel(nbC, 'air')]].forEach(([k, v]) => {
      const dt = document.createElement('dt'); dt.textContent = k;
      const dd = document.createElement('dd'); dd.textContent = v;
      liste.append(dt, dd);
    });
    bilan.append(liste);
    const err = $('.ast-erreur', e5), bouton = $('.ast-envoyer', e5);
    err.hidden = true; $('.ast-changer-prenom', e5).hidden = true;
    if (etat.envoye) { bouton.hidden = true; return; }
    if (!nbP || !nbC) {
      bouton.disabled = true;
      err.textContent = !nbP ? 'Il faut au moins une phrase enregistrée. Revenez à l’étape Lecture.' : 'Il faut au moins un air chanté. Revenez à l’étape Chant.';
      err.hidden = false;
      return;
    }
    bouton.disabled = false;
    signaler('Étape 6 : envoi. ' + pluriel(nbP, 'phrase') + ' et ' + pluriel(nbC, 'air') + ' prêts à être envoyés.');
  }
  function progression(p) {
    const piste = $('.ast-piste', e5);
    piste.style.setProperty('--p', p.toFixed(3));
    piste.setAttribute('aria-valuenow', Math.round(p * 100));
    $('.ast-pourcent', e5).textContent = p >= 0.95 && p < 1 ? 'Traitement sur le serveur…' : Math.round(p * 100) + ' %';
  }
  let essais = 0;
  function envoyer() {
    if (etat.occupe || etat.envoye) return;
    const err = $('.ast-erreur', e5), bouton = $('.ast-envoyer', e5);
    err.hidden = true; $('.ast-changer-prenom', e5).hidden = true;
    const fd = new FormData();
    fd.append('csrf', csrf); fd.append('nom', etat.prenom);
    etat.paroles.forEach((p, k) => { if (p) fd.append('parole', p.blob, 'parole-' + (k + 1) + '.' + extension(p.type)); });
    Object.keys(etat.chants).forEach(id => { const c = etat.chants[id]; fd.append('chant', c.blob, 'chant-' + id + '.' + extension(c.type)); fd.append('chant_chanson', id); });
    etat.occupe = true; retour.disabled = true; bouton.disabled = true; bouton.textContent = 'Envoi en cours…';
    $('.ast-lancement', e5).hidden = false;
    progression(0);
    signaler('Envoi en cours.');
    const x = new XMLHttpRequest();
    x.open('POST', racine.dataset.envoi);
    x.setRequestHeader('X-CSRF', csrf);
    x.setRequestHeader('Accept', 'application/json');
    x.timeout = 15 * 60 * 1000;
    x.upload.onprogress = e => { if (e.lengthComputable) progression(0.95 * e.loaded / e.total); };
    x.onload = () => {
      let r = null; try { r = JSON.parse(x.responseText); } catch (_) {}
      if (x.status >= 200 && x.status < 300 && r && r.ok) reussite(r);
      else echec((r && r.erreur) || (x.status === 403 ? 'La page a expiré. Rechargez-la : les enregistrements sont gardés.' : 'Le serveur a répondu ' + x.status + '.'), x.status >= 500);
    };
    x.onerror = () => echec('Pas de connexion à Internet. Vérifiez le réseau puis réessayez : les enregistrements sont gardés.', true);
    x.ontimeout = () => echec('L’envoi a pris trop de temps. Réessayez.', true);
    x.send(fd);
  }
  function echec(texte, reseau) {
    etat.occupe = false; retour.disabled = false;
    $('.ast-lancement', e5).hidden = true;
    progression(0);
    const err = $('.ast-erreur', e5), bouton = $('.ast-envoyer', e5);
    err.textContent = texte; err.hidden = false;
    bouton.disabled = false; bouton.textContent = 'Réessayer';
    $('.ast-changer-prenom', e5).hidden = reseau;
    if (reseau && essais++ < 3) { // nouvel essai automatique quand le réseau revient
      const reprendre = () => { window.removeEventListener('online', reprendre); if (etat.etape === 5 && !etat.envoye) envoyer(); };
      if (navigator.onLine === false) window.addEventListener('online', reprendre);
    }
  }
  function reussite(r) {
    etat.occupe = false; etat.envoye = true;
    progression(1);
    $('.ast-lancement', e5).hidden = true;
    memoire.vider();
    $('.ast-envoyer', e5).hidden = true; retour.disabled = true;
    const fin = $('.ast-fin', e5); fin.hidden = false; if (r.redirection) fin.href = r.redirection;
    const msg = r.message || 'Votre voix a bien été envoyée. Elle apparaîtra dans le tableau une fois prête.';
    const ok = $('.ast-succes', e5); ok.textContent = msg; ok.hidden = false;
    signaler(msg);
    fin.focus();
  }
  $('.ast-envoyer', e5).addEventListener('click', envoyer);
  $('.ast-changer-prenom', e5).addEventListener('click', () => aller(1));

  /* ---------- Ne jamais perdre les prises ---------- */
  window.addEventListener('beforeunload', e => {
    const prises = etat.paroles.some(Boolean) || Object.keys(etat.chants).length;
    if ((prises && !etat.envoye) || etat.occupe) { e.preventDefault(); e.returnValue = ''; }
  });
  // Reprise après un rechargement : nom et prises gardés dans IndexedDB.
  memoire.tout().then(t => {
    if (!t) return;
    let nb = 0;
    Object.keys(t).forEach(cle => {
      const v = t[cle]; if (!v) return;
      if (cle === 'meta') {
        if (v.prenom) { etat.prenom = v.prenom; champPrenom.value = v.prenom; $('.ast-suivant', ecran(1)).disabled = !prenomValide(); }
        if (v.nbPhrases) etat.nbPhrases = Math.min(PHRASES.length, Math.max(PHRASES_BASE, v.nbPhrases));
      } else if (cle.indexOf('parole-') === 0 && v.blob) { etat.paroles[+cle.slice(7)] = v; nb++; }
      else if (cle.indexOf('chant-') === 0 && v.blob) { etat.chants[cle.slice(6)] = v; nb++; }
    });
    if (nb) {
      const p = $('.ast-reprise', ecran(0));
      p.textContent = pluriel(nb, 'enregistrement') + ' de la session précédente ' + (nb > 1 ? 'sont gardés' : 'est gardé') + '. ';
      const b = document.createElement('button'); b.type = 'button'; b.className = 'ast-lien'; b.textContent = 'Tout effacer et recommencer';
      b.addEventListener('click', () => {
        if (!confirm('Effacer les enregistrements gardés ?')) return;
        memoire.vider(); etat.paroles = []; etat.chants = {}; etat.nbPhrases = PHRASES_BASE; etat.phrase = 0; p.hidden = true;
      });
      p.append(b); p.hidden = false;
      const premiere = etat.paroles.findIndex(x => !x);
      etat.phrase = premiere >= 0 && premiere < etat.nbPhrases ? premiere : (etat.paroles.length >= etat.nbPhrases ? etat.nbPhrases - 1 : etat.paroles.length);
    }
  });

  aller(0);
})();
