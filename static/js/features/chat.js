// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { playBase64Wav } from '../core/audio.js';
import { SCENARIO_META } from '../core/constants.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';
export function appendMessage(role, text, correction = null, audioBase64 = null, options = {}) {
    const box = $('chatBox');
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
export function showTyping() {
    const box = $('chatBox');
    const wrapper = document.createElement('div');
    wrapper.id = 'typingIndicator';
    wrapper.className = 'msg msg-tutor';
    wrapper.innerHTML =
        '<div class="bubble bubble-tutor"><div class="typing" aria-label="Tutor digitando"><span></span><span></span><span></span></div></div>';
    box.appendChild(wrapper);
    box.scrollTop = box.scrollHeight;
}
export function hideTyping() {
    const node = document.getElementById('typingIndicator');
    if (node)
        node.remove();
}
export function updateChatMeta() {
    const tag = $('chatScenarioTag');
    const hint = $('chatLevelHint');
    if (tag)
        tag.textContent = (SCENARIO_META[state.scenario] || SCENARIO_META.daily).tag;
    if (hint)
        hint.textContent = `Nível ${state.level}`;
}
let sessionSeq = 0;
let sendSeq = 0;
let sessionLoading = false;
let composerBusy = false;
function applyComposerState() {
    const input = document.getElementById('textInput');
    const send = document.getElementById('sendBtn');
    const mic = document.getElementById('micBtn');
    if (!input || !send || !mic)
        return;
    const busy = composerBusy || sessionLoading;
    input.disabled = busy || state.recording;
    send.disabled = busy || state.recording;
    mic.disabled = busy;
    send.textContent = composerBusy ? 'Enviando…' : 'Enviar';
}
export function setComposerBusy(busy) {
    composerBusy = Boolean(busy);
    applyComposerState();
}
export async function initSession() {
    const box = $('chatBox');
    const seq = ++sessionSeq;
    const lang = state.lang;
    sendSeq += 1;
    composerBusy = false;
    sessionLoading = true;
    hideTyping();
    applyComposerState();
    box.innerHTML =
        '<div class="chat-loading"><div class="skeleton-line"></div><div class="skeleton-line"></div><div class="skeleton-line"></div></div>';
    state.history = [];
    try {
        const data = await api(`/api/init/${lang}`);
        if (seq !== sessionSeq || lang !== state.lang)
            return;
        state.level = data.level;
        state.scenario = data.scenario;
        $('levelSelect').value = data.level;
        $('scenarioSelect').value = data.scenario;
        updateChatMeta();
        box.innerHTML = '';
        let lastUserText = '';
        data.history.forEach((message, index) => {
            const isLast = index === data.history.length - 1;
            if (message.role === 'user')
                lastUserText = message.content;
            appendMessage(message.role, message.content, message.correction, isLast ? data.audio_base64 : null, { wrongText: message.role === 'assistant' ? lastUserText : '' });
            state.history.push({ role: message.role, content: message.content });
        });
        if (data.audio_base64) {
            playBase64Wav(data.audio_base64, 'Abertura do tutor', { silent: true });
        }
    }
    catch (error) {
        if (seq !== sessionSeq || lang !== state.lang)
            return;
        box.innerHTML = `<div class="empty-state"><strong>Não foi possível carregar a sessão</strong><span>Verifique se o servidor e o Ollama estão rodando.</span><span class="mono">${escapeHtml(error.message)}</span></div>`;
        toast('Falha ao iniciar a sessão.', 'error');
    }
    finally {
        if (seq === sessionSeq) {
            sessionLoading = false;
            applyComposerState();
        }
    }
}
export async function sendText() {
    if (sessionLoading || composerBusy)
        return;
    const input = $('textInput');
    const message = input.value.trim();
    if (!message)
        return;
    if (state.recording) {
        toast('Pare a gravação antes de enviar texto.', 'info');
        return;
    }
    const seq = ++sendSeq;
    const lang = state.lang;
    const session = sessionSeq;
    const box = $('chatBox');
    const historyRef = state.history;
    const current = () => seq === sendSeq && lang === state.lang && session === sessionSeq && historyRef === state.history;
    input.value = '';
    appendMessage('user', message);
    const optimistic = box.lastElementChild;
    state.history.push({ role: 'user', content: message });
    showTyping();
    setComposerBusy(true);
    try {
        const data = await api('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ lang, message, history: state.history }),
        });
        if (!current())
            return;
        hideTyping();
        state.history.push({ role: 'assistant', content: data.tutor.spoken_reply });
        appendMessage('assistant', data.tutor.spoken_reply, data.tutor, data.audio_base64, {
            wrongText: message,
        });
        playBase64Wav(data.audio_base64, 'Resposta do tutor');
    }
    catch (error) {
        if (!current())
            return;
        hideTyping();
        if (optimistic && optimistic.isConnected)
            optimistic.remove();
        if (historyRef.length && historyRef[historyRef.length - 1]?.role === 'user') {
            historyRef.pop();
        }
        if (!input.value.trim())
            input.value = message;
        toast(`Não foi possível enviar: ${error.message}`, 'error');
    }
    finally {
        if (current()) {
            setComposerBusy(false);
            input.focus();
        }
    }
}
/* --------------------------------------------------------------------------
   Modo Professor
   -------------------------------------------------------------------------- */
export async function translateMessage(button, text, host) {
    const existing = host.querySelector('.bubble-translation');
    if (existing) {
        existing.hidden = !existing.hidden;
        return;
    }
    const lang = state.lang;
    const original = button.textContent;
    button.disabled = true;
    button.textContent = 'Traduzindo…';
    try {
        const data = await api('/api/translate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ lang, term: text, context: '', mode: 'text' }),
        });
        if (!host.isConnected || lang !== state.lang)
            return;
        const note = document.createElement('p');
        note.className = 'bubble-translation';
        note.textContent = data.translation;
        host.appendChild(note);
    }
    catch (error) {
        if (!host.isConnected || lang !== state.lang)
            return;
        toast(`Não foi possível traduzir a mensagem: ${error.message}`, 'error');
    }
    finally {
        if (button.isConnected && lang === state.lang) {
            button.disabled = false;
            button.textContent = original;
        }
    }
}
