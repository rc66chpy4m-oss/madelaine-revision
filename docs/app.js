/* ==========================================================================
   Madelaine avant l'aube — Application Web statique & PWA
   Base unique partagée : ./data/content.json
   Progression compatible avec python_app/progress.json
   ========================================================================== */

(() => {
  'use strict';

  const STORAGE_KEY = 'madelaine_progress_v1';
  const FICHE_CAT_ORDER = ['Repères', 'Résumé', 'Thèmes', 'Style & Portée', 'Méthode'];
  const CHAR_GROUP_ORDER = ['Les Montées', 'Les maîtres', 'Animaux', 'La Foye'];
  const DIFF_LABELS = { 1: 'Repères', 2: 'Approfondi', 3: 'Analyse fine' };
  const VALID_VIEWS = ['dashboard', 'course', 'fiches', 'characters', 'timeline', 'quotes', 'flashcards', 'quiz', 'search'];

  /* ---------- État global ---------- */
  let DB = null;
  let progress = defaultProgress();
  let currentView = 'dashboard';
  let deferredInstallPrompt = null;
  let toastTimer = null;

  const ui = {
    spotlightQuoteId: null,
    selectedLessonId: null,
    lessonChecks: {}, // { 'l01:0': chosenIdx }
    ficheCat: 'Toutes',
    ficheSearch: '',
    selectedFicheId: null,
    charTab: 'characters',
    charGroup: 'Tous',
    charSearch: '',
    tlTab: 'timeline',
    tlPart: 'all',
    chronoItems: [],
    chronoValidated: false,
    quoteTheme: 'Tous',
    quotePart: 'all',
    quoteSearch: '',
    quoteTestMode: false,
    quoteRevealed: new Set(),
    fcCategory: 'Toutes',
    fcDeck: [],
    fcIndex: 0,
    fcFlipped: false,
    quizMode: 'practice', // practice | exam | mistakes
    quizPart: 'all',
    quizDiff: 'all',
    quizCount: '10',
    quizSession: null, // { mode, modeLabel, questions, index, score, answeredChoice, results, remainingSec, timerId, finished }
    searchQuery: '',
  };

  /* ---------- Références DOM ---------- */
  const $ = (id) => document.getElementById(id);
  const elMain = $('app-main');
  const elSidebar = $('sidebar');
  const elBackdrop = $('drawer-backdrop');
  const elToast = $('toast');
  const elSearchInput = $('global-search-input');

  /* ---------- Utilitaires ---------- */
  function esc(val) {
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function norm(str) {
    return String(str ?? '')
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '');
  }

  function shuffle(arr) {
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  function nowIso() {
    return new Date().toISOString().slice(0, 19);
  }

  function formatTime(sec) {
    const s = Math.max(0, Math.floor(sec));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
  }

  function formatShortDate(iso) {
    if (!iso) return '';
    const d = iso.slice(0, 10).split('-');
    if (d.length === 3) return `${d[2]}/${d[1]}/${d[0]}`;
    return iso.slice(0, 10);
  }

  function partObj(partId) {
    return (DB?.parts || []).find((p) => p.id === partId) || { id: partId, label: partId || 'Général', short: partId || '' };
  }

  function showToast(msg) {
    elToast.textContent = msg;
    elToast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      elToast.hidden = true;
    }, 2800);
  }

  /* ---------- Progression (schéma identique à python_app/progress.json) ---------- */
  function defaultProgress() {
    return {
      schema_version: 1,
      theme: 'dark',
      completed_lessons: [],
      read_fiches: [],
      flashcards: {},
      quiz: {
        attempts: 0,
        best_percent: 0,
        answered: {},
        history: [],
      },
      chrono_best: 0,
      updated_at: '',
    };
  }

  function normalizeProgress(raw) {
    const base = defaultProgress();
    if (!raw || typeof raw !== 'object') return base;
    base.schema_version = 1;
    base.theme = raw.theme === 'light' ? 'light' : 'dark';
    base.completed_lessons = Array.isArray(raw.completed_lessons) ? [...new Set(raw.completed_lessons.map(String))] : [];
    base.read_fiches = Array.isArray(raw.read_fiches) ? [...new Set(raw.read_fiches.map(String))] : [];
    base.flashcards = raw.flashcards && typeof raw.flashcards === 'object' ? { ...raw.flashcards } : {};
    if (raw.quiz && typeof raw.quiz === 'object') {
      base.quiz.attempts = Number(raw.quiz.attempts) || 0;
      base.quiz.best_percent = Number(raw.quiz.best_percent) || 0;
      base.quiz.answered = raw.quiz.answered && typeof raw.quiz.answered === 'object' ? { ...raw.quiz.answered } : {};
      base.quiz.history = Array.isArray(raw.quiz.history) ? raw.quiz.history.slice(-30) : [];
    }
    base.chrono_best = Number(raw.chrono_best) || 0;
    base.updated_at = typeof raw.updated_at === 'string' ? raw.updated_at : '';
    return base;
  }

  function loadProgress() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) return normalizeProgress(JSON.parse(saved));
    } catch (_) {
      // Ignore storage errors (private mode / quota)
    }
    return defaultProgress();
  }

  function saveProgress() {
    progress.updated_at = nowIso();
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(progress));
    } catch (_) {
      // Ignore storage errors
    }
  }

  function getWrongQuizIds() {
    return Object.entries(progress.quiz.answered)
      .filter(([, rec]) => rec && rec.last_ok === false)
      .map(([id]) => id);
  }

  function getMasteredQuizCount() {
    return Object.values(progress.quiz.answered).filter((r) => r && r.last_ok === true).length;
  }

  function getFlashcardsToReviewCount() {
    if (!DB) return 0;
    return DB.flashcards.filter((c) => {
      const st = progress.flashcards[c.id]?.status;
      return st !== 'mastered';
    }).length;
  }

  function getFlashcardsMasteredCount() {
    if (!DB) return 0;
    return DB.flashcards.filter((c) => progress.flashcards[c.id]?.status === 'mastered').length;
  }

  /* ---------- Thème & tiroir mobile ---------- */
  function applyTheme(theme) {
    const t = theme === 'light' ? 'light' : 'dark';
    progress.theme = t;
    document.documentElement.dataset.theme = t;
    const metaTheme = $('meta-theme-color');
    if (metaTheme) metaTheme.setAttribute('content', t === 'light' ? '#f5f1e8' : '#11151c');
    const btnTheme = $('btn-theme');
    if (btnTheme) btnTheme.textContent = t === 'light' ? '🌙 Passer en mode sombre' : '☀ Passer en mode clair';
    const btnMobileTheme = $('btn-mobile-theme');
    if (btnMobileTheme) btnMobileTheme.textContent = t === 'light' ? '🌙' : '☀';
  }

  function toggleTheme() {
    applyTheme(progress.theme === 'dark' ? 'light' : 'dark');
    saveProgress();
  }

  function openDrawer() {
    elSidebar.classList.add('open');
    elBackdrop.hidden = false;
  }

  function closeDrawer() {
    elSidebar.classList.remove('open');
    elBackdrop.hidden = true;
  }

  /* ---------- Navigation & hash routing ---------- */
  function clearQuizTimer() {
    if (ui.quizSession && ui.quizSession.timerId) {
      clearInterval(ui.quizSession.timerId);
      ui.quizSession.timerId = null;
    }
  }

  function navigate(view, opts = {}) {
    if (!VALID_VIEWS.includes(view)) view = 'dashboard';
    if (currentView === 'quiz' && view !== 'quiz') {
      clearQuizTimer();
    }
    currentView = view;
    closeDrawer();

    // Update active nav pills
    document.querySelectorAll('.nav-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.view === view);
    });
    document.querySelectorAll('.bnav-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.view === view);
    });

    if (!opts.skipHash && view !== 'search') {
      const targetHash = `#${view}`;
      if (location.hash !== targetHash) {
        history.replaceState(null, '', targetHash);
      }
    }

    renderCurrentView();
    if (!opts.preserveScroll) {
      window.scrollTo({ top: 0, behavior: 'instant' });
    }
  }

  function renderCurrentView() {
    if (!DB) return;
    switch (currentView) {
      case 'dashboard':
        renderDashboard();
        break;
      case 'course':
        renderCourse();
        break;
      case 'fiches':
        renderFiches();
        break;
      case 'characters':
        renderCharacters();
        break;
      case 'timeline':
        renderTimeline();
        break;
      case 'quotes':
        renderQuotes();
        break;
      case 'flashcards':
        renderFlashcards();
        break;
      case 'quiz':
        renderQuiz();
        break;
      case 'search':
        renderSearch();
        break;
      default:
        renderDashboard();
    }
  }

  /* ========================================================================
     1. TABLEAU DE BORD
     ======================================================================== */
  function pickSpotlightQuote(excludeId = null) {
    if (!DB || !DB.quotes.length) return null;
    const pool = DB.quotes.length > 1 ? DB.quotes.filter((q) => q.id !== excludeId) : DB.quotes;
    const picked = pool[Math.floor(Math.random() * pool.length)];
    ui.spotlightQuoteId = picked.id;
    return picked;
  }

  function renderDashboard() {
    const lessons = DB.lessons || [];
    const totalLessons = lessons.length;
    const doneLessons = lessons.filter((l) => progress.completed_lessons.includes(l.id)).length;
    const nextLesson = lessons.find((l) => !progress.completed_lessons.includes(l.id)) || lessons[0] || null;
    const totalFiches = DB.fiches.length;
    const readFiches = DB.fiches.filter((f) => progress.read_fiches.includes(f.id)).length;
    const totalFc = DB.flashcards.length;
    const masteredFc = getFlashcardsMasteredCount();
    const totalQuiz = DB.quiz.length;
    const masteredQuiz = getMasteredQuizCount();
    const bestPct = progress.quiz.best_percent || 0;
    const wrongCount = getWrongQuizIds().length;
    const fcReviewCount = getFlashcardsToReviewCount();

    const quote =
      DB.quotes.find((q) => q.id === ui.spotlightQuoteId) ||
      pickSpotlightQuote();

    const partBarsHtml = DB.parts
      .map((p) => {
        const qs = DB.quiz.filter((q) => q.part === p.id);
        const ok = qs.filter((q) => progress.quiz.answered[q.id]?.last_ok === true).length;
        const pct = qs.length ? Math.round((ok / qs.length) * 100) : 0;
        return `
          <div class="part-bar-row">
            <span>${esc(p.label)}</span>
            <div class="progress-track"><div class="progress-fill emerald" style="width:${pct}%"></div></div>
            <span class="nums">${ok} / ${qs.length}</span>
          </div>
        `;
      })
      .join('');

    const recentHistory = [...progress.quiz.history].reverse().slice(0, 6);
    const historyHtml = recentHistory.length
      ? recentHistory
          .map((h) => {
            const cls = h.percent >= 80 ? 'emerald' : h.percent >= 50 ? 'gold' : 'red';
            return `
              <div class="hist-item">
                <div>
                  <strong>${esc(h.mode || 'Quiz')}</strong>
                  <span class="muted small"> · ${esc(formatShortDate(h.date))}</span>
                </div>
                <span class="badge ${cls}">${h.score}/${h.total} (${h.percent} %)</span>
              </div>
            `;
          })
          .join('')
      : `<p class="muted small" style="margin:8px 0 0">Aucun quiz terminé pour l'instant. Lance un entraînement ou un examen blanc pour suivre ta progression !</p>`;

    elMain.innerHTML = `
      <section class="hero-card">
        <div class="row-wrap" style="margin-bottom:8px">
          <span class="badge gold">${esc(DB.meta.author)}</span>
          <span class="badge muted">${esc(DB.meta.publisher)} · ${esc(DB.meta.year)}</span>
        </div>
        <h1>${esc(DB.meta.title)}</h1>
        <p class="hero-epigraph">« ${esc(DB.meta.epigraph)} »</p>
        <p class="hero-spoiler">⚠ ${esc(DB.meta.spoiler_warning)}</p>
      </section>

      ${
        nextLesson
          ? `
        <section class="course-banner">
          <div style="flex:1;min-width:240px">
            <div class="row-wrap" style="margin-bottom:6px">
              <span class="badge">Étape 1 · Apprendre le cours avant de s'exercer</span>
              <span class="badge emerald">${doneLessons} / ${totalLessons} leçons apprises</span>
            </div>
            <h2 style="margin:0 0 4px;font-size:17px">${
              doneLessons === 0
                ? 'Commence par découvrir le livre et son histoire pas à pas'
                : doneLessons < totalLessons
                ? `Prochaine leçon : ${nextLesson.order}. ${esc(nextLesson.title)}`
                : 'Parcours de cours terminé — prêt pour les exercices !'
            }</h2>
            <p class="muted small" style="margin:0 0 8px">${esc(nextLesson.subtitle)}</p>
            <div class="progress-track"><div class="progress-fill emerald" style="width:${
              totalLessons ? Math.round((doneLessons / totalLessons) * 100) : 0
            }%"></div></div>
          </div>
          <button class="btn primary" id="qa-open-course">${
            doneLessons === 0 ? '📚 Commencer le cours →' : doneLessons < totalLessons ? '📚 Continuer le cours →' : '📚 Relire le cours →'
          }</button>
        </section>
      `
          : ''
      }

      <section class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Leçons de cours apprises</div>
          <div class="kpi-value emerald">${doneLessons} / ${totalLessons}</div>
          <div class="progress-track"><div class="progress-fill emerald" style="width:${totalLessons ? Math.round((doneLessons / totalLessons) * 100) : 0}%"></div></div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Fiches lues</div>
          <div class="kpi-value blue">${readFiches} / ${totalFiches}</div>
          <div class="progress-track"><div class="progress-fill" style="width:${totalFiches ? Math.round((readFiches / totalFiches) * 100) : 0}%"></div></div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Flashcards maîtrisées</div>
          <div class="kpi-value emerald">${masteredFc} / ${totalFc}</div>
          <div class="progress-track"><div class="progress-fill emerald" style="width:${totalFc ? Math.round((masteredFc / totalFc) * 100) : 0}%"></div></div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Questions QCM maîtrisées</div>
          <div class="kpi-value gold">${masteredQuiz} / ${totalQuiz}</div>
          <div class="muted small">Record Quiz : ${bestPct} % · Chrono ${progress.chrono_best}/5</div>
        </div>
      </section>

      <section class="card">
        <div class="flex-between">
          <h2 style="margin:0;font-size:16px">Étape 2 · S'exercer &amp; tester ses connaissances</h2>
          <span class="muted small">Base commune : ${totalLessons} leçons · ${totalFiches} fiches · ${DB.quotes.length} citations · ${totalQuiz} questions</span>
        </div>
        <div class="quick-grid">
          <button class="btn primary" id="qa-quick-quiz">▶ Quiz rapide (10 q.)</button>
          <button class="btn gold" id="qa-exam">⏱ Examen blanc (20 q.)</button>
          <button class="btn" id="qa-mistakes" ${wrongCount === 0 ? 'disabled' : ''}>🔁 Revoir erreurs (${wrongCount})</button>
          <button class="btn emerald" id="qa-fc-review">🃏 Cartes à revoir (${fcReviewCount})</button>
        </div>
      </section>

      <section class="dash-split">
        <div class="card">
          <h2 style="margin:0 0 10px;font-size:16px">Maîtrise QCM par partie</h2>
          ${partBarsHtml}
        </div>
        <div class="card">
          <div class="flex-between" style="margin-bottom:10px">
            <h2 style="margin:0;font-size:16px">Derniers quiz</h2>
            <span class="badge gold">Défi Chrono : ${progress.chrono_best} / 5</span>
          </div>
          ${historyHtml}
        </div>
      </section>

      ${
        quote
          ? `
        <section class="quote-spotlight">
          <div class="flex-between">
            <div class="row-wrap">
              <span class="badge gold">Citation du moment</span>
              <span class="badge muted">${esc(quote.theme)}</span>
              <span class="badge">${esc(partObj(quote.part).label)}</span>
            </div>
            <div class="row-wrap">
              <button class="btn sm" id="btn-next-spotlight">↻ Autre citation</button>
              <button class="btn sm" id="btn-all-quotes">Toutes les citations →</button>
            </div>
          </div>
          <blockquote>« ${esc(quote.text)} »</blockquote>
          <div class="quote-meta"><strong>${esc(quote.speaker)}</strong> — ${esc(quote.context)} ${quote.page ? `(p. ${esc(quote.page)})` : ''}</div>
        </section>
      `
          : ''
      }
    `;

    const btnCourse = $('qa-open-course');
    if (btnCourse && nextLesson) {
      btnCourse.onclick = () => {
        ui.selectedLessonId = nextLesson.id;
        navigate('course');
      };
    }
    $('qa-quick-quiz').onclick = () => {
      ui.quizMode = 'practice';
      ui.quizPart = 'all';
      ui.quizDiff = 'all';
      ui.quizCount = '10';
      startQuizSession();
      navigate('quiz');
    };
    $('qa-exam').onclick = () => {
      ui.quizMode = 'exam';
      startQuizSession();
      navigate('quiz');
    };
    $('qa-mistakes').onclick = () => {
      ui.quizMode = 'mistakes';
      startQuizSession();
      navigate('quiz');
    };
    $('qa-fc-review').onclick = () => {
      ui.fcCategory = 'À revoir';
      buildFlashcardDeck(false);
      navigate('flashcards');
    };
    const btnSpot = $('btn-next-spotlight');
    if (btnSpot) {
      btnSpot.onclick = () => {
        pickSpotlightQuote(ui.spotlightQuoteId);
        renderDashboard();
      };
    }
    const btnAllQ = $('btn-all-quotes');
    if (btnAllQ) btnAllQ.onclick = () => navigate('quotes');
  }

  /* ========================================================================
     1b. PARCOURS DE COURS (APPRENDRE LE LIVRE ET SON HISTOIRE AVANT DE S'EXERCER)
     ======================================================================== */
  function renderCourse() {
    const lessons = [...(DB.lessons || [])].sort((a, b) => a.order - b.order);
    if (!lessons.length) {
      elMain.innerHTML = `<div class="empty-state">Aucune leçon disponible.</div>`;
      return;
    }
    if (!lessons.some((l) => l.id === ui.selectedLessonId)) {
      const firstTodo = lessons.find((l) => !progress.completed_lessons.includes(l.id));
      ui.selectedLessonId = (firstTodo || lessons[0]).id;
    }
    const idx = lessons.findIndex((l) => l.id === ui.selectedLessonId);
    const active = lessons[idx];
    const isDone = progress.completed_lessons.includes(active.id);
    const doneCount = lessons.filter((l) => progress.completed_lessons.includes(l.id)).length;
    const partQuizCount = DB.quiz.filter((q) => q.part === active.part).length;

    // Grouper la liste latérale par phase
    let lastPhase = null;
    const listHtml = lessons
      .map((l) => {
        const phaseHeader =
          l.phase !== lastPhase
            ? `<div class="course-phase-label">${esc(l.phase)}</div>`
            : '';
        lastPhase = l.phase;
        const done = progress.completed_lessons.includes(l.id);
        const isCurrent = l.id === active.id;
        return `
          ${phaseHeader}
          <button class="fiche-list-item ${isCurrent ? 'active' : ''}" data-lid="${esc(l.id)}">
            <span class="check">${done ? '✓' : String(l.order).padStart(2, '0')}</span>
            <span>
              <div>${esc(l.title)}</div>
              <small class="muted">${esc(partObj(l.part).label)} · ~${esc(l.duration_min || 4)} min</small>
            </span>
          </button>
        `;
      })
      .join('');

    const blocksHtml = (active.blocks || [])
      .map((blk) => {
        if (blk.kind === 'quote') {
          return `
            <div class="lesson-quote">
              <blockquote>« ${esc(blk.text)} »</blockquote>
              <div class="small muted">— ${esc(blk.attribution || 'Roman')}</div>
            </div>
          `;
        }
        const kindLabel = blk.kind === 'story' ? 'Histoire du livre' : 'Repère & Analyse';
        return `
          <section class="lesson-block ${blk.kind === 'story' ? 'story' : ''}">
            <div class="row-wrap" style="margin-bottom:6px">
              <span class="badge ${blk.kind === 'story' ? 'gold' : ''}">${kindLabel}</span>
            </div>
            <h3>${esc(blk.heading)}</h3>
            <p>${esc(blk.body)}</p>
          </section>
        `;
      })
      .join('');

    const miniChecksHtml = (active.mini_check || [])
      .map((mc, qi) => {
        const key = `${active.id}:${qi}`;
        const chosen = ui.lessonChecks[key];
        const answered = chosen !== undefined;
        const ok = answered && chosen === mc.answer;
        return `
          <div class="mini-check-box">
            <h4>${qi + 1}. ${esc(mc.question)}</h4>
            <div class="mini-choices">
              ${mc.choices
                .map((ch, ci) => {
                  let cls = '';
                  if (answered) {
                    if (ci === mc.answer) cls = 'ok';
                    else if (ci === chosen) cls = 'bad';
                  }
                  return `<button class="mini-choice ${cls}" data-mcheck="${esc(key)}:${ci}" ${answered ? 'disabled' : ''}>${esc(ch)}</button>`;
                })
                .join('')}
            </div>
            ${
              answered
                ? `<div class="small" style="margin-top:9px;color:${ok ? 'var(--emerald)' : 'var(--red)'}">
                     <strong>${ok ? '✓ Exact !' : '✗ À retenir :'}</strong>
                     <span style="color:var(--text)">${esc(mc.explanation)}</span>
                   </div>`
                : ''
            }
          </div>
        `;
      })
      .join('');

    elMain.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Apprendre le cours — Le livre et son histoire</h1>
          <p class="muted small" style="margin:2px 0 0">Parcours guidé en ${lessons.length} leçons progressives pour maîtriser toute l'histoire et l'analyse avant de s'exercer.</p>
        </div>
        <span class="badge emerald">${doneCount} / ${lessons.length} apprises</span>
      </div>

      <div class="progress-track" style="margin-bottom:16px">
        <div class="progress-fill emerald" style="width:${Math.round((doneCount / lessons.length) * 100)}%"></div>
      </div>

      <div class="fiches-layout">
        <aside class="fiche-list" role="listbox" aria-label="Plan du cours">
          ${listHtml}
        </aside>

        <article class="card">
          <div class="flex-between" style="margin-bottom:12px">
            <div class="row-wrap">
              <span class="badge gold">${esc(active.phase)}</span>
              <span class="badge">${esc(partObj(active.part).label)}</span>
              <span class="badge muted">Leçon ${active.order} / ${lessons.length} · ~${esc(active.duration_min || 4)} min</span>
            </div>
            <button class="btn sm ${isDone ? 'emerald' : ''}" id="btn-lesson-done">
              ${isDone ? '✓ Leçon apprise' : '○ Marquer comme apprise'}
            </button>
          </div>

          <h2 class="serif-title" style="font-size:24px;margin-bottom:6px">${esc(active.title)}</h2>
          <p class="muted" style="margin:0 0 16px;font-size:14.5px">${esc(active.subtitle)}</p>

          <div class="lesson-objectives">
            <h3>🎯 Objectifs de cette leçon</h3>
            <ul>
              ${(active.objectives || []).map((o) => `<li>${esc(o)}</li>`).join('')}
            </ul>
          </div>

          ${blocksHtml}

          <div class="lesson-keypoints">
            <h3>📌 À retenir absolument</h3>
            <ul>
              ${(active.key_points || []).map((kp) => `<li>${esc(kp)}</li>`).join('')}
            </ul>
          </div>

          ${
            miniChecksHtml
              ? `
            <section style="margin-top:18px">
              <h3 style="margin:0 0 10px;font-size:16px">🧠 Mini-vérification avant de continuer</h3>
              ${miniChecksHtml}
            </section>
          `
              : ''
          }

          <div class="card-alt flex-between" style="margin-top:18px">
            <div>
              <strong>Prêt à t'exercer sur « ${esc(partObj(active.part).label)} » ?</strong>
              <div class="small muted">${partQuizCount} questions QCM disponibles pour cette partie</div>
            </div>
            <button class="btn gold" id="btn-lesson-practice">✅ S'exercer sur cette partie →</button>
          </div>

          <div class="flex-between" style="margin-top:16px;padding-top:12px;border-top:1px solid var(--border)">
            <button class="btn sm" id="btn-lesson-prev" ${idx <= 0 ? 'disabled' : ''}>← Leçon précédente</button>
            <button class="btn sm primary" id="btn-lesson-next" ${idx >= lessons.length - 1 ? 'disabled' : ''}>Leçon suivante →</button>
          </div>
        </article>
      </div>
    `;

    elMain.querySelectorAll('[data-lid]').forEach((btn) => {
      btn.onclick = () => {
        ui.selectedLessonId = btn.dataset.lid;
        renderCourse();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      };
    });

    elMain.querySelectorAll('[data-mcheck]').forEach((btn) => {
      btn.onclick = () => {
        const parts = btn.dataset.mcheck.split(':');
        const key = `${parts[0]}:${parts[1]}`;
        ui.lessonChecks[key] = Number(parts[2]);
        renderCourse();
      };
    });

    $('btn-lesson-done').onclick = () => {
      const pos = progress.completed_lessons.indexOf(active.id);
      if (pos >= 0) {
        progress.completed_lessons.splice(pos, 1);
        showToast('Leçon marquée à revoir');
      } else {
        progress.completed_lessons.push(active.id);
        showToast('Leçon marquée comme apprise ✓');
      }
      saveProgress();
      renderCourse();
    };

    $('btn-lesson-practice').onclick = () => {
      const qs = DB.quiz.filter((q) => q.part === active.part);
      startQuizSession(qs.slice(0, Math.min(10, qs.length)), `Quiz · ${partObj(active.part).label}`);
      navigate('quiz');
    };

    const bPrev = $('btn-lesson-prev');
    if (bPrev && idx > 0) {
      bPrev.onclick = () => {
        ui.selectedLessonId = lessons[idx - 1].id;
        renderCourse();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      };
    }
    const bNext = $('btn-lesson-next');
    if (bNext && idx < lessons.length - 1) {
      bNext.onclick = () => {
        if (!progress.completed_lessons.includes(active.id)) {
          progress.completed_lessons.push(active.id);
          saveProgress();
        }
        ui.selectedLessonId = lessons[idx + 1].id;
        renderCourse();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      };
    }
  }

  /* ========================================================================
     2. FICHES & RÉSUMÉS
     ======================================================================== */
  function getFilteredFiches() {
    const q = norm(ui.ficheSearch.trim());
    return DB.fiches.filter((f) => {
      if (ui.ficheCat !== 'Toutes' && f.category !== ui.ficheCat) return false;
      if (!q) return true;
      const hay = norm(`${f.title} ${f.category} ${f.sections.map((s) => `${s.heading} ${s.text}`).join(' ')}`);
      return hay.includes(q);
    });
  }

  function renderFiches() {
    const presentCats = [...new Set(DB.fiches.map((f) => f.category))];
    const orderedCats = [
      'Toutes',
      ...FICHE_CAT_ORDER.filter((c) => presentCats.includes(c)),
      ...presentCats.filter((c) => !FICHE_CAT_ORDER.includes(c)),
    ];

    const filtered = getFilteredFiches();
    if (!filtered.some((f) => f.id === ui.selectedFicheId)) {
      ui.selectedFicheId = filtered.length ? filtered[0].id : null;
    }
    const currentIdx = filtered.findIndex((f) => f.id === ui.selectedFicheId);
    const activeFiche = currentIdx >= 0 ? filtered[currentIdx] : null;
    const isRead = activeFiche ? progress.read_fiches.includes(activeFiche.id) : false;

    const readTotal = DB.fiches.filter((f) => progress.read_fiches.includes(f.id)).length;

    elMain.innerHTML = `
      <div class="page-header">
        <h1 class="page-title">Fiches &amp; Résumés</h1>
        <span class="badge emerald">${readTotal} / ${DB.fiches.length} lues</span>
      </div>

      <div class="filter-bar">
        <div class="pills" style="margin:0;flex:1">
          ${orderedCats
            .map(
              (c) => `<button class="pill ${ui.ficheCat === c ? 'active' : ''}" data-fcat="${esc(c)}">${esc(c)}</button>`
            )
            .join('')}
        </div>
        <input class="input" id="fiche-search" type="search" placeholder="Filtrer les fiches…" value="${esc(ui.ficheSearch)}" style="max-width:260px" />
      </div>

      ${
        filtered.length === 0
          ? `<div class="empty-state">Aucune fiche ne correspond à « ${esc(ui.ficheSearch)} ».</div>`
          : `
        <div class="fiches-layout">
          <div class="fiche-list" role="listbox" aria-label="Liste des fiches">
            ${filtered
              .map((f) => {
                const done = progress.read_fiches.includes(f.id);
                const act = activeFiche && activeFiche.id === f.id;
                return `
                  <button class="fiche-list-item ${act ? 'active' : ''}" data-fid="${esc(f.id)}">
                    <span class="check">${done ? '✓' : '○'}</span>
                    <span>
                      <div>${esc(f.title)}</div>
                      <small class="muted">${esc(f.category)}</small>
                    </span>
                  </button>
                `;
              })
              .join('')}
          </div>

          <article class="card fiche-reader">
            <div class="flex-between" style="margin-bottom:14px">
              <div class="row-wrap">
                <span class="badge">${esc(activeFiche.category)}</span>
                ${activeFiche.part ? `<span class="badge gold">${esc(partObj(activeFiche.part).label)}</span>` : ''}
                <span class="muted small">Fiche ${currentIdx + 1} / ${filtered.length}</span>
              </div>
              <button class="btn sm ${isRead ? 'emerald' : ''}" id="btn-toggle-read">
                ${isRead ? '✓ Fiche lue' : '○ Marquer comme lue'}
              </button>
            </div>

            <h2 class="serif-title" style="font-size:24px;margin-bottom:16px">${esc(activeFiche.title)}</h2>

            ${activeFiche.sections
              .map(
                (sec) => `
              <section class="fiche-section">
                <h3>${esc(sec.heading)}</h3>
                ${String(sec.text)
                  .split(/\n+/)
                  .map((p) => `<p>${esc(p)}</p>`)
                  .join('')}
              </section>
            `
              )
              .join('')}

            <div class="flex-between" style="margin-top:16px;padding-top:12px;border-top:1px solid var(--border)">
              <button class="btn sm" id="btn-fiche-prev" ${currentIdx <= 0 ? 'disabled' : ''}>← Précédente</button>
              <button class="btn sm primary" id="btn-fiche-next" ${currentIdx >= filtered.length - 1 ? 'disabled' : ''}>Suivante →</button>
            </div>
          </article>
        </div>
      `
      }
    `;

    elMain.querySelectorAll('[data-fcat]').forEach((btn) => {
      btn.onclick = () => {
        ui.ficheCat = btn.dataset.fcat;
        renderFiches();
      };
    });

    const inputSearch = $('fiche-search');
    if (inputSearch) {
      inputSearch.oninput = (e) => {
        ui.ficheSearch = e.target.value;
        const pos = e.target.selectionStart;
        renderFiches();
        const fresh = $('fiche-search');
        if (fresh) {
          fresh.focus();
          fresh.setSelectionRange(pos, pos);
        }
      };
    }

    elMain.querySelectorAll('[data-fid]').forEach((btn) => {
      btn.onclick = () => {
        ui.selectedFicheId = btn.dataset.fid;
        renderFiches();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      };
    });

    const btnRead = $('btn-toggle-read');
    if (btnRead && activeFiche) {
      btnRead.onclick = () => {
        const idx = progress.read_fiches.indexOf(activeFiche.id);
        if (idx >= 0) {
          progress.read_fiches.splice(idx, 1);
          showToast('Fiche marquée comme non lue');
        } else {
          progress.read_fiches.push(activeFiche.id);
          showToast('Fiche marquée comme lue ✓');
        }
        saveProgress();
        renderFiches();
      };
    }

    const btnPrev = $('btn-fiche-prev');
    if (btnPrev && currentIdx > 0) {
      btnPrev.onclick = () => {
        ui.selectedFicheId = filtered[currentIdx - 1].id;
        renderFiches();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      };
    }

    const btnNext = $('btn-fiche-next');
    if (btnNext && currentIdx < filtered.length - 1) {
      btnNext.onclick = () => {
        ui.selectedFicheId = filtered[currentIdx + 1].id;
        renderFiches();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      };
    }
  }

  /* ========================================================================
     3. PERSONNAGES & SYMBOLES
     ======================================================================== */
  function renderCharacters() {
    const presentGroups = [...new Set(DB.characters.map((c) => c.group))];
    const groups = [
      'Tous',
      ...CHAR_GROUP_ORDER.filter((g) => presentGroups.includes(g)),
      ...presentGroups.filter((g) => !CHAR_GROUP_ORDER.includes(g)),
    ];

    const q = norm(ui.charSearch.trim());

    let bodyHtml = '';
    if (ui.charTab === 'characters') {
      const list = DB.characters.filter((c) => {
        if (ui.charGroup !== 'Tous' && c.group !== ui.charGroup) return false;
        if (!q) return true;
        return norm(`${c.name} ${c.role} ${c.group} ${c.traits.join(' ')} ${c.description} ${c.trajectory} ${c.image}`).includes(q);
      });

      bodyHtml = `
        <div class="filter-bar">
          <div class="pills" style="margin:0;flex:1">
            ${groups
              .map(
                (g) => `<button class="pill ${ui.charGroup === g ? 'active' : ''}" data-cgroup="${esc(g)}">${esc(g)}</button>`
              )
              .join('')}
          </div>
          <input class="input" id="char-search" type="search" placeholder="Chercher un personnage…" value="${esc(ui.charSearch)}" style="max-width:250px" />
        </div>
        ${
          list.length === 0
            ? `<div class="empty-state">Aucun personnage trouvé.</div>`
            : `
          <div class="cards-2col">
            ${list
              .map(
                (c) => `
              <article class="card char-card" id="char-${esc(c.id)}">
                <div class="flex-between">
                  <h3>${esc(c.name)}</h3>
                  <span class="badge gold">${esc(c.group)}</span>
                </div>
                <div class="char-role">${esc(c.role)}</div>
                <div class="traits-row">
                  ${(c.traits || []).map((t) => `<span class="badge muted">${esc(t)}</span>`).join('')}
                </div>
                <p style="margin:0 0 8px;font-size:14px">${esc(c.description)}</p>
                <p style="margin:0;font-size:13.5px;color:var(--muted)"><strong style="color:var(--text)">Trajectoire :</strong> ${esc(c.trajectory)}</p>
                ${c.image ? `<div class="char-quote">${esc(c.image)}</div>` : ''}
              </article>
            `
              )
              .join('')}
          </div>
        `
        }
      `;
    } else {
      const list = DB.symbols.filter((s) => {
        if (!q) return true;
        return norm(`${s.title} ${s.meaning}`).includes(q);
      });
      bodyHtml = `
        <div class="filter-bar">
          <span class="muted small">${list.length} symbole${list.length > 1 ? 's' : ''} &amp; motif${list.length > 1 ? 's' : ''}</span>
          <input class="input" id="char-search" type="search" placeholder="Chercher un symbole…" value="${esc(ui.charSearch)}" style="max-width:260px;margin-left:auto" />
        </div>
        ${
          list.length === 0
            ? `<div class="empty-state">Aucun symbole trouvé.</div>`
            : `
          <div class="cards-2col">
            ${list
              .map(
                (s) => `
              <article class="card">
                <h3 class="serif-title" style="color:var(--gold);font-size:19px;margin-bottom:8px">${esc(s.title)}</h3>
                <p style="margin:0;font-size:14.5px">${esc(s.meaning)}</p>
              </article>
            `
              )
              .join('')}
          </div>
        `
        }
      `;
    }

    elMain.innerHTML = `
      <div class="page-header">
        <h1 class="page-title">Personnages &amp; Symboles</h1>
        <div class="tabs">
          <button class="tab-btn ${ui.charTab === 'characters' ? 'active' : ''}" data-ctab="characters">Personnages (${DB.characters.length})</button>
          <button class="tab-btn ${ui.charTab === 'symbols' ? 'active' : ''}" data-ctab="symbols">Symboles &amp; Motifs (${DB.symbols.length})</button>
        </div>
      </div>
      ${bodyHtml}
    `;

    elMain.querySelectorAll('[data-ctab]').forEach((b) => {
      b.onclick = () => {
        ui.charTab = b.dataset.ctab;
        ui.charSearch = '';
        renderCharacters();
      };
    });

    elMain.querySelectorAll('[data-cgroup]').forEach((b) => {
      b.onclick = () => {
        ui.charGroup = b.dataset.cgroup;
        renderCharacters();
      };
    });

    const sInput = $('char-search');
    if (sInput) {
      sInput.oninput = (e) => {
        ui.charSearch = e.target.value;
        const pos = e.target.selectionStart;
        renderCharacters();
        const fresh = $('char-search');
        if (fresh) {
          fresh.focus();
          fresh.setSelectionRange(pos, pos);
        }
      };
    }
  }

  /* ========================================================================
     4. FRISE CHRONOLOGIQUE & DÉFI CHRONO
     ======================================================================== */
  function startNewChronoRound() {
    const pool = DB.timeline.filter((e) => e.part !== 'prologue');
    const chosen = shuffle(pool).slice(0, 5);
    let mixed = shuffle(chosen);
    // Évite qu'un tirage ne soit déjà dans l'ordre exact
    const isSorted = (arr) => arr.every((ev, idx) => idx === 0 || arr[idx - 1].order < ev.order);
    let guard = 0;
    while (isSorted(mixed) && guard < 10) {
      mixed = shuffle(chosen);
      guard++;
    }
    ui.chronoItems = mixed;
    ui.chronoValidated = false;
  }

  function renderTimeline() {
    const tlParts = DB.parts.filter((p) => p.id !== 'analyse');
    let bodyHtml = '';

    if (ui.tlTab === 'timeline') {
      const items = DB.timeline
        .filter((ev) => ui.tlPart === 'all' || ev.part === ui.tlPart)
        .sort((a, b) => a.order - b.order);

      bodyHtml = `
        <div class="callout">
          <strong>Structure en boucle :</strong> Le roman s'ouvre par un <em>Prologue</em> situé à la toute fin de l'intrigue (le massacre à la cour de la Foye), avant de remonter vingt ans en arrière aux Montées pour retracer l'arrivée de Madelaine et le chemin jusqu'à cette nuit tragique.
        </div>

        <div class="pills">
          <button class="pill ${ui.tlPart === 'all' ? 'active' : ''}" data-tpart="all">Toutes les parties (${DB.timeline.length})</button>
          ${tlParts
            .map(
              (p) => `<button class="pill ${ui.tlPart === p.id ? 'active' : ''}" data-tpart="${esc(p.id)}">${esc(p.label)}</button>`
            )
            .join('')}
        </div>

        <div class="timeline-list">
          ${items
            .map(
              (ev) => `
            <article class="timeline-item">
              <div class="timeline-num">${ev.order}</div>
              <div>
                <div class="row-wrap" style="margin-bottom:4px">
                  <span class="badge">${esc(partObj(ev.part).label)}</span>
                  <span class="badge gold">${esc(ev.period)}</span>
                </div>
                <h3 style="margin:4px 0 6px;font-size:16px">${esc(ev.title)}</h3>
                <p style="margin:0;font-size:14px;color:var(--muted)">${esc(ev.description)}</p>
              </div>
            </article>
          `
            )
            .join('')}
        </div>
      `;
    } else {
      if (ui.chronoItems.length !== 5) startNewChronoRound();
      const expected = [...ui.chronoItems].sort((a, b) => a.order - b.order);
      let score = 0;
      if (ui.chronoValidated) {
        ui.chronoItems.forEach((ev, i) => {
          if (ev.id === expected[i].id) score++;
        });
      }

      bodyHtml = `
        <div class="card" style="margin-bottom:14px">
          <div class="flex-between">
            <div>
              <h2 style="margin:0 0 4px;font-size:17px">Défi Chrono : remets ces 5 événements dans l'ordre du roman</h2>
              <p class="muted small" style="margin:0">Utilise les boutons ▲ et ▼ pour déplacer chaque événement du plus ancien (1) au plus récent (5).</p>
            </div>
            <span class="badge gold">Record : ${progress.chrono_best} / 5</span>
          </div>
        </div>

        <div>
          ${ui.chronoItems
            .map((ev, i) => {
              const correctRank = expected.findIndex((x) => x.id === ev.id) + 1;
              const isOk = ui.chronoValidated && ev.id === expected[i].id;
              const rowCls = ui.chronoValidated ? (isOk ? 'ok' : 'bad') : '';
              return `
                <div class="chrono-row ${rowCls}">
                  <div class="timeline-num" style="width:36px;height:36px;font-size:14px">${i + 1}</div>
                  <div>
                    <strong>${esc(ev.title)}</strong>
                    <div class="muted small" style="margin-top:2px">${esc(ev.description)}</div>
                    ${
                      ui.chronoValidated
                        ? `<div class="small" style="margin-top:5px;font-weight:600">${
                            isOk
                              ? `✓ Bien placé ! (${esc(partObj(ev.part).label)} · ${esc(ev.period)})`
                              : `✗ Position réelle : n°${correctRank} (${esc(partObj(ev.part).label)} · ${esc(ev.period)})`
                          }</div>`
                        : ''
                    }
                  </div>
                  <div class="row-wrap">
                    <button class="btn sm" data-cmove="${i}:-1" ${ui.chronoValidated || i === 0 ? 'disabled' : ''} aria-label="Monter">▲</button>
                    <button class="btn sm" data-cmove="${i}:1" ${ui.chronoValidated || i === ui.chronoItems.length - 1 ? 'disabled' : ''} aria-label="Descendre">▼</button>
                  </div>
                </div>
              `;
            })
            .join('')}
        </div>

        <div class="flex-between" style="margin-top:16px">
          ${
            ui.chronoValidated
              ? `<div class="badge ${score === 5 ? 'emerald' : score >= 3 ? 'gold' : 'red'}" style="font-size:14px;padding:7px 14px">Score : ${score} / 5 ${score === 5 ? '— Parfait !' : ''}</div>`
              : `<button class="btn primary" id="btn-chrono-check">✓ Valider mon ordre</button>`
          }
          <button class="btn ${ui.chronoValidated ? 'primary' : ''}" id="btn-chrono-new">↻ Nouvelle manche</button>
        </div>
      `;
    }

    elMain.innerHTML = `
      <div class="page-header">
        <h1 class="page-title">Frise &amp; Défi Chrono</h1>
        <div class="tabs">
          <button class="tab-btn ${ui.tlTab === 'timeline' ? 'active' : ''}" data-tltab="timeline">Frise chronologique (${DB.timeline.length})</button>
          <button class="tab-btn ${ui.tlTab === 'chrono' ? 'active' : ''}" data-tltab="chrono">Défi Chrono</button>
        </div>
      </div>
      ${bodyHtml}
    `;

    elMain.querySelectorAll('[data-tltab]').forEach((b) => {
      b.onclick = () => {
        ui.tlTab = b.dataset.tltab;
        if (ui.tlTab === 'chrono' && ui.chronoItems.length !== 5) startNewChronoRound();
        renderTimeline();
      };
    });

    elMain.querySelectorAll('[data-tpart]').forEach((b) => {
      b.onclick = () => {
        ui.tlPart = b.dataset.tpart;
        renderTimeline();
      };
    });

    elMain.querySelectorAll('[data-cmove]').forEach((b) => {
      b.onclick = () => {
        const [idxStr, deltaStr] = b.dataset.cmove.split(':');
        const idx = Number(idxStr);
        const target = idx + Number(deltaStr);
        if (target < 0 || target >= ui.chronoItems.length) return;
        [ui.chronoItems[idx], ui.chronoItems[target]] = [ui.chronoItems[target], ui.chronoItems[idx]];
        renderTimeline();
      };
    });

    const btnCheck = $('btn-chrono-check');
    if (btnCheck) {
      btnCheck.onclick = () => {
        const expected = [...ui.chronoItems].sort((a, b) => a.order - b.order);
        let score = 0;
        ui.chronoItems.forEach((ev, i) => {
          if (ev.id === expected[i].id) score++;
        });
        ui.chronoValidated = true;
        if (score > progress.chrono_best) {
          progress.chrono_best = score;
          saveProgress();
          showToast(`Nouveau record Défi Chrono : ${score} / 5 !`);
        }
        renderTimeline();
      };
    }

    const btnNew = $('btn-chrono-new');
    if (btnNew) {
      btnNew.onclick = () => {
        startNewChronoRound();
        renderTimeline();
      };
    }
  }

  /* ========================================================================
     5. CITATIONS VERBATIM + MODE TEST
     ======================================================================== */
  function renderQuotes() {
    const themes = ['Tous', ...[...new Set(DB.quotes.map((q) => q.theme))].sort((a, b) => a.localeCompare(b, 'fr'))];
    const parts = DB.parts.filter((p) => p.id !== 'analyse');
    const q = norm(ui.quoteSearch.trim());

    const list = DB.quotes.filter((item) => {
      if (ui.quoteTheme !== 'Tous' && item.theme !== ui.quoteTheme) return false;
      if (ui.quotePart !== 'all' && item.part !== ui.quotePart) return false;
      if (!q) return true;
      return norm(`${item.text} ${item.speaker} ${item.context} ${item.theme}`).includes(q);
    });

    elMain.innerHTML = `
      <div class="page-header">
        <h1 class="page-title">Citations du roman</h1>
        <span class="badge gold">${list.length} / ${DB.quotes.length} citations vérifiées</span>
      </div>

      <div class="filter-bar">
        <select class="select" id="q-theme" aria-label="Filtrer par thème">
          ${themes.map((t) => `<option value="${esc(t)}" ${ui.quoteTheme === t ? 'selected' : ''}>Thème : ${esc(t)}</option>`).join('')}
        </select>

        <select class="select" id="q-part" aria-label="Filtrer par partie">
          <option value="all" ${ui.quotePart === 'all' ? 'selected' : ''}>Partie : Toutes</option>
          ${parts.map((p) => `<option value="${esc(p.id)}" ${ui.quotePart === p.id ? 'selected' : ''}>${esc(p.label)}</option>`).join('')}
        </select>

        <input class="input" id="q-search" type="search" placeholder="Rechercher un mot ou personnage…" value="${esc(ui.quoteSearch)}" style="flex:1;min-width:180px" />

        <label class="toggle-label">
          <input type="checkbox" id="q-test-mode" ${ui.quoteTestMode ? 'checked' : ''} />
          <span>Mode test (masquer locuteur)</span>
        </label>
      </div>

      ${
        list.length === 0
          ? `<div class="empty-state">Aucune citation ne correspond à ces filtres.</div>`
          : list
              .map((item) => {
                const hiddenMeta = ui.quoteTestMode && !ui.quoteRevealed.has(item.id);
                return `
                  <article class="quote-card">
                    <div class="row-wrap">
                      <span class="badge gold">${esc(item.theme)}</span>
                      <span class="badge">${esc(partObj(item.part).label)}</span>
                      ${!hiddenMeta && item.page ? `<span class="badge muted">PDF p. ${esc(item.page)}</span>` : ''}
                    </div>
                    <blockquote>« ${esc(item.text)} »</blockquote>
                    ${
                      hiddenMeta
                        ? `<button class="btn sm" data-qreveal="${esc(item.id)}">👁 Révéler locuteur &amp; contexte</button>`
                        : `<div class="small muted"><strong style="color:var(--text)">${esc(item.speaker)}</strong> — ${esc(item.context)}</div>`
                    }
                  </article>
                `;
              })
              .join('')
      }
    `;

    $('q-theme').onchange = (e) => {
      ui.quoteTheme = e.target.value;
      renderQuotes();
    };
    $('q-part').onchange = (e) => {
      ui.quotePart = e.target.value;
      renderQuotes();
    };
    $('q-search').oninput = (e) => {
      ui.quoteSearch = e.target.value;
      const pos = e.target.selectionStart;
      renderQuotes();
      const fresh = $('q-search');
      if (fresh) {
        fresh.focus();
        fresh.setSelectionRange(pos, pos);
      }
    };
    $('q-test-mode').onchange = (e) => {
      ui.quoteTestMode = e.target.checked;
      ui.quoteRevealed.clear();
      renderQuotes();
    };
    elMain.querySelectorAll('[data-qreveal]').forEach((b) => {
      b.onclick = () => {
        ui.quoteRevealed.add(b.dataset.qreveal);
        renderQuotes();
      };
    });
  }

  /* ========================================================================
     6. FLASHCARDS (FLIP 3D + SWIPE + RACCOURCIS CLAVIER)
     ======================================================================== */
  function buildFlashcardDeck(doShuffle = false) {
    let cards;
    if (ui.fcCategory === 'Toutes') {
      cards = DB.flashcards.slice();
    } else if (ui.fcCategory === 'À revoir') {
      cards = DB.flashcards.filter((c) => progress.flashcards[c.id]?.status !== 'mastered');
    } else {
      cards = DB.flashcards.filter((c) => c.category === ui.fcCategory);
    }
    ui.fcDeck = doShuffle ? shuffle(cards) : cards;
    ui.fcIndex = 0;
    ui.fcFlipped = false;
  }

  function rateFlashcard(status) {
    const card = ui.fcDeck[ui.fcIndex];
    if (!card) return;
    const prev = progress.flashcards[card.id] || { status: 'again', reviews: 0, last_seen: '' };
    progress.flashcards[card.id] = {
      status,
      reviews: (prev.reviews || 0) + 1,
      last_seen: nowIso(),
    };
    saveProgress();

    const labels = { again: 'À revoir', almost: 'Presque', mastered: 'Maîtrisée ✓' };
    showToast(`Carte notée : ${labels[status]}`);

    if (ui.fcIndex < ui.fcDeck.length - 1) {
      ui.fcIndex++;
      ui.fcFlipped = false;
    } else if (ui.fcCategory === 'À revoir') {
      buildFlashcardDeck(false);
    } else {
      ui.fcIndex = 0;
      ui.fcFlipped = false;
    }
    renderFlashcards();
  }

  function renderFlashcards() {
    if (!ui.fcDeck.length && ui.fcCategory === 'Toutes') {
      buildFlashcardDeck(false);
    }

    const cats = [...new Set(DB.flashcards.map((c) => c.category))].sort((a, b) => a.localeCompare(b, 'fr'));
    const toReviewCount = getFlashcardsToReviewCount();
    const masteredCount = getFlashcardsMasteredCount();

    const card = ui.fcDeck[ui.fcIndex] || null;
    const st = card ? progress.flashcards[card.id]?.status : null;
    const stBadge =
      st === 'mastered'
        ? '<span class="badge emerald">Maîtrisée</span>'
        : st === 'almost'
        ? '<span class="badge amber">Presque</span>'
        : st === 'again'
        ? '<span class="badge red">À revoir</span>'
        : '<span class="badge muted">Nouvelle</span>';

    elMain.innerHTML = `
      <div class="page-header">
        <h1 class="page-title">Flashcards</h1>
        <span class="badge emerald">${masteredCount} / ${DB.flashcards.length} maîtrisées</span>
      </div>

      <div class="filter-bar">
        <select class="select" id="fc-cat" aria-label="Catégorie de flashcards">
          <option value="Toutes" ${ui.fcCategory === 'Toutes' ? 'selected' : ''}>Toutes (${DB.flashcards.length})</option>
          <option value="À revoir" ${ui.fcCategory === 'À revoir' ? 'selected' : ''}>À revoir (${toReviewCount})</option>
          ${cats.map((c) => `<option value="${esc(c)}" ${ui.fcCategory === c ? 'selected' : ''}>${esc(c)}</option>`).join('')}
        </select>
        <button class="btn sm" id="fc-shuffle">🔀 Mélanger</button>
        <span class="muted small" style="margin-left:auto">Raccourcis : Espace (retourner) · 1/2/3 (noter) · ←/→ (naviguer)</span>
      </div>

      ${
        !card
          ? `
        <div class="empty-state">
          <p style="font-size:17px;color:var(--emerald);margin:0 0 8px">🎉 Bravo ! Toutes les flashcards de cette sélection sont maîtrisées.</p>
          <button class="btn primary" id="fc-all-btn">Revoir toutes les cartes</button>
        </div>
      `
          : `
        <div class="fc-stage">
          <div class="flex-between">
            <span class="muted small">Carte <strong>${ui.fcIndex + 1}</strong> / ${ui.fcDeck.length}</span>
            ${stBadge}
          </div>

          <div class="fc-scene">
            <div class="fc-card ${ui.fcFlipped ? 'flipped' : ''}" id="fc-card" role="button" tabindex="0" aria-label="Retourner la flashcard">
              <div class="fc-face front">
                <div class="flex-between">
                  <span class="badge">RECTO</span>
                  <span class="badge gold">${esc(card.category)}</span>
                </div>
                <div class="fc-face-body">${esc(card.front)}</div>
                <div class="fc-hint">Cliquez ou appuyez sur Espace pour voir la réponse</div>
              </div>
              <div class="fc-face back">
                <div class="flex-between">
                  <span class="badge gold">VERSO · Réponse</span>
                  <span class="badge muted">${esc(card.category)}</span>
                </div>
                <div class="fc-face-body">${esc(card.back)}</div>
                <div class="fc-hint">Évaluez votre mémorisation ci-dessous</div>
              </div>
            </div>
          </div>

          <div class="fc-controls" style="margin-bottom:14px">
            <button class="btn sm" id="fc-prev" ${ui.fcDeck.length <= 1 ? 'disabled' : ''}>← Précédente</button>
            <button class="btn primary sm" id="fc-flip">↻ Retourner</button>
            <button class="btn sm" id="fc-next" ${ui.fcDeck.length <= 1 ? 'disabled' : ''}>Suivante →</button>
          </div>

          <div class="fc-rate-group">
            <button class="btn red sm" id="fc-rate-again">✕ À revoir (1)</button>
            <button class="btn amber sm" id="fc-rate-almost">~ Presque (2)</button>
            <button class="btn emerald sm" id="fc-rate-mastered">✓ Maîtrisée (3)</button>
          </div>
        </div>
      `
      }
    `;

    $('fc-cat').onchange = (e) => {
      ui.fcCategory = e.target.value;
      buildFlashcardDeck(false);
      renderFlashcards();
    };
    $('fc-shuffle').onclick = () => {
      buildFlashcardDeck(true);
      showToast('Paquet mélangé 🔀');
      renderFlashcards();
    };

    const btnAll = $('fc-all-btn');
    if (btnAll) {
      btnAll.onclick = () => {
        ui.fcCategory = 'Toutes';
        buildFlashcardDeck(false);
        renderFlashcards();
      };
    }

    const fcCardEl = $('fc-card');
    if (fcCardEl) {
      let touchStartX = null;
      let touchStartY = null;

      fcCardEl.onclick = () => {
        ui.fcFlipped = !ui.fcFlipped;
        fcCardEl.classList.toggle('flipped', ui.fcFlipped);
      };

      fcCardEl.addEventListener(
        'touchstart',
        (e) => {
          if (e.touches.length === 1) {
            touchStartX = e.touches[0].clientX;
            touchStartY = e.touches[0].clientY;
          }
        },
        { passive: true }
      );

      fcCardEl.addEventListener(
        'touchend',
        (e) => {
          if (touchStartX === null) return;
          const dx = e.changedTouches[0].clientX - touchStartX;
          const dy = e.changedTouches[0].clientY - touchStartY;
          touchStartX = null;
          touchStartY = null;
          if (Math.abs(dx) > 55 && Math.abs(dx) > Math.abs(dy) * 1.4) {
            if (dx < 0) {
              ui.fcIndex = (ui.fcIndex + 1) % ui.fcDeck.length;
            } else {
              ui.fcIndex = (ui.fcIndex - 1 + ui.fcDeck.length) % ui.fcDeck.length;
            }
            ui.fcFlipped = false;
            renderFlashcards();
          }
        },
        { passive: true }
      );

      $('fc-flip').onclick = () => {
        ui.fcFlipped = !ui.fcFlipped;
        fcCardEl.classList.toggle('flipped', ui.fcFlipped);
      };
      $('fc-prev').onclick = () => {
        ui.fcIndex = (ui.fcIndex - 1 + ui.fcDeck.length) % ui.fcDeck.length;
        ui.fcFlipped = false;
        renderFlashcards();
      };
      $('fc-next').onclick = () => {
        ui.fcIndex = (ui.fcIndex + 1) % ui.fcDeck.length;
        ui.fcFlipped = false;
        renderFlashcards();
      };
      $('fc-rate-again').onclick = () => rateFlashcard('again');
      $('fc-rate-almost').onclick = () => rateFlashcard('almost');
      $('fc-rate-mastered').onclick = () => rateFlashcard('mastered');
    }
  }

  /* ========================================================================
     7. QUIZ QCM (ENTRAÎNEMENT, EXAMEN BLANC CHRONO, RÉVISION DES ERREURS)
     ======================================================================== */
  function startQuizSession(customQuestions = null, customLabel = null) {
    clearQuizTimer();
    let pool = [];
    let modeLabel = customLabel || 'Entraînement';
    let remainingSec = null;

    if (customQuestions) {
      pool = shuffle(customQuestions);
    } else if (ui.quizMode === 'exam') {
      modeLabel = 'Examen blanc';
      pool = shuffle(DB.quiz).slice(0, 20);
      remainingSec = 12 * 60;
    } else if (ui.quizMode === 'mistakes') {
      modeLabel = 'Révision des erreurs';
      const wrongSet = new Set(getWrongQuizIds());
      pool = shuffle(DB.quiz.filter((q) => wrongSet.has(q.id)));
      if (!pool.length) {
        showToast('Aucune erreur enregistrée à revoir !');
        ui.quizSession = null;
        return;
      }
    } else {
      modeLabel = 'Entraînement';
      pool = DB.quiz.filter((q) => {
        if (ui.quizPart !== 'all' && q.part !== ui.quizPart) return false;
        if (ui.quizDiff !== 'all' && String(q.difficulty) !== String(ui.quizDiff)) return false;
        return true;
      });
      pool = shuffle(pool);
      if (ui.quizCount !== 'all') {
        pool = pool.slice(0, Number(ui.quizCount) || 10);
      }
      if (!pool.length) {
        showToast('Aucune question ne correspond à ces filtres.');
        ui.quizSession = null;
        return;
      }
    }

    ui.quizSession = {
      mode: ui.quizMode,
      modeLabel,
      questions: pool,
      index: 0,
      score: 0,
      answeredChoice: null,
      results: [],
      remainingSec,
      timerId: null,
      finished: false,
    };

    if (remainingSec !== null) {
      ui.quizSession.timerId = setInterval(() => {
        if (!ui.quizSession || ui.quizSession.finished) {
          clearQuizTimer();
          return;
        }
        ui.quizSession.remainingSec--;
        const pill = $('quiz-timer');
        if (pill) {
          pill.textContent = `⏱ ${formatTime(ui.quizSession.remainingSec)}`;
          pill.classList.toggle('urgent', ui.quizSession.remainingSec <= 60);
        }
        if (ui.quizSession.remainingSec <= 0) {
          finishQuizSession(true);
        }
      }, 1000);
    }
  }

  function submitQuizChoice(choiceIdx) {
    const sess = ui.quizSession;
    if (!sess || sess.finished || sess.answeredChoice !== null) return;
    const q = sess.questions[sess.index];
    const ok = choiceIdx === q.answer;
    sess.answeredChoice = choiceIdx;
    if (ok) sess.score++;
    sess.results.push({ q, chosen: choiceIdx, ok });

    const prev = progress.quiz.answered[q.id] || { correct: 0, wrong: 0, last_ok: false };
    progress.quiz.answered[q.id] = {
      correct: (prev.correct || 0) + (ok ? 1 : 0),
      wrong: (prev.wrong || 0) + (ok ? 0 : 1),
      last_ok: ok,
    };
    saveProgress();
    renderQuiz();
  }

  function nextQuizStep() {
    const sess = ui.quizSession;
    if (!sess || sess.finished) return;
    if (sess.index < sess.questions.length - 1) {
      sess.index++;
      sess.answeredChoice = null;
      renderQuiz();
    } else {
      finishQuizSession(false);
    }
  }

  function finishQuizSession(timedOut = false) {
    const sess = ui.quizSession;
    if (!sess || sess.finished) return;
    clearQuizTimer();
    sess.finished = true;
    sess.timedOut = timedOut;

    const total = sess.questions.length;
    const pct = total ? Math.round((sess.score / total) * 100) : 0;

    progress.quiz.attempts = (progress.quiz.attempts || 0) + 1;
    if (pct > (progress.quiz.best_percent || 0)) {
      progress.quiz.best_percent = pct;
    }
    progress.quiz.history.push({
      date: nowIso(),
      mode: sess.modeLabel,
      score: sess.score,
      total,
      percent: pct,
    });
    if (progress.quiz.history.length > 30) {
      progress.quiz.history = progress.quiz.history.slice(-30);
    }
    saveProgress();
    renderQuiz();
  }

  function renderQuiz() {
    const sess = ui.quizSession;
    if (!sess) {
      renderQuizSetup();
    } else if (sess.finished) {
      renderQuizSummary();
    } else {
      renderQuizQuestion();
    }
  }

  function renderQuizSetup() {
    const wrongCount = getWrongQuizIds().length;
    const matchingCount = DB.quiz.filter((q) => {
      if (ui.quizPart !== 'all' && q.part !== ui.quizPart) return false;
      if (ui.quizDiff !== 'all' && String(q.difficulty) !== String(ui.quizDiff)) return false;
      return true;
    }).length;

    elMain.innerHTML = `
      <div class="page-header">
        <h1 class="page-title">Quiz QCM</h1>
        <span class="badge">${DB.quiz.length} questions vérifiées</span>
      </div>

      <div class="mode-grid">
        <div class="mode-card ${ui.quizMode === 'practice' ? 'active' : ''}" data-qmode="practice" role="button" tabindex="0">
          <h3>🎯 Entraînement libre</h3>
          <p>Choisis la partie du roman, la difficulté et le nombre de questions avec explications sourcées.</p>
        </div>
        <div class="mode-card ${ui.quizMode === 'exam' ? 'active' : ''}" data-qmode="exam" role="button" tabindex="0">
          <h3>⏱ Examen blanc</h3>
          <p>20 questions tirées de tout le roman et du dossier d'analyse en 12 minutes chronométrées.</p>
        </div>
        <div class="mode-card ${ui.quizMode === 'mistakes' ? 'active' : ''}" data-qmode="mistakes" role="button" tabindex="0">
          <h3>🔁 Révision des erreurs</h3>
          <p>Retravaille uniquement tes questions ratées (${wrongCount} actuellement en attente).</p>
        </div>
      </div>

      ${
        ui.quizMode === 'practice'
          ? `
        <div class="card" style="margin-bottom:16px">
          <div class="options-grid">
            <div>
              <label class="field-label" for="qs-part">Partie du programme</label>
              <select class="select" id="qs-part" style="width:100%">
                <option value="all" ${ui.quizPart === 'all' ? 'selected' : ''}>Toutes les parties</option>
                ${DB.parts
                  .map((p) => `<option value="${esc(p.id)}" ${ui.quizPart === p.id ? 'selected' : ''}>${esc(p.label)}</option>`)
                  .join('')}
              </select>
            </div>
            <div>
              <label class="field-label" for="qs-diff">Niveau de difficulté</label>
              <select class="select" id="qs-diff" style="width:100%">
                <option value="all" ${ui.quizDiff === 'all' ? 'selected' : ''}>Tous niveaux</option>
                <option value="1" ${ui.quizDiff === '1' ? 'selected' : ''}>1 — Repères</option>
                <option value="2" ${ui.quizDiff === '2' ? 'selected' : ''}>2 — Approfondi</option>
                <option value="3" ${ui.quizDiff === '3' ? 'selected' : ''}>3 — Analyse fine</option>
              </select>
            </div>
            <div>
              <label class="field-label" for="qs-count">Nombre de questions (${matchingCount} dispo.)</label>
              <select class="select" id="qs-count" style="width:100%">
                ${['5', '10', '20', '30', '50', 'all']
                  .map(
                    (v) =>
                      `<option value="${v}" ${ui.quizCount === v ? 'selected' : ''}>${
                        v === 'all' ? `Toutes (${matchingCount})` : `${v} questions`
                      }</option>`
                  )
                  .join('')}
              </select>
            </div>
          </div>
        </div>
      `
          : ''
      }

      <div class="flex-between">
        <span class="muted small">Astuce clavier : touches <strong>1–4</strong> pour répondre, <strong>Espace</strong> ou <strong>Entrée</strong> pour la question suivante.</span>
        <button class="btn primary" id="btn-start-quiz" ${
          (ui.quizMode === 'mistakes' && wrongCount === 0) || (ui.quizMode === 'practice' && matchingCount === 0) ? 'disabled' : ''
        }>▶ Lancer le quiz</button>
      </div>
    `;

    elMain.querySelectorAll('[data-qmode]').forEach((card) => {
      card.onclick = () => {
        ui.quizMode = card.dataset.qmode;
        renderQuizSetup();
      };
    });

    const elPart = $('qs-part');
    if (elPart) elPart.onchange = (e) => { ui.quizPart = e.target.value; renderQuizSetup(); };
    const elDiff = $('qs-diff');
    if (elDiff) elDiff.onchange = (e) => { ui.quizDiff = e.target.value; renderQuizSetup(); };
    const elCount = $('qs-count');
    if (elCount) elCount.onchange = (e) => { ui.quizCount = e.target.value; renderQuizSetup(); };

    $('btn-start-quiz').onclick = () => {
      startQuizSession();
      renderQuiz();
    };
  }

  function renderQuizQuestion() {
    const sess = ui.quizSession;
    const q = sess.questions[sess.index];
    const total = sess.questions.length;
    const pct = Math.round(((sess.index + (sess.answeredChoice !== null ? 1 : 0)) / total) * 100);
    const keys = ['1', '2', '3', '4'];
    const answered = sess.answeredChoice !== null;
    const isCorrect = answered && sess.answeredChoice === q.answer;
    const srcLabel = q.source === 'dossier' ? "Dossier d'analyse" : 'Roman';

    elMain.innerHTML = `
      <div class="flex-between" style="margin-bottom:12px">
        <div class="row-wrap">
          <span class="badge">${esc(sess.modeLabel)}</span>
          <span class="badge gold">${esc(partObj(q.part).label)}</span>
          <span class="badge muted">Niveau ${q.difficulty} · ${esc(DIFF_LABELS[q.difficulty] || '')}</span>
        </div>
        <div class="row-wrap">
          ${
            sess.remainingSec !== null
              ? `<span class="timer-pill ${sess.remainingSec <= 60 ? 'urgent' : ''}" id="quiz-timer">⏱ ${formatTime(sess.remainingSec)}</span>`
              : ''
          }
          <span class="badge emerald">Score : ${sess.score} / ${sess.index + (answered ? 1 : 0)}</span>
          <button class="btn sm" id="btn-quit-quiz">Quitter</button>
        </div>
      </div>

      <div class="flex-between small muted" style="margin-bottom:6px">
        <span>Question ${sess.index + 1} sur ${total}</span>
        <span>${pct} %</span>
      </div>
      <div class="progress-track" style="margin-bottom:18px"><div class="progress-fill" style="width:${pct}%"></div></div>

      <div class="card">
        <h2 class="serif-title" style="font-size:21px;line-height:1.4;margin-bottom:6px">${esc(q.question)}</h2>

        <div class="quiz-choices">
          ${q.choices
            .map((choice, idx) => {
              let cls = '';
              if (answered) {
                if (idx === q.answer) cls = 'correct';
                else if (idx === sess.answeredChoice) cls = 'wrong';
              }
              return `
                <button class="choice-btn ${cls}" data-choice="${idx}" ${answered ? 'disabled' : ''}>
                  <span class="choice-key">${keys[idx] || idx + 1}</span>
                  <span>${esc(choice)}</span>
                </button>
              `;
            })
            .join('')}
        </div>

        ${
          answered
            ? `
          <div class="feedback-box ${isCorrect ? 'ok' : 'bad'}">
            <div class="flex-between" style="margin-bottom:6px">
              <strong>${isCorrect ? '✓ Bonne réponse !' : '✗ Réponse incorrecte'}</strong>
              <span class="badge muted">Source : ${esc(srcLabel)}</span>
            </div>
            <p style="margin:0;font-size:14.5px">${esc(q.explanation)}</p>
          </div>
          <div class="flex-between" style="margin-top:16px">
            <span class="muted small">Appuie sur Espace ou Entrée pour continuer</span>
            <button class="btn primary" id="btn-next-q">${
              sess.index < total - 1 ? 'Question suivante →' : 'Voir le bilan →'
            }</button>
          </div>
        `
            : ''
        }
      </div>
    `;

    $('btn-quit-quiz').onclick = () => {
      clearQuizTimer();
      ui.quizSession = null;
      renderQuiz();
    };

    elMain.querySelectorAll('[data-choice]').forEach((b) => {
      b.onclick = () => submitQuizChoice(Number(b.dataset.choice));
    });

    const btnNext = $('btn-next-q');
    if (btnNext) btnNext.onclick = () => nextQuizStep();
  }

  function renderQuizSummary() {
    const sess = ui.quizSession;
    const total = sess.questions.length;
    const pct = total ? Math.round((sess.score / total) * 100) : 0;
    const missed = sess.results.filter((r) => !r.ok);
    const unanswered = sess.questions.slice(sess.results.length);
    const allErrors = [...missed.map((m) => m.q), ...unanswered];

    const verdict =
      pct >= 90
        ? 'Maîtrise remarquable du roman et de ses enjeux !'
        : pct >= 75
        ? 'Très bon niveau, quelques détails à consolider.'
        : pct >= 50
        ? 'Bases acquises : relis les fiches ciblées et rejoue tes erreurs.'
        : 'Encore un peu d’entraînement : parcours les fiches et les flashcards avant de retenter.';

    const colorCls = pct >= 75 ? 'emerald' : pct >= 50 ? 'gold' : 'red';

    elMain.innerHTML = `
      <div class="card" style="text-align:center;margin-bottom:18px">
        <span class="badge ${colorCls}">${esc(sess.modeLabel)}${sess.timedOut ? ' · Temps écoulé' : ''}</span>
        <div class="summary-score" style="color:var(--${colorCls})">${sess.score} / ${total} (${pct} %)</div>
        <p class="muted" style="margin:0 0 18px">${esc(verdict)}</p>
        <div class="row-wrap" style="justify-content:center">
          ${
            allErrors.length
              ? `<button class="btn gold" id="btn-replay-errors">🔁 Rejouer les ${allErrors.length} erreur${allErrors.length > 1 ? 's' : ''}</button>`
              : ''
          }
          <button class="btn primary" id="btn-new-quiz">↻ Nouveau quiz</button>
          <button class="btn" id="btn-go-dash">🏠 Tableau de bord</button>
        </div>
      </div>

      ${
        missed.length
          ? `
        <section class="card">
          <h2 style="margin:0 0 12px;font-size:17px">Correction détaillée des erreurs (${missed.length})</h2>
          ${missed
            .map(
              (m) => `
            <div class="error-review-item">
              <div style="font-weight:600;margin-bottom:6px">${esc(m.q.question)}</div>
              <div class="small" style="color:var(--red)">Ta réponse : ${esc(m.q.choices[m.chosen])}</div>
              <div class="small" style="color:var(--emerald);margin-bottom:6px">Bonne réponse : ${esc(m.q.choices[m.q.answer])}</div>
              <div class="small muted">${esc(m.q.explanation)}</div>
            </div>
          `
            )
            .join('')}
        </section>
      `
          : `<div class="empty-state" style="color:var(--emerald)">Aucune erreur sur cette session. Sans faute !</div>`
      }
    `;

    const btnReplay = $('btn-replay-errors');
    if (btnReplay) {
      btnReplay.onclick = () => {
        startQuizSession(allErrors, 'Reprise des erreurs');
        renderQuiz();
      };
    }
    $('btn-new-quiz').onclick = () => {
      ui.quizSession = null;
      renderQuiz();
    };
    $('btn-go-dash').onclick = () => {
      ui.quizSession = null;
      navigate('dashboard');
    };
  }

  /* ========================================================================
     8. RECHERCHE GLOBALE
     ======================================================================== */
  function renderSearch() {
    const raw = ui.searchQuery.trim();
    const q = norm(raw);
    if (!q) {
      elMain.innerHTML = `<div class="empty-state">Saisis un mot-clé dans la barre de recherche (ex. <em>Bran</em>, <em>Léon</em>, <em>couteau</em>, <em>rouille</em>, <em>La Foye</em>…).</div>`;
      return;
    }

    const lessons = (DB.lessons || []).filter((l) =>
      norm(`${l.title} ${l.subtitle} ${l.phase} ${(l.blocks || []).map((b) => `${b.heading || ''} ${b.body || ''} ${b.text || ''}`).join(' ')}`).includes(q)
    );
    const fiches = DB.fiches.filter((f) =>
      norm(`${f.title} ${f.category} ${f.sections.map((s) => `${s.heading} ${s.text}`).join(' ')}`).includes(q)
    );
    const chars = DB.characters.filter((c) =>
      norm(`${c.name} ${c.role} ${c.group} ${c.description} ${c.trajectory} ${c.image}`).includes(q)
    );
    const syms = DB.symbols.filter((s) => norm(`${s.title} ${s.meaning}`).includes(q));
    const tls = DB.timeline.filter((t) => norm(`${t.title} ${t.period} ${t.description}`).includes(q));
    const quotes = DB.quotes.filter((qt) => norm(`${qt.text} ${qt.speaker} ${qt.context} ${qt.theme}`).includes(q));
    const fcs = DB.flashcards.filter((c) => norm(`${c.front} ${c.back} ${c.category}`).includes(q));
    const quizs = DB.quiz.filter((z) => norm(`${z.question} ${z.choices.join(' ')} ${z.explanation}`).includes(q));

    const total = lessons.length + fiches.length + chars.length + syms.length + tls.length + quotes.length + fcs.length + quizs.length;

    elMain.innerHTML = `
      <div class="page-header">
        <h1 class="page-title">Recherche : « ${esc(raw)} »</h1>
        <span class="badge">${total} résultat${total > 1 ? 's' : ''}</span>
      </div>

      ${
        total === 0
          ? `<div class="empty-state">Aucun résultat pour « ${esc(raw)} » dans la base pédagogique.</div>`
          : `
        <div class="stack-md">
          ${
            lessons.length
              ? `
            <section>
              <h2 style="font-size:15px;margin:0 0 8px">📚 Leçons de cours (${lessons.length})</h2>
              ${lessons
                .map(
                  (l) => `
                <div class="search-result-card flex-between">
                  <div>
                    <span class="badge gold">Leçon ${l.order}</span>
                    <strong style="margin-left:8px">${esc(l.title)}</strong>
                  </div>
                  <button class="btn sm" data-jump-lesson="${esc(l.id)}">Ouvrir →</button>
                </div>
              `
                )
                .join('')}
            </section>
          `
              : ''
          }
          ${
            fiches.length
              ? `
            <section>
              <h2 style="font-size:15px;margin:0 0 8px">📖 Fiches (${fiches.length})</h2>
              ${fiches
                .map(
                  (f) => `
                <div class="search-result-card flex-between">
                  <div>
                    <span class="badge">${esc(f.category)}</span>
                    <strong style="margin-left:8px">${esc(f.title)}</strong>
                  </div>
                  <button class="btn sm" data-jump-fiche="${esc(f.id)}">Ouvrir →</button>
                </div>
              `
                )
                .join('')}
            </section>
          `
              : ''
          }

          ${
            chars.length
              ? `
            <section>
              <h2 style="font-size:15px;margin:0 0 8px">👥 Personnages (${chars.length})</h2>
              ${chars
                .map(
                  (c) => `
                <div class="search-result-card flex-between">
                  <div>
                    <strong>${esc(c.name)}</strong> <span class="muted small">· ${esc(c.role)}</span>
                    <div class="small muted">${esc(c.description.slice(0, 150))}${c.description.length > 150 ? '…' : ''}</div>
                  </div>
                  <button class="btn sm" data-jump-char="${esc(c.name)}">Voir →</button>
                </div>
              `
                )
                .join('')}
            </section>
          `
              : ''
          }

          ${
            syms.length
              ? `
            <section>
              <h2 style="font-size:15px;margin:0 0 8px">✦ Symboles &amp; Motifs (${syms.length})</h2>
              ${syms
                .map(
                  (s) => `
                <div class="search-result-card">
                  <strong style="color:var(--gold)">${esc(s.title)}</strong>
                  <p class="small muted" style="margin:4px 0 0">${esc(s.meaning)}</p>
                </div>
              `
                )
                .join('')}
            </section>
          `
              : ''
          }

          ${
            tls.length
              ? `
            <section>
              <h2 style="font-size:15px;margin:0 0 8px">⏳ Frise chronologique (${tls.length})</h2>
              ${tls
                .map(
                  (t) => `
                <div class="search-result-card">
                  <span class="badge">#${t.order} · ${esc(partObj(t.part).label)}</span>
                  <strong style="margin-left:8px">${esc(t.title)}</strong>
                  <p class="small muted" style="margin:4px 0 0">${esc(t.description)}</p>
                </div>
              `
                )
                .join('')}
            </section>
          `
              : ''
          }

          ${
            quotes.length
              ? `
            <section>
              <h2 style="font-size:15px;margin:0 0 8px">❝ Citations (${quotes.length})</h2>
              ${quotes
                .slice(0, 12)
                .map(
                  (qt) => `
                <div class="quote-card" style="margin-bottom:8px">
                  <blockquote style="margin:0 0 6px;font-size:15px">« ${esc(qt.text)} »</blockquote>
                  <div class="small muted"><strong>${esc(qt.speaker)}</strong> — ${esc(qt.context)}</div>
                </div>
              `
                )
                .join('')}
            </section>
          `
              : ''
          }

          ${
            fcs.length
              ? `
            <section>
              <h2 style="font-size:15px;margin:0 0 8px">🃏 Flashcards (${fcs.length})</h2>
              ${fcs
                .slice(0, 10)
                .map(
                  (c) => `
                <div class="search-result-card">
                  <span class="badge gold">${esc(c.category)}</span>
                  <div style="font-weight:600;margin:4px 0">${esc(c.front)}</div>
                  <div class="small muted">${esc(c.back)}</div>
                </div>
              `
                )
                .join('')}
            </section>
          `
              : ''
          }

          ${
            quizs.length
              ? `
            <section>
              <h2 style="font-size:15px;margin:0 0 8px">✅ Questions QCM (${quizs.length})</h2>
              <div class="search-result-card flex-between">
                <span>${quizs.length} question${quizs.length > 1 ? 's' : ''} contien${quizs.length > 1 ? 'nent' : 't'} « ${esc(raw)} ».</span>
                <button class="btn sm primary" id="btn-quiz-from-search">▶ Lancer un quiz sur ces questions</button>
              </div>
            </section>
          `
              : ''
          }
        </div>
      `
      }
    `;

    elMain.querySelectorAll('[data-jump-lesson]').forEach((b) => {
      b.onclick = () => {
        ui.selectedLessonId = b.dataset.jumpLesson;
        navigate('course');
      };
    });
    elMain.querySelectorAll('[data-jump-fiche]').forEach((b) => {
      b.onclick = () => {
        ui.ficheCat = 'Toutes';
        ui.ficheSearch = '';
        ui.selectedFicheId = b.dataset.jumpFiche;
        navigate('fiches');
      };
    });
    elMain.querySelectorAll('[data-jump-char]').forEach((b) => {
      b.onclick = () => {
        ui.charTab = 'characters';
        ui.charGroup = 'Tous';
        ui.charSearch = b.dataset.jumpChar;
        navigate('characters');
      };
    });
    const btnQuizSearch = $('btn-quiz-from-search');
    if (btnQuizSearch) {
      btnQuizSearch.onclick = () => {
        startQuizSession(quizs, `Quiz : ${raw}`);
        navigate('quiz');
      };
    }
  }

  /* ========================================================================
     IMPORT / EXPORT / RESET PROGRESSION
     ======================================================================== */
  function handleExport() {
    saveProgress();
    const blob = new Blob([JSON.stringify(progress, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'progress.json';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast('progress.json exporté ✓');
  }

  function handleImportFile(file) {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result));
        if (!parsed || typeof parsed !== 'object' || (!('quiz' in parsed) && !('read_fiches' in parsed) && !('flashcards' in parsed))) {
          throw new Error('Format non reconnu');
        }
        progress = normalizeProgress(parsed);
        applyTheme(progress.theme);
        saveProgress();
        renderCurrentView();
        showToast('Progression importée avec succès ✓');
      } catch (err) {
        showToast(`Import impossible : ${err.message}`);
      }
    };
    reader.readAsText(file, 'utf-8');
  }

  function handleReset() {
    if (!window.confirm('Réinitialiser toute ta progression locale (fiches lues, flashcards, historique de quiz et record chrono) ?')) {
      return;
    }
    const keepTheme = progress.theme;
    progress = defaultProgress();
    progress.theme = keepTheme;
    saveProgress();
    ui.quizSession = null;
    clearQuizTimer();
    buildFlashcardDeck(false);
    renderCurrentView();
    showToast('Progression réinitialisée');
  }

  /* ========================================================================
     RACCOURCIS CLAVIER & ÉVÉNEMENTS GLOBAUX
     ======================================================================== */
  function bindGlobalEvents() {
    // Navigation desktop & mobile bottom bar
    document.querySelectorAll('[data-view]').forEach((btn) => {
      btn.addEventListener('click', () => navigate(btn.dataset.view));
    });

    // Mobile drawer
    $('btn-open-drawer').addEventListener('click', openDrawer);
    $('btn-close-drawer').addEventListener('click', closeDrawer);
    elBackdrop.addEventListener('click', closeDrawer);

    // Theme toggles
    $('btn-theme').addEventListener('click', toggleTheme);
    $('btn-mobile-theme').addEventListener('click', toggleTheme);

    // Import / Export / Reset
    $('btn-export').addEventListener('click', handleExport);
    $('btn-import').addEventListener('click', () => $('import-file-input').click());
    $('import-file-input').addEventListener('change', (e) => {
      handleImportFile(e.target.files[0]);
      e.target.value = '';
    });
    $('btn-reset').addEventListener('click', handleReset);

    // Global search
    $('global-search-form').addEventListener('submit', (e) => {
      e.preventDefault();
      ui.searchQuery = elSearchInput.value;
      navigate('search');
    });

    let searchDebounce = null;
    elSearchInput.addEventListener('input', () => {
      clearTimeout(searchDebounce);
      searchDebounce = setTimeout(() => {
        ui.searchQuery = elSearchInput.value;
        if (ui.searchQuery.trim().length >= 2) {
          if (currentView !== 'search') navigate('search');
          else renderSearch();
        } else if (currentView === 'search' && !ui.searchQuery.trim()) {
          navigate('dashboard');
        }
      }, 220);
    });

    // Hash routing
    window.addEventListener('hashchange', () => {
      const h = location.hash.replace(/^#/, '');
      if (VALID_VIEWS.includes(h) && h !== currentView) {
        navigate(h, { skipHash: true });
      }
    });

    // Online / offline status pill
    const updateOnlineStatus = () => {
      $('offline-indicator').hidden = navigator.onLine;
    };
    window.addEventListener('online', updateOnlineStatus);
    window.addEventListener('offline', updateOnlineStatus);
    updateOnlineStatus();

    // PWA install prompt
    const btnInstall = $('btn-install-pwa');
    window.addEventListener('beforeinstallprompt', (e) => {
      e.preventDefault();
      deferredInstallPrompt = e;
      btnInstall.hidden = false;
    });
    btnInstall.addEventListener('click', async () => {
      if (!deferredInstallPrompt) return;
      deferredInstallPrompt.prompt();
      const { outcome } = await deferredInstallPrompt.userChoice;
      deferredInstallPrompt = null;
      btnInstall.hidden = true;
      if (outcome === 'accepted') showToast("Application installée !");
    });
    window.addEventListener('appinstalled', () => {
      btnInstall.hidden = true;
      deferredInstallPrompt = null;
    });

    // Keyboard shortcuts
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        closeDrawer();
        return;
      }
      const tag = (e.target && e.target.tagName) || '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

      if (currentView === 'flashcards' && ui.fcDeck.length) {
        if (e.code === 'Space') {
          e.preventDefault();
          ui.fcFlipped = !ui.fcFlipped;
          const cardEl = $('fc-card');
          if (cardEl) cardEl.classList.toggle('flipped', ui.fcFlipped);
        } else if (e.key === 'ArrowRight') {
          e.preventDefault();
          ui.fcIndex = (ui.fcIndex + 1) % ui.fcDeck.length;
          ui.fcFlipped = false;
          renderFlashcards();
        } else if (e.key === 'ArrowLeft') {
          e.preventDefault();
          ui.fcIndex = (ui.fcIndex - 1 + ui.fcDeck.length) % ui.fcDeck.length;
          ui.fcFlipped = false;
          renderFlashcards();
        } else if (e.key === '1') {
          rateFlashcard('again');
        } else if (e.key === '2') {
          rateFlashcard('almost');
        } else if (e.key === '3') {
          rateFlashcard('mastered');
        }
      } else if (currentView === 'quiz' && ui.quizSession && !ui.quizSession.finished) {
        if (ui.quizSession.answeredChoice === null) {
          const map = { '1': 0, '2': 1, '3': 2, '4': 3, a: 0, b: 1, c: 2, d: 3 };
          const idx = map[e.key.toLowerCase()];
          if (idx !== undefined) {
            e.preventDefault();
            submitQuizChoice(idx);
          }
        } else if (e.code === 'Space' || e.key === 'Enter') {
          e.preventDefault();
          nextQuizStep();
        }
      }
    });
  }

  /* ========================================================================
     DÉMARRAGE
     ======================================================================== */
  async function init() {
    progress = loadProgress();
    applyTheme(progress.theme);
    bindGlobalEvents();

    if ('serviceWorker' in navigator && location.protocol !== 'file:') {
      navigator.serviceWorker.register('./sw.js').catch(() => {});
    }

    try {
      const resp = await fetch('./data/content.json', { cache: 'no-cache' });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      DB = await resp.json();
    } catch (err) {
      elMain.innerHTML = `
        <div class="card" style="max-width:640px;margin:40px auto">
          <h2 class="serif-title" style="color:var(--red);margin-bottom:10px">Impossible de charger data/content.json</h2>
          <p class="small">Détail technique : <code>${esc(err.message)}</code></p>
          <p class="small muted">
            Si tu as ouvert <code>docs/index.html</code> directement en double-cliquant (protocole <code>file://</code>), les navigateurs bloquent <code>fetch()</code> pour des raisons de sécurité.
            Lance un serveur local depuis le dossier du projet :
          </p>
          <pre class="card-alt" style="overflow-x:auto;font-size:13px">python -m http.server 8000 --directory docs</pre>
          <p class="small muted">Puis ouvre <strong>http://localhost:8000</strong> (ou déploie sur GitHub Pages).</p>
        </div>
      `;
      return;
    }

    // Compteurs de la barre latérale
    const elCountCourse = $('count-course');
    if (elCountCourse) elCountCourse.textContent = (DB.lessons || []).length;
    $('count-fiches').textContent = DB.fiches.length;
    $('count-quotes').textContent = DB.quotes.length;
    $('count-flashcards').textContent = DB.flashcards.length;
    $('count-quiz').textContent = DB.quiz.length;

    buildFlashcardDeck(false);

    const initialHash = location.hash.replace(/^#/, '');
    navigate(VALID_VIEWS.includes(initialHash) ? initialHash : 'dashboard', { skipHash: true });
  }

  document.addEventListener('DOMContentLoaded', init);
})();
