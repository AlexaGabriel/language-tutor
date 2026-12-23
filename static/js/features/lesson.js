// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { playBase64Wav } from '../core/audio.js';
import { LEVEL_ORDER, MODULE_TYPE_META, STATUS_META } from '../core/constants.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
export function updateLessonXp(xp) {
    const node = $('lessonXp');
    if (node)
        node.textContent = `${Number(xp) || 0} XP`;
}
export function moduleCardTemplate(module, currentId) {
    const type = MODULE_TYPE_META[module.module_type] || { tag: 'LESSON', label: 'Aula' };
    const status = STATUS_META[module.status] || STATUS_META.locked;
    const isCurrent = currentId === module.id;
    const disabled = module.status === 'locked' ? 'disabled' : '';
    const score = module.score ? `${module.score}%` : '—';
    const steps = (module.activity_results || []).filter((item) => ['correct', 'revealed'].includes(item?.status)).length;
    return `
    <article class="module-card module-${module.status} module-type-${module.module_type}${isCurrent ? ' is-current' : ''}">
      <div class="module-card-head">
        <span class="mono-tag">${escapeHtml(type.tag)}</span>
        <span class="module-status">${escapeHtml(status.label)}</span>
      </div>
      <h3 class="module-title">${escapeHtml(module.title)}</h3>
      <p class="module-objective">${escapeHtml(module.objective)}</p>
      <div class="module-foot">
        <span class="module-score">${escapeHtml(score)}</span>
        <span class="module-steps">${steps ? `${steps} feitas` : '—'}</span>
        <button
          type="button"
          class="btn btn-sm ${module.status === 'available' || module.status === 'in_progress'
        ? 'btn-primary'
        : 'btn-ghost'}"
          data-action="open-module"
          data-id="${module.id}"
          ${disabled}
        >${escapeHtml(status.action)}</button>
      </div>
    </article>`;
}
export function renderCurriculum(data) {
    state.curriculum = data;
    $('lessonLevelTag').textContent = `Nível ${data.level}`;
    updateLessonXp(data.xp);
    const path = $('curriculumPath');
    const modules = data.modules || [];
    if (!modules.length) {
        path.innerHTML = `<div class="empty-state empty-wide">
      <strong>Trilha ainda não carregada</strong>
      <span>Verifique se o servidor reiniciou com o novo currículo.</span>
    </div>`;
        return;
    }
    const completed = modules.filter((module) => module.status === 'completed').length;
    const groups = LEVEL_ORDER.map((level) => {
        const items = modules.filter((module) => module.level === level);
        if (!items.length)
            return '';
        const done = items.filter((module) => module.status === 'completed').length;
        const units = [];
        items.forEach((module) => {
            const unitName = module.unit || `${level} · Unidade 1`;
            let unit = units.find((entry) => entry.name === unitName);
            if (!unit) {
                unit = { name: unitName, modules: [] };
                units.push(unit);
            }
            unit.modules.push(module);
        });
        const unitMarkup = units
            .map((unit) => {
            const unitDone = unit.modules.filter((module) => module.status === 'completed').length;
            return `
          <div class="curriculum-unit">
            <div class="curriculum-unit-head">
              <h4>${escapeHtml(unit.name)}</h4>
              <span class="mono">${unitDone}/${unit.modules.length}</span>
            </div>
            <div class="module-grid">
              ${unit.modules.map((module) => moduleCardTemplate(module, data.current_module?.id)).join('')}
            </div>
          </div>`;
        })
            .join('');
        return `
      <section class="curriculum-level">
        <div class="curriculum-level-head">
          <h3>${level}</h3>
          <span class="mono">${done}/${items.length}</span>
        </div>
        ${unitMarkup}
      </section>`;
    }).join('');
    path.innerHTML = `
    <div class="curriculum-summary">
      <div class="curriculum-summary-text">
        <span class="mono-tag">TRILHA</span>
        <strong>${completed}/${modules.length} módulos concluídos</strong>
      </div>
      <div class="curriculum-bar">
        <span style="width:${Math.round((completed / modules.length) * 100)}%"></span>
      </div>
    </div>
    ${groups}`;
}
let curriculumSeq = 0;
let lessonContextSeq = 0;
let lessonAudioSeq = 0;
export function invalidateLessonRequests() {
    lessonContextSeq += 1;
    lessonAudioSeq += 1;
    state.lessonLoading = false;
}
export async function loadCurriculum(silent = false) {
    const path = $('curriculumPath');
    if (!path)
        return;
    const seq = ++curriculumSeq;
    const lang = state.lang;
    if (!silent) {
        path.innerHTML =
            '<div class="skeleton-card"></div><div class="skeleton-card"></div>';
    }
    try {
        const data = await api(`/api/curriculum/${lang}`);
        if (seq !== curriculumSeq || lang !== state.lang)
            return;
        renderCurriculum(data);
    }
    catch (error) {
        if (seq !== curriculumSeq || lang !== state.lang)
            return;
        if (!silent) {
            path.innerHTML = `<div class="empty-state empty-wide">
        <strong>Não foi possível carregar a trilha</strong>
        <span>Verifique se o Ollama e o servidor estão rodando.</span>
        <span class="mono">${escapeHtml(error.message)}</span>
      </div>`;
        }
        toast(`Falha ao carregar a trilha: ${error.message}`, 'error');
    }
}
const LESSON_KIND_LABELS = {
    multiple_choice: 'Múltipla escolha',
    fill_blank: 'Completar',
    reorder: 'Reordenar',
    listen: 'Escutar',
    translate: 'Tradução',
};
const LESSON_PHASE_LABELS = {
    practice: 'Prática',
    application: 'Aplicação',
    review: 'Revisão',
};
export function lessonResultMap(progress) {
    const map = {};
    (progress?.activity_results || []).forEach((item) => {
        if (item && item.index != null)
            map[Number(item.index)] = item;
    });
    return map;
}
export function resetLessonSessionState() {
    state.lessonFeedback = {};
    state.lessonMistakes = [];
    state.lessonHints = new Set();
    state.lessonReorder = [];
    state.lessonReorderIndex = -1;
    state.lessonViewIndex = null;
}
export function lessonStepDotsMarkup(board, module, progress) {
    const activities = board?.activities || [];
    const total = Number(progress?.total ?? activities.length);
    const serverIndex = Number(progress?.activity_index ?? 0);
    const completed = module?.status === 'completed' || serverIndex >= total;
    const results = lessonResultMap(progress);
    const viewing = state.lessonViewIndex;
    const viewedIndex = viewing != null && viewing >= 0 && viewing < total
        ? viewing
        : completed
            ? -1
            : Math.min(serverIndex, Math.max(total - 1, 0));
    return activities
        .map((activity, dotIndex) => {
        const result = results[dotIndex];
        const statusClass = result?.status === 'correct'
            ? 'is-done'
            : result?.status === 'revealed'
                ? 'is-revealed'
                : result?.status === 'wrong'
                    ? 'is-wrong'
                    : '';
        const reachable = completed || Boolean(result) || dotIndex === serverIndex;
        const currentClass = dotIndex === viewedIndex && !completed ? 'is-current' : '';
        const viewingClass = dotIndex === viewedIndex && (completed || dotIndex !== serverIndex) ? 'is-viewing' : '';
        const label = LESSON_KIND_LABELS[activity.kind] || activity.kind || '';
        const title = reachable ? label : 'Atividade ainda não liberada';
        return `<button type="button" class="lesson-step ${statusClass} ${currentClass} ${viewingClass}" data-action="lesson-open-step" data-index="${dotIndex}" ${reachable ? '' : 'disabled aria-disabled="true"'} title="${escapeHtml(title)}" aria-label="Atividade ${dotIndex + 1}${reachable ? '' : ' (bloqueada)'}">${dotIndex + 1}</button>`;
    })
        .join('');
}
function updateLessonDots() {
    const track = document.querySelector('.lesson-step-track');
    if (!track)
        return;
    track.innerHTML = lessonStepDotsMarkup(state.lessonBoard, state.activeLesson?.module, state.lessonProgress);
}
export function openLessonStep(index) {
    const board = state.lessonBoard;
    const module = state.activeLesson?.module;
    const progress = state.lessonProgress;
    const activities = board?.activities || [];
    const total = Number(progress?.total ?? activities.length);
    if (!total || index < 0 || index >= total)
        return;
    const serverIndex = Number(progress?.activity_index ?? 0);
    const completed = module?.status === 'completed' || serverIndex >= total;
    const results = lessonResultMap(progress);
    const reachable = completed || Boolean(results[index]) || index === serverIndex;
    if (!reachable) {
        toast('Conclua as atividades anteriores para acessar esta.', 'info');
        return;
    }
    state.lessonViewIndex = completed ? index : index === serverIndex ? null : index;
    updateLessonDots();
    renderLessonActivity();
}
export function exitLessonReview() {
    state.lessonViewIndex = null;
    updateLessonDots();
    renderLessonActivity();
}
export function renderLessonBoard(board, module, progress) {
    const container = $('lessonBoard');
    if (!board) {
        if (module.status === 'completed') {
            container.innerHTML = `<div class="empty-state">
        <strong>Aula concluída</strong>
        <span>O conteúdo desta aula foi concluído antes da revisão atual e não possui board salvo.</span>
        <div class="lesson-review-actions">
          <button type="button" class="btn btn-primary" data-action="reset-lesson" data-id="${module.id}">Refazer aula</button>
          <button type="button" class="btn btn-ghost" data-action="close-lesson">Voltar à trilha</button>
        </div>
      </div>`;
            return;
        }
        container.innerHTML = `<div class="empty-state">
      <strong>Aula sem conteúdo</strong>
      <span>Gere a aula novamente para começar a praticar.</span>
      <button type="button" class="btn btn-primary" data-action="reset-lesson" data-id="${module.id}">Gerar aula</button>
    </div>`;
        return;
    }
    const type = MODULE_TYPE_META[module.module_type] || { tag: 'LESSON', label: 'Aula' };
    const status = STATUS_META[module.status] || STATUS_META.available;
    const score = progress?.score ?? module.score ?? 0;
    const activities = board.activities || [];
    const total = progress?.total ?? activities.length;
    const index = Number(progress?.activity_index ?? 0);
    const completed = module.status === 'completed' || index >= total;
    const paragraphs = String(board.explanation_pt || '')
        .split(/\n+/)
        .filter((line) => line.trim())
        .map((line) => `<p>${escapeHtml(line.trim())}</p>`)
        .join('');
    const examples = (board.examples || [])
        .map((example, exampleIndex) => `
      <li class="lesson-example">
        <div class="lesson-example-head">
          <span class="mono-tag">${exampleIndex + 1}</span>
          <button type="button" class="audio-link" data-action="speak" data-text="${escapeHtml(example.target_sentence)}">Ouvir</button>
        </div>
        <p class="lesson-example-target">${escapeHtml(example.target_sentence)}</p>
        <p class="lesson-example-translation">${escapeHtml(example.portuguese_translation)}</p>
        <p class="lesson-example-note">${escapeHtml(example.usage_note)}</p>
      </li>`)
        .join('');
    const stepDots = lessonStepDotsMarkup(board, module, progress);
    container.className = `lesson-board module-type-${module.module_type}`;
    container.innerHTML = `
    <div class="lesson-board-top">
      <button type="button" class="btn btn-sm btn-ghost" data-action="close-lesson">← Trilha</button>
      <div class="lesson-board-meta">
        <span class="mono-tag">${escapeHtml(module.level)}</span>
        <span class="mono-tag">${escapeHtml(type.tag)}</span>
        <span class="module-status">${escapeHtml(status.label)}</span>
        ${board.source ? '<span class="mono-tag">AULA PRONTA</span>' : ''}
      </div>
    </div>

    <h2 class="lesson-title">${escapeHtml(board.title || module.title)}</h2>
    <p class="lesson-objective">${escapeHtml(module.objective)}</p>

    <div class="lesson-explanation">${paragraphs}</div>

    <section class="lesson-examples-block">
      <div class="lesson-section-head">
        <h3>Exemplos progressivos</h3>
        <span class="mono">${examples ? '3 frases' : 'sem exemplos'}</span>
      </div>
      <ul class="lesson-examples">${examples}</ul>
    </section>

    <div class="lesson-pitfall">
      <span class="mono-tag">ARMADILHA COMUM</span>
      <p>${escapeHtml(board.common_pitfall_pt)}</p>
    </div>

    <section class="lesson-videos" id="lessonVideos">
      <p class="lesson-note">Carregando vídeos recomendados…</p>
    </section>

    <div class="lesson-progress">
      <div class="lesson-step-track">${stepDots}</div>
      <span class="mono">${completed ? total : Math.min(index, total)}/${total} atividades · ${score}%</span>
    </div>

    <div class="lesson-board-actions">
      <button type="button" class="btn btn-sm btn-ghost" data-action="reset-lesson" data-id="${module.id}">Refazer aula</button>
    </div>`;
    loadLessonVideos(module);
}
export async function loadLessonVideos(module) {
    const host = document.getElementById('lessonVideos');
    if (!host || !module)
        return;
    const lang = module.language || state.lang;
    const level = module.level || state.level;
    const theme = module.theme || '';
    try {
        const data = await api(`/api/videos/${encodeURIComponent(lang)}?level=${encodeURIComponent(level)}&theme=${encodeURIComponent(theme)}&title=${encodeURIComponent(module.title || '')}`);
        if (!host.isConnected)
            return;
        const cards = (data.videos || [])
            .map((video) => `<a class="video-card" href="${escapeHtml(video.url)}" target="_blank" rel="noopener noreferrer">
          <span class="mono-tag">VÍDEO</span>
          <strong>${escapeHtml(video.title)}</strong>
          <span class="video-channel">${escapeHtml(video.channel)}</span>
          <p>${escapeHtml(video.description_pt || '')}</p>
        </a>`)
            .join('');
        host.innerHTML = `
      <div class="lesson-section-head">
        <h3>Vídeos com contexto</h3>
        <span class="mono">links externos</span>
      </div>
      <div class="video-grid">${cards || '<p class="lesson-note">Nenhum vídeo para este tema.</p>'}</div>
      ${data.search_url
            ? `<a class="audio-link" href="${escapeHtml(data.search_url)}" target="_blank" rel="noopener noreferrer">Buscar no YouTube sobre este tema</a>`
            : ''}`;
    }
    catch (error) {
        host.innerHTML = '<p class="lesson-note">Vídeos indisponíveis no momento.</p>';
    }
}
export function lessonFeedbackMarkup(feedback) {
    if (!feedback)
        return '';
    const tone = feedback.correct ? 'is-correct' : feedback.revealed ? 'is-help' : 'is-retry';
    return `<div class="lesson-feedback ${tone}">
    <strong>${feedback.correct ? 'Correto!' : feedback.revealed ? 'Resposta revelada' : 'Quase!'}</strong>
    ${feedback.feedback ? `<p>${escapeHtml(feedback.feedback)}</p>` : ''}
    ${feedback.user_answer ? `<p class="lesson-answer">Sua resposta: <strong>${escapeHtml(feedback.user_answer)}</strong></p>` : ''}
    ${!feedback.correct && feedback.answer ? `<p class="lesson-answer">Resposta: <strong>${escapeHtml(feedback.answer)}</strong></p>` : ''}
    ${feedback.explanation_pt ? `<p class="lesson-note">${escapeHtml(feedback.explanation_pt)}</p>` : ''}
  </div>`;
}
export function lessonFeedbackFromResult(result, activity) {
    if (!result)
        return null;
    const answer = result.correct_answer || activity?.answer || '';
    const explanation = result.explanation_pt || activity?.explanation_pt || '';
    if (result.status === 'correct') {
        return {
            correct: true,
            revealed: false,
            feedback: '',
            answer,
            user_answer: result.answer || '',
            explanation_pt: explanation,
        };
    }
    if (result.status === 'wrong') {
        return {
            correct: false,
            revealed: false,
            feedback: '',
            answer,
            user_answer: result.answer || '',
            explanation_pt: explanation,
        };
    }
    if (result.status === 'revealed') {
        return {
            correct: false,
            revealed: true,
            feedback: 'Resposta revelada. Revise e siga para a próxima.',
            answer,
            user_answer: '',
            explanation_pt: explanation,
        };
    }
    return null;
}
export function renderReorderPieces(activity, solved, readOnly = false, userAnswer = '') {
    const answerBox = document.getElementById('lessonReorderAnswer');
    const bank = document.getElementById('lessonReorderBank');
    if (!answerBox || !bank)
        return;
    const options = activity.options || [];
    const selected = readOnly ? [] : state.lessonReorder;
    if (readOnly) {
        answerBox.innerHTML = `<span class="lesson-reorder-empty">${escapeHtml(userAnswer || 'Sem resposta registrada.')}</span>`;
        bank.innerHTML = '';
        return;
    }
    answerBox.innerHTML = selected.length
        ? selected
            .map((optionIndex) => `<button type="button" class="lesson-chip is-selected" data-action="lesson-reorder-remove" data-index="${optionIndex}" ${solved ? 'disabled' : ''}>${escapeHtml(options[optionIndex] || '')}</button>`)
            .join('')
        : '<span class="lesson-reorder-empty">Clique nas palavras na ordem correta.</span>';
    bank.innerHTML = options
        .map((option, optionIndex) => selected.includes(optionIndex)
        ? ''
        : `<button type="button" class="lesson-chip" data-action="lesson-reorder-add" data-index="${optionIndex}" ${solved ? 'disabled' : ''}>${escapeHtml(option)}</button>`)
        .join('');
}
export function renderLessonActivity() {
    const host = $('lessonActivity');
    const review = $('lessonReview');
    const lesson = state.activeLesson;
    const board = state.lessonBoard;
    const module = lesson?.module;
    const progress = state.lessonProgress;
    const activities = board?.activities || [];
    const total = activities.length;
    const serverIndex = Number(progress?.activity_index ?? 0);
    if (!lesson || !board || !total) {
        host.hidden = true;
        host.innerHTML = '';
        return;
    }
    const results = lessonResultMap(progress);
    const completed = module?.status === 'completed' || serverIndex >= total;
    const viewCandidate = state.lessonViewIndex;
    const reviewing = viewCandidate != null &&
        viewCandidate >= 0 &&
        viewCandidate < total &&
        (completed || Boolean(results[viewCandidate]) || viewCandidate === serverIndex);
    if (!reviewing && completed) {
        host.hidden = true;
        host.innerHTML = '';
        renderLessonReview();
        return;
    }
    const index = reviewing ? Number(viewCandidate) : serverIndex;
    if (index < 0 || index >= total) {
        host.hidden = true;
        host.innerHTML = '';
        renderLessonReview();
        return;
    }
    review.hidden = true;
    review.innerHTML = '';
    host.hidden = false;
    const readOnly = completed || reviewing;
    if (!readOnly && state.lessonReorderIndex !== index) {
        state.lessonReorderIndex = index;
        state.lessonReorder = [];
    }
    const activity = activities[index] || {};
    const result = results[index];
    const solved = readOnly || Boolean(result && ['correct', 'revealed'].includes(result.status));
    const answered = Boolean(result);
    const feedback = state.lessonFeedback[index] || lessonFeedbackFromResult(result, activity);
    const hintOpen = state.lessonHints.has(index);
    const kind = LESSON_KIND_LABELS[activity.kind] || activity.kind || 'Atividade';
    const phase = LESSON_PHASE_LABELS[activity.phase] || activity.phase || '';
    let answerArea = '';
    if (activity.kind === 'multiple_choice') {
        answerArea = `<div class="lesson-options">${(activity.options || [])
            .map((option) => `<button type="button" class="lesson-option" data-action="lesson-answer-choice" data-value="${escapeHtml(option)}" ${solved ? 'disabled' : ''}>${escapeHtml(option)}</button>`)
            .join('')}</div>`;
    }
    else if (activity.kind === 'reorder') {
        answerArea = `<div id="lessonReorderAnswer" class="lesson-reorder-answer"></div>
      <div id="lessonReorderBank" class="lesson-reorder-bank"></div>
      <div class="lesson-reorder-tools">
        <button type="button" class="btn btn-sm btn-ghost" data-action="lesson-reorder-clear" ${solved ? 'disabled' : ''}>Limpar</button>
        <button type="button" class="btn btn-primary" data-action="lesson-check-reorder" ${solved || state.lessonChecking ? 'disabled' : ''}>${state.lessonChecking ? '<span class="btn-spinner" aria-hidden="true"></span> Conferindo…' : 'Conferir'}</button>
      </div>`;
    }
    else {
        const prefill = solved && feedback?.answer ? escapeHtml(feedback.answer) : '';
        answerArea = `<form id="lessonAnswerForm" class="lesson-answer-form" autocomplete="off">
      <input id="lessonAnswerInput" class="text-input" type="text" placeholder="${activity.kind === 'translate' ? 'Escreva no idioma alvo...' : 'Sua resposta...'}" value="${prefill}" ${solved ? 'disabled' : ''} />
      <button type="submit" class="btn btn-primary" ${solved || state.lessonChecking ? 'disabled' : ''}>${state.lessonChecking ? '<span class="btn-spinner" aria-hidden="true"></span> Conferindo…' : 'Conferir'}</button>
    </form>`;
    }
    const primaryAction = readOnly
        ? `<button type="button" class="btn btn-primary" data-action="lesson-exit-review">${completed ? 'Voltar ao resultado' : 'Voltar para atividade atual'}</button>`
        : answered
            ? `<button type="button" class="btn btn-primary" data-action="lesson-advance" data-index="${index}">${index + 1 >= total ? 'Ver resultado' : 'Próxima atividade'}</button>`
            : `<button type="button" class="btn btn-sm btn-ghost" data-action="lesson-reveal" data-index="${index}">Revelar resposta</button>`;
    host.innerHTML = `
    <div class="lesson-activity-top">
      <span class="mono-tag">${escapeHtml(phase)}</span>
      <span class="mono-tag">${escapeHtml(kind)}</span>
      ${readOnly && !completed ? '<span class="mono-tag">REVISANDO</span>' : ''}
      <span class="mono">Atividade ${index + 1} de ${total}</span>
      <button type="button" class="audio-link" data-action="lesson-listen" data-index="${index}">Ouvir</button>
    </div>
    <h3 class="lesson-activity-instruction">${escapeHtml(activity.instruction_pt || '')}</h3>
    <p class="lesson-activity-prompt">${escapeHtml(activity.prompt || '')}</p>
    ${state.lessonChecking && !readOnly ? `<span class="lesson-checking">Conferindo resposta…</span>` : ''}
    ${answerArea}
    ${hintOpen && activity.hint_pt ? `<p class="lesson-hint">Dica: ${escapeHtml(activity.hint_pt)}</p>` : ''}
    ${lessonFeedbackMarkup(feedback)}
    <div class="lesson-activity-actions">
      ${activity.hint_pt
        ? `<button type="button" class="btn btn-sm btn-ghost" data-action="lesson-toggle-hint" data-index="${index}">${hintOpen ? 'Ocultar dica' : 'Dica'}</button>`
        : ''}
      ${primaryAction}
    </div>`;
    if (activity.kind === 'reorder') {
        renderReorderPieces(activity, solved, readOnly, result?.answer || '');
    }
}
export function renderLessonReview() {
    const host = $('lessonReview');
    const lesson = state.activeLesson;
    const board = state.lessonBoard;
    const module = lesson?.module;
    const progress = state.lessonProgress;
    const total = progress?.total ?? board?.activities?.length ?? 0;
    const correct = progress?.correct ?? 0;
    const score = progress?.score ?? module?.score ?? 0;
    const completed = module?.status === 'completed' || Number(progress?.activity_index ?? 0) >= total;
    host.hidden = false;
    host.innerHTML = `
    <article class="lesson-review-card">
      <span class="mono-tag">${completed ? 'AULA CONCLUÍDA' : 'REVISÃO'}</span>
      <h2>${completed ? 'Bom trabalho!' : 'Vamos revisar'}</h2>
      <p class="lesson-review-score"><strong>${score}%</strong> · ${correct}/${total} atividades corretas</p>
      ${board?.consolidation_prompt
        ? `<p class="lesson-review-prompt">${escapeHtml(board.consolidation_prompt)}</p>`
        : ''}
      <section class="lesson-review-mistakes">
        <h3>Pontos para revisar</h3>
        ${state.lessonMistakes.length
        ? state.lessonMistakes
            .map((mistake) => `<article class="lesson-mistake">
                    <div class="lesson-mistake-text">
                      <strong>${escapeHtml(mistake.term)}</strong>
                      <span>${escapeHtml(mistake.translation || '')}</span>
                    </div>
                    <button type="button" class="btn btn-sm btn-ghost" data-action="lesson-save-card" data-index="${mistake.index}" ${mistake.saved ? 'disabled' : ''}>${mistake.saved ? 'Salvo' : 'Salvar card'}</button>
                  </article>`)
            .join('')
        : '<p class="lesson-note">Nenhum erro registrado nesta sessão.</p>'}
      </section>
      <div class="lesson-review-actions">
        <button type="button" class="btn btn-primary" data-action="reset-lesson" data-id="${module.id}">Refazer aula</button>
        <button type="button" class="btn btn-ghost" data-action="close-lesson">Voltar à trilha</button>
      </div>
    </article>`;
}
export function renderLessonSnapshot(snapshot) {
    if (!snapshot)
        return;
    state.activeLesson = snapshot;
    state.lessonBoard = snapshot.board;
    state.lessonProgress = snapshot.progress || null;
    renderLessonBoard(snapshot.board, snapshot.module, snapshot.progress);
    renderLessonActivity();
    if (snapshot.xp != null)
        updateLessonXp(snapshot.xp);
}
export async function startLesson(moduleId) {
    const seq = ++lessonContextSeq;
    lessonAudioSeq += 1;
    const data = await api(`/api/lessons/${moduleId}/start`, { method: 'POST' });
    if (seq !== lessonContextSeq)
        return;
    resetLessonSessionState();
    renderLessonSnapshot(data);
}
export async function openLesson(moduleId) {
    if (state.lessonLoading)
        return;
    const stage = $('lessonStage');
    const path = $('curriculumPath');
    const board = $('lessonBoard');
    const activity = $('lessonActivity');
    const review = $('lessonReview');
    const seq = ++lessonContextSeq;
    lessonAudioSeq += 1;
    const lang = state.lang;
    stage.hidden = false;
    path.hidden = true;
    board.innerHTML = '<div class="skeleton-card"></div>';
    activity.hidden = true;
    activity.innerHTML = '';
    review.hidden = true;
    review.innerHTML = '';
    state.lessonLoading = true;
    try {
        let data = await api(`/api/lessons/${moduleId}`);
        if (seq !== lessonContextSeq || lang !== state.lang)
            return;
        const needsStart = data.module.status !== 'completed' && !data.board;
        if (needsStart) {
            data = await api(`/api/lessons/${moduleId}/start`, { method: 'POST' });
            if (seq !== lessonContextSeq || lang !== state.lang)
                return;
        }
        state.lessonLoading = false;
        resetLessonSessionState();
        renderLessonSnapshot(data);
    }
    catch (error) {
        if (seq !== lessonContextSeq || lang !== state.lang)
            return;
        state.lessonLoading = false;
        board.innerHTML = `<div class="empty-state">
      <strong>Não foi possível abrir a aula</strong>
      <span>${escapeHtml(error.message)}</span>
    </div>`;
        toast(`Falha ao abrir a aula: ${error.message}`, 'error');
    }
}
export function lessonCurrentIndex() {
    return Number(state.lessonProgress?.activity_index ?? 0);
}
export function applyLessonResult(data, wasCompleted) {
    if (data.completed && !wasCompleted && data.activity_index != null) {
        state.lessonViewIndex = Number(data.activity_index);
    }
    renderLessonSnapshot(data);
    if (data.xp_total != null)
        updateLessonXp(data.xp_total);
    if (data.xp != null)
        updateLessonXp(data.xp);
    if (data.next_module) {
        toast(`Próximo módulo desbloqueado: ${data.next_module.title}`, 'success');
    }
    if (data.completed && !wasCompleted) {
        toast('Aula concluída! Bom trabalho.', 'success');
        loadCurriculum(true);
    }
}
export function recordLessonMistake(index, userAnswer, correctAnswer, explanationPt = '') {
    const lesson = state.activeLesson;
    const board = state.lessonBoard;
    const activity = (board?.activities || [])[index] || {};
    const term = String(correctAnswer || activity.prompt || userAnswer || '').trim();
    let translation = '';
    if (activity.kind === 'translate') {
        translation = String(activity.prompt || '').trim();
    }
    if (!translation) {
        const example = (board?.examples || []).find((item) => item.target_sentence === term);
        translation = String(example?.portuguese_translation || explanationPt || '').trim();
    }
    if (!term)
        return;
    const existing = state.lessonMistakes.find((item) => item.index === index);
    if (existing) {
        if (!existing.saved) {
            existing.term = term;
            existing.translation = translation;
        }
        return;
    }
    state.lessonMistakes.push({
        index,
        term,
        translation,
        contextTitle: board?.title || lesson?.module?.title || '',
        saved: false,
    });
}
export async function checkLessonAnswer(value) {
    const lesson = state.activeLesson;
    if (!lesson || state.lessonChecking)
        return;
    const index = lessonCurrentIndex();
    const answer = String(value ?? '').trim();
    if (!answer) {
        toast('Escreva ou selecione uma resposta.', 'info');
        return;
    }
    const seq = lessonContextSeq;
    const wasCompleted = lesson.module?.status === 'completed';
    state.lessonChecking = true;
    renderLessonActivity();
    try {
        const data = await api(`/api/lessons/${lesson.module.id}/check`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ activity_index: index, answer }),
        });
        if (seq !== lessonContextSeq || state.activeLesson?.module?.id !== lesson.module.id)
            return;
        state.lessonFeedback[index] = {
            correct: Boolean(data.correct),
            feedback: data.feedback || '',
            answer: data.answer || '',
            user_answer: answer,
            explanation_pt: data.explanation_pt || '',
            revealed: false,
        };
        if (data.correct) {
            state.lessonMistakes = state.lessonMistakes.filter((item) => item.index !== index);
            toast('Correto!', 'success');
        }
        else {
            recordLessonMistake(index, answer, data.answer, data.explanation_pt);
            toast('Errado! A resposta correta será mostrada.', 'error');
        }
        state.lessonChecking = false;
        applyLessonResult(data, wasCompleted);
    }
    catch (error) {
        if (seq !== lessonContextSeq || state.activeLesson?.module?.id !== lesson.module.id)
            return;
        state.lessonChecking = false;
        toast(`Não foi possível conferir: ${error.message}`, 'error');
        renderLessonActivity();
    }
    finally {
        if (seq === lessonContextSeq)
            state.lessonChecking = false;
    }
}
export async function revealLessonAnswer() {
    const lesson = state.activeLesson;
    if (!lesson)
        return;
    const index = lessonCurrentIndex();
    const seq = lessonContextSeq;
    const wasCompleted = lesson.module?.status === 'completed';
    try {
        const data = await api(`/api/lessons/${lesson.module.id}/reveal`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ activity_index: index }),
        });
        if (seq !== lessonContextSeq || state.activeLesson?.module?.id !== lesson.module.id)
            return;
        state.lessonFeedback[index] = {
            correct: false,
            revealed: true,
            feedback: 'Resposta revelada. Revise e siga para a próxima.',
            answer: data.answer || '',
            explanation_pt: data.explanation_pt || '',
        };
        applyLessonResult(data, wasCompleted);
    }
    catch (error) {
        if (seq !== lessonContextSeq || state.activeLesson?.module?.id !== lesson.module.id)
            return;
        toast(`Não foi possível revelar: ${error.message}`, 'error');
    }
}
export async function advanceLesson() {
    const lesson = state.activeLesson;
    if (!lesson)
        return;
    const index = lessonCurrentIndex();
    const seq = lessonContextSeq;
    const wasCompleted = lesson.module?.status === 'completed';
    try {
        const data = await api(`/api/lessons/${lesson.module.id}/advance`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ activity_index: index }),
        });
        if (seq !== lessonContextSeq || state.activeLesson?.module?.id !== lesson.module.id)
            return;
        state.lessonReorder = [];
        state.lessonReorderIndex = -1;
        state.lessonViewIndex = null;
        applyLessonResult(data, wasCompleted);
    }
    catch (error) {
        if (seq !== lessonContextSeq || state.activeLesson?.module?.id !== lesson.module.id)
            return;
        toast(`Não foi possível avançar: ${error.message}`, 'error');
    }
}
export function checkLessonReorder() {
    const lesson = state.activeLesson;
    const board = state.lessonBoard;
    const index = lessonCurrentIndex();
    const activity = (board?.activities || [])[index];
    if (!activity || activity.kind !== 'reorder')
        return;
    const answer = state.lessonReorder
        .map((optionIndex) => activity.options?.[optionIndex] || '')
        .join(' ')
        .trim();
    checkLessonAnswer(answer);
}
export async function loadLessonActivityAudio(index) {
    const lesson = state.activeLesson;
    if (!lesson)
        return;
    const seq = ++lessonAudioSeq;
    const contextSeq = lessonContextSeq;
    try {
        const data = await api(`/api/lessons/${lesson.module.id}/activity/${index}/audio`);
        if (seq !== lessonAudioSeq || contextSeq !== lessonContextSeq)
            return;
        playBase64Wav(data.audio_base64, 'Atividade');
    }
    catch (error) {
        if (seq !== lessonAudioSeq || contextSeq !== lessonContextSeq)
            return;
        toast(`Áudio indisponível: ${error.message}`, 'error');
    }
}
export async function saveLessonCard(index) {
    const lesson = state.activeLesson;
    const mistake = state.lessonMistakes.find((item) => item.index === index);
    if (!lesson || !mistake)
        return;
    try {
        await api('/api/flashcards', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                lang: lesson.module.language,
                level: lesson.module.level,
                term: mistake.term,
                translation: mistake.translation,
                context_title: mistake.contextTitle || lesson.module.title,
            }),
        });
        mistake.saved = true;
        toast('Flashcard salvo.', 'success');
        renderLessonReview();
    }
    catch (error) {
        toast(`Falha ao salvar flashcard: ${error.message}`, 'error');
    }
}
export async function resetLessonPractice(moduleId) {
    if (!window.confirm('Refazer esta aula? O conteúdo é o mesmo; só o progresso das atividades será reiniciado.')) {
        return;
    }
    const board = $('lessonBoard');
    const previous = board.innerHTML;
    const seq = ++lessonContextSeq;
    lessonAudioSeq += 1;
    board.innerHTML = '<div class="skeleton-card"></div>';
    try {
        const data = await api(`/api/lessons/${moduleId}/reset`, { method: 'POST' });
        if (seq !== lessonContextSeq)
            return;
        resetLessonSessionState();
        renderLessonSnapshot(data);
        toast('Aula reiniciada.', 'success');
        loadCurriculum(true);
    }
    catch (error) {
        if (seq !== lessonContextSeq)
            return;
        board.innerHTML = previous;
        toast(`Falha ao reiniciar: ${error.message}`, 'error');
    }
}
export function closeLesson() {
    invalidateLessonRequests();
    state.activeLesson = null;
    state.lessonBoard = null;
    state.lessonProgress = null;
    resetLessonSessionState();
    const stage = $('lessonStage');
    const path = $('curriculumPath');
    if (stage)
        stage.hidden = true;
    if (path)
        path.hidden = false;
    loadCurriculum(true);
}
/* --------------------------------------------------------------------------
   Memória
   -------------------------------------------------------------------------- */
