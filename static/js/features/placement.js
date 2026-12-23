// Teste de nível: sorteia a forma no backend (/api/placement/*), corrige de
// forma determinística no servidor e mostra o CEFR estimado com subscores.
// A escrita é avaliada por juiz de IA no backend (opcional).
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { playBase64Wav, stopAudio } from '../core/audio.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
import { onLevelChange, showTab } from '../main.js';
const KIND_LABELS = {
    grammar: 'Gramática e uso',
    vocab: 'Vocabulário',
    reading: 'Leitura',
    listening: 'Escuta',
};
const SKILL_LABELS = {
    grammar: 'Gramática',
    vocab: 'Vocabulário',
    reading: 'Leitura',
    listening: 'Escuta',
};
let testData = null;
let lastResult = null;
let currentIndex = 0;
let onWritingStep = false;
let answers = {};
let plays = {};
let appliedLevel = false;
let loadSeq = 0;
let startSeq = 0;
let submitSeq = 0;
let audioSeq = 0;
let starting = false;
let writingDraft = '';
function host() {
    return $('placementResult');
}
function formatDate(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? '' : date.toLocaleString('pt-BR');
}
export async function loadPlacement() {
    const seq = ++loadSeq;
    const langAtStart = state.lang;
    try {
        const tag = document.getElementById('placementLevelTag');
        if (tag)
            tag.textContent = `NÍVEL ATUAL ${state.level || '—'}`;
        const subtitle = document.getElementById('placementSubtitle');
        if (subtitle) {
            subtitle.textContent = state.lang === 'es'
                ? 'Descubra seu CEFR atual em espanhol com gramática, vocabulário, leitura, escuta e escrita.'
                : 'Descubra seu CEFR atual em inglês com gramática, vocabulário, leitura, escuta e escrita.';
        }
        if (testData && !lastResult) {
            if (onWritingStep)
                renderWritingStep();
            else
                renderQuestion();
            return;
        }
        if (lastResult) {
            renderResult();
            return;
        }
        renderLoading('Carregando teste de nível…');
        const data = await api(`/api/placement/history/${state.lang}`);
        // Troca rápida de idioma/aba invalida esta carga (evita render obsoleto).
        if (seq !== loadSeq || state.lang !== langAtStart || testData || lastResult)
            return;
        renderIntro(data.attempts || []);
    }
    catch (error) {
        if (seq !== loadSeq)
            return;
        renderLoadError(`Não foi possível carregar a aba: ${error.message}`, () => {
            void loadPlacement();
        });
    }
}
function renderLoading(message) {
    host().innerHTML = `
    <div class="placement-loading" role="status" aria-live="polite">
      <span class="placement-spinner" aria-hidden="true"></span>
      <p>${escapeHtml(message)}</p>
    </div>`;
}
function renderLoadError(message, onRetry) {
    host().innerHTML = `
    <div class="placement-error">
      <strong>Algo não carregou</strong>
      <p>${escapeHtml(message)}</p>
      <button type="button" id="btnPlacementRetry" class="btn btn-primary">Tentar de novo</button>
    </div>`;
    $('btnPlacementRetry').addEventListener('click', onRetry);
}
function historyMarkup(attempts) {
    if (!attempts.length)
        return '';
    const items = attempts.map((attempt) => `
    <div class="placement-history-item">
      <span class="mono-tag">${escapeHtml(attempt.estimated_level || '—')}</span>
      <strong>${escapeHtml(formatDate(attempt.created_at))}</strong>
      <span>confiança ${escapeHtml(attempt.confidence || '—')}</span>
      ${attempt.borderline_next ? `<span>limítrofe para ${escapeHtml(attempt.borderline_next)}</span>` : ''}
      ${attempt.writing_level ? `<span>escrita ${escapeHtml(attempt.writing_level)}</span>` : ''}
    </div>`).join('');
    return `<h3 class="placement-section-title">Tentativas anteriores</h3>${items}`;
}
function renderIntro(attempts = []) {
    host().innerHTML = `
    <div class="placement-intro">
      <p>Responda <strong>30 questões</strong> (gramática, vocabulário, leitura e escuta do A1 ao C1)
      e escreva um texto curto. Leva cerca de <strong>12 a 18 minutos</strong>, sem consulta.</p>
      <div class="placement-meta">
        <span class="pill">Nível configurado hoje: ${escapeHtml(state.level || '—')}</span>
        <span class="pill">Resultado estimado, não é certificado</span>
        <span class="pill">Fala não é avaliada</span>
      </div>
      <p>O teste sorteia itens de um banco validado e embaralha tudo. Ao final você vê seu CEFR
      estimado, os subscores por habilidade, seus pontos fortes e fracos — e só aplica o nível
      à trilha se quiser.</p>
      <div class="placement-actions">
        <button type="button" id="btnStartPlacement" class="btn btn-primary">Começar o teste</button>
        <span class="spacer"></span>
      </div>
      ${historyMarkup(attempts)}
    </div>`;
    $('btnStartPlacement').addEventListener('click', () => {
        void startPlacement();
    });
}
async function startPlacement() {
    if (starting)
        return;
    const seq = ++startSeq;
    const lang = state.lang;
    starting = true;
    stopAudio();
    audioSeq += 1;
    renderLoading('Preparando seu teste…');
    try {
        const data = await api('/api/placement/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ lang }),
        });
        if (seq !== startSeq || lang !== state.lang)
            return;
        testData = data;
        lastResult = null;
        currentIndex = 0;
        onWritingStep = false;
        answers = {};
        plays = {};
        appliedLevel = false;
        writingDraft = '';
        renderQuestion();
    }
    catch (error) {
        if (seq !== startSeq || lang !== state.lang)
            return;
        toast(`Falha ao iniciar o teste: ${error.message}`, 'error');
        renderLoadError(`Não foi possível preparar o teste: ${error.message}`, () => {
            void startPlacement();
        });
    }
    finally {
        if (seq === startSeq)
            starting = false;
    }
}
function totalSteps() {
    return (testData?.questions?.length || 0) + 1;
}
function progressMarkup(stepNumber) {
    const pct = Math.round((100 * (stepNumber - 1)) / Math.max(1, totalSteps()));
    return `
    <div class="placement-progress-label">Etapa ${stepNumber} de ${totalSteps()}</div>
    <div class="placement-progress"><span style="width:${pct}%"></span></div>`;
}
function renderQuestion() {
    if (!testData)
        return;
    audioSeq += 1;
    const question = testData.questions[currentIndex];
    if (!question) {
        renderWritingStep();
        return;
    }
    const kindLabel = KIND_LABELS[question.kind] || 'Questão';
    const playCount = plays[question.id] || 0;
    const maxPlays = question.max_plays || 2;
    const canPlay = question.kind === 'listening' && question.has_audio !== false && playCount < maxPlays;
    const passage = question.passage
        ? `<div class="placement-passage">${escapeHtml(question.passage)}</div>`
        : '';
    const listening = question.kind === 'listening'
        ? `<div class="placement-actions" style="margin-bottom:16px">
         <button type="button" id="btnPlayPlacementAudio" class="btn btn-ghost" ${canPlay ? '' : 'disabled'}>
           ${question.has_audio === false ? 'Áudio indisponível' : `Ouvir áudio (${playCount}/${maxPlays})`}
         </button>
         <span class="placement-word-count" style="margin:0">Ouça com atenção e responda.</span>
       </div>`
        : '';
    const options = (question.options || []).map((option) => `
    <label class="placement-option">
      <input type="radio" name="placement-option" value="${escapeHtml(option)}" ${answers[question.id] === option ? 'checked' : ''} />
      <span>${escapeHtml(option)}</span>
    </label>`).join('');
    host().innerHTML = `
    ${progressMarkup(currentIndex + 1)}
    <div class="placement-question-head">
      <span class="mono-tag">${escapeHtml(kindLabel)}</span>
      <span class="placement-word-count" style="margin:0">Questão ${currentIndex + 1} de ${testData.questions.length}</span>
    </div>
    ${passage}
    ${listening}
    <p class="placement-prompt">${escapeHtml(question.prompt)}</p>
    <div class="placement-options">${options}</div>
    <div class="placement-actions">
      <button type="button" id="btnPlacementPrev" class="btn btn-ghost" ${currentIndex === 0 ? 'disabled' : ''}>Anterior</button>
      <span class="spacer"></span>
      <button type="button" id="btnPlacementNext" class="btn btn-primary">
        ${currentIndex === testData.questions.length - 1 ? 'Ir para a escrita' : 'Próxima'}
      </button>
    </div>`;
    host().querySelectorAll('input[name="placement-option"]').forEach((input) => {
        input.addEventListener('change', () => {
            answers[question.id] = input.value;
        });
    });
    const playBtn = document.getElementById('btnPlayPlacementAudio');
    if (playBtn) {
        playBtn.addEventListener('click', async () => {
            const currentPlays = plays[question.id] || 0;
            if (currentPlays >= maxPlays)
                return;
            const seq = ++audioSeq;
            const lang = testData.lang || state.lang;
            const attemptId = testData.attempt_id;
            const questionId = question.id;
            playBtn.disabled = true;
            if (!question.audio_base64) {
                playBtn.textContent = 'Gerando áudio…';
                try {
                    const data = await api('/api/placement/audio', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            lang,
                            attempt_id: attemptId,
                            question_id: questionId,
                        }),
                    });
                    question.audio_base64 = data.audio_base64 || '';
                }
                catch (error) {
                    if (seq !== audioSeq)
                        return;
                    toast(`Falha ao gerar o áudio: ${error.message}`, 'error');
                }
            }
            if (seq !== audioSeq || !testData || testData.attempt_id !== attemptId)
                return;
            if (!question.audio_base64) {
                playBtn.textContent = `Ouvir áudio (${currentPlays}/${maxPlays})`;
                playBtn.disabled = false;
                return;
            }
            plays[question.id] = currentPlays + 1;
            playBase64Wav(question.audio_base64, 'Áudio do teste de nível');
            playBtn.textContent = `Ouvir áudio (${plays[question.id]}/${maxPlays})`;
            playBtn.disabled = plays[question.id] >= maxPlays;
        });
    }
    $('btnPlacementPrev').addEventListener('click', () => {
        stopAudio();
        if (currentIndex > 0) {
            currentIndex -= 1;
            renderQuestion();
        }
    });
    $('btnPlacementNext').addEventListener('click', () => {
        stopAudio();
        if (currentIndex < testData.questions.length - 1) {
            currentIndex += 1;
            renderQuestion();
        }
        else {
            renderWritingStep();
        }
    });
}
function renderWritingStep() {
    if (!testData)
        return;
    audioSeq += 1;
    onWritingStep = true;
    const prompt = testData.writing_prompt || {};
    const isSpanish = (testData.lang || state.lang) === 'es';
    const targetPrompt = prompt.prompt_target || prompt.prompt_en || prompt.prompt_es || '';
    host().innerHTML = `
    ${progressMarkup(totalSteps())}
    <div class="placement-question-head">
      <span class="mono-tag">Escrita</span>
      <span class="placement-word-count" style="margin:0">Última etapa</span>
    </div>
    <p class="placement-prompt">${escapeHtml(prompt.prompt_pt || targetPrompt || '')}</p>
    ${targetPrompt ? `<p class="placement-word-count">${escapeHtml(targetPrompt)}</p>` : ''}
    <textarea id="placementWriting" class="placement-writing" placeholder="${isSpanish ? 'Escribe en español aquí...' : 'Write in English here...'}"></textarea>
    <div id="placementWordCount" class="placement-word-count">0 palavras — mire entre 80 e 120, mas escreva o que conseguir.</div>
    <div class="placement-actions">
      <button type="button" id="btnPlacementBackToQuestions" class="btn btn-ghost">Voltar às questões</button>
      <span class="spacer"></span>
      <button type="button" id="btnSubmitPlacement" class="btn btn-primary">Enviar teste</button>
    </div>`;
    const textarea = $('placementWriting');
    const counter = $('placementWordCount');
    const updateCount = () => {
        const words = textarea.value.trim() ? textarea.value.trim().split(/\s+/).length : 0;
        counter.textContent = `${words} palavras — mire entre 80 e 120, mas escreva o que conseguir.`;
    };
    textarea.value = writingDraft;
    updateCount();
    textarea.addEventListener('input', () => {
        writingDraft = textarea.value;
        updateCount();
    });
    textarea.focus();
    $('btnPlacementBackToQuestions').addEventListener('click', () => {
        if (!testData)
            return;
        writingDraft = textarea.value;
        onWritingStep = false;
        currentIndex = testData.questions.length - 1;
        renderQuestion();
    });
    $('btnSubmitPlacement').addEventListener('click', () => {
        writingDraft = textarea.value;
        void submitPlacement();
    });
}
async function submitPlacement() {
    if (!testData)
        return;
    const missing = (testData.questions || []).filter((question) => !String(answers[question.id] || '').trim());
    if (missing.length && !window.confirm(`Você ainda não respondeu ${missing.length} questão(ões). Enviar mesmo assim?`)) {
        return;
    }
    const btn = document.getElementById('btnSubmitPlacement');
    if (!btn)
        return;
    const seq = ++submitSeq;
    const lang = testData.lang || state.lang;
    const attemptId = testData.attempt_id;
    const writingPromptId = testData.writing_prompt?.id || '';
    const answersSnapshot = Object.entries(answers).map(([id, answer]) => ({ id, answer }));
    const writing = writingDraft;
    btn.disabled = true;
    btn.textContent = 'Corrigindo… (a escrita leva alguns segundos)';
    try {
        const data = await api('/api/placement/submit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                lang,
                attempt_id: attemptId,
                answers: answersSnapshot,
                writing_prompt_id: writingPromptId,
                writing,
            }),
        });
        if (seq !== submitSeq || lang !== state.lang)
            return;
        lastResult = data;
        testData = null;
        onWritingStep = false;
        appliedLevel = false;
        writingDraft = '';
        renderResult();
        host().scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    catch (error) {
        if (seq !== submitSeq || lang !== state.lang)
            return;
        toast(`Falha ao enviar o teste: ${error.message}`, 'error');
        btn.disabled = false;
        btn.textContent = 'Enviar teste';
    }
}
function perLevelChips(result) {
    const order = ['A1', 'A2', 'B1', 'B2', 'C1'];
    return order.map((level) => {
        const stats = result.per_level?.[level] || {};
        const hit = level === result.estimated_level ? ' is-hit' : '';
        return `<span class="placement-chip${hit}">${level} ${Number(stats.correct || 0)}/${Number(stats.total || 0)}</span>`;
    }).join('');
}
function skillBars(result) {
    return Object.entries(SKILL_LABELS).map(([skill, label]) => {
        const stats = result.per_skill?.[skill] || {};
        const pct = Number(stats.pct || 0);
        return `
      <div class="placement-skill">
        <span>${escapeHtml(label)}</span>
        <span class="placement-skill-bar"><span style="width:${pct}%"></span></span>
        <span>${pct}%</span>
      </div>`;
    }).join('');
}
function resultNotes(result) {
    const notes = [];
    if (result.borderline_next)
        notes.push(`limítrofe para ${result.borderline_next}`);
    if (result.below_floor)
        notes.push('desempenho ainda no início do A1 — comece pela trilha A1');
    if (result.at_ceiling)
        notes.push('você atingiu o teto C1 do app');
    if (result.irregular)
        notes.push('perfil irregular: acertos altos com quedas em níveis básicos');
    if (result.writing_divergent)
        notes.push('sua escrita sugere um nível bem diferente do objetivo — por isso a confiança caiu');
    if (result.writing_supports_next)
        notes.push('sua escrita apoia o próximo nível');
    return notes;
}
function writingMarkup(result) {
    const writing = result.writing || {};
    const evaluation = writing.evaluation;
    if (!evaluation) {
        if (writing.text) {
            return `<div class="placement-writing-card"><strong>Escrita não avaliada</strong>
        <p>O juiz de IA não respondeu a tempo; o nível acima veio só das questões objetivas.</p></div>`;
        }
        return `<div class="placement-writing-card"><strong>Sem texto escrito</strong>
      <p>A etapa de escrita ficou em branco, então ela não pesou no resultado.</p></div>`;
    }
    const scores = [
        ['Tarefa', evaluation.task_score],
        ['Gramática', evaluation.grammar_score],
        ['Vocabulário', evaluation.vocabulary_score],
        ['Coerência', evaluation.coherence_score],
    ].map(([label, value]) => `<span class="pill">${escapeHtml(label)}: ${escapeHtml(value)}/5</span>`).join('');
    return `
    <div class="placement-writing-card">
      <strong>Escrita: nível indicativo ${escapeHtml(evaluation.level || '—')}</strong>
      <div class="placement-meta" style="margin-top:10px">${scores}</div>
      ${evaluation.explanation_pt ? `<p>${escapeHtml(evaluation.explanation_pt)}</p>` : ''}
      ${evaluation.corrected_excerpt ? `<blockquote>“${escapeHtml(evaluation.corrected_excerpt)}”</blockquote>` : ''}
    </div>`;
}
function reviewMarkup(result) {
    const items = (result.items || []).map((item, index) => {
        const verdict = item.correct ? 'Certo' : 'Revisar';
        const cls = item.correct ? 'is-ok' : 'is-wrong';
        const promptShort = String(item.prompt || '').slice(0, 90);
        return `
      <details>
        <summary><span class="${cls}">${escapeHtml(verdict)}</span> · ${index + 1}. ${escapeHtml(item.topic_label_pt || 'Questão')} — ${escapeHtml(promptShort)}</summary>
        <div class="placement-review-body">
          ${item.passage ? `<div class="placement-passage">${escapeHtml(item.passage)}</div>` : ''}
          <p><strong>Pergunta:</strong> ${escapeHtml(item.prompt)}</p>
          <p><strong>Sua resposta:</strong> ${escapeHtml(item.user_answer || '(em branco)')}</p>
          <p><strong>Resposta correta:</strong> ${escapeHtml(item.correct_answer)}</p>
          ${item.explanation_pt ? `<p>${escapeHtml(item.explanation_pt)}</p>` : ''}
        </div>
      </details>`;
    }).join('');
    return items ? `<h3 class="placement-section-title">Gabarito comentado</h3><div class="placement-review">${items}</div>` : '';
}
function renderResult() {
    if (!lastResult)
        return;
    const result = lastResult;
    const notes = resultNotes(result);
    const strengths = (result.strengths || []).map((item) => `<span class="pill">${escapeHtml(item.label_pt)}</span>`).join('');
    const weaknesses = (result.weaknesses || []).map((item) => `
    <div class="placement-weakness">${escapeHtml(item.label_pt)}
      ${item.module_title ? `<span>Módulo sugerido na trilha: ${escapeHtml(item.module_title)}</span>` : ''}
    </div>`).join('');
    const alreadyCurrent = result.estimated_level === state.level;
    const applyButton = appliedLevel
        ? '<button type="button" class="btn btn-primary" disabled>Nível aplicado</button>'
        : alreadyCurrent
            ? '<button type="button" class="btn btn-primary" disabled>Este já é o seu nível atual</button>'
            : `<button type="button" id="btnApplyPlacementLevel" class="btn btn-primary">Usar ${escapeHtml(result.estimated_level)} como meu nível</button>`;
    host().innerHTML = `
    <div class="placement-result-head">
      <div class="placement-level-badge">${escapeHtml(result.estimated_level)}</div>
      <div>
        <h3 style="margin:4px 0 0">Seu ${result.lang === 'es' ? 'espanhol' : 'inglês'} estimado</h3>
        <div class="placement-level-note">confiança ${escapeHtml(result.confidence || '—')}</div>
        ${notes.map((note) => `<div class="placement-level-note">${escapeHtml(note)}</div>`).join('')}
      </div>
    </div>

    <h3 class="placement-section-title">Acertos por nível</h3>
    <div class="placement-level-chips">${perLevelChips(result)}</div>

    <h3 class="placement-section-title">Por habilidade</h3>
    ${skillBars(result)}

    ${strengths ? `<h3 class="placement-section-title">Pontos fortes</h3><div class="placement-pills">${strengths}</div>` : ''}
    ${weaknesses ? `<h3 class="placement-section-title">A trabalhar</h3>${weaknesses}` : ''}

    <h3 class="placement-section-title">Escrita</h3>
    ${writingMarkup(result)}

    <div class="placement-actions" style="margin-top:20px">
      ${applyButton}
      <button type="button" id="btnPlacementLesson" class="btn btn-ghost">Ir para a Aula</button>
      <button type="button" id="btnRetakePlacement" class="btn btn-ghost">Refazer o teste</button>
    </div>

    ${reviewMarkup(result)}`;
    const tag = document.getElementById('placementLevelTag');
    if (tag)
        tag.textContent = `NÍVEL ATUAL ${state.level || '—'}`;
    const applyBtn = document.getElementById('btnApplyPlacementLevel');
    if (applyBtn) {
        applyBtn.addEventListener('click', async () => {
            const currentResult = result;
            const select = $('levelSelect');
            const previousSelectValue = select.value;
            applyBtn.disabled = true;
            applyBtn.textContent = 'Aplicando…';
            select.value = result.estimated_level;
            const ok = await onLevelChange();
            if (lastResult !== currentResult)
                return;
            if (!ok) {
                if (select.value === result.estimated_level)
                    select.value = previousSelectValue;
                appliedLevel = false;
                renderResult();
                return;
            }
            appliedLevel = true;
            renderResult();
        });
    }
    $('btnPlacementLesson').addEventListener('click', () => showTab('lesson'));
    $('btnRetakePlacement').addEventListener('click', () => {
        lastResult = null;
        testData = null;
        void startPlacement();
    });
}
export function clearPlacementStage() {
    loadSeq += 1;
    startSeq += 1;
    submitSeq += 1;
    audioSeq += 1;
    starting = false;
    stopAudio();
    testData = null;
    lastResult = null;
    currentIndex = 0;
    onWritingStep = false;
    answers = {};
    plays = {};
    appliedLevel = false;
    writingDraft = '';
    const result = document.getElementById('placementResult');
    if (result)
        result.innerHTML = '';
}
