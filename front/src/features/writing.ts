// Modo Escrita: sorteia um tema, o aluno escreve um texto e recebe
// versão corrigida + ajustes concretos (origem -> sugestão + explicação em PT).

import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { readAloud } from '../core/audio.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';

let currentCorrectedText = '';
let promptSequence = 0;
let checkSequence = 0;

export async function generateWritingPrompt(forceRandom = false): Promise<void> {
  const btn = $<HTMLButtonElement>('btnGenWriting');
  const topicInput = $<HTMLInputElement>('writingTopic');
  if (forceRandom) topicInput.value = '';
  const topic = forceRandom ? '' : topicInput.value.trim();
  const token = ++promptSequence;
  const lang = state.lang;
  checkSequence += 1;
  btn.disabled = true;
  btn.textContent = 'Sorteando…';

  try {
    const data = await api('/api/writing/prompt', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang, topic }),
    });
    if (token !== promptSequence || lang !== state.lang) return;
    state.currentWriting = data;
    renderWritingPrompt(data);
  } catch (error) {
    if (token !== promptSequence || lang !== state.lang) return;
    toast(`Falha ao gerar tema: ${(error as Error).message}`, 'error');
  } finally {
    if (token === promptSequence) {
      btn.disabled = false;
      btn.textContent = 'Gerar tema';
    }
  }
}

export function renderWritingPrompt(data): void {
  const result = $<HTMLDivElement>('writingResult');
  const prompt = data.prompt || {};
  checkSequence += 1;
  currentCorrectedText = '';

  result.innerHTML = `
    <article class="writing-paper">
      <header class="writing-head">
        <div>
          <span class="mono-tag">Escrita · ${escapeHtml(data.level || state.level)}</span>
          <h2 class="writing-title">${escapeHtml(prompt.title || 'Tema livre')}</h2>
        </div>
        <button type="button" class="btn btn-sm btn-ghost" data-action="another-writing-topic">Outro tema</button>
      </header>
      <p class="writing-prompt">${escapeHtml(prompt.prompt_pt || '')}</p>
      <div class="writing-prompts-meta">
        ${prompt.target_lang ? `<span class="pill">${escapeHtml(prompt.target_lang)}</span>` : ''}
        ${prompt.min_words ? `<span class="pill">~${escapeHtml(prompt.min_words)} palavras</span>` : ''}
      </div>
      <textarea id="writingAnswer" class="writing-answer" placeholder="Escreva seu texto aqui..."></textarea>
      <p id="writingWordCount" class="writing-word-count" aria-live="polite">0 palavras</p>
      <div class="writing-actions">
        <button type="button" id="btnCheckWriting" class="btn btn-primary">Corrigir texto</button>
        <button type="button" id="btnClearWriting" class="btn btn-ghost">Limpar</button>
      </div>
      <div id="writingFeedback" hidden></div>
    </article>`;

  result.hidden = false;
  $<HTMLButtonElement>('btnCheckWriting').addEventListener('click', checkWriting);
  $<HTMLButtonElement>('btnClearWriting').addEventListener('click', () => {
    checkSequence += 1;
    const answer = document.getElementById('writingAnswer') as HTMLTextAreaElement | null;
    if (answer) {
      answer.disabled = false;
      answer.value = '';
      answer.focus();
    }
    const checkBtn = document.getElementById('btnCheckWriting') as HTMLButtonElement | null;
    if (checkBtn) {
      checkBtn.disabled = false;
      checkBtn.textContent = 'Corrigir texto';
    }
    updateWritingWordCount();
    const feedback = document.getElementById('writingFeedback');
    if (feedback) {
      feedback.innerHTML = '';
      feedback.hidden = true;
    }
  });
  $<HTMLTextAreaElement>('writingAnswer').addEventListener('input', updateWritingWordCount);
  updateWritingWordCount();
  $<HTMLTextAreaElement>('writingAnswer').focus();
}

function countWords(text: string): number {
  const trimmed = text.trim();
  return trimmed ? trimmed.split(/\s+/).length : 0;
}

function updateWritingWordCount(): void {
  const answer = document.getElementById('writingAnswer') as HTMLTextAreaElement | null;
  const counter = document.getElementById('writingWordCount');
  if (!answer || !counter) return;
  const words = countWords(answer.value);
  const minWords = Number(state.currentWriting?.prompt?.min_words || 0);
  const label = `${words} palavra${words === 1 ? '' : 's'}`;
  counter.textContent = minWords ? `${label} · meta ~${minWords}` : label;
}

export async function checkWriting(): Promise<void> {
  const answerEl = $<HTMLTextAreaElement>('writingAnswer');
  const btn = $<HTMLButtonElement>('btnCheckWriting');
  const text = answerEl.value.trim();
  if (!text) {
    toast('Escreva seu texto primeiro.', 'info');
    answerEl.focus();
    return;
  }

  const topic = state.currentWriting?.prompt?.title || '';
  const token = ++checkSequence;
  const lang = state.lang;
  answerEl.disabled = true;
  btn.disabled = true;
  btn.textContent = 'Corrigindo…';
  try {
    const data = await api('/api/writing/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang, topic, text }),
    });
    if (token !== checkSequence || lang !== state.lang) return;
    renderWritingFeedback(data);
  } catch (error) {
    if (token !== checkSequence || lang !== state.lang) return;
    toast(`Falha ao corrigir: ${(error as Error).message}`, 'error');
  } finally {
    if (token === checkSequence) {
      answerEl.disabled = false;
      btn.disabled = false;
      btn.textContent = 'Corrigir texto';
    }
  }
}

export function renderWritingFeedback(data): void {
  const host = document.getElementById('writingFeedback') as HTMLDivElement | null;
  if (!host) return;
  const evaluation = data.evaluation || {};
  const corrections = evaluation.corrections || [];
  currentCorrectedText = evaluation.corrected_text || '';
  const hasIssues = corrections.length > 0;

  const strengths = (evaluation.strengths || [])
    .map((item: string) => `<li>${escapeHtml(item)}</li>`)
    .join('');

  const correctionsHtml = corrections
    .map(
      (item) => `
      <li class="writing-correction">
        <div class="writing-correction-row">
          <span class="writing-correction-original">${escapeHtml(item.original || '')}</span>
          <span class="writing-correction-arrow">→</span>
          <span class="writing-correction-suggestion">${escapeHtml(item.suggestion || '')}</span>
        </div>
        ${item.explanation_pt ? `<p class="writing-correction-note">${escapeHtml(item.explanation_pt)}</p>` : ''}
      </li>`
    )
    .join('');

  host.hidden = false;
  host.innerHTML = `
    <div class="writing-feedback ${hasIssues ? 'is-has-issues' : 'is-ok'}">
      <p class="writing-verdict">${
        hasIssues
          ? `${corrections.length} ajuste${corrections.length > 1 ? 's' : ''} sugerido${corrections.length > 1 ? 's' : ''}`
          : 'Texto muito bom!'
      }</p>
      <div class="writing-corrected">
        <span class="writing-corrected-label">Versão corrigida</span>
        ${escapeHtml(currentCorrectedText)}
      </div>
      <div class="writing-actions">
        <button type="button" class="btn btn-sm btn-ghost" data-action="play-writing-corrected">Ouvir texto corrigido</button>
      </div>
      ${evaluation.overall_feedback_pt ? `<p>${escapeHtml(evaluation.overall_feedback_pt)}</p>` : ''}
      ${
        strengths
          ? `<div class="writing-block">
               <span class="writing-section-title">Pontos fortes</span>
               <ul class="writing-strengths">${strengths}</ul>
             </div>`
          : ''
      }
      ${
        correctionsHtml
          ? `<div class="writing-block">
               <span class="writing-section-title">Como melhorar</span>
               <ul class="writing-corrections">${correctionsHtml}</ul>
             </div>`
          : ''
      }
      ${evaluation.next_step_pt ? `<p class="writing-next-step">${escapeHtml(evaluation.next_step_pt)}</p>` : ''}
      ${evaluation.grammar_topic ? `<span class="writing-topic">${escapeHtml(evaluation.grammar_topic)}</span>` : ''}
    </div>`;

  host.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

export function playWritingCorrected(): void {
  if (currentCorrectedText) readAloud(currentCorrectedText);
}

export function clearWritingStage(): void {
  promptSequence += 1;
  checkSequence += 1;
  state.currentWriting = null;
  currentCorrectedText = '';
  const result = document.getElementById('writingResult');
  if (result) {
    result.innerHTML = '';
    result.hidden = true;
  }
  const genBtn = document.getElementById('btnGenWriting') as HTMLButtonElement | null;
  if (genBtn) {
    genBtn.disabled = false;
    genBtn.textContent = 'Gerar tema';
  }
}
