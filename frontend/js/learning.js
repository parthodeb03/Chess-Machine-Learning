import { apiFetch, escapeHtml, toast } from './api.js';
import { initLayout, renderError } from './layout.js';
import { ChessBoard } from './chessboard.js';

await initLayout({
  active: 'learning',
  title: 'Learning Academy',
  subtitle: 'Concept-driven chess training',
});

const overview = document.getElementById('academy-overview');
const lessonView = document.getElementById('lesson-view');
const lessonGrid = document.getElementById('lesson-grid');
const categoryGrid = document.getElementById('category-grid');
const filterChips = document.getElementById('category-filters');

let categories = [];
let lessons = [];
let recommendations = [];
let activeCategory = '';
let activeDifficulty = '';
let currentLesson = null;
let practiceBoard = null;
let demoBoard = null;
let demoSettings = null;
let demoSolvable = true;

const CATEGORY_GLYPH = {
  attacking: '⚔', defensive: '🛡', tactics: '♞', openings: '♟', endgames: '♔', strategy: '♜',
};

function categoryName(slug) {
  return categories.find((category) => category.slug === slug)?.title || slug;
}

async function loadAcademy() {
  try {
    const [categoryData, lessonData, progress, recommendationData] = await Promise.all([
      apiFetch('/api/lessons/categories'),
      apiFetch('/api/lessons'),
      apiFetch('/api/learning/progress'),
      apiFetch('/api/learning/recommendations'),
    ]);
    categories = categoryData.categories;
    lessons = lessonData.lessons;
    recommendations = recommendationData.recommendations;
    renderProgress(progress);
    renderCategories();
    renderFilterChips();
    renderRecommendations();
    renderLessons();
  } catch (error) {
    renderError(categoryGrid, error, loadAcademy);
  }
}

function renderProgress(progress) {
  document.getElementById('academy-progress-number').innerHTML = `${progress.completed_lessons}<small>/${progress.total_lessons}</small>`;
  document.getElementById('academy-progress-bar').style.width = `${progress.percent}%`;
  document.getElementById('academy-progress-note').textContent = `${progress.percent}% of the academy complete`;
  document.getElementById('academy-stats').innerHTML = [
    ['Lessons complete', `${progress.completed_lessons}`, `${progress.total_lessons - progress.completed_lessons} remaining`],
    ['Skill tracks', `${progress.by_category.length}`, 'Attacking through strategy'],
    ['Validated exercises', `${progress.total_lessons}`, 'Every solution checked server-side'],
    ['Personalized picks', `${recommendations.length}`, 'Based on measured weaknesses'],
  ].map(([label, value, foot]) => `
    <div class="academy-stat"><span>${label}</span><strong>${value}</strong><small>${foot}</small></div>
  `).join('');
}

function renderCategories() {
  categoryGrid.innerHTML = categories.map((category) => `
    <button class="category-card panel" data-category="${category.slug}" type="button">
      <span class="category-icon">${CATEGORY_GLYPH[category.slug] || category.icon}</span>
      <span class="category-copy"><strong>${escapeHtml(category.title)}</strong><small>${escapeHtml(category.description)}</small></span>
      <span class="category-progress"><strong>${category.completed_count}/${category.lesson_count}</strong><em>lessons</em><i class="progress-track"><b style="width:${category.lesson_count ? category.completed_count / category.lesson_count * 100 : 0}%"></b></i></span>
      <span class="category-arrow">→</span>
    </button>
  `).join('');
  categoryGrid.querySelectorAll('[data-category]').forEach((button) => {
    button.addEventListener('click', () => {
      activeCategory = button.dataset.category;
      renderFilterChips();
      renderLessons();
      document.querySelector('.lesson-filter-head')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });
}

function renderFilterChips() {
  const chips = [{ slug: '', title: 'All lessons' }, ...categories];
  filterChips.innerHTML = chips.map((category) => `
    <button class="filter-chip ${activeCategory === category.slug ? 'active' : ''}" data-filter="${category.slug}" type="button">
      ${escapeHtml(category.title)}
      ${category.slug ? `<span>${category.lesson_count}</span>` : `<span>${lessons.length}</span>`}
    </button>
  `).join('');
  filterChips.querySelectorAll('[data-filter]').forEach((button) => {
    button.addEventListener('click', () => {
      activeCategory = button.dataset.filter;
      renderFilterChips();
      renderLessons();
    });
  });
}

function renderRecommendations() {
  const container = document.getElementById('academy-recommendations');
  if (!recommendations.length) {
    container.innerHTML = '<div class="empty-state compact"><span class="empty-icon">◇</span><p>Complete all lessons or play more games to refresh recommendations.</p></div>';
    return;
  }
  container.innerHTML = recommendations.map((item, index) => `
    <button class="recommendation-card" data-lesson="${item.lesson}" type="button">
      <span class="rec-number">0${index + 1}</span>
      <span class="rec-skill">${escapeHtml(item.category_title)}</span>
      <strong>${escapeHtml(item.title)}</strong>
      <p>${escapeHtml(item.reason)}</p>
      <span class="rec-score">${Math.round(item.skill_score)}<small>/100</small></span>
    </button>
  `).join('');
  container.querySelectorAll('[data-lesson]').forEach((button) => {
    button.addEventListener('click', () => openLesson(button.dataset.lesson));
  });
}

function renderLessons() {
  const filtered = lessons.filter((lesson) => (
    (!activeCategory || lesson.category === activeCategory)
    && (!activeDifficulty || lesson.difficulty === activeDifficulty)
  ));
  if (!filtered.length) {
    lessonGrid.innerHTML = '<div class="empty-state"><span class="empty-icon">♜</span><h3>No lessons in this filter</h3><p>Try another category or difficulty.</p></div>';
    return;
  }
  lessonGrid.innerHTML = filtered.map((lesson) => `
    <button class="lesson-card panel ${lesson.completed ? 'completed' : ''}" data-lesson="${lesson.slug}" type="button">
      <div class="lesson-card-top">
        <span class="lesson-category-icon">${CATEGORY_GLYPH[lesson.category] || '♟'}</span>
        <span class="pill">${escapeHtml(lesson.difficulty)}</span>
        ${lesson.completed ? '<span class="lesson-check">✓</span>' : ''}
      </div>
      <h3>${escapeHtml(lesson.title)}</h3>
      <p>${escapeHtml(lesson.objective)}</p>
      <div class="lesson-card-foot">
        <span>${escapeHtml(lesson.category_title)}</span>
        <span>${lesson.estimated_minutes} min ${lesson.best_score ? `· best ${Math.round(lesson.best_score)}` : ''}</span>
      </div>
    </button>
  `).join('');
  lessonGrid.querySelectorAll('[data-lesson]').forEach((button) => {
    button.addEventListener('click', () => openLesson(button.dataset.lesson));
  });
}

async function openLesson(slug, pushState = true) {
  if (pushState) history.replaceState({}, '', `learning.html?lesson=${encodeURIComponent(slug)}`);
  overview.hidden = true;
  lessonView.hidden = false;
  lessonView.innerHTML = '<div class="lesson-loading"><div class="skeleton skeleton-card"></div><div class="skeleton skeleton-card"></div></div>';
  window.scrollTo({ top: 0, behavior: 'smooth' });
  try {
    const detail = await apiFetch(`/api/lessons/${encodeURIComponent(slug)}`);
    currentLesson = detail;
    renderLesson(detail);
  } catch (error) {
    toast(error.message, 'error');
    closeLesson();
  }
}

function renderLesson(detail) {
  lessonView.innerHTML = `
    <button class="back-link" id="back-to-academy" type="button">← Back to academy</button>
    <div class="lesson-header">
      <div>
        <div class="lesson-header-meta">
          <span class="pill pill-gold">${escapeHtml(detail.category_title)}</span>
          <span class="pill">${escapeHtml(detail.difficulty)}</span>
          <span class="pill">${detail.estimated_minutes} min</span>
          ${detail.completed ? '<span class="pill pill-green">Completed</span>' : ''}
        </div>
        <h2 class="page-display">${escapeHtml(detail.title)}</h2>
        <p class="page-lead">${escapeHtml(detail.objective)}</p>
      </div>
      <div class="lesson-score-box"><span>Best score</span><strong>${detail.best_score ? Math.round(detail.best_score) : '—'}<small>/100</small></strong><small>${detail.attempt_count} attempt${detail.attempt_count === 1 ? '' : 's'}</small></div>
    </div>

    <div class="lesson-layout">
      <div class="lesson-board-column">
        <section class="panel practice-panel">
          <div class="practice-head">
            <div><span class="eyebrow">Interactive exercise</span><h3>Find the move</h3></div>
            <span class="pill pill-green" id="exercise-state">White to move</span>
          </div>
          <p class="practice-prompt">Play the move that best satisfies the lesson objective. The server validates legality and the solution.</p>
          <div id="practice-board"></div>
          <div class="exercise-feedback" id="exercise-feedback">
            <span class="hint">Select a piece, then a destination square.</span>
          </div>
          <div class="practice-actions">
            <button class="btn btn-outline btn-sm" id="reset-exercise" type="button">Reset exercise</button>
            <button class="btn btn-ghost btn-sm" id="reveal-solution" type="button">Reveal solution</button>
          </div>
        </section>

        <section class="panel demo-panel">
          <div class="practice-head">
            <div><span class="eyebrow">Guided board</span><h3>Step through the idea</h3></div>
            <button class="btn btn-outline btn-sm" id="demo-next" type="button">Next move →</button>
          </div>
          <div id="demo-board"></div>
          <div class="demo-caption" id="demo-caption">Starting position. Step through the correct sequence.</div>
        </section>
      </div>

      <div class="lesson-content-column">
        <section class="panel concept-panel">
          <span class="eyebrow">The concept</span>
          <h3>${escapeHtml(detail.title)}</h3>
          <p>${escapeHtml(detail.concept)}</p>
        </section>

        <section class="panel demonstration-panel">
          <div class="panel-heading"><h3>Demonstration</h3><span class="hint">${detail.demonstration.length} critical move${detail.demonstration.length === 1 ? '' : 's'}</span></div>
          <div class="demo-steps" id="demo-steps"></div>
        </section>

        <section class="panel solution-panel" id="solution-panel" hidden>
          <div class="panel-heading"><h3>Solution</h3><span class="pill pill-green" id="solution-pill">Correct</span></div>
          <p class="solution-move" id="solution-move"></p>
          <p class="solution-explanation" id="solution-explanation"></p>
          <div class="alternatives" id="alternatives"></div>
        </section>
      </div>
    </div>
  `;
  document.getElementById('back-to-academy').addEventListener('click', closeLesson);
  document.getElementById('difficulty-filter').value = activeDifficulty;
  demoSettings = { fen: detail.fen, steps: detail.demonstration, index: 0 };
  practiceBoard = new ChessBoard('#practice-board', {
    fen: detail.practice_fen,
    legalMoves: detail.practice_legal_moves,
    onMove: submitPracticeMove,
  });
  demoBoard = new ChessBoard('#demo-board', {
    fen: detail.fen,
    interactive: false,
  });
  renderDemoSteps();
  document.getElementById('demo-next').addEventListener('click', nextDemoStep);
  document.getElementById('reset-exercise').addEventListener('click', resetExercise);
  document.getElementById('reveal-solution').addEventListener('click', revealSolution);
}

function renderDemoSteps(active = 0) {
  const steps = demoSettings.steps;
  document.getElementById('demo-steps').innerHTML = steps.length
    ? steps.map((step, index) => `
      <div class="demo-step ${index === active ? 'active' : ''}">
        <span>${String(index + 1).padStart(2, '0')}</span>
        <div><strong>${escapeHtml(step.san)}</strong><p>${escapeHtml(step.explanation)}</p></div>
      </div>
    `).join('')
    : '<p class="hint">This lesson is conceptual; use the exercise board to practise the idea.</p>';
}

function nextDemoStep() {
  if (!demoSettings) return;
  if (demoSettings.index >= demoSettings.steps.length) {
    demoSettings.index = 0;
    demoBoard.setPosition({ fen: demoSettings.fen, legalMoves: [], disabled: true });
    document.getElementById('demo-caption').textContent = 'Starting position. Step through the correct sequence.';
    renderDemoSteps(0);
    return;
  }
  const step = demoSettings.steps[demoSettings.index];
  demoBoard.setPosition({ fen: step.fen_after, legalMoves: [], disabled: true });
  document.getElementById('demo-caption').innerHTML = `<strong>${escapeHtml(step.san)}</strong> — ${escapeHtml(step.explanation)}`;
  demoSettings.index += 1;
  renderDemoSteps(demoSettings.index - 1);
  if (demoSettings.index >= demoSettings.steps.length) {
    document.getElementById('demo-next').textContent = 'Replay ↺';
  }
}

function resetExercise() {
  if (!currentLesson) return;
  practiceBoard.setPosition({
    fen: currentLesson.practice_fen,
    legalMoves: currentLesson.practice_legal_moves,
    disabled: false,
  });
  document.getElementById('exercise-feedback').innerHTML = '<span class="hint">Select a piece, then a destination square.</span>';
  document.getElementById('exercise-state').textContent = 'White to move';
  document.getElementById('exercise-state').className = 'pill pill-green';
  demoSolvable = true;
}

async function submitPracticeMove(from, to, promotion) {
  if (!demoSolvable) return;
  const uci = `${from}${to}${promotion ? promotion.toLowerCase() : ''}`;
  const feedback = document.getElementById('exercise-feedback');
  feedback.innerHTML = '<span class="spinner"></span> <span>Validating your move…</span>';
  practiceBoard.setPosition({
    fen: currentLesson.practice_fen,
    legalMoves: currentLesson.practice_legal_moves,
    disabled: true,
  });
  try {
    const result = await apiFetch(`/api/lessons/${encodeURIComponent(currentLesson.slug)}/attempt`, {
      method: 'POST',
      body: JSON.stringify({ moves: [uci] }),
    });
    if (result.passed) {
      demoSolvable = false;
      practiceBoard.disabled = true;
      feedback.innerHTML = `<div class="feedback-success"><strong>Correct.</strong> ${escapeHtml(result.explanation)}</div>`;
      document.getElementById('exercise-state').textContent = 'Solved';
      document.getElementById('exercise-state').className = 'pill pill-green';
      showSolution(result, true);
      toast('Lesson complete — progress saved', 'success');
      const [progress, categoryData, lessonData] = await Promise.all([
        apiFetch('/api/learning/progress'),
        apiFetch('/api/lessons/categories'),
        apiFetch('/api/lessons'),
      ]);
      categories = categoryData.categories;
      lessons = lessonData.lessons;
      renderProgress(progress);
      renderCategories();
      renderFilterChips();
      renderLessons();
      currentLesson.completed = true;
    } else {
      feedback.innerHTML = `<div class="feedback-error"><strong>Not the lesson solution.</strong> ${escapeHtml(result.explanation || 'The move is legal, but there is a stronger idea.')}</div>`;
      setTimeout(() => resetExercise(), 1300);
    }
  } catch (error) {
    feedback.innerHTML = `<div class="feedback-error">${escapeHtml(error.message)}</div>`;
    setTimeout(() => resetExercise(), 1300);
  }
}

function showSolution(result, passed) {
  const panel = document.getElementById('solution-panel');
  panel.hidden = false;
  document.getElementById('solution-pill').textContent = passed ? 'Correct' : 'Revealed';
  document.getElementById('solution-pill').className = `pill ${passed ? 'pill-green' : 'pill-gold'}`;
  document.getElementById('solution-move').textContent = (result.solution_san || result.correct_moves || []).join(' · ');
  document.getElementById('solution-explanation').textContent = result.explanation || currentLesson.explanation;
  document.getElementById('alternatives').innerHTML = result.alternatives ? `<strong>Alternatives</strong><p>${escapeHtml(result.alternatives)}</p>` : '';
  panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function revealSolution() {
  if (!currentLesson) return;
  demoSolvable = false;
  practiceBoard.disabled = true;
  showSolution({
    solution_san: currentLesson.solution_moves,
    explanation: currentLesson.explanation,
    alternatives: currentLesson.alternatives,
  }, false);
  document.getElementById('exercise-feedback').innerHTML = '<div class="feedback-reveal">Solution revealed. Reset to try the exercise yourself.</div>';
  document.getElementById('exercise-state').textContent = 'Revealed';
  document.getElementById('exercise-state').className = 'pill';
}

function closeLesson() {
  history.replaceState({}, '', 'learning.html');
  overview.hidden = false;
  lessonView.hidden = true;
  currentLesson = null;
  practiceBoard = null;
  demoBoard = null;
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

const difficulty = document.getElementById('difficulty-filter');
difficulty.addEventListener('change', () => {
  activeDifficulty = difficulty.value;
  renderLessons();
});

await loadAcademy();
const requestedLesson = new URLSearchParams(location.search).get('lesson');
if (requestedLesson) await openLesson(requestedLesson, false);
