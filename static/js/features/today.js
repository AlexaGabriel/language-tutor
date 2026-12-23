// Hoje: dashboard do dia (streak, meta de ações, plano) — consome /api/today/{lang}
// e encaminha cada item do plano para a feature dona da ação.
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
import { loadFlashcards, startStudy } from './flashcards.js';
import { loadCurriculum, openLesson } from './lesson.js';
import { showTab } from '../main.js';
const COMPLETED_KEY = (lang, date) => `today|${lang}|${date}`;
let currentCompleted = new Set();
let lastTodayData = null;
let todaySeq = 0;
function getCompletedToday(lang, date) {
    try {
        const raw = localStorage.getItem(COMPLETED_KEY(lang, date));
        if (!raw)
            return new Set();
        return new Set(JSON.parse(raw));
    }
    catch {
        return new Set();
    }
}
function saveCompletedToday(lang, date, completed) {
    try {
        localStorage.setItem(COMPLETED_KEY(lang, date), JSON.stringify([...completed]));
    }
    catch {
        // ignore quota/private-mode errors
    }
}
function itemKey(item) {
    return `${item.type}|${item.module_id ?? ''}`;
}
export async function loadToday() {
    const host = document.getElementById('todayResult');
    if (!host)
        return;
    const seq = ++todaySeq;
    const lang = state.lang;
    host.innerHTML = '<div class="skeleton-card"></div><div class="skeleton-card"></div>';
    try {
        const data = await api(`/api/today/${lang}`);
        if (seq !== todaySeq || lang !== state.lang)
            return;
        renderToday(data);
    }
    catch (error) {
        if (seq !== todaySeq || lang !== state.lang)
            return;
        renderTodayError(host, error);
    }
}
function renderTodayError(host, error) {
    host.innerHTML = `
    <div class="empty-state empty-wide">
      <strong>Não foi possível montar seu plano de hoje</strong>
      <span>${escapeHtml(error.message || 'Tente novamente em instantes.')}</span>
    </div>`;
    toast('Falha ao carregar o Hoje.', 'error');
}
function planItemMarkup(item, completed) {
    const moduleId = item.module_id ? ` data-module-id="${Number(item.module_id)}"` : '';
    const key = itemKey(item);
    const done = completed.has(key);
    const doneCls = done ? 'is-done' : '';
    const checked = done ? 'checked' : '';
    return `
    <div class="today-plan-item ${doneCls}">
      <input type="checkbox" class="today-checkbox" data-today-checkbox="${escapeHtml(key)}" aria-label="Marcar ${escapeHtml(item.title || 'atividade')} como feito" ${checked} />
      <div>
        <strong class="${doneCls ? 'is-done' : ''}">${escapeHtml(item.title || '')}</strong>
        <span class="${doneCls ? 'is-done' : ''}">${escapeHtml(item.detail || '')}</span>
      </div>
      <button type="button" class="btn btn-ghost btn-sm" data-today-action="${escapeHtml(item.type || '')}"${moduleId} ${done ? 'disabled' : ''}>
        ${done ? 'Feito' : (escapeHtml(item.cta || 'Abrir'))}
      </button>
    </div>`;
}
export function renderToday(data) {
    const host = $('todayResult');
    const levelTag = document.getElementById('todayLevelTag');
    if (levelTag)
        levelTag.textContent = `NÍVEL ${data.level || ''}`;
    const subtitle = document.getElementById('todaySubtitle');
    if (subtitle) {
        subtitle.textContent = data.studied_today
            ? 'Bom ritmo — a meta de hoje está em andamento.'
            : 'Um passo curto já mantém a sequência.';
    }
    const today = data.today || {};
    const lang = data.lang || state.lang;
    const goal = Number(data.daily_goal || 5);
    const plan = Array.isArray(data.plan) ? data.plan : [];
    const weaknesses = Array.isArray(data.weaknesses) ? data.weaknesses : [];
    const planKeys = plan.map(itemKey);
    const validKeys = new Set(planKeys);
    const stored = getCompletedToday(lang, data.date);
    currentCompleted = new Set([...stored].filter((key) => validKeys.has(key)));
    lastTodayData = data;
    const completed = currentCompleted;
    const done = planKeys.filter((key) => completed.has(key)).length;
    const pct = goal > 0 ? Math.min(100, Math.round((done / goal) * 100)) : 0;
    const streak = Number(data.streak_days || 0);
    const goalDone = done >= goal && goal > 0;
    const allDone = plan.length > 0 && done >= plan.length;
    host.innerHTML = `
    <div class="today-stats">
      <div class="today-stat">
        <span class="today-stat-number">${streak}</span>
        <span class="today-stat-label">dias de sequência</span>
      </div>
      <div class="today-stat">
        <span class="today-stat-number">${done}/${goal}</span>
        <span class="today-stat-label">ações de hoje</span>
        <span class="today-goal-bar"><span style="width:${pct}%"></span></span>
      </div>
      <div class="today-stat">
        <span class="today-stat-number">${Number(data.xp_total || 0)}</span>
        <span class="today-stat-label">XP total</span>
      </div>
      <div class="today-stat">
        <span class="today-stat-number">${Number(data.due_flashcards || 0)}</span>
        <span class="today-stat-label">cards vencidos</span>
      </div>
    </div>

    ${goalDone
        ? `<div class="today-goal-met">✅ Objetivo diário cumprido! Volte amanhã para novos objetivos.</div>`
        : ''}

    <h3 class="today-section-title">Plano de hoje</h3>
    <div class="today-plan">
      ${plan.map((item) => planItemMarkup(item, completed)).join('') ||
        '<div class="empty-state empty-wide"><strong>Nada por aqui</strong><span>Gere um texto na aba Tradução para começar.</span></div>'}
    </div>
    ${allDone ? `<div class="today-goal-met">🎉 Você completou todo o plano de hoje!</div>` : ''}
    ${weaknesses.length ? `<h3 class="today-section-title">Focos recentes</h3><div class="today-weaknesses">${weaknesses.map((topic) => `<span class="pill">${escapeHtml(topic)}</span>`).join('')}</div>` : ''}`;
    // CTA buttons (open feature)
    host.querySelectorAll('[data-today-action]').forEach((button) => {
        button.addEventListener('click', () => {
            void runTodayAction(button);
        });
    });
    // Checkboxes (mark item done)
    host.querySelectorAll('[data-today-checkbox]').forEach((checkbox) => {
        checkbox.addEventListener('change', (event) => {
            const target = event.target;
            const key = target.dataset.todayCheckbox || '';
            if (target.checked)
                currentCompleted.add(key);
            else
                currentCompleted.delete(key);
            saveCompletedToday(lang, data.date, currentCompleted);
            if (lastTodayData === data) {
                renderToday(lastTodayData);
                const next = Array.from(host.querySelectorAll('[data-today-checkbox]')).find((item) => item.dataset.todayCheckbox === key);
                next?.focus();
            }
        });
    });
}
export async function runTodayAction(button) {
    const action = button.dataset.todayAction || '';
    if (action === 'continue_lesson') {
        await openTodayLesson(Number(button.dataset.moduleId || 0));
        return;
    }
    if (action === 'review_flashcards') {
        await openTodayStudy();
        return;
    }
    if (action === 'review_mistakes') {
        showTab('review');
        return;
    }
    if (action === 'translation') {
        showTab('translate');
        return;
    }
    if (action === 'reading') {
        showTab('read');
        return;
    }
    if (action === 'writing') {
        showTab('write');
        return;
    }
    if (action === 'chat') {
        showTab('chat');
    }
}
async function openTodayLesson(moduleId) {
    if (!moduleId)
        return;
    showTab('lesson', { skipLoad: true });
    await loadCurriculum(true);
    await openLesson(moduleId);
}
async function openTodayStudy() {
    const lang = state.lang;
    showTab('flashcards', { skipLoad: true });
    const loaded = await loadFlashcards();
    if (!loaded || lang !== state.lang)
        return;
    startStudy();
}
