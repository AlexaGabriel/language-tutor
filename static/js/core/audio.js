// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from '../components/Toast.js';
import { appendMessage } from '../features/chat.js';
import { api } from './api.js';
import { $ } from './dom.js';
import { state } from './state.js';
// Estado do áudio/gravação (playback + microfone); carregamento lazy mantido
// no backend — aqui só tocamos WebAudio/MediaRecorder do navegador.
let audioContext = null;
let scriptProcessor = null;
let micStream = null;
let pcmChunks = [];
// Player de TTS: um AudioContext desbloqueado no primeiro gesto evita o
// bloqueio de autoplay depois do await (síntese Piper pode levar segundos).
let playbackContext = null;
let currentSource = null;
let currentHtmlAudio = null;
let playSequence = 0;
let readSequence = 0;
let pendingPlay = null;
function playbackCtor() {
    if (typeof window === 'undefined')
        return null;
    return window.AudioContext || window.webkitAudioContext || null;
}
function ensurePlaybackContext() {
    if (!playbackContext) {
        const Ctor = playbackCtor();
        if (!Ctor)
            return null;
        try {
            playbackContext = new Ctor();
        }
        catch {
            playbackContext = null;
        }
    }
    return playbackContext;
}
export function unlockAudio() {
    const ctx = ensurePlaybackContext();
    if (!ctx)
        return;
    const retry = () => {
        if (ctx.state === 'running' && pendingPlay) {
            const action = pendingPlay;
            pendingPlay = null;
            action();
        }
    };
    if (ctx.state === 'suspended') {
        ctx.resume().then(retry).catch(() => { });
    }
    else {
        retry();
    }
}
if (typeof document !== 'undefined') {
    const onGesture = () => unlockAudio();
    document.addEventListener('pointerdown', onGesture, { capture: true, passive: true });
    document.addEventListener('keydown', onGesture, { capture: true, passive: true });
    document.addEventListener('click', onGesture, { capture: true, passive: true });
}
function decodeBase64(base64) {
    try {
        const payload = String(base64).replace(/^data:audio\/[^;]+;base64,/, '');
        const binary = atob(payload);
        const bytes = new Uint8Array(binary.length);
        for (let i = 0; i < binary.length; i += 1)
            bytes[i] = binary.charCodeAt(i);
        return bytes.buffer;
    }
    catch {
        return null;
    }
}
function showAudioDock(label) {
    const dock = $('audioDock');
    const labelNode = $('audioLabel');
    if (labelNode)
        labelNode.textContent = label;
    updateRateLabel();
    if (dock) {
        dock.hidden = false;
        dock.classList.add('is-playing');
    }
}
function hideAudioDock() {
    const dock = $('audioDock');
    if (dock) {
        dock.classList.remove('is-playing');
        dock.hidden = true;
    }
}
function clearPlayback() {
    if (currentSource) {
        try {
            currentSource.onended = null;
            currentSource.stop();
        }
        catch {
            // fonte já finalizada
        }
        currentSource = null;
    }
    if (currentHtmlAudio) {
        const audio = currentHtmlAudio;
        currentHtmlAudio = null;
        audio.onended = null;
        audio.onerror = null;
        audio.pause();
    }
    if (state.audio.current) {
        state.audio.current = null;
    }
    hideAudioDock();
}
export function playBase64Wav(base64, label = 'Resposta do tutor', options = {}) {
    if (!base64) {
        if (!options.silent)
            toast('Áudio indisponível para esta mensagem.', 'info');
        return;
    }
    const token = ++playSequence;
    readSequence += 1;
    pendingPlay = null;
    clearPlayback();
    showAudioDock(label);
    const startHtml = () => {
        if (token !== playSequence)
            return;
        const audio = new Audio('data:audio/wav;base64,' + base64);
        audio.playbackRate = state.audio.rate;
        currentHtmlAudio = audio;
        state.audio.current = audio;
        audio.onended = () => {
            if (currentHtmlAudio !== audio)
                return;
            currentHtmlAudio = null;
            state.audio.current = null;
            hideAudioDock();
        };
        audio.onerror = () => {
            if (currentHtmlAudio !== audio)
                return;
            if (!options.silent)
                toast('Não foi possível reproduzir o áudio.', 'error');
            if (token === playSequence) {
                currentHtmlAudio = null;
                state.audio.current = null;
                hideAudioDock();
            }
        };
        audio.play().catch((error) => {
            if (currentHtmlAudio !== audio)
                return;
            currentHtmlAudio = null;
            state.audio.current = null;
            if (error?.name === 'NotAllowedError' && !options.silent) {
                hideAudioDock();
                pendingPlay = () => playBase64Wav(base64, label, options);
                toast('Clique em "Ouvir" para reproduzir o áudio.', 'info');
                return;
            }
            if (!options.silent)
                toast('Não foi possível reproduzir o áudio.', 'error');
            hideAudioDock();
        });
    };
    const playingCtx = ensurePlaybackContext();
    const buffer = decodeBase64(base64);
    if (!playingCtx || !buffer) {
        startHtml();
        return;
    }
    const startBuffer = (decoded) => {
        if (token !== playSequence)
            return;
        if (playingCtx.state !== 'running') {
            startHtml();
            return;
        }
        try {
            const source = playingCtx.createBufferSource();
            source.buffer = decoded;
            source.playbackRate.value = state.audio.rate;
            source.connect(playingCtx.destination);
            currentSource = source;
            state.audio.current = source;
            source.onended = () => {
                if (currentSource !== source)
                    return;
                currentSource = null;
                state.audio.current = null;
                hideAudioDock();
            };
            source.start(0);
        }
        catch {
            currentSource = null;
            state.audio.current = null;
            startHtml();
        }
    };
    const decode = () => {
        if (token !== playSequence)
            return;
        const copy = buffer.slice(0);
        playingCtx.decodeAudioData(copy).then(startBuffer).catch(() => {
            if (token !== playSequence)
                return;
            startHtml();
        });
    };
    if (playingCtx.state === 'suspended') {
        playingCtx.resume().then(decode).catch(() => {
            if (token !== playSequence)
                return;
            startHtml();
        });
    }
    else {
        decode();
    }
}
export function stopAudio() {
    readSequence += 1;
    playSequence += 1;
    pendingPlay = null;
    clearPlayback();
}
export function updateRateLabel() {
    const label = state.audio.rate === 1 ? '1x' : `${state.audio.rate}x`;
    const rateBtn = $('rateBtn');
    const rateLabel = $('audioRateLabel');
    if (rateBtn)
        rateBtn.textContent = label;
    if (rateLabel)
        rateLabel.textContent = `velocidade ${label}`;
}
export function toggleRate() {
    state.audio.rate = state.audio.rate === 1 ? 0.85 : 1;
    if (currentSource) {
        try {
            currentSource.playbackRate.value = state.audio.rate;
        }
        catch {
            // fonte encerrada
        }
    }
    if (currentHtmlAudio)
        currentHtmlAudio.playbackRate = state.audio.rate;
    updateRateLabel();
}
export async function readAloud(text, lang = state.lang) {
    if (!text)
        return;
    const token = ++readSequence;
    try {
        const data = await api('/api/tts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ lang, text }),
        });
        if (token !== readSequence)
            return;
        if (!data.audio_base64) {
            toast('Áudio indisponível para este texto.', 'info');
            return;
        }
        playBase64Wav(data.audio_base64, text.length > 42 ? `${text.slice(0, 42)}…` : text);
    }
    catch (error) {
        if (token !== readSequence)
            return;
        toast(`Não foi possível gerar o áudio: ${error.message}`, 'error');
    }
}
/* --------------------------------------------------------------------------
   Chat
   -------------------------------------------------------------------------- */
export function encodeWAV(samples, sampleRate) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const writeString = (offset, str) => {
        for (let i = 0; i < str.length; i += 1)
            view.setUint8(offset + i, str.charCodeAt(i));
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
let recordingSeq = 0;
let transcriptionSeq = 0;
let recordingStarting = false;
export function recordingElements() {
    return {
        mic: $('micBtn'),
        label: $('micLabel'),
        input: $('textInput'),
        send: $('sendBtn'),
    };
}
export function resetRecordingUI() {
    const { mic, label, input, send } = recordingElements();
    if (!mic)
        return;
    mic.classList.remove('is-recording');
    mic.setAttribute('aria-pressed', 'false');
    mic.disabled = false;
    if (label)
        label.textContent = 'Falar';
    if (input)
        input.disabled = false;
    if (send)
        send.disabled = false;
}
export function cancelRecording() {
    recordingSeq += 1;
    transcriptionSeq += 1;
    recordingStarting = false;
    const stream = micStream;
    const ctx = audioContext;
    const processor = scriptProcessor;
    micStream = null;
    audioContext = null;
    scriptProcessor = null;
    pcmChunks = [];
    try {
        processor?.disconnect();
    }
    catch {
        // já desconectado
    }
    try {
        stream?.getTracks().forEach((track) => track.stop());
    }
    catch {
        // stream encerrado
    }
    try {
        ctx?.close().catch(() => { });
    }
    catch {
        // contexto já fechado
    }
    state.recording = false;
    state.recordingTarget = 'chat';
    resetRecordingUI();
}
export async function toggleRecording(target = 'chat') {
    if (state.recording) {
        await stopRecording();
        return;
    }
    if (recordingStarting)
        return;
    const { mic, label, input, send } = recordingElements();
    if (!mic)
        return;
    recordingStarting = true;
    const seq = ++recordingSeq;
    const lang = state.lang;
    state.recordingTarget = target;
    mic.disabled = true;
    if (label)
        label.textContent = 'Preparando…';
    let stream = null;
    let ctx = null;
    try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (seq !== recordingSeq || lang !== state.lang) {
            stream.getTracks().forEach((track) => track.stop());
            return;
        }
        ctx = new AudioContext({ sampleRate: 16000 });
        const source = ctx.createMediaStreamSource(stream);
        const processor = ctx.createScriptProcessor(4096, 1, 1);
        const chunks = [];
        processor.onaudioprocess = (event) => {
            chunks.push(new Float32Array(event.inputBuffer.getChannelData(0)));
        };
        source.connect(processor);
        processor.connect(ctx.destination);
        micStream = stream;
        audioContext = ctx;
        scriptProcessor = processor;
        pcmChunks = chunks;
        state.recording = true;
        mic.disabled = false;
        mic.classList.add('is-recording');
        mic.setAttribute('aria-pressed', 'true');
        if (label)
            label.textContent = 'Parar';
        if (input)
            input.disabled = true;
        if (send)
            send.disabled = true;
    }
    catch (_) {
        try {
            stream?.getTracks().forEach((track) => track.stop());
        }
        catch {
            // stream encerrado
        }
        try {
            ctx?.close().catch(() => { });
        }
        catch {
            // contexto já fechado
        }
        if (seq === recordingSeq && lang === state.lang) {
            toast('Não foi possível acessar o microfone. Verifique as permissões do navegador.', 'error');
            resetRecordingUI();
        }
    }
    finally {
        if (seq === recordingSeq)
            recordingStarting = false;
    }
}
export async function stopRecording() {
    if (!state.recording)
        return;
    const { mic, label } = recordingElements();
    const seq = ++transcriptionSeq;
    const lang = state.lang;
    const history = [...state.history];
    const stream = micStream;
    const ctx = audioContext;
    const processor = scriptProcessor;
    const chunks = pcmChunks;
    micStream = null;
    audioContext = null;
    scriptProcessor = null;
    pcmChunks = [];
    state.recording = false;
    try {
        processor?.disconnect();
    }
    catch {
        // já desconectado
    }
    try {
        stream?.getTracks().forEach((track) => track.stop());
    }
    catch {
        // stream encerrado
    }
    const totalLength = chunks.reduce((acc, chunk) => acc + chunk.length, 0);
    const merged = new Float32Array(totalLength);
    let offset = 0;
    for (const chunk of chunks) {
        merged.set(chunk, offset);
        offset += chunk.length;
    }
    const sampleRate = ctx?.sampleRate || 16000;
    try {
        await ctx?.close();
    }
    catch {
        // contexto já fechado
    }
    if (seq !== transcriptionSeq || lang !== state.lang)
        return;
    mic.classList.remove('is-recording');
    mic.setAttribute('aria-pressed', 'false');
    if (label)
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
        formData.append('lang', lang);
        formData.append('history', JSON.stringify(history));
        formData.append('audio', wavBlob, 'speech.wav');
        const data = await api('/api/audio', { method: 'POST', body: formData });
        if (seq !== transcriptionSeq || lang !== state.lang)
            return;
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
    }
    catch (error) {
        if (seq !== transcriptionSeq || lang !== state.lang)
            return;
        toast(`Falha ao transcrever: ${error.message}`, 'error');
    }
    finally {
        if (seq === transcriptionSeq && lang === state.lang)
            resetRecordingUI();
    }
}
/* --------------------------------------------------------------------------
   Leitura
   -------------------------------------------------------------------------- */
