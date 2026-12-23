// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { readAloud } from '../core/audio.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
import { normalizeAnswer } from '../core/utils.js';
import { translationCache } from './reading.js';
export function flashcardTemplate(card) {
    const term = escapeHtml(card.term);
    const context = card.context_title
        ? `<span class="flashcard-context">${escapeHtml(card.context_title)}</span>`
        : '';
    return `
    <article class="flashcard" data-id="${card.id}">
      <div class="flashcard-top">
        <span class="mono-tag">${escapeHtml(card.level)}</span>
        <span class="flashcard-mastery">Domínio ${card.mastered_count}x</span>
      </div>

      <button type="button" class="flashcard-flip" data-action="flip-card" aria-expanded="false"
              aria-label="Virar flashcard ${term}">
        <span class="flashcard-inner">
          <span class="flashcard-face flashcard-front">
            <span class="flashcard-term">${term}</span>
            <span class="flashcard-hint">clique para virar</span>
          </span>
          <span class="flashcard-face flashcard-back">
            <span class="flashcard-translation">${escapeHtml(card.translation)}</span>
            ${context}
          </span>
        </span>
      </button>

      <div class="flashcard-actions">
        <div class="flashcard-tools">
          <button type="button" class="btn btn-sm btn-ghost" data-action="speak" data-text="${term}">Ouvir</button>
          <button type="button" class="btn btn-sm btn-ghost" data-action="edit-card" data-id="${card.id}">Editar</button>
          <button type="button" class="icon-btn danger" data-action="delete-card" data-id="${card.id}" aria-label="Excluir flashcard">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14M10 11v5M14 11v5"/>
            </svg>
          </button>
        </div>
        <div class="grade-group">
          <button type="button" class="grade-btn grade-again" data-action="grade-card" data-id="${card.id}" data-grade="again">Errei</button>
          <button type="button" class="grade-btn grade-hard" data-action="grade-card" data-id="${card.id}" data-grade="hard">Difícil</button>
          <button type="button" class="grade-btn grade-good" data-action="grade-card" data-id="${card.id}" data-grade="good">Dominei</button>
        </div>
      </div>
    </article>`;
}
export function cardIsDue(card) {
    if (!card.next_review_at)
        return true;
    const due = new Date(card.next_review_at);
    return Number.isNaN(due.getTime()) || due.getTime() <= Date.now();
}
export function cardIsConsolidated(card) {
    return (card.mastered_count || 0) >= 3 || (card.interval_days || 0) >= 30;
}
let flashcardsSeq = 0;
export async function loadFlashcards() {
    const grid = $('flashcardsGrid');
    const counter = $('cardsCount');
    const dueCounter = $('dueCount');
    const seq = ++flashcardsSeq;
    const lang = state.lang;
    state.flashcards = [];
    grid.innerHTML = '<div class="skeleton-card"></div><div class="skeleton-card"></div>';
    try {
        const data = await api(`/api/flashcards/${lang}`);
        if (seq !== flashcardsSeq || lang !== state.lang)
            return false;
        state.flashcards = data.cards;
        const total = data.cards.length;
        const due = data.cards.filter(cardIsDue).length;
        counter.textContent = `${total} card${total === 1 ? '' : 's'}`;
        if (dueCounter) {
            dueCounter.textContent = `${due} para revisar`;
            dueCounter.classList.toggle('is-hot', due > 0);
        }
        if (!total) {
            grid.innerHTML = `<div class="empty-state empty-wide">
        <strong>Nenhum flashcard ainda</strong>
        <span>Gere um texto na aba Leitura, selecione uma palavra e salve o card.</span>
      </div>`;
            return true;
        }
        grid.innerHTML = data.cards.map(flashcardTemplate).join('');
        return true;
    }
    catch (error) {
        if (seq !== flashcardsSeq || lang !== state.lang)
            return false;
        grid.innerHTML =
            '<div class="empty-state empty-wide"><strong>Não foi possível carregar os flashcards</strong></div>';
        toast(error.message, 'error');
        return false;
    }
}
export async function gradeCard(id, grade, button) {
    button.disabled = true;
    try {
        await api(`/api/flashcards/${id}/grade`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ grade }),
        });
        const messages = {
            again: 'Card marcado para revisar de novo.',
            hard: 'Card marcado como difícil.',
            good: 'Boa! Domínio registrado.',
        };
        toast(messages[grade] || 'Card atualizado.', grade === 'good' ? 'success' : 'info');
        await loadFlashcards();
    }
    catch (error) {
        button.disabled = false;
        toast(`Falha ao atualizar o card: ${error.message}`, 'error');
    }
}
export async function deleteCard(id, button) {
    if (!window.confirm('Excluir este flashcard?'))
        return;
    button.disabled = true;
    try {
        await api(`/api/flashcards/${id}`, { method: 'DELETE' });
        toast('Flashcard excluído.', 'info');
        await loadFlashcards();
    }
    catch (error) {
        button.disabled = false;
        toast(`Falha ao excluir: ${error.message}`, 'error');
    }
}
/* ----- Editar / criar flashcard ----- */
export function openFlashcardEditor(card) {
    const overlay = $('flashcardEditor');
    if (!overlay)
        return;
    state.editingCardId = card ? card.id : null;
    $('flashcardEditorTitle').textContent = card ? 'Editar flashcard' : 'Novo flashcard';
    $('flashcardTerm').value = card?.term || '';
    $('flashcardTranslation').value = card?.translation || '';
    $('flashcardContext').value = card?.context_title || '';
    $('flashcardLevel').value = card?.level || state.level || 'B1';
    overlay.hidden = false;
    $('flashcardTerm').focus();
}
export function closeFlashcardEditor() {
    const overlay = $('flashcardEditor');
    if (overlay)
        overlay.hidden = true;
    state.editingCardId = null;
}
export async function saveFlashcardEditor(button) {
    const term = $('flashcardTerm').value.trim();
    const translation = $('flashcardTranslation').value.trim();
    if (!term || !translation) {
        toast('Informe termo e tradução.', 'info');
        return;
    }
    const payload = {
        lang: state.lang,
        level: $('flashcardLevel').value,
        term,
        translation,
        context_title: $('flashcardContext').value.trim(),
    };
    if (button)
        button.disabled = true;
    try {
        if (state.editingCardId) {
            await api(`/api/flashcards/${state.editingCardId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });
            toast('Flashcard atualizado.', 'success');
        }
        else {
            const data = await api('/api/flashcards', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });
            toast(data.created === false ? 'Esse card já existia.' : 'Flashcard criado.', 'success');
        }
        const termKey = term.toLowerCase();
        for (const key of [...translationCache.keys()]) {
            if (key.startsWith(`${state.lang}|`) && key.toLowerCase().includes(termKey)) {
                translationCache.delete(key);
            }
        }
        closeFlashcardEditor();
        await loadFlashcards();
    }
    catch (error) {
        toast(`Não foi possível salvar o card: ${error.message}`, 'error');
    }
    finally {
        if (button)
            button.disabled = false;
    }
}
/* ----- Sessão de treino ----- */
const STUDY_MODE_META = {
    term: { tag: 'TERMO', label: 'Termo → tradução' },
    translation: { tag: 'TRADUÇÃO', label: 'Tradução → termo' },
    audio: { tag: 'ÁUDIO', label: 'Ouvir → termo' },
};
let studySeq = 0;
let studyGrading = false;
export function cancelStudy() {
    studySeq += 1;
    studyGrading = false;
    state.study.active = false;
    const stage = $('studyStage');
    if (stage) {
        stage.hidden = true;
        stage.innerHTML = '';
    }
    const grid = document.getElementById('flashcardsGrid');
    if (grid)
        grid.hidden = false;
}
export function startStudy() {
    studySeq += 1;
    studyGrading = false;
    const cards = state.flashcards || [];
    if (!cards.length) {
        toast('Crie alguns flashcards primeiro.', 'info');
        return;
    }
    const mode = $('studyMode').value || 'term';
    const ordered = [...cards]
        .filter((card) => !cardIsConsolidated(card))
        .map((card) => ({
        card,
        due: cardIsDue(card) ? 0 : 1,
        mastery: card.mastered_count || 0,
        lapses: card.lapses || 0,
    }))
        .sort((a, b) => a.due - b.due || a.mastery - b.mastery || b.lapses - a.lapses)
        .slice(0, 20)
        .map((item) => item.card);
    if (!ordered.length) {
        toast('Não há cards para revisar hoje. Tudo em dia!', 'success');
        return;
    }
    state.study = {
        active: true,
        queue: ordered,
        index: 0,
        mode,
        revealed: false,
        answered: null,
        userAnswer: '',
        results: { again: 0, hard: 0, good: 0 },
    };
    $('flashcardsGrid').hidden = true;
    $('studyStage').hidden = false;
    renderStudyCard();
}
export function exitStudy() {
    cancelStudy();
    loadFlashcards();
}
export function renderStudyCard() {
    const stage = $('studyStage');
    const study = state.study;
    if (!stage || !study.active)
        return;
    if (study.index >= study.queue.length) {
        renderStudySummary();
        return;
    }
    const card = study.queue[study.index];
    const total = study.queue.length;
    const progress = Math.round((study.index / total) * 100);
    const meta = STUDY_MODE_META[study.mode] || STUDY_MODE_META.term;
    let prompt = '';
    let inputBlock = '';
    if (study.mode === 'term') {
        prompt = `<span class="study-term">${escapeHtml(card.term)}</span>`;
    }
    else if (study.mode === 'translation') {
        prompt = `<span class="study-term">${escapeHtml(card.translation)}</span>`;
        inputBlock = study.revealed
            ? ''
            : `<input id="studyAnswer" class="text-input study-input" type="text" autocomplete="off"
                placeholder="Escreva o termo no idioma alvo..." />`;
    }
    else {
        prompt = `<span class="study-audio-prompt">Ouça e escreva o termo</span>
              <button type="button" class="btn btn-sm btn-ghost" data-action="speak-study">Ouvir termo</button>`;
        inputBlock = study.revealed
            ? ''
            : `<input id="studyAnswer" class="text-input study-input" type="text" autocomplete="off"
                placeholder="Escreva o que você ouviu..." />`;
    }
    let reveal = '';
    if (study.revealed) {
        let verdict = '';
        if (study.answered !== null) {
            verdict = study.answered
                ? '<p class="study-verdict is-correct">✓ Correto</p>'
                : `<p class="study-verdict is-wrong">✗ Resposta: <strong>${escapeHtml(card.term)}</strong></p>`;
        }
        reveal = `
      <div class="study-reveal">
        ${verdict}
        <span class="study-reveal-term">${escapeHtml(card.term)}</span>
        <span class="study-reveal-translation">${escapeHtml(card.translation)}</span>
        ${card.context_title ? `<span class="study-context">${escapeHtml(card.context_title)}</span>` : ''}
      </div>`;
    }
    const actions = study.revealed
        ? `<div class="grade-group study-grades">
         <button type="button" class="grade-btn grade-again" data-action="grade-study" data-grade="again">Errei</button>
         <button type="button" class="grade-btn grade-hard" data-action="grade-study" data-grade="hard">Difícil</button>
         <button type="button" class="grade-btn grade-good" data-action="grade-study" data-grade="good">Dominei</button>
       </div>`
        : study.mode === 'term'
            ? `<button type="button" class="btn btn-primary" data-action="reveal-study">Revelar</button>`
            : `<button type="button" class="btn btn-primary" data-action="check-study">Conferir</button>`;
    stage.innerHTML = `
    <div class="study-top">
      <span class="mono-tag">${meta.tag}</span>
      <span class="study-progress-text">Card ${study.index + 1} de ${total}</span>
      <button type="button" class="btn btn-sm btn-ghost" data-action="exit-study">Encerrar</button>
    </div>
    <div class="study-progress"><span style="width:${progress}%"></span></div>
    <article class="study-card">
      <span class="mono-tag study-level">${escapeHtml(card.level)}</span>
      <div class="study-prompt">${prompt}</div>
      ${inputBlock}
      ${reveal}
      <div class="study-actions">${actions}</div>
    </article>`;
    if (study.mode !== 'term' && !study.revealed) {
        const input = $('studyAnswer');
        input.focus();
        input.addEventListener('keydown', (event) => {
            if (event.key === 'Enter') {
                event.preventDefault();
                checkStudy();
            }
        });
    }
    if (study.mode === 'audio' && !study.revealed) {
        readAloud(card.term);
    }
}
export function revealStudy() {
    state.study.revealed = true;
    state.study.answered = null;
    renderStudyCard();
}
export function checkStudy() {
    const study = state.study;
    const card = study.queue[study.index];
    const input = $('studyAnswer');
    const answer = input ? input.value.trim() : '';
    if (!answer) {
        toast('Escreva sua resposta.', 'info');
        if (input)
            input.focus();
        return;
    }
    study.userAnswer = answer;
    study.answered = normalizeAnswer(answer) === normalizeAnswer(card.term);
    study.revealed = true;
    renderStudyCard();
}
export async function gradeStudyCard(grade, button) {
    const study = state.study;
    const card = study.queue[study.index];
    if (!card || studyGrading)
        return;
    const session = studySeq;
    const studyRef = study;
    studyGrading = true;
    const gradeButtons = document.querySelectorAll('.study-grades button');
    gradeButtons.forEach((item) => {
        item.disabled = true;
    });
    if (button)
        button.disabled = true;
    try {
        await api(`/api/flashcards/${card.id}/grade`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ grade }),
        });
        if (session !== studySeq || state.study !== studyRef)
            return;
        if (grade === 'again')
            card.mastered_count = 0;
        else if (grade === 'hard')
            card.mastered_count = Math.max(0, (card.mastered_count || 0) - 1);
        else
            card.mastered_count = (card.mastered_count || 0) + 1;
        study.results[grade] = (study.results[grade] || 0) + 1;
        study.index += 1;
        study.revealed = false;
        study.answered = null;
        study.userAnswer = '';
        studyGrading = false;
        renderStudyCard();
    }
    catch (error) {
        if (session !== studySeq || state.study !== studyRef)
            return;
        studyGrading = false;
        document.querySelectorAll('.study-grades button').forEach((item) => {
            item.disabled = false;
        });
        if (button)
            button.disabled = false;
        toast(`Falha ao atualizar o card: ${error.message}`, 'error');
    }
}
export function renderStudySummary() {
    const stage = $('studyStage');
    const study = state.study;
    const { again, hard, good } = study.results;
    stage.innerHTML = `
    <article class="study-card study-summary">
      <span class="mono-tag">Sessão concluída</span>
      <h3 class="study-summary-title">Bom trabalho!</h3>
      <div class="study-summary-grid">
        <div class="study-stat"><strong>${good}</strong><span>Dominei</span></div>
        <div class="study-stat"><strong>${hard}</strong><span>Difícil</span></div>
        <div class="study-stat"><strong>${again}</strong><span>Errei</span></div>
      </div>
      <div class="study-actions">
        <button type="button" class="btn btn-ghost" data-action="exit-study">Voltar aos cards</button>
        <button type="button" class="btn btn-primary" data-action="restart-study">Treinar de novo</button>
      </div>
    </article>`;
}
export async function restartStudy() {
    const lang = state.lang;
    const loaded = await loadFlashcards();
    if (!loaded || lang !== state.lang)
        return;
    startStudy();
}
/* --------------------------------------------------------------------------
   Revisão
   -------------------------------------------------------------------------- */
