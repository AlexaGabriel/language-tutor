// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { MEMORY_CATEGORY_META } from '../core/constants.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
import { formatDate } from '../core/utils.js';
export function renderMemory(data) {
    const panel = $('memoryPanel');
    if (!panel)
        return;
    const summary = (data.summary || '').trim();
    const items = data.items || [];
    if (!summary && !items.length) {
        panel.innerHTML = `<div class="empty-state empty-wide">
      <strong>Nenhuma memória ainda</strong>
      <span>Converse ou faça uma aula; o tutor vai guardar fatos importantes aqui.</span>
    </div>`;
        return;
    }
    const summaryHtml = summary
        ? `<div class="memory-summary">
         <span class="mono-tag">RESUMO</span>
         <p>${escapeHtml(summary)}</p>
       </div>`
        : '';
    const itemsHtml = items
        .map((item) => {
        const category = MEMORY_CATEGORY_META[item.category] || item.category;
        return `<article class="memory-item">
        <div class="memory-item-head">
          <span class="memory-category">${escapeHtml(category)}</span>
          <span class="memory-date">${escapeHtml(formatDate(item.last_seen_at))}</span>
          <button type="button" class="icon-btn danger" data-action="delete-memory" data-id="${item.id}" aria-label="Excluir memória">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14M10 11v5M14 11v5"/>
            </svg>
          </button>
        </div>
        <p>${escapeHtml(item.content)}</p>
      </article>`;
    })
        .join('');
    panel.innerHTML = `${summaryHtml}<div class="memory-list">${itemsHtml || '<p class="muted">Nenhum fato lembrado ainda.</p>'}</div>`;
}
export async function loadMemory() {
    const panel = $('memoryPanel');
    if (!panel)
        return;
    panel.innerHTML = '<div class="skeleton-card"></div>';
    try {
        const data = await api(`/api/memory/${state.lang}`);
        state.memory = data;
        renderMemory(data);
    }
    catch (error) {
        panel.innerHTML = `<div class="empty-state empty-wide">
      <strong>Não foi possível carregar a memória</strong>
      <span class="mono">${escapeHtml(error.message)}</span>
    </div>`;
        toast(`Falha ao carregar a memória: ${error.message}`, 'error');
    }
}
export async function refreshMemory() {
    const button = $('refreshMemoryBtn');
    if (!button)
        return;
    button.disabled = true;
    button.textContent = 'Atualizando…';
    try {
        const data = await api(`/api/memory/${state.lang}/refresh`, { method: 'POST' });
        renderMemory(data);
        toast('Memória atualizada.', 'success');
    }
    catch (error) {
        toast(`Falha ao atualizar a memória: ${error.message}`, 'error');
    }
    finally {
        button.disabled = false;
        button.textContent = 'Atualizar';
    }
}
export async function clearMemory() {
    if (!window.confirm('Apagar toda a memória deste idioma?'))
        return;
    try {
        await api(`/api/memory/${state.lang}`, { method: 'DELETE' });
        await loadMemory();
        toast('Memória apagada.', 'info');
    }
    catch (error) {
        toast(`Falha ao apagar a memória: ${error.message}`, 'error');
    }
}
export async function deleteMemory(id, button) {
    button.disabled = true;
    try {
        await api(`/api/memory/${state.lang}/${id}`, { method: 'DELETE' });
        await loadMemory();
        toast('Memória removida.', 'info');
    }
    catch (error) {
        button.disabled = false;
        toast(`Falha ao remover a memória: ${error.message}`, 'error');
    }
}
/* --------------------------------------------------------------------------
   Gravação de voz
   -------------------------------------------------------------------------- */
