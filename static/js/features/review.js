// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
export function reviewTemplate(item) {
    return `
    <article class="review-card">
      <div class="review-head">
        <span class="review-topic">${escapeHtml(item.topic || 'Geral')}</span>
        <span class="review-count">Revisado ${item.reviewed_count}x${item.attempts > 1 ? ` · erro ${item.attempts}x` : ''}</span>
      </div>
      <p class="review-wrong">${escapeHtml(item.user_input)}</p>
      <p class="review-right">✓ ${escapeHtml(item.corrected)}</p>
      <p class="review-note">${escapeHtml(item.explanation)}</p>
      <div class="review-actions">
        <button type="button" class="btn btn-sm btn-ghost" data-action="speak" data-text="${escapeHtml(item.corrected)}">Ouvir</button>
        <button type="button" class="btn btn-sm btn-primary" data-action="mark-review" data-id="${item.id}">Marcar revisado</button>
      </div>
    </article>`;
}
export async function loadReviews() {
    const list = $('reviewList');
    list.innerHTML = '<div class="skeleton-card"></div><div class="skeleton-card"></div>';
    try {
        const data = await api(`/api/review/${state.lang}`);
        if (!data.items.length) {
            list.innerHTML = `<div class="empty-state">
        <strong>Nenhum erro registrado</strong>
        <span>Converse na aba Conversa e as correções aparecerão aqui para revisão.</span>
      </div>`;
            return;
        }
        list.innerHTML = data.items.map(reviewTemplate).join('');
    }
    catch (error) {
        list.innerHTML =
            '<div class="empty-state"><strong>Não foi possível carregar a revisão</strong></div>';
        toast(error.message, 'error');
    }
}
export async function markReviewDone(id, button) {
    button.disabled = true;
    try {
        await api(`/api/review/${id}/done`, { method: 'POST' });
        toast('Revisão registrada.', 'success');
        await loadReviews();
    }
    catch (error) {
        button.disabled = false;
        toast(`Falha ao registrar revisão: ${error.message}`, 'error');
    }
}
/* --------------------------------------------------------------------------
   Progresso
   -------------------------------------------------------------------------- */
