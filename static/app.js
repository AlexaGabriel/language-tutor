/* ==========================================================================
   meu-tutor — front-end controller
   ========================================================================== */

const SCENARIO_META = {
  daily: { tag: 'DAILY', label: 'Cotidiano & Viagens' },
  tech: { tag: 'TECH', label: 'Carreira & Tech' },
  debate: { tag: 'DEBATE', label: 'Cultura & Atualidades' },
};

const LANG_NAMES = { en: 'Inglês', es: 'Espanhol' };
const LEVEL_ORDER = ['A1', 'A2', 'B1', 'B2', 'C1'];

const MODULE_TYPE_META = {
  grammar: { tag: 'GRAMMAR', label: 'Gramática' },
  vocabulary_chunks: { tag: 'CHUNKS', label: 'Vocabulário' },
  dialogue: { tag: 'DIALOGUE', label: 'Diálogo' },
  checkpoint_mission: { tag: 'MISSION', label: 'Checkpoint' },
  remedial: { tag: 'REMEDIAL', label: 'Reforço' },
};

const STATUS_META = {
  locked: { label: 'Bloqueado', action: 'Bloqueado' },
  available: { label: 'Disponível', action: 'Começar' },
  in_progress: { label: 'Em andamento', action: 'Continuar' },
  completed: { label: 'Concluído', action: 'Revisar' },
};

const MEMORY_CATEGORY_META = {
  fact: 'Fato',
  preference: 'Preferência',
  goal: 'Objetivo',
  event: 'Evento',
  topic: 'Tópico',
};

const state = {
  lang: 'en',
  level: 'B1',
  scenario: 'daily',
  history: [],
  currentReading: null,
  flashcards: [],
  editingCardId: null,
  pendingSelection: null,
  study: {
    active: false,
    queue: [],
    index: 0,
    mode: 'term',
    revealed: false,
    answered: null,
    userAnswer: '',
    results: { again: 0, hard: 0, good: 0 },
  },
  lastFeedbackAudio: '',
  recording: false,
  recordingTarget: 'chat',
  audio: { current: null, rate: 1 },
  curriculum: null,
  activeLesson: null,
  lessonBoard: null,
  lessonProgress: null,
  lessonFeedback: {},
  lessonMistakes: [],
  lessonHints: new Set(),
  lessonReorder: [],
  lessonReorderIndex: -1,
  lessonLoading: false,
  lessonChecking: false,
  memory: null,
};

let audioContext = null;
let scriptProcessor = null;
let micStream = null;
let pcmChunks = [];

/* --------------------------------------------------------------------------
   Helpers
   -------------------------------------------------------------------------- */

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[ch]));
}

function toast(message, type = 'info') {
  const host = document.getElementById('toastHost');
  if (!host) return;
  const node = document.createElement('div');
  node.className = `toast toast-${type}`;
  node.textContent = message;
  host.appendChild(node);
  window.setTimeout(() => {
    node.classList.add('is-leaving');
    window.setTimeout(() => node.remove(), 220);
  }, 3600);
}

async function api(path, options = {}) {
  const { timeoutMs = 180000, ...fetchOptions } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response;
  try {
    response = await fetch(path, { ...fetchOptions, signal: controller.signal });
  } catch (error) {
    clearTimeout(timer);
    if (error.name === 'AbortError') {
      throw new Error('A requisição demorou demais. Tente novamente.');
    }
    throw error;
  }
  clearTimeout(timer);
  if (!response.ok) {
    let detail = `Erro ${response.status}`;
    try {
      const data = await response.json();
      if (data && data.detail) {
        detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch (_) {
      /* corpo não-JSON */
    }
    throw new Error(detail);
  }
  return response.json();
}

/* --------------------------------------------------------------------------
   Áudio
   -------------------------------------------------------------------------- */

function playBase64Wav(base64, label = 'Resposta do tutor', options = {}) {
  if (!base64) {
    if (!options.silent) toast('Áudio indisponível para esta mensagem.', 'info');
    return;
  }

  stopAudio();

  const audio = new Audio('data:audio/wav;base64,' + base64);
  audio.playbackRate = state.audio.rate;
  state.audio.current = audio;

  const dock = document.getElementById('audioDock');
  document.getElementById('audioLabel').textContent = label;
  updateRateLabel();
  dock.hidden = false;
  dock.classList.add('is-playing');

  audio.onended = stopAudio;
  audio.onerror = () => {
    if (!options.silent) toast('Não foi possível reproduzir o áudio.', 'error');
    stopAudio();
  };

  audio.play().catch(() => {
    if (!options.silent) toast('Clique em "Ouvir" para reproduzir o áudio.', 'info');
    stopAudio();
  });
}

function stopAudio() {
  if (state.audio.current) {
    state.audio.current.pause();
    state.audio.current = null;
  }
  const dock = document.getElementById('audioDock');
  if (dock) {
    dock.classList.remove('is-playing');
    dock.hidden = true;
  }
}

function updateRateLabel() {
  const label = state.audio.rate === 1 ? '1x' : `${state.audio.rate}x`;
  const rateBtn = document.getElementById('rateBtn');
  const rateLabel = document.getElementById('audioRateLabel');
  if (rateBtn) rateBtn.textContent = label;
  if (rateLabel) rateLabel.textContent = `velocidade ${label}`;
}

function toggleRate() {
  state.audio.rate = state.audio.rate === 1 ? 0.85 : 1;
  if (state.audio.current) state.audio.current.playbackRate = state.audio.rate;
  updateRateLabel();
}

async function readAloud(text) {
  if (!text) return;
  try {
    const data = await api('/api/tts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang: state.lang, text }),
    });
    playBase64Wav(data.audio_base64, text.length > 42 ? `${text.slice(0, 42)}…` : text);
  } catch (error) {
    toast(`Não foi possível gerar o áudio: ${error.message}`, 'error');
  }
}

/* --------------------------------------------------------------------------
   Chat
   -------------------------------------------------------------------------- */

function appendMessage(role, text, correction = null, audioBase64 = null, options = {}) {
  const box = document.getElementById('chatBox');
  const isUser = role === 'user';

  const wrapper = document.createElement('div');
  wrapper.className = `msg ${isUser ? 'msg-user' : 'msg-tutor'}`;

  if (!isUser) {
    const tag = document.createElement('span');
    tag.className = 'msg-tag';
    tag.textContent = 'tutor';
    wrapper.appendChild(tag);
  }

  const bubble = document.createElement('div');
  bubble.className = `bubble ${isUser ? 'bubble-user' : 'bubble-tutor'}`;

  const paragraph = document.createElement('p');
  paragraph.textContent = text;
  bubble.appendChild(paragraph);

  if (!isUser && audioBase64) {
    const listen = document.createElement('button');
    listen.type = 'button';
    listen.className = 'audio-link';
    listen.textContent = 'Ouvir resposta';
    listen.addEventListener('click', () => playBase64Wav(audioBase64, 'Resposta do tutor'));
    bubble.appendChild(listen);
  }

  if (!isUser && text.trim()) {
    const translate = document.createElement('button');
    translate.type = 'button';
    translate.className = 'audio-link';
    translate.textContent = 'Traduzir mensagem';
    translate.addEventListener('click', () => translateMessage(translate, text, bubble));
    bubble.appendChild(translate);
  }

  wrapper.appendChild(bubble);

  if (!isUser && correction && correction.has_error) {
    const block = document.createElement('div');
    block.className = 'correction';

    const head = document.createElement('div');
    head.className = 'correction-head';
    head.textContent = `Correção · ${correction.grammar_topic || 'gramática'}`;
    block.appendChild(head);

    if (options.wrongText) {
      const wrong = document.createElement('p');
      wrong.className = 'correction-wrong';
      wrong.textContent = options.wrongText;
      block.appendChild(wrong);
    }

    if (correction.corrected_sentence) {
      const right = document.createElement('p');
      right.className = 'correction-right';
      right.textContent = `✓ ${correction.corrected_sentence}`;
      block.appendChild(right);
    }

    if (correction.explanation_pt) {
      const note = document.createElement('p');
      note.className = 'correction-note';
      note.textContent = correction.explanation_pt;
      block.appendChild(note);
    }

    wrapper.appendChild(block);
  }

  box.appendChild(wrapper);
  box.scrollTop = box.scrollHeight;
}

function showTyping() {
  const box = document.getElementById('chatBox');
  const wrapper = document.createElement('div');
  wrapper.id = 'typingIndicator';
  wrapper.className = 'msg msg-tutor';
  wrapper.innerHTML =
    '<div class="bubble bubble-tutor"><div class="typing" aria-label="Tutor digitando"><span></span><span></span><span></span></div></div>';
  box.appendChild(wrapper);
  box.scrollTop = box.scrollHeight;
}

function hideTyping() {
  const node = document.getElementById('typingIndicator');
  if (node) node.remove();
}

function updateChatMeta() {
  const tag = document.getElementById('chatScenarioTag');
  const hint = document.getElementById('chatLevelHint');
  if (tag) tag.textContent = (SCENARIO_META[state.scenario] || SCENARIO_META.daily).tag;
  if (hint) hint.textContent = `Nível ${state.level}`;
}

function setComposerBusy(busy) {
  const input = document.getElementById('textInput');
  const send = document.getElementById('sendBtn');
  const mic = document.getElementById('micBtn');
  input.disabled = busy || state.recording;
  send.disabled = busy || state.recording;
  mic.disabled = busy;
  send.textContent = busy ? 'Enviando…' : 'Enviar';
}

async function initSession() {
  const box = document.getElementById('chatBox');
  box.innerHTML =
    '<div class="chat-loading"><div class="skeleton-line"></div><div class="skeleton-line"></div><div class="skeleton-line"></div></div>';
  state.history = [];

  try {
    const data = await api(`/api/init/${state.lang}`);
    state.level = data.level;
    state.scenario = data.scenario;

    document.getElementById('levelSelect').value = data.level;
    document.getElementById('scenarioSelect').value = data.scenario;
    updateChatMeta();

    box.innerHTML = '';
    let lastUserText = '';

    data.history.forEach((message, index) => {
      const isLast = index === data.history.length - 1;
      if (message.role === 'user') lastUserText = message.content;
      appendMessage(
        message.role,
        message.content,
        message.correction,
        isLast ? data.audio_base64 : null,
        { wrongText: message.role === 'assistant' ? lastUserText : '' }
      );
      state.history.push({ role: message.role, content: message.content });
    });

    if (data.audio_base64) {
      playBase64Wav(data.audio_base64, 'Abertura do tutor', { silent: true });
    }
  } catch (error) {
    box.innerHTML = `<div class="empty-state"><strong>Não foi possível carregar a sessão</strong><span>Verifique se o servidor e o Ollama estão rodando.</span><span class="mono">${escapeHtml(
      error.message
    )}</span></div>`;
    toast('Falha ao iniciar a sessão.', 'error');
  }
}

async function sendText() {
  const input = document.getElementById('textInput');
  const message = input.value.trim();
  if (!message) return;
  if (state.recording) {
    toast('Pare a gravação antes de enviar texto.', 'info');
    return;
  }

  input.value = '';
  appendMessage('user', message);
  state.history.push({ role: 'user', content: message });
  showTyping();
  setComposerBusy(true);

  try {
    const data = await api('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang: state.lang, message, history: state.history }),
    });

    hideTyping();
    state.history.push({ role: 'assistant', content: data.tutor.spoken_reply });
    appendMessage('assistant', data.tutor.spoken_reply, data.tutor, data.audio_base64, {
      wrongText: message,
    });
    playBase64Wav(data.audio_base64, 'Resposta do tutor');
  } catch (error) {
    hideTyping();
    toast(`Não foi possível enviar: ${error.message}`, 'error');
  } finally {
    setComposerBusy(false);
    input.focus();
  }
}

/* --------------------------------------------------------------------------
   Modo Professor
   -------------------------------------------------------------------------- */

function formatDate(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString('pt-BR');
}

function updateLessonXp(xp) {
  const node = document.getElementById('lessonXp');
  if (node) node.textContent = `${Number(xp) || 0} XP`;
}

function moduleCardTemplate(module, currentId) {
  const type = MODULE_TYPE_META[module.module_type] || { tag: 'LESSON', label: 'Aula' };
  const status = STATUS_META[module.status] || STATUS_META.locked;
  const isCurrent = currentId === module.id;
  const disabled = module.status === 'locked' ? 'disabled' : '';
  const score = module.score ? `${module.score}%` : '—';
  const steps = (module.activity_results || []).filter((item) =>
    ['correct', 'revealed'].includes(item?.status)
  ).length;

  return `
    <article class="module-card module-${module.status} module-type-${module.module_type}${
      isCurrent ? ' is-current' : ''
    }">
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
          class="btn btn-sm ${
            module.status === 'available' || module.status === 'in_progress'
              ? 'btn-primary'
              : 'btn-ghost'
          }"
          data-action="open-module"
          data-id="${module.id}"
          ${disabled}
        >${escapeHtml(status.action)}</button>
      </div>
    </article>`;
}

function renderCurriculum(data) {
  state.curriculum = data;
  document.getElementById('lessonLevelTag').textContent = `Nível ${data.level}`;
  updateLessonXp(data.xp);

  const path = document.getElementById('curriculumPath');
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
    if (!items.length) return '';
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

async function loadCurriculum(silent = false) {
  const path = document.getElementById('curriculumPath');
  if (!path) return;
  if (!silent) {
    path.innerHTML =
      '<div class="skeleton-card"></div><div class="skeleton-card"></div>';
  }
  try {
    const data = await api(`/api/curriculum/${state.lang}`);
    renderCurriculum(data);
  } catch (error) {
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

function lessonResultMap(progress) {
  const map = {};
  (progress?.activity_results || []).forEach((item) => {
    if (item && item.index != null) map[Number(item.index)] = item;
  });
  return map;
}

function resetLessonSessionState() {
  state.lessonFeedback = {};
  state.lessonMistakes = [];
  state.lessonHints = new Set();
  state.lessonReorder = [];
  state.lessonReorderIndex = -1;
}

function renderLessonBoard(board, module, progress) {
  const container = document.getElementById('lessonBoard');
  if (!board) {
    if (module.status === 'completed') {
      container.innerHTML = `<div class="empty-state">
        <strong>Aula concluída</strong>
        <span>O conteúdo desta aula foi concluído antes da revisão atual e não possui board salvo.</span>
        <div class="lesson-review-actions">
          <button type="button" class="btn btn-primary" data-action="reset-lesson" data-id="${
            module.id
          }">Refazer aula</button>
          <button type="button" class="btn btn-ghost" data-action="close-lesson">Voltar à trilha</button>
        </div>
      </div>`;
      return;
    }
    container.innerHTML = `<div class="empty-state">
      <strong>Aula sem conteúdo</strong>
      <span>Gere a aula novamente para começar a praticar.</span>
      <button type="button" class="btn btn-primary" data-action="reset-lesson" data-id="${
        module.id
      }">Gerar aula</button>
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
  const results = lessonResultMap(progress);

  const paragraphs = String(board.explanation_pt || '')
    .split(/\n+/)
    .filter((line) => line.trim())
    .map((line) => `<p>${escapeHtml(line.trim())}</p>`)
    .join('');

  const examples = (board.examples || [])
    .map(
      (example, exampleIndex) => `
      <li class="lesson-example">
        <div class="lesson-example-head">
          <span class="mono-tag">${exampleIndex + 1}</span>
          <button type="button" class="audio-link" data-action="speak" data-text="${escapeHtml(
            example.target_sentence
          )}">Ouvir</button>
        </div>
        <p class="lesson-example-target">${escapeHtml(example.target_sentence)}</p>
        <p class="lesson-example-translation">${escapeHtml(example.portuguese_translation)}</p>
        <p class="lesson-example-note">${escapeHtml(example.usage_note)}</p>
      </li>`
    )
    .join('');

  const stepDots = activities
    .map((activity, dotIndex) => {
      const result = results[dotIndex];
      const statusClass =
        result?.status === 'correct'
          ? 'is-done'
          : result?.status === 'revealed'
            ? 'is-revealed'
            : result?.status === 'wrong'
              ? 'is-wrong'
              : '';
      const currentClass =
        dotIndex === Math.min(index, total - 1) && !completed ? 'is-current' : '';
      return `<span class="lesson-step ${statusClass} ${currentClass}" title="${escapeHtml(
        LESSON_KIND_LABELS[activity.kind] || activity.kind || ''
      )}">${dotIndex + 1}</span>`;
    })
    .join('');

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
      <button type="button" class="btn btn-sm btn-ghost" data-action="reset-lesson" data-id="${
        module.id
      }">Refazer aula</button>
    </div>`;

  loadLessonVideos(module);
}

async function loadLessonVideos(module) {
  const host = document.getElementById('lessonVideos');
  if (!host || !module) return;
  const lang = module.language || state.lang;
  const level = module.level || state.level;
  const theme = module.theme || '';
  try {
    const data = await api(
      `/api/videos/${encodeURIComponent(lang)}?level=${encodeURIComponent(level)}&theme=${encodeURIComponent(
        theme
      )}&title=${encodeURIComponent(module.title || '')}`
    );
    if (!host.isConnected) return;
    const cards = (data.videos || [])
      .map(
        (video) => `<a class="video-card" href="${escapeHtml(video.url)}" target="_blank" rel="noopener noreferrer">
          <span class="mono-tag">VÍDEO</span>
          <strong>${escapeHtml(video.title)}</strong>
          <span class="video-channel">${escapeHtml(video.channel)}</span>
          <p>${escapeHtml(video.description_pt || '')}</p>
        </a>`
      )
      .join('');
    host.innerHTML = `
      <div class="lesson-section-head">
        <h3>Vídeos com contexto</h3>
        <span class="mono">links externos</span>
      </div>
      <div class="video-grid">${cards || '<p class="lesson-note">Nenhum vídeo para este tema.</p>'}</div>
      ${
        data.search_url
          ? `<a class="audio-link" href="${escapeHtml(data.search_url)}" target="_blank" rel="noopener noreferrer">Buscar no YouTube sobre este tema</a>`
          : ''
      }`;
  } catch (error) {
    host.innerHTML = '<p class="lesson-note">Vídeos indisponíveis no momento.</p>';
  }
}

function lessonFeedbackMarkup(feedback) {
  if (!feedback) return '';
  const tone = feedback.correct ? 'is-correct' : feedback.revealed ? 'is-help' : 'is-retry';
  return `<div class="lesson-feedback ${tone}">
    <strong>${feedback.correct ? 'Correto!' : feedback.revealed ? 'Resposta revelada' : 'Quase!'}</strong>
    ${feedback.feedback ? `<p>${escapeHtml(feedback.feedback)}</p>` : ''}
    ${feedback.answer ? `<p class="lesson-answer">Resposta: <strong>${escapeHtml(feedback.answer)}</strong></p>` : ''}
    ${feedback.explanation_pt ? `<p class="lesson-note">${escapeHtml(feedback.explanation_pt)}</p>` : ''}
  </div>`;
}

function renderReorderPieces(activity, solved) {
  const answerBox = document.getElementById('lessonReorderAnswer');
  const bank = document.getElementById('lessonReorderBank');
  if (!answerBox || !bank) return;
  const options = activity.options || [];
  const selected = state.lessonReorder;
  answerBox.innerHTML = selected.length
    ? selected
        .map(
          (optionIndex) =>
            `<button type="button" class="lesson-chip is-selected" data-action="lesson-reorder-remove" data-index="${optionIndex}" ${
              solved ? 'disabled' : ''
            }>${escapeHtml(options[optionIndex] || '')}</button>`
        )
        .join('')
    : '<span class="lesson-reorder-empty">Clique nas palavras na ordem correta.</span>';
  bank.innerHTML = options
    .map((option, optionIndex) =>
      selected.includes(optionIndex)
        ? ''
        : `<button type="button" class="lesson-chip" data-action="lesson-reorder-add" data-index="${optionIndex}" ${
            solved ? 'disabled' : ''
          }>${escapeHtml(option)}</button>`
    )
    .join('');
}

function renderLessonActivity() {
  const host = document.getElementById('lessonActivity');
  const review = document.getElementById('lessonReview');
  const lesson = state.activeLesson;
  const board = state.lessonBoard;
  const module = lesson?.module;
  const progress = state.lessonProgress;
  const activities = board?.activities || [];
  const total = activities.length;
  const index = Number(progress?.activity_index ?? 0);

  if (!lesson || !board || !total) {
    host.hidden = true;
    host.innerHTML = '';
    return;
  }
  if (module?.status === 'completed' || index >= total) {
    host.hidden = true;
    host.innerHTML = '';
    renderLessonReview();
    return;
  }

  review.hidden = true;
  review.innerHTML = '';
  host.hidden = false;

  if (state.lessonReorderIndex !== index) {
    state.lessonReorderIndex = index;
    state.lessonReorder = [];
  }

  const activity = activities[index] || {};
  const result = lessonResultMap(progress)[index];
  const solved = Boolean(result && ['correct', 'revealed'].includes(result.status));
  const feedback = state.lessonFeedback[index];
  const hintOpen = state.lessonHints.has(index);
  const kind = LESSON_KIND_LABELS[activity.kind] || activity.kind || 'Atividade';
  const phase = LESSON_PHASE_LABELS[activity.phase] || activity.phase || '';

  let answerArea = '';
  if (activity.kind === 'multiple_choice') {
    answerArea = `<div class="lesson-options">${(activity.options || [])
      .map(
        (option) =>
          `<button type="button" class="lesson-option" data-action="lesson-answer-choice" data-value="${escapeHtml(
            option
          )}" ${solved ? 'disabled' : ''}>${escapeHtml(option)}</button>`
      )
      .join('')}</div>`;
  } else if (activity.kind === 'reorder') {
    answerArea = `<div id="lessonReorderAnswer" class="lesson-reorder-answer"></div>
      <div id="lessonReorderBank" class="lesson-reorder-bank"></div>
      <div class="lesson-reorder-tools">
        <button type="button" class="btn btn-sm btn-ghost" data-action="lesson-reorder-clear" ${
          solved ? 'disabled' : ''
        }>Limpar</button>
        <button type="button" class="btn btn-primary" data-action="lesson-check-reorder" ${
          solved ? 'disabled' : ''
        }>Conferir</button>
      </div>`;
  } else {
    const prefill = solved && feedback?.answer ? escapeHtml(feedback.answer) : '';
    answerArea = `<form id="lessonAnswerForm" class="lesson-answer-form" autocomplete="off">
      <input id="lessonAnswerInput" class="text-input" type="text" placeholder="${
        activity.kind === 'translate' ? 'Escreva no idioma alvo...' : 'Sua resposta...'
      }" value="${prefill}" ${solved ? 'disabled' : ''} />
      <button type="submit" class="btn btn-primary" ${solved ? 'disabled' : ''}>Conferir</button>
    </form>`;
  }

  host.innerHTML = `
    <div class="lesson-activity-top">
      <span class="mono-tag">${escapeHtml(phase)}</span>
      <span class="mono-tag">${escapeHtml(kind)}</span>
      <span class="mono">Atividade ${index + 1} de ${total}</span>
      <button type="button" class="audio-link" data-action="lesson-listen" data-index="${index}">Ouvir</button>
    </div>
    <h3 class="lesson-activity-instruction">${escapeHtml(activity.instruction_pt || '')}</h3>
    <p class="lesson-activity-prompt">${escapeHtml(activity.prompt || '')}</p>
    ${answerArea}
    ${hintOpen && activity.hint_pt ? `<p class="lesson-hint">Dica: ${escapeHtml(activity.hint_pt)}</p>` : ''}
    ${lessonFeedbackMarkup(feedback)}
    <div class="lesson-activity-actions">
      ${
        activity.hint_pt
          ? `<button type="button" class="btn btn-sm btn-ghost" data-action="lesson-toggle-hint" data-index="${index}">${
              hintOpen ? 'Ocultar dica' : 'Dica'
            }</button>`
          : ''
      }
      ${
        solved
          ? `<button type="button" class="btn btn-primary" data-action="lesson-advance" data-index="${index}">${
              index + 1 >= total ? 'Ver resultado' : 'Próxima atividade'
            }</button>`
          : `<button type="button" class="btn btn-sm btn-ghost" data-action="lesson-reveal" data-index="${index}">Revelar resposta</button>`
      }
    </div>`;

  if (activity.kind === 'reorder') renderReorderPieces(activity, solved);
}

function renderLessonReview() {
  const host = document.getElementById('lessonReview');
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
      ${
        board?.consolidation_prompt
          ? `<p class="lesson-review-prompt">${escapeHtml(board.consolidation_prompt)}</p>`
          : ''
      }
      <section class="lesson-review-mistakes">
        <h3>Pontos para revisar</h3>
        ${
          state.lessonMistakes.length
            ? state.lessonMistakes
                .map(
                  (mistake) => `<article class="lesson-mistake">
                    <div class="lesson-mistake-text">
                      <strong>${escapeHtml(mistake.term)}</strong>
                      <span>${escapeHtml(mistake.translation || '')}</span>
                    </div>
                    <button type="button" class="btn btn-sm btn-ghost" data-action="lesson-save-card" data-index="${
                      mistake.index
                    }" ${mistake.saved ? 'disabled' : ''}>${
                      mistake.saved ? 'Salvo' : 'Salvar card'
                    }</button>
                  </article>`
                )
                .join('')
            : '<p class="lesson-note">Nenhum erro registrado nesta sessão.</p>'
        }
      </section>
      <div class="lesson-review-actions">
        <button type="button" class="btn btn-primary" data-action="reset-lesson" data-id="${
          module.id
        }">Refazer aula</button>
        <button type="button" class="btn btn-ghost" data-action="close-lesson">Voltar à trilha</button>
      </div>
    </article>`;
}

function renderLessonSnapshot(snapshot) {
  if (!snapshot) return;
  state.activeLesson = snapshot;
  state.lessonBoard = snapshot.board;
  state.lessonProgress = snapshot.progress || null;
  renderLessonBoard(snapshot.board, snapshot.module, snapshot.progress);
  renderLessonActivity();
  if (snapshot.xp != null) updateLessonXp(snapshot.xp);
}

async function startLesson(moduleId) {
  const data = await api(`/api/lessons/${moduleId}/start`, { method: 'POST' });
  resetLessonSessionState();
  renderLessonSnapshot(data);
}

async function openLesson(moduleId) {
  if (state.lessonLoading) return;
  const stage = document.getElementById('lessonStage');
  const path = document.getElementById('curriculumPath');
  const board = document.getElementById('lessonBoard');
  const activity = document.getElementById('lessonActivity');
  const review = document.getElementById('lessonReview');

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
    const needsStart = data.module.status !== 'completed' && !data.board;
    if (needsStart) {
      data = await api(`/api/lessons/${moduleId}/start`, { method: 'POST' });
    }
    state.lessonLoading = false;
    resetLessonSessionState();
    renderLessonSnapshot(data);
  } catch (error) {
    state.lessonLoading = false;
    board.innerHTML = `<div class="empty-state">
      <strong>Não foi possível abrir a aula</strong>
      <span>${escapeHtml(error.message)}</span>
    </div>`;
    toast(`Falha ao abrir a aula: ${error.message}`, 'error');
  }
}

function lessonCurrentIndex() {
  return Number(state.lessonProgress?.activity_index ?? 0);
}

function applyLessonResult(data, wasCompleted) {
  renderLessonSnapshot(data);
  if (data.xp_total != null) updateLessonXp(data.xp_total);
  if (data.xp != null) updateLessonXp(data.xp);
  if (data.next_module) {
    toast(`Próximo módulo desbloqueado: ${data.next_module.title}`, 'success');
  }
  if (data.completed && !wasCompleted) {
    toast('Aula concluída! Bom trabalho.', 'success');
    loadCurriculum(true);
  }
}

function recordLessonMistake(index, userAnswer, correctAnswer, explanationPt = '') {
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
  if (!term) return;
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

async function checkLessonAnswer(value) {
  const lesson = state.activeLesson;
  if (!lesson || state.lessonChecking) return;
  state.lessonChecking = true;
  const index = lessonCurrentIndex();
  const answer = String(value ?? '').trim();
  if (!answer) {
    toast('Escreva ou selecione uma resposta.', 'info');
    return;
  }
  const wasCompleted = lesson.module?.status === 'completed';

  try {
    const data = await api(`/api/lessons/${lesson.module.id}/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ activity_index: index, answer }),
    });
    state.lessonFeedback[index] = {
      correct: Boolean(data.correct),
      feedback: data.feedback || '',
      answer: data.answer || '',
      explanation_pt: data.explanation_pt || '',
      revealed: false,
    };
    if (data.correct) {
      state.lessonMistakes = state.lessonMistakes.filter((item) => item.index !== index);
      toast('Correto!', 'success');
    } else {
      recordLessonMistake(index, answer, data.answer, data.explanation_pt);
      toast('Quase! Veja o feedback e tente novamente.', 'info');
    }
    applyLessonResult(data, wasCompleted);
  } catch (error) {
    toast(`Não foi possível conferir: ${error.message}`, 'error');
  } finally {
    state.lessonChecking = false;
  }
}

async function revealLessonAnswer() {
  const lesson = state.activeLesson;
  if (!lesson) return;
  const index = lessonCurrentIndex();
  const wasCompleted = lesson.module?.status === 'completed';

  try {
    const data = await api(`/api/lessons/${lesson.module.id}/reveal`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ activity_index: index }),
    });
    state.lessonFeedback[index] = {
      correct: false,
      revealed: true,
      feedback: 'Resposta revelada. Revise e siga para a próxima.',
      answer: data.answer || '',
      explanation_pt: data.explanation_pt || '',
    };
    applyLessonResult(data, wasCompleted);
  } catch (error) {
    toast(`Não foi possível revelar: ${error.message}`, 'error');
  }
}

async function advanceLesson() {
  const lesson = state.activeLesson;
  if (!lesson) return;
  const index = lessonCurrentIndex();
  const wasCompleted = lesson.module?.status === 'completed';

  try {
    const data = await api(`/api/lessons/${lesson.module.id}/advance`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ activity_index: index }),
    });
    state.lessonReorder = [];
    state.lessonReorderIndex = -1;
    applyLessonResult(data, wasCompleted);
  } catch (error) {
    toast(`Não foi possível avançar: ${error.message}`, 'error');
  }
}

function checkLessonReorder() {
  const lesson = state.activeLesson;
  const board = state.lessonBoard;
  const index = lessonCurrentIndex();
  const activity = (board?.activities || [])[index];
  if (!activity || activity.kind !== 'reorder') return;
  const answer = state.lessonReorder
    .map((optionIndex) => activity.options?.[optionIndex] || '')
    .join(' ')
    .trim();
  checkLessonAnswer(answer);
}

async function loadLessonActivityAudio(index) {
  const lesson = state.activeLesson;
  if (!lesson) return;
  try {
    const data = await api(`/api/lessons/${lesson.module.id}/activity/${index}/audio`);
    playBase64Wav(data.audio_base64, 'Atividade');
  } catch (error) {
    toast(`Áudio indisponível: ${error.message}`, 'error');
  }
}

async function saveLessonCard(index) {
  const lesson = state.activeLesson;
  const mistake = state.lessonMistakes.find((item) => item.index === index);
  if (!lesson || !mistake) return;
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
  } catch (error) {
    toast(`Falha ao salvar flashcard: ${error.message}`, 'error');
  }
}

async function resetLessonPractice(moduleId) {
  if (!window.confirm('Refazer esta aula? O conteúdo é o mesmo; só o progresso das atividades será reiniciado.')) {
    return;
  }
  const board = document.getElementById('lessonBoard');
  const previous = board.innerHTML;
  board.innerHTML = '<div class="skeleton-card"></div>';
  try {
    const data = await api(`/api/lessons/${moduleId}/reset`, { method: 'POST' });
    resetLessonSessionState();
    renderLessonSnapshot(data);
    toast('Aula reiniciada.', 'success');
    loadCurriculum(true);
  } catch (error) {
    board.innerHTML = previous;
    toast(`Falha ao reiniciar: ${error.message}`, 'error');
  }
}

function closeLesson() {
  state.activeLesson = null;
  state.lessonBoard = null;
  state.lessonProgress = null;
  resetLessonSessionState();
  const stage = document.getElementById('lessonStage');
  const path = document.getElementById('curriculumPath');
  if (stage) stage.hidden = true;
  if (path) path.hidden = false;
  loadCurriculum(true);
}

/* --------------------------------------------------------------------------
   Memória
   -------------------------------------------------------------------------- */

function renderMemory(data) {
  const panel = document.getElementById('memoryPanel');
  if (!panel) return;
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
          <button type="button" class="icon-btn danger" data-action="delete-memory" data-id="${
            item.id
          }" aria-label="Excluir memória">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14M10 11v5M14 11v5"/>
            </svg>
          </button>
        </div>
        <p>${escapeHtml(item.content)}</p>
      </article>`;
    })
    .join('');

  panel.innerHTML = `${summaryHtml}<div class="memory-list">${
    itemsHtml || '<p class="muted">Nenhum fato lembrado ainda.</p>'
  }</div>`;
}

async function loadMemory() {
  const panel = document.getElementById('memoryPanel');
  if (!panel) return;
  panel.innerHTML = '<div class="skeleton-card"></div>';
  try {
    const data = await api(`/api/memory/${state.lang}`);
    state.memory = data;
    renderMemory(data);
  } catch (error) {
    panel.innerHTML = `<div class="empty-state empty-wide">
      <strong>Não foi possível carregar a memória</strong>
      <span class="mono">${escapeHtml(error.message)}</span>
    </div>`;
    toast(`Falha ao carregar a memória: ${error.message}`, 'error');
  }
}

async function refreshMemory() {
  const button = document.getElementById('refreshMemoryBtn');
  if (!button) return;
  button.disabled = true;
  button.textContent = 'Atualizando…';
  try {
    const data = await api(`/api/memory/${state.lang}/refresh`, { method: 'POST' });
    renderMemory(data);
    toast('Memória atualizada.', 'success');
  } catch (error) {
    toast(`Falha ao atualizar a memória: ${error.message}`, 'error');
  } finally {
    button.disabled = false;
    button.textContent = 'Atualizar';
  }
}

async function clearMemory() {
  if (!window.confirm('Apagar toda a memória deste idioma?')) return;
  try {
    await api(`/api/memory/${state.lang}`, { method: 'DELETE' });
    await loadMemory();
    toast('Memória apagada.', 'info');
  } catch (error) {
    toast(`Falha ao apagar a memória: ${error.message}`, 'error');
  }
}

async function deleteMemory(id, button) {
  button.disabled = true;
  try {
    await api(`/api/memory/${state.lang}/${id}`, { method: 'DELETE' });
    await loadMemory();
    toast('Memória removida.', 'info');
  } catch (error) {
    button.disabled = false;
    toast(`Falha ao remover a memória: ${error.message}`, 'error');
  }
}

/* --------------------------------------------------------------------------
   Gravação de voz
   -------------------------------------------------------------------------- */

function encodeWAV(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeString = (offset, str) => {
    for (let i = 0; i < str.length; i += 1) view.setUint8(offset + i, str.charCodeAt(i));
  };

  writeString(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeString(8, 'WAVE');
  writeString(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, 'data');
  view.setUint32(40, samples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i += 1, offset += 2) {
    const sample = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
  }

  return new Blob([view], { type: 'audio/wav' });
}

function recordingElements() {
  return {
    mic: document.getElementById('micBtn'),
    label: document.getElementById('micLabel'),
    input: document.getElementById('textInput'),
    send: document.getElementById('sendBtn'),
  };
}

function resetRecordingUI() {
  const { mic, label, input, send } = recordingElements();
  if (!mic) return;
  mic.classList.remove('is-recording');
  mic.setAttribute('aria-pressed', 'false');
  mic.disabled = false;
  label.textContent = 'Falar';
  if (input) input.disabled = false;
  if (send) send.disabled = false;
}

async function toggleRecording(target = 'chat') {
  if (state.recording) {
    await stopRecording();
    return;
  }
  state.recordingTarget = target;
  const { mic, label, input, send } = recordingElements();
  if (!mic) return;

  try {
    micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    audioContext = new AudioContext({ sampleRate: 16000 });
    const source = audioContext.createMediaStreamSource(micStream);
    scriptProcessor = audioContext.createScriptProcessor(4096, 1, 1);
    pcmChunks = [];

    scriptProcessor.onaudioprocess = (event) => {
      pcmChunks.push(new Float32Array(event.inputBuffer.getChannelData(0)));
    };

    source.connect(scriptProcessor);
    scriptProcessor.connect(audioContext.destination);

    state.recording = true;
    mic.classList.add('is-recording');
    mic.setAttribute('aria-pressed', 'true');
    label.textContent = 'Parar';
    if (input) input.disabled = true;
    if (send) send.disabled = true;
  } catch (_) {
    toast('Não foi possível acessar o microfone. Verifique as permissões do navegador.', 'error');
    resetRecordingUI();
  }
}

async function stopRecording() {
  if (!state.recording) return;

  const { mic, label } = recordingElements();

  scriptProcessor.disconnect();
  micStream.getTracks().forEach((track) => track.stop());

  const totalLength = pcmChunks.reduce((acc, chunk) => acc + chunk.length, 0);
  const merged = new Float32Array(totalLength);
  let offset = 0;
  for (const chunk of pcmChunks) {
    merged.set(chunk, offset);
    offset += chunk.length;
  }

  const sampleRate = audioContext.sampleRate;
  await audioContext.close();

  state.recording = false;
  mic.classList.remove('is-recording');
  mic.setAttribute('aria-pressed', 'false');
  label.textContent = 'Transcrevendo…';
  mic.disabled = true;

  if (!totalLength) {
    toast('Nada foi gravado. Tente novamente.', 'info');
    resetRecordingUI();
    return;
  }

  const wavBlob = encodeWAV(merged, sampleRate);

  try {
    const formData = new FormData();
    formData.append('lang', state.lang);
    formData.append('history', JSON.stringify(state.history));
    formData.append('audio', wavBlob, 'speech.wav');

    const data = await api('/api/audio', { method: 'POST', body: formData });

    if (data.empty) {
      toast('Não entendi o áudio. Tente falar mais perto do microfone.', 'info');
      return;
    }

    appendMessage('user', data.user_text);
    state.history.push({ role: 'user', content: data.user_text });
    state.history.push({ role: 'assistant', content: data.tutor.spoken_reply });
    appendMessage('assistant', data.tutor.spoken_reply, data.tutor, data.audio_base64, {
      wrongText: data.user_text,
    });
    playBase64Wav(data.audio_base64, 'Resposta do tutor');
  } catch (error) {
    toast(`Falha ao transcrever: ${error.message}`, 'error');
  } finally {
    resetRecordingUI();
  }
}

/* --------------------------------------------------------------------------
   Leitura
   -------------------------------------------------------------------------- */

async function generateReading() {
  const btn = document.getElementById('btnGenRead');
  const topic = document.getElementById('readTopic').value;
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
  } catch (error) {
    toast(`Falha ao gerar leitura: ${error.message}`, 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = 'Gerar texto';
  }
}

function renderReading(data) {
  const result = document.getElementById('readingResult');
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

const translationCache = new Map();

function selectionScopeFor(node) {
  const element = node && node.nodeType === Node.TEXT_NODE ? node.parentElement : node;
  if (!element || !element.closest) return null;
  if (element.closest('input, textarea, select, button, a, #selectionPopover')) return null;
  return element.closest('.reading-passage, .bubble, .correction, .lesson-board');
}

function selectionContextFor(scope, term = '') {
  if (!scope) return '';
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

function selectionMetaFor(scope, term = '') {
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

function handlePassageSelection() {
  const selection = window.getSelection();
  if (!selection || selection.rangeCount === 0 || selection.isCollapsed) return;

  const range = selection.getRangeAt(0);
  const container = range.commonAncestorContainer;
  const scope = selectionScopeFor(container);
  if (!scope) return;

  const term = selection.toString().replace(/\s+/g, ' ').trim();
  if (!term || term.length > 160) return;

  openSelectionPopover(term, range.getBoundingClientRect(), scope);
}

function openSelectionPopover(term, rect, scope) {
  const popover = document.getElementById('selectionPopover');
  const termEl = document.getElementById('selectionTerm');
  const input = document.getElementById('selectionTranslation');
  if (!popover) return;

  if (state.pendingSelection && state.pendingSelection.term === term && !popover.hidden) {
    positionSelectionPopover(popover, rect);
    return;
  }

  const meta = selectionMetaFor(scope, term);
  const sourceEl = document.getElementById('selectionSource');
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
  if (sourceEl) sourceEl.textContent = cached ? (match ? 'Vocabulário do texto' : 'Cache local') : 'Buscando no dicionário…';

  popover.hidden = false;
  positionSelectionPopover(popover, rect);
  input.focus();

  if (!cached) translateSelection(term, cacheKey);
}

function positionSelectionPopover(popover, rect) {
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

async function translateSelection(term, cacheKey) {
  const input = document.getElementById('selectionTranslation');
  const pending = state.pendingSelection;
  if (!pending) return;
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
      const sourceEl = document.getElementById('selectionSource');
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
  } catch (error) {
    if (state.pendingSelection && state.pendingSelection.term === term) {
      input.placeholder = 'IA indisponível — escreva a tradução';
      const sourceEl = document.getElementById('selectionSource');
      if (sourceEl) sourceEl.textContent = 'Não encontrada — edite manualmente';
      toast('Não foi possível traduzir automaticamente. Edite a tradução manualmente.', 'info');
    }
  } finally {
    input.classList.remove('is-loading');
  }
}

function speakSelection() {
  if (state.pendingSelection) readAloud(state.pendingSelection.term);
}

async function saveSelection() {
  const pending = state.pendingSelection;
  const input = document.getElementById('selectionTranslation');
  if (!pending) return;

  const translation = input.value.trim();
  if (!translation) {
    toast('Informe a tradução do card.', 'info');
    input.focus();
    return;
  }

  const button = document.querySelector('[data-action="save-selection"]');
  if (button) button.disabled = true;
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
    if (!document.getElementById('view-flashcards').hidden) loadFlashcards();
  } catch (error) {
    if (button) button.disabled = false;
    toast(`Não foi possível salvar o card: ${error.message}`, 'error');
  }
}

async function translateMessage(button, text, host) {
  const existing = host.querySelector('.bubble-translation');
  if (existing) {
    existing.hidden = !existing.hidden;
    return;
  }

  const original = button.textContent;
  button.disabled = true;
  button.textContent = 'Traduzindo…';
  try {
    const data = await api('/api/translate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang: state.lang, term: text, context: '', mode: 'text' }),
    });
    const note = document.createElement('p');
    note.className = 'bubble-translation';
    note.textContent = data.translation;
    host.appendChild(note);
  } catch (error) {
    toast(`Não foi possível traduzir a mensagem: ${error.message}`, 'error');
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

function closeSelectionPopover() {
  const popover = document.getElementById('selectionPopover');
  if (popover) popover.hidden = true;
  state.pendingSelection = null;
  const selection = window.getSelection();
  if (selection) selection.removeAllRanges();
}

async function saveSingleVocab(index, button) {
  if (!state.currentReading) return;
  const item = state.currentReading.reading.key_vocabulary[index];
  if (!item) return;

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
  } catch (error) {
    button.disabled = false;
    toast(`Não foi possível salvar o card: ${error.message}`, 'error');
  }
}

async function saveAllVocab(button) {
  if (!state.currentReading) return;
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
      const cardButton = document.querySelector(
        `[data-action="save-vocab"][data-index="${index}"]`
      );
      if (cardButton) {
        cardButton.textContent = 'Salvo';
        cardButton.disabled = true;
        cardButton.classList.remove('btn-primary');
        cardButton.classList.add('is-saved');
      }
    }
    button.textContent = 'Todos salvos';
    toast('Vocabulário salvo nos flashcards.', 'success');
  } catch (error) {
    button.disabled = false;
    button.textContent = 'Salvar todos';
    toast(`Falha ao salvar vocabulário: ${error.message}`, 'error');
  }
}

async function submitReadingAnswer(button) {
  if (!state.currentReading) return;
  const input = document.getElementById('readingAnswerInput');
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
  } catch (error) {
    toast(`Falha ao avaliar: ${error.message}`, 'error');
  } finally {
    button.disabled = false;
    button.textContent = 'Responder';
  }
}

function renderReadingFeedback(data) {
  const feedback = document.getElementById('readingFeedback');
  if (!feedback) return;

  const correction =
    data.tutor.has_error && data.tutor.corrected_sentence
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

function flashcardTemplate(card) {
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

function cardIsDue(card) {
  if (!card.next_review_at) return true;
  const due = new Date(card.next_review_at);
  return Number.isNaN(due.getTime()) || due.getTime() <= Date.now();
}

async function loadFlashcards() {
  const grid = document.getElementById('flashcardsGrid');
  const counter = document.getElementById('cardsCount');
  const dueCounter = document.getElementById('dueCount');
  grid.innerHTML = '<div class="skeleton-card"></div><div class="skeleton-card"></div>';

  try {
    const data = await api(`/api/flashcards/${state.lang}`);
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
      return;
    }

    grid.innerHTML = data.cards.map(flashcardTemplate).join('');
  } catch (error) {
    grid.innerHTML =
      '<div class="empty-state empty-wide"><strong>Não foi possível carregar os flashcards</strong></div>';
    toast(error.message, 'error');
  }
}

async function gradeCard(id, grade, button) {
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
  } catch (error) {
    button.disabled = false;
    toast(`Falha ao atualizar o card: ${error.message}`, 'error');
  }
}

async function deleteCard(id, button) {
  if (!window.confirm('Excluir este flashcard?')) return;
  button.disabled = true;
  try {
    await api(`/api/flashcards/${id}`, { method: 'DELETE' });
    toast('Flashcard excluído.', 'info');
    await loadFlashcards();
  } catch (error) {
    button.disabled = false;
    toast(`Falha ao excluir: ${error.message}`, 'error');
  }
}

/* ----- Editar / criar flashcard ----- */

function openFlashcardEditor(card) {
  const overlay = document.getElementById('flashcardEditor');
  if (!overlay) return;
  state.editingCardId = card ? card.id : null;
  document.getElementById('flashcardEditorTitle').textContent = card ? 'Editar flashcard' : 'Novo flashcard';
  document.getElementById('flashcardTerm').value = card?.term || '';
  document.getElementById('flashcardTranslation').value = card?.translation || '';
  document.getElementById('flashcardContext').value = card?.context_title || '';
  document.getElementById('flashcardLevel').value = card?.level || state.level || 'B1';
  overlay.hidden = false;
  document.getElementById('flashcardTerm').focus();
}

function closeFlashcardEditor() {
  const overlay = document.getElementById('flashcardEditor');
  if (overlay) overlay.hidden = true;
  state.editingCardId = null;
}

async function saveFlashcardEditor(button) {
  const term = document.getElementById('flashcardTerm').value.trim();
  const translation = document.getElementById('flashcardTranslation').value.trim();
  if (!term || !translation) {
    toast('Informe termo e tradução.', 'info');
    return;
  }
  const payload = {
    lang: state.lang,
    level: document.getElementById('flashcardLevel').value,
    term,
    translation,
    context_title: document.getElementById('flashcardContext').value.trim(),
  };
  if (button) button.disabled = true;
  try {
    if (state.editingCardId) {
      await api(`/api/flashcards/${state.editingCardId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      toast('Flashcard atualizado.', 'success');
    } else {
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
  } catch (error) {
    toast(`Não foi possível salvar o card: ${error.message}`, 'error');
  } finally {
    if (button) button.disabled = false;
  }
}

/* ----- Sessão de treino ----- */

const STUDY_MODE_META = {
  term: { tag: 'TERMO', label: 'Termo → tradução' },
  translation: { tag: 'TRADUÇÃO', label: 'Tradução → termo' },
  audio: { tag: 'ÁUDIO', label: 'Ouvir → termo' },
};

function normalizeAnswer(value) {
  return String(value ?? '')
    .toLowerCase()
    .replaceAll('ñ', '\ue000')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replaceAll('\ue000', 'ñ')
    .replace(/[^\p{L}\p{N}\s]/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function startStudy() {
  const cards = state.flashcards || [];
  if (!cards.length) {
    toast('Crie alguns flashcards primeiro.', 'info');
    return;
  }

  const mode = document.getElementById('studyMode').value || 'term';
  const ordered = [...cards]
    .map((card) => ({
      card,
      due: cardIsDue(card) ? 0 : 1,
      mastery: card.mastered_count || 0,
      lapses: card.lapses || 0,
    }))
    .sort((a, b) => a.due - b.due || a.mastery - b.mastery || b.lapses - a.lapses)
    .slice(0, 20)
    .map((item) => item.card);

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

  document.getElementById('flashcardsGrid').hidden = true;
  document.getElementById('studyStage').hidden = false;
  renderStudyCard();
}

function exitStudy() {
  state.study.active = false;
  const stage = document.getElementById('studyStage');
  if (stage) {
    stage.hidden = true;
    stage.innerHTML = '';
  }
  document.getElementById('flashcardsGrid').hidden = false;
  loadFlashcards();
}

function renderStudyCard() {
  const stage = document.getElementById('studyStage');
  const study = state.study;
  if (!stage || !study.active) return;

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
  } else if (study.mode === 'translation') {
    prompt = `<span class="study-term">${escapeHtml(card.translation)}</span>`;
    inputBlock = study.revealed
      ? ''
      : `<input id="studyAnswer" class="text-input study-input" type="text" autocomplete="off"
                placeholder="Escreva o termo no idioma alvo..." />`;
  } else {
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

  const input = document.getElementById('studyAnswer');
  if (input) {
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

function revealStudy() {
  state.study.revealed = true;
  state.study.answered = null;
  renderStudyCard();
}

function checkStudy() {
  const study = state.study;
  const card = study.queue[study.index];
  const input = document.getElementById('studyAnswer');
  const answer = input ? input.value.trim() : '';
  if (!answer) {
    toast('Escreva sua resposta.', 'info');
    if (input) input.focus();
    return;
  }
  study.userAnswer = answer;
  study.answered = normalizeAnswer(answer) === normalizeAnswer(card.term);
  study.revealed = true;
  renderStudyCard();
}

async function gradeStudyCard(grade, button) {
  const study = state.study;
  const card = study.queue[study.index];
  if (!card) return;
  if (button) button.disabled = true;
  try {
    await api(`/api/flashcards/${card.id}/grade`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ grade }),
    });
    if (grade === 'again') card.mastered_count = 0;
    else if (grade === 'hard') card.mastered_count = Math.max(0, (card.mastered_count || 0) - 1);
    else card.mastered_count = (card.mastered_count || 0) + 1;

    study.results[grade] = (study.results[grade] || 0) + 1;
    study.index += 1;
    study.revealed = false;
    study.answered = null;
    study.userAnswer = '';
    renderStudyCard();
  } catch (error) {
    if (button) button.disabled = false;
    toast(`Falha ao atualizar o card: ${error.message}`, 'error');
  }
}

function renderStudySummary() {
  const stage = document.getElementById('studyStage');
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

async function restartStudy() {
  await loadFlashcards();
  startStudy();
}

/* --------------------------------------------------------------------------
   Revisão
   -------------------------------------------------------------------------- */

function reviewTemplate(item) {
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
        <button type="button" class="btn btn-sm btn-ghost" data-action="speak" data-text="${escapeHtml(
          item.corrected
        )}">Ouvir</button>
        <button type="button" class="btn btn-sm btn-primary" data-action="mark-review" data-id="${item.id}">Marcar revisado</button>
      </div>
    </article>`;
}

async function loadReviews() {
  const list = document.getElementById('reviewList');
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
  } catch (error) {
    list.innerHTML =
      '<div class="empty-state"><strong>Não foi possível carregar a revisão</strong></div>';
    toast(error.message, 'error');
  }
}

async function markReviewDone(id, button) {
  button.disabled = true;
  try {
    await api(`/api/review/${id}/done`, { method: 'POST' });
    toast('Revisão registrada.', 'success');
    await loadReviews();
  } catch (error) {
    button.disabled = false;
    toast(`Falha ao registrar revisão: ${error.message}`, 'error');
  }
}

/* --------------------------------------------------------------------------
   Progresso
   -------------------------------------------------------------------------- */

function statsTemplate(code, stats, name) {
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
        .map(
          (topic) => `
        <div class="topic-row">
          <span>${escapeHtml(topic.topic)}</span>
          <span class="mono">${topic.count}x</span>
          <div class="topic-bar"><span style="width:${Math.round((topic.count / max) * 100)}%"></span></div>
        </div>`
        )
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

async function loadStats() {
  const grid = document.getElementById('statsGrid');
  grid.innerHTML = '<div class="skeleton-card"></div><div class="skeleton-card"></div>';

  try {
    const data = await api('/api/stats');
    grid.innerHTML = ['en', 'es']
      .map((code) => statsTemplate(code, data[code], LANG_NAMES[code]))
      .join('');
  } catch (error) {
    grid.innerHTML =
      '<div class="empty-state empty-wide"><strong>Não foi possível carregar o progresso</strong></div>';
    toast(error.message, 'error');
  }
}

/* --------------------------------------------------------------------------
   Navegação e controles
   -------------------------------------------------------------------------- */

function showTab(tab) {
  document.querySelectorAll('.tab').forEach((button) => {
    const active = button.dataset.tab === tab;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-selected', String(active));
  });

  if (window.history && window.history.replaceState) {
    window.history.replaceState(null, '', `#${tab}`);
  }

  document.querySelectorAll('.view').forEach((view) => {
    const active = view.id === `view-${tab}`;
    view.hidden = !active;
    view.classList.toggle('is-active', active);
  });

  if (tab === 'lesson') loadCurriculum();
  if (tab === 'flashcards') loadFlashcards();
  if (tab === 'review') loadReviews();
  if (tab === 'stats') {
    loadStats();
    loadMemory();
  }
  if (tab === 'chat') {
    const box = document.getElementById('chatBox');
    box.scrollTop = box.scrollHeight;
  }
}

function clearLessonStage() {
  state.activeLesson = null;
  state.lessonBoard = null;
  state.lessonProgress = null;
  resetLessonSessionState();
  const stage = document.getElementById('lessonStage');
  const path = document.getElementById('curriculumPath');
  if (stage) stage.hidden = true;
  if (path) path.hidden = false;
}

function reloadCurriculumTab() {
  clearLessonStage();
  loadCurriculum();
}

async function onLanguageChange() {
  state.lang = document.getElementById('langSelect').value;
  state.memory = null;
  if (state.study.active) {
    state.study.active = false;
    const stage = document.getElementById('studyStage');
    if (stage) stage.hidden = true;
    document.getElementById('flashcardsGrid').hidden = false;
  }
  clearLessonStage();
  stopAudio();
  await initSession();

  if (!document.getElementById('view-lesson').hidden) loadCurriculum();
  if (!document.getElementById('view-flashcards').hidden) loadFlashcards();
  if (!document.getElementById('view-review').hidden) loadReviews();
  if (!document.getElementById('view-stats').hidden) {
    loadStats();
    loadMemory();
  }
}

async function onLevelChange() {
  const level = document.getElementById('levelSelect').value;
  try {
    await api('/api/level', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang: state.lang, level }),
    });
    state.level = level;
    clearLessonStage();
    updateChatMeta();
    await initSession();
    if (!document.getElementById('view-lesson').hidden) loadCurriculum();
    if (!document.getElementById('view-stats').hidden) loadStats();
    toast(`Nível atualizado para ${level}.`, 'success');
  } catch (error) {
    toast(`Falha ao atualizar o nível: ${error.message}`, 'error');
  }
}

async function onScenarioChange() {
  const scenario = document.getElementById('scenarioSelect').value;
  try {
    await api('/api/scenario', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang: state.lang, scenario }),
    });
    state.scenario = scenario;
    updateChatMeta();
    await initSession();
    toast('Cenário atualizado.', 'success');
  } catch (error) {
    toast(`Falha ao atualizar o cenário: ${error.message}`, 'error');
  }
}

async function resetConversation() {
  if (!window.confirm('Salvar a memória deste papo e iniciar uma nova conversa?')) return;
  const button = document.getElementById('resetBtn');
  button.disabled = true;
  button.textContent = 'Salvando…';

  try {
    await api(`/api/chat/reset/${state.lang}`, { method: 'POST' });
    toast('Novo papo iniciado.', 'success');
    await initSession();
  } catch (error) {
    toast(`Falha ao reiniciar: ${error.message}`, 'error');
  } finally {
    button.disabled = false;
    button.textContent = 'Novo papo';
  }
}

/* --------------------------------------------------------------------------
   Ações delegadas
   -------------------------------------------------------------------------- */

function handleActionClick(event) {
  const button = event.target.closest('[data-action]');
  if (!button) return;

  switch (button.dataset.action) {
    case 'speak':
      readAloud(button.dataset.text || '');
      break;
    case 'play-reading-text':
      if (state.currentReading) readAloud(state.currentReading.reading.text);
      break;
    case 'play-reading-question':
      if (state.currentReading) {
        playBase64Wav(state.currentReading.question_audio_base64, 'Pergunta de compreensão');
      }
      break;
    case 'play-feedback':
      playBase64Wav(state.lastFeedbackAudio, 'Feedback do tutor');
      break;
    case 'save-vocab':
      saveSingleVocab(Number(button.dataset.index), button);
      break;
    case 'save-all-vocab':
      saveAllVocab(button);
      break;
    case 'flip-card': {
      const card = button.closest('.flashcard');
      if (card) {
        card.classList.toggle('is-flipped');
        button.setAttribute('aria-expanded', String(card.classList.contains('is-flipped')));
      }
      break;
    }
    case 'grade-card':
      gradeCard(Number(button.dataset.id), button.dataset.grade, button);
      break;
    case 'delete-card':
      deleteCard(Number(button.dataset.id), button);
      break;
    case 'edit-card': {
      const card = (state.flashcards || []).find((item) => item.id === Number(button.dataset.id));
      openFlashcardEditor(card || null);
      break;
    }
    case 'create-card':
      openFlashcardEditor(null);
      break;
    case 'close-flashcard-editor':
      closeFlashcardEditor();
      break;
    case 'speak-flashcard-editor':
      readAloud(document.getElementById('flashcardTerm')?.value || '');
      break;
    case 'mark-review':
      markReviewDone(Number(button.dataset.id), button);
      break;
    case 'open-module':
      openLesson(Number(button.dataset.id));
      break;
    case 'close-lesson':
      closeLesson();
      break;
    case 'reset-lesson':
      resetLessonPractice(Number(button.dataset.id));
      break;
    case 'lesson-answer-choice':
      checkLessonAnswer(button.dataset.value || '');
      break;
    case 'lesson-answer-submit':
      checkLessonAnswer(document.getElementById('lessonAnswerInput')?.value || '');
      break;
    case 'lesson-check-reorder':
      checkLessonReorder();
      break;
    case 'lesson-reveal':
      revealLessonAnswer();
      break;
    case 'lesson-advance':
      advanceLesson();
      break;
    case 'lesson-toggle-hint': {
      const hintIndex = Number(button.dataset.index);
      if (state.lessonHints.has(hintIndex)) {
        state.lessonHints.delete(hintIndex);
      } else {
        state.lessonHints.add(hintIndex);
      }
      renderLessonActivity();
      break;
    }
    case 'lesson-reorder-add': {
      const optionIndex = Number(button.dataset.index);
      if (!state.lessonReorder.includes(optionIndex)) {
        state.lessonReorder.push(optionIndex);
      }
      const activity = (state.lessonBoard?.activities || [])[lessonCurrentIndex()];
      if (activity) renderReorderPieces(activity, false);
      break;
    }
    case 'lesson-reorder-remove': {
      const optionIndex = Number(button.dataset.index);
      state.lessonReorder = state.lessonReorder.filter((item) => item !== optionIndex);
      const activity = (state.lessonBoard?.activities || [])[lessonCurrentIndex()];
      if (activity) renderReorderPieces(activity, false);
      break;
    }
    case 'lesson-reorder-clear':
      state.lessonReorder = [];
      renderLessonActivity();
      break;
    case 'lesson-listen':
      loadLessonActivityAudio(Number(button.dataset.index));
      break;
    case 'lesson-save-card':
      saveLessonCard(Number(button.dataset.index));
      break;
    case 'delete-memory':
      deleteMemory(Number(button.dataset.id), button);
      break;
    case 'close-selection':
      closeSelectionPopover();
      break;
    case 'speak-selection':
      speakSelection();
      break;
    case 'save-selection':
      saveSelection();
      break;
    case 'reveal-study':
      revealStudy();
      break;
    case 'check-study':
      checkStudy();
      break;
    case 'speak-study': {
      const card = state.study.queue[state.study.index];
      if (card) readAloud(card.term);
      break;
    }
    case 'grade-study':
      gradeStudyCard(button.dataset.grade, button);
      break;
    case 'exit-study':
      exitStudy();
      break;
    case 'restart-study':
      restartStudy();
      break;
    default:
      break;
  }
}

/* --------------------------------------------------------------------------
   Inicialização
   -------------------------------------------------------------------------- */

function init() {
  document.querySelectorAll('.tab').forEach((button) => {
    button.addEventListener('click', () => showTab(button.dataset.tab));
  });

  document.getElementById('langSelect').addEventListener('change', onLanguageChange);
  document.getElementById('levelSelect').addEventListener('change', onLevelChange);
  document.getElementById('scenarioSelect').addEventListener('change', onScenarioChange);
  document.getElementById('resetBtn').addEventListener('click', resetConversation);

  document.getElementById('composer').addEventListener('submit', (event) => {
    event.preventDefault();
    sendText();
  });
  document.getElementById('micBtn').addEventListener('click', () => toggleRecording('chat'));

  document.getElementById('refreshMemoryBtn').addEventListener('click', refreshMemory);
  document.getElementById('clearMemoryBtn').addEventListener('click', clearMemory);

  document.getElementById('readingForm').addEventListener('submit', (event) => {
    event.preventDefault();
    generateReading();
  });

  document.addEventListener('submit', (event) => {
    if (event.target.id === 'readingAnswerForm') {
      event.preventDefault();
      submitReadingAnswer(document.getElementById('btnAnsRead'));
    }
    if (event.target.id === 'lessonAnswerForm') {
      event.preventDefault();
      checkLessonAnswer(document.getElementById('lessonAnswerInput')?.value || '');
    }
    if (event.target.id === 'flashcardEditorForm') {
      event.preventDefault();
      saveFlashcardEditor(document.getElementById('flashcardSaveBtn'));
    }
  });

  document.getElementById('stopAudioBtn').addEventListener('click', stopAudio);
  document.getElementById('rateBtn').addEventListener('click', toggleRate);

  document.getElementById('startStudyBtn').addEventListener('click', startStudy);

  document.addEventListener('mouseup', (event) => {
    if (event.target.closest && event.target.closest('#selectionPopover')) return;
    setTimeout(handlePassageSelection, 0);
  });
  document.addEventListener('touchend', (event) => {
    if (event.target.closest && event.target.closest('#selectionPopover')) return;
    setTimeout(handlePassageSelection, 30);
  });
  document.addEventListener('pointerdown', (event) => {
    const popover = document.getElementById('selectionPopover');
    if (!popover || popover.hidden) return;
    if (event.target.closest && event.target.closest('#selectionPopover')) return;
    if (selectionScopeFor(event.target)) return;
    closeSelectionPopover();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      closeSelectionPopover();
      closeFlashcardEditor();
    }
  });
  window.addEventListener('scroll', () => {
    const popover = document.getElementById('selectionPopover');
    if (popover && !popover.hidden) closeSelectionPopover();
  }, true);

  document.addEventListener('click', handleActionClick);

  window.addEventListener('hashchange', () => {
    const tab = window.location.hash.replace('#', '');
    if (['chat', 'lesson', 'read', 'flashcards', 'review', 'stats'].includes(tab)) {
      showTab(tab);
    }
  });

  updateChatMeta();
  updateRateLabel();
  initSession();

  const initialTab = window.location.hash.replace('#', '');
  if (['chat', 'lesson', 'read', 'flashcards', 'review', 'stats'].includes(initialTab)) {
    showTab(initialTab);
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
