// Modo Tradução: o app envia um texto e o aluno traduz (alvo->PT ou PT->alvo);
// a correção é um juiz semântico no backend (/api/translation/*).

import { toast } from '../components/Toast.js';
import { api } from '../core/api.js';
import { readAloud } from '../core/audio.js';
import { $, escapeHtml } from '../core/dom.js';
import { state } from '../core/state.js';

type Direction = 'to_pt' | 'to_target';

let currentDirection: Direction = 'to_pt';
let currentSourceText = '';

function targetLangName(): string {
  return state.lang === 'en' ? 'inglês' : 'espanhol';
}

export async function generateTranslation(): Promise<void> {
  const btn = $<HTMLButtonElement>('btnGenTranslation');
  const direction = $<HTMLSelectElement>('translationDirection').value;
  const topic = $<HTMLInputElement>('translationTopic').value;
  currentDirection = direction === 'to_target' ? 'to_target' : 'to_pt';
  const originalLabel = btn.textContent || 'Gerar texto';
  btn.disabled = true;
  btn.textContent = 'Gerando…';

  try {
    const data = await api('/api/translation/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang: state.lang, direction: currentDirection, topic }),
    });
    renderTranslationExercise(data);
  } catch (error) {
    toast(`Falha ao gerar texto: ${(error as Error).message}`, 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = originalLabel;
  }
}

export function renderTranslationExercise(data) {
  const result = $<HTMLDivElement>('translationResult');
  const exercise = data.exercise || {};
  currentSourceText = exercise.source_text || '';
  const title = escapeHtml(exercise.title || 'Texto para traduzir');
  const source = escapeHtml(exercise.source_text || '');
  const answerLangName = currentDirection === 'to_pt' ? 'português' : targetLangName();
  const listenButton =
    currentDirection === 'to_pt'
      ? '<button type="button" id="btnListenTranslation" class="btn btn-ghost btn-sm">Ouvir</button>'
      : '';

  result.hidden = false;
  result.innerHTML = `
    <div class="translation-paper">
      <div class="translation-head">
        <div>
          <span class="mono-tag">Tradução · ${escapeHtml(data.level || state.level)}</span>
          <h3 class="translation-title">${title}</h3>
        </div>
        ${listenButton}
      </div>
      <p class="translation-source">${source}</p>
      <p class="translation-instruction" id="translationInstruction">Traduza para o ${answerLangName}:</p>
      <textarea id="translationAnswer" class="translation-answer" placeholder="Escreva sua tradução aqui..."></textarea>
      <div class="translation-actions">
        <button type="button" id="btnCheckTranslation" class="btn btn-primary">Corrigir</button>
        <button type="button" id="btnRetryTranslation" class="btn btn-ghost" hidden>Tentar de novo</button>
        <button type="button" id="btnAnotherTranslation" class="btn btn-ghost">Gerar outro texto</button>
      </div>
      <div id="translationFeedback" hidden></div>
    </div>`;

  const listenBtn = document.getElementById('btnListenTranslation') as HTMLButtonElement | null;
  if (listenBtn) listenBtn.addEventListener('click', () => readAloud(currentSourceText));
  $<HTMLButtonElement>('btnCheckTranslation').addEventListener('click', checkTranslation);
  $<HTMLButtonElement>('btnAnotherTranslation').addEventListener('click', () => {
    void generateTranslation();
  });
  const retryBtn = document.getElementById('btnRetryTranslation') as HTMLButtonElement | null;
  if (retryBtn) retryBtn.addEventListener('click', resetTranslationAttempt);
  $<HTMLTextAreaElement>('translationAnswer').focus();
}

export async function checkTranslation(): Promise<void> {
  const answerEl = $<HTMLTextAreaElement>('translationAnswer');
  const btn = $<HTMLButtonElement>('btnCheckTranslation');
  const userTranslation = answerEl.value.trim();
  if (!userTranslation) {
    toast('Escreva sua tradução primeiro.', 'info');
    answerEl.focus();
    return;
  }

  answerEl.disabled = true;
  btn.disabled = true;
  btn.textContent = 'Corrigindo…';
  try {
    const data = await api('/api/translation/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        lang: state.lang,
        direction: currentDirection,
        source_text: currentSourceText,
        user_translation: userTranslation,
      }),
    });
    renderTranslationFeedback(data);
  } catch (error) {
    toast(`Falha ao corrigir: ${(error as Error).message}`, 'error');
  } finally {
    answerEl.disabled = false;
    btn.disabled = false;
    btn.textContent = 'Corrigir';
  }
}

export function renderTranslationFeedback(data) {
  const host = $<HTMLDivElement>('translationFeedback');
  const evaluation = data.evaluation || {};
  const equivalent = Boolean(evaluation.equivalent);
  const correctedLabel =
    currentDirection === 'to_pt'
      ? 'Versão natural em português'
      : `Versão natural em ${targetLangName()}`;

  host.hidden = false;
  host.innerHTML = `
    <div class="translation-feedback ${equivalent ? 'is-ok' : 'is-wrong'}">
      <p class="translation-verdict">${equivalent ? 'Tradução equivalente' : 'Faltaram ajustes'}</p>
      <div class="translation-corrected">
        <span class="translation-corrected-label">${correctedLabel}</span>
        ${escapeHtml(evaluation.corrected_translation || '')}
      </div>
      ${evaluation.explanation_pt ? `<p>${escapeHtml(evaluation.explanation_pt)}</p>` : ''}
      ${evaluation.grammar_topic ? `<span class="translation-topic">${escapeHtml(evaluation.grammar_topic)}</span>` : ''}
    </div>`;

  const retryBtn = document.getElementById('btnRetryTranslation') as HTMLButtonElement | null;
  if (retryBtn) retryBtn.hidden = false;
  host.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

export function resetTranslationAttempt(): void {
  const feedback = document.getElementById('translationFeedback');
  if (feedback) {
    feedback.innerHTML = '';
    feedback.hidden = true;
  }
  const retryBtn = document.getElementById('btnRetryTranslation') as HTMLButtonElement | null;
  if (retryBtn) retryBtn.hidden = true;
  const answerEl = $<HTMLTextAreaElement>('translationAnswer');
  answerEl.value = '';
  answerEl.disabled = false;
  answerEl.focus();
}

export function handleTranslationDirectionChange(): void {
  const value = $<HTMLSelectElement>('translationDirection').value;
  currentDirection = value === 'to_target' ? 'to_target' : 'to_pt';
  clearTranslationStage();
}

export function clearTranslationStage(): void {
  currentSourceText = '';
  const result = document.getElementById('translationResult');
  if (result) {
    result.innerHTML = '';
    result.hidden = true;
  }
}
