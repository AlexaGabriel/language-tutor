// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { LANG_NAMES } from '../core/constants.js';
import { $, escapeHtml } from '../core/dom.js';
export function statsTemplate(code, stats, name) {
    const safe = stats || {
        level: '—',
        total_mistakes: 0,
        total_reviewed: 0,
        top_topics: [],
        xp: 0,
        modules_total: 0,
        modules_completed: 0,
        current_module: null,
    };
    const topics = safe.top_topics || [];
    const max = Math.max(1, ...topics.map((topic) => topic.count));
    const modulesTotal = safe.modules_total || 0;
    const modulesCompleted = safe.modules_completed || 0;
    const progressPct = modulesTotal
        ? Math.round((modulesCompleted / modulesTotal) * 100)
        : 0;
    const current = safe.current_module;
    const topicsHtml = topics.length
        ? topics
            .map((topic) => `
        <div class="topic-row">
          <span>${escapeHtml(topic.topic)}</span>
          <span class="mono">${topic.count}x</span>
          <div class="topic-bar"><span style="width:${Math.round((topic.count / max) * 100)}%"></span></div>
        </div>`)
            .join('')
        : '<p class="muted">Sem dados suficientes ainda.</p>';
    const currentHtml = current
        ? `<div class="stat-current">
         <span class="mono-tag">${escapeHtml(current.level)}</span>
         <div>
           <span class="stat-current-label">Módulo atual</span>
           <strong>${escapeHtml(current.title)}</strong>
         </div>
       </div>`
        : '<p class="muted">Trilha concluída neste idioma.</p>';
    return `
    <article class="stat-card">
      <div class="stat-head">
        <h3 class="stat-title">${escapeHtml(name)}</h3>
        <span class="mono-tag">Nível ${escapeHtml(safe.level)}</span>
      </div>
      <div class="stat-metrics">
        <div class="metric">
          <div class="metric-value">${safe.xp || 0}</div>
          <div class="metric-label">XP total</div>
        </div>
        <div class="metric">
          <div class="metric-value">${modulesCompleted}/${modulesTotal}</div>
          <div class="metric-label">Módulos</div>
        </div>
        <div class="metric">
          <div class="metric-value">${safe.total_mistakes}</div>
          <div class="metric-label">Erros registrados</div>
        </div>
        <div class="metric">
          <div class="metric-value">${safe.total_reviewed}</div>
          <div class="metric-label">Revisões feitas</div>
        </div>
      </div>
      <div class="curriculum-bar stat-bar"><span style="width:${progressPct}%"></span></div>
      ${currentHtml}
      <p class="topics-title">Pontos de atenção</p>
      ${topicsHtml}
    </article>`;
}
export async function loadStats() {
    const grid = $('statsGrid');
    grid.innerHTML = '<div class="skeleton-card"></div><div class="skeleton-card"></div>';
    try {
        const data = await api('/api/stats');
        grid.innerHTML = ['en', 'es']
            .map((code) => statsTemplate(code, data[code], LANG_NAMES[code]))
            .join('');
    }
    catch (error) {
        grid.innerHTML =
            '<div class="empty-state empty-wide"><strong>Não foi possível carregar o progresso</strong></div>';
        toast(error.message, 'error');
    }
}
/* --------------------------------------------------------------------------
   Navegação e controles
   -------------------------------------------------------------------------- */
