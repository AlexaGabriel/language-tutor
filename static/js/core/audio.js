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
export function playBase64Wav(base64, label = 'Resposta do tutor', options = {}) {
    if (!base64) {
        if (!options.silent)
            toast('Áudio indisponível para esta mensagem.', 'info');
        return;
    }
    stopAudio();
    const audio = new Audio('data:audio/wav;base64,' + base64);
    audio.playbackRate = state.audio.rate;
    state.audio.current = audio;
    const dock = $('audioDock');
    $('audioLabel').textContent = label;
    updateRateLabel();
    dock.hidden = false;
    dock.classList.add('is-playing');
    audio.onended = stopAudio;
    audio.onerror = () => {
        if (!options.silent)
            toast('Não foi possível reproduzir o áudio.', 'error');
        stopAudio();
    };
    audio.play().catch(() => {
        if (!options.silent)
            toast('Clique em "Ouvir" para reproduzir o áudio.', 'info');
        stopAudio();
    });
}
export function stopAudio() {
    if (state.audio.current) {
        state.audio.current.pause();
        state.audio.current = null;
    }
    const dock = $('audioDock');
    if (dock) {
        dock.classList.remove('is-playing');
        dock.hidden = true;
    }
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
    if (state.audio.current)
        state.audio.current.playbackRate = state.audio.rate;
    updateRateLabel();
}
export async function readAloud(text) {
    if (!text)
        return;
    try {
        const data = await api('/api/tts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ lang: state.lang, text }),
        });
        playBase64Wav(data.audio_base64, text.length > 42 ? `${text.slice(0, 42)}…` : text);
    }
    catch (error) {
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
    label.textContent = 'Falar';
    if (input)
        input.disabled = false;
    if (send)
        send.disabled = false;
}
export async function toggleRecording(target = 'chat') {
    if (state.recording) {
        await stopRecording();
        return;
    }
    state.recordingTarget = target;
    const { mic, label, input, send } = recordingElements();
    if (!mic)
        return;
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
        if (input)
            input.disabled = true;
        if (send)
            send.disabled = true;
    }
    catch (_) {
        toast('Não foi possível acessar o microfone. Verifique as permissões do navegador.', 'error');
        resetRecordingUI();
    }
}
export async function stopRecording() {
    if (!state.recording)
        return;
    const { mic, label } = recordingElements();
    scriptProcessor.disconnect();
    micStream?.getTracks().forEach((track) => track.stop());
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
    }
    catch (error) {
        toast(`Falha ao transcrever: ${error.message}`, 'error');
    }
    finally {
        resetRecordingUI();
    }
}
/* --------------------------------------------------------------------------
   Leitura
   -------------------------------------------------------------------------- */
