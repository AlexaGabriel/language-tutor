// Hoje: dashboard do dia (streak, meta de ações, plano) — consome /api/today/{lang}
// e encaminha cada item do plano para a feature dona da ação.
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
import { loadFlashcards, startStudy } from './flashcards.js';
import { loadCurriculum, openLesson } from './lesson.js';
import { showTab } from '../main.js';
export async function loadToday() {
    const host = document.getElementById('todayResult');
    if (!host)
        return;
    host.innerHTML = '<div class="skeleton-card"></div><div class="skeleton-card"></div>';
    try {
        const data = await api(`/api/today/${state.lang}`);
        renderToday(data);
    }
    catch (error) {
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
function planItemMarkup(item) {
    const moduleId = item.module_id ? ` data-module-id="${Number(item.module_id)}"` : '';
    return `
    <div class="today-plan-item">
      <div>
        <strong>${escapeHtml(item.title || '')}</strong>
        <span>${escapeHtml(item.detail || '')}</span>
      </div>
      <button type="button" class="btn btn-ghost btn-sm" data-today-action="${escapeHtml(item.type || '')}"${moduleId}>
        ${escapeHtml(item.cta || 'Abrir')}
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
    const goal = Number(data.daily_goal || 5);
    const done = Number(today.events || 0);
    const pct = goal > 0 ? Math.min(100, Math.round((done / goal) * 100)) : 0;
    const streak = Number(data.streak_days || 0);
    const plan = Array.isArray(data.plan) ? data.plan : [];
    const weaknesses = Array.isArray(data.weaknesses) ? data.weaknesses : [];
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
    <h3 class="today-section-title">Plano de hoje</h3>
    <div class="today-plan">
      ${plan.map(planItemMarkup).join('') || '<div class="empty-state empty-wide"><strong>Nada por aqui</strong><span>Gere um texto na aba Tradução para começar.</span></div>'}
    </div>
    ${weaknesses.length ? `<h3 class="today-section-title">Focos recentes</h3><div class="today-weaknesses">${weaknesses.map((topic) => `<span class="pill">${escapeHtml(topic)}</span>`).join('')}</div>` : ''}`;
    host.querySelectorAll('[data-today-action]').forEach((button) => {
        button.addEventListener('click', () => {
            void runTodayAction(button);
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
    if (action === 'chat') {
        showTab('chat');
    }
}
async function openTodayLesson(moduleId) {
    if (!moduleId)
        return;
    showTab('lesson');
    await loadCurriculum(true);
    await openLesson(moduleId);
}
async function openTodayStudy() {
    showTab('flashcards');
    await loadFlashcards();
    startStudy();
}
