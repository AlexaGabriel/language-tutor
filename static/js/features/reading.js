// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { playBase64Wav, readAloud } from '../core/audio.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
import { loadFlashcards } from './flashcards.js';
export async function generateReading() {
    const btn = $('btnGenRead');
    const topic = $('readTopic').value;
    btn.disabled = true;
    btn.textContent = 'Gerando…';
    try {
        const data = await api('/api/read', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ lang: state.lang, topic }),
        });
        state.currentReading = data;
        state.lastFeedbackAudio = '';
        renderReading(data);
    }
    catch (error) {
        toast(`Falha ao gerar leitura: ${error.message}`, 'error');
    }
    finally {
        btn.disabled = false;
        btn.textContent = 'Gerar texto';
    }
}
export function renderReading(data) {
    const result = $('readingResult');
    const reading = data.reading;
    const vocab = (reading.key_vocabulary || [])
        .map((item, index) => {
        const term = escapeHtml(item.term);
        return `
        <li class="vocab-item">
          <div>
            <span class="vocab-term">${term}</span>
            <span class="vocab-arrow">→</span>
            <span>${escapeHtml(item.translation)}</span>
          </div>
          <div class="vocab-actions">
            <button type="button" class="btn btn-sm btn-ghost" data-action="speak" data-text="${term}">Ouvir</button>
            <button type="button" class="btn btn-sm btn-primary" data-action="save-vocab" data-index="${index}">+ Card</button>
          </div>
        </li>`;
    })
        .join('');
    result.innerHTML = `
    <article class="reading-paper">
      <header class="reading-head">
        <div>
          <span class="mono-tag">${escapeHtml(data.level)}</span>
          <h2 class="reading-title">${escapeHtml(reading.title)}</h2>
        </div>
        <button type="button" class="btn btn-sm btn-ghost" data-action="play-reading-text">Ouvir texto</button>
      </header>

      <p class="reading-passage">${escapeHtml(reading.text)}</p>
      <p class="reading-select-hint">Dica: selecione uma palavra ou expressão no texto para criar um flashcard.</p>

      <section class="vocab-block">
        <div class="vocab-head">
          <h3 class="vocab-title">Vocabulário-chave</h3>
          <button type="button" class="btn btn-sm btn-primary" data-action="save-all-vocab">Salvar todos</button>
        </div>
        <ul class="vocab-list">${vocab}</ul>
      </section>

      <section class="question-block">
        <div class="question-head">
          <p class="question-text">${escapeHtml(reading.comprehension_question)}</p>
          <button type="button" class="btn btn-sm btn-ghost" data-action="play-reading-question">Ouvir pergunta</button>
        </div>
        <form id="readingAnswerForm" class="inline-form">
          <input id="readingAnswerInput" class="text-input" type="text" autocomplete="off"
                 placeholder="Responda à pergunta sobre o texto..." />
          <button type="submit" id="btnAnsRead" class="btn btn-accent">Responder</button>
        </form>
        <div id="readingFeedback"></div>
      </section>
    </article>`;
    result.hidden = false;
}
/* ----- Traduzir seleção em conversa, leitura e aulas ----- */
export const translationCache = new Map();
export function selectionScopeFor(node) {
    const element = node && node.nodeType === Node.TEXT_NODE ? node.parentElement : node;
    if (!element || !element.closest)
        return null;
    if (element.closest('input, textarea, select, button, a, #selectionPopover'))
        return null;
    return element.closest('.reading-passage, .bubble, .correction, .lesson-board');
}
export function selectionContextFor(scope, term = '') {
    if (!scope)
        return '';
    const text = (scope.innerText || scope.textContent || '').replace(/\s+/g, ' ').trim();
    if (term) {
        const index = text.toLowerCase().indexOf(term.toLowerCase());
        if (index >= 0) {
            const start = Math.max(0, index - 250);
            const end = Math.min(text.length, index + term.length + 250);
            return text.slice(start, end);
        }
    }
    return text.slice(0, 700);
}
export function selectionMetaFor(scope, term = '') {
    if (scope && scope.classList.contains('reading-passage') && state.currentReading) {
        return {
            level: state.currentReading.level || state.level,
            title: state.currentReading.reading?.title || 'Leitura',
            context: state.currentReading.reading?.text || selectionContextFor(scope),
        };
    }
    const lesson = scope && scope.closest ? scope.closest('.lesson-board') : null;
    if (lesson && state.activeLesson?.module) {
        return {
            level: state.activeLesson.module.level || state.level,
            title: state.activeLesson.module.title || 'Aula',
            context: selectionContextFor(scope, term),
        };
    }
    return { level: state.level, title: 'Conversa', context: selectionContextFor(scope, term) };
}
export function handlePassageSelection() {
    const selection = window.getSelection();
    if (!selection || selection.rangeCount === 0 || selection.isCollapsed)
        return;
    const range = selection.getRangeAt(0);
    const container = range.commonAncestorContainer;
    const scope = selectionScopeFor(container);
    if (!scope)
        return;
    const term = selection.toString().replace(/\s+/g, ' ').trim();
    if (!term || term.length > 160)
        return;
    openSelectionPopover(term, range.getBoundingClientRect(), scope);
}
export function openSelectionPopover(term, rect, scope) {
    const popover = $('selectionPopover');
    const termEl = $('selectionTerm');
    const input = $('selectionTranslation');
    if (!popover)
        return;
    if (state.pendingSelection && state.pendingSelection.term === term && !popover.hidden) {
        positionSelectionPopover(popover, rect);
        return;
    }
    const meta = selectionMetaFor(scope, term);
    const sourceEl = $('selectionSource');
    const vocabulary = state.currentReading?.reading?.key_vocabulary || [];
    const match = scope?.classList?.contains('reading-passage')
        ? vocabulary.find((item) => item.term.trim().toLowerCase() === term.toLowerCase())
        : null;
    const cacheKey = `${state.lang}|${meta.level}|${term.toLowerCase()}`;
    const cached = match ? match.translation : translationCache.get(cacheKey) || '';
    state.pendingSelection = {
        term,
        translation: cached,
        lang: state.lang,
        level: meta.level,
        context: meta.context,
        contextTitle: meta.title,
        cacheKey,
    };
    termEl.textContent = term;
    input.value = cached;
    input.placeholder = cached ? 'Tradução em português...' : 'Traduzindo…';
    input.classList.toggle('is-loading', !cached);
    if (sourceEl)
        sourceEl.textContent = cached ? (match ? 'Vocabulário do texto' : 'Cache local') : 'Buscando no dicionário…';
    popover.hidden = false;
    positionSelectionPopover(popover, rect);
    input.focus();
    if (!cached)
        translateSelection(term, cacheKey);
}
export function positionSelectionPopover(popover, rect) {
    const margin = 8;
    const width = popover.offsetWidth;
    const height = popover.offsetHeight;
    let left = rect.left + rect.width / 2 - width / 2;
    left = Math.max(margin, Math.min(left, window.innerWidth - width - margin));
    let top = rect.bottom + margin;
    if (top + height > window.innerHeight - margin) {
        top = Math.max(margin, rect.top - height - margin);
    }
    popover.style.left = `${left}px`;
    popover.style.top = `${top}px`;
}
export async function translateSelection(term, cacheKey) {
    const input = $('selectionTranslation');
    const pending = state.pendingSelection;
    if (!pending)
        return;
    try {
        const data = await api('/api/translate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                lang: pending.lang,
                term,
                context: pending.context,
            }),
        });
        translationCache.set(cacheKey, data.translation);
        if (state.pendingSelection && state.pendingSelection.term === term) {
            state.pendingSelection.translation = data.translation;
            state.pendingSelection.source = data.source || '';
            state.pendingSelection.alternatives = data.alternatives || [];
            input.value = data.translation;
            input.placeholder = 'Tradução em português...';
            const sourceEl = $('selectionSource');
            if (sourceEl) {
                const labels = {
                    dictionary: 'Dicionário local',
                    personal: 'Seus flashcards',
                    cache: 'Cache local',
                    argos: 'Offline (Argos)',
                    llm: 'IA local',
                };
                const alternatives = (data.alternatives || []).filter((item) => item !== data.translation);
                sourceEl.textContent =
                    (labels[data.source] || 'Tradução') +
                        (alternatives.length ? ` · alternativas: ${alternatives.join(' · ')}` : '');
            }
        }
    }
    catch (error) {
        if (state.pendingSelection && state.pendingSelection.term === term) {
            input.placeholder = 'IA indisponível — escreva a tradução';
            const sourceEl = $('selectionSource');
            if (sourceEl)
                sourceEl.textContent = 'Não encontrada — edite manualmente';
            toast('Não foi possível traduzir automaticamente. Edite a tradução manualmente.', 'info');
        }
    }
    finally {
        input.classList.remove('is-loading');
    }
}
export function speakSelection() {
    if (state.pendingSelection)
        readAloud(state.pendingSelection.term);
}
export async function saveSelection() {
    const pending = state.pendingSelection;
    const input = $('selectionTranslation');
    if (!pending)
        return;
    const translation = input.value.trim();
    if (!translation) {
        toast('Informe a tradução do card.', 'info');
        input.focus();
        return;
    }
    const button = document.querySelector('[data-action="save-selection"]');
    if (button)
        button.disabled = true;
    try {
        const data = await api('/api/flashcards', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                lang: pending.lang,
                level: pending.level,
                term: pending.term,
                translation,
                context_title: pending.contextTitle,
            }),
        });
        const existed = data.created === false;
        toast(existed ? 'Esse card já existia.' : 'Flashcard criado.', existed ? 'info' : 'success');
        closeSelectionPopover();
        if (!$('view-flashcards').hidden)
            loadFlashcards();
    }
    catch (error) {
        toast(`Não foi possível salvar o card: ${error.message}`, 'error');
    }
    finally {
        if (button)
            button.disabled = false;
    }
}
export function closeSelectionPopover() {
    const popover = $('selectionPopover');
    if (popover)
        popover.hidden = true;
    state.pendingSelection = null;
    const selection = window.getSelection();
    if (selection)
        selection.removeAllRanges();
}
export async function saveSingleVocab(index, button) {
    if (!state.currentReading)
        return;
    const item = state.currentReading.reading.key_vocabulary[index];
    if (!item)
        return;
    button.disabled = true;
    try {
        await api('/api/flashcards', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                lang: state.lang,
                level: state.currentReading.level,
                term: item.term,
                translation: item.translation,
                context_title: state.currentReading.reading.title,
            }),
        });
        button.textContent = 'Salvo';
        button.classList.remove('btn-primary');
        button.classList.add('is-saved');
    }
    catch (error) {
        button.disabled = false;
        toast(`Não foi possível salvar o card: ${error.message}`, 'error');
    }
}
export async function saveAllVocab(button) {
    if (!state.currentReading)
        return;
    const vocabulary = state.currentReading.reading.key_vocabulary || [];
    button.disabled = true;
    button.textContent = 'Salvando…';
    try {
        for (let index = 0; index < vocabulary.length; index += 1) {
            const item = vocabulary[index];
            await api('/api/flashcards', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    lang: state.lang,
                    level: state.currentReading.level,
                    term: item.term,
                    translation: item.translation,
                    context_title: state.currentReading.reading.title,
                }),
            });
            const cardButton = document.querySelector(`[data-action="save-vocab"][data-index="${index}"]`);
            if (cardButton) {
                cardButton.textContent = 'Salvo';
                cardButton.disabled = true;
                cardButton.classList.remove('btn-primary');
                cardButton.classList.add('is-saved');
            }
        }
        button.textContent = 'Todos salvos';
        toast('Vocabulário salvo nos flashcards.', 'success');
    }
    catch (error) {
        button.disabled = false;
        button.textContent = 'Salvar todos';
        toast(`Falha ao salvar vocabulário: ${error.message}`, 'error');
    }
}
export async function submitReadingAnswer(button) {
    if (!state.currentReading)
        return;
    const input = $('readingAnswerInput');
    const answer = input.value.trim();
    if (!answer) {
        toast('Escreva uma resposta primeiro.', 'info');
        return;
    }
    button.disabled = true;
    button.textContent = 'Avaliando…';
    try {
        const data = await api('/api/read/answer', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                lang: state.lang,
                passage_text: state.currentReading.reading.text,
                question: state.currentReading.reading.comprehension_question,
                answer,
            }),
        });
        state.lastFeedbackAudio = data.audio_base64;
        renderReadingFeedback(data);
        playBase64Wav(data.audio_base64, 'Feedback do tutor');
    }
    catch (error) {
        toast(`Falha ao avaliar: ${error.message}`, 'error');
    }
    finally {
        button.disabled = false;
        button.textContent = 'Responder';
    }
}
export function renderReadingFeedback(data) {
    const feedback = document.getElementById('readingFeedback');
    if (!feedback)
        return;
    const correction = data.tutor.has_error && data.tutor.corrected_sentence
        ? `<div class="correction">
           <div class="correction-head">Ajuste · ${escapeHtml(data.tutor.grammar_topic || 'gramática')}</div>
           <p class="correction-right">✓ ${escapeHtml(data.tutor.corrected_sentence)}</p>
           ${data.tutor.explanation_pt ? `<p class="correction-note">${escapeHtml(data.tutor.explanation_pt)}</p>` : ''}
         </div>`
        : '';
    feedback.innerHTML = `
    <div class="feedback-card">
      <div class="review-head">
        <span class="mono-tag">TUTOR</span>
        <button type="button" class="audio-link" data-action="play-feedback">Ouvir feedback</button>
      </div>
      <p>${escapeHtml(data.tutor.spoken_reply)}</p>
      ${correction}
    </div>`;
}
/* --------------------------------------------------------------------------
   Flashcards
   -------------------------------------------------------------------------- */
