// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
import { toast } from './components/Toast.js';
import { api } from './core/api.js';
import { playBase64Wav, readAloud, stopAudio, toggleRate, toggleRecording, updateRateLabel } from './core/audio.js';
import { $ } from './core/dom.js';
import { state } from './core/state.js';
import { initTheme } from './core/theme.js';
import { initSession, sendText, updateChatMeta } from './features/chat.js';
import { checkStudy, closeFlashcardEditor, deleteCard, exitStudy, gradeCard, gradeStudyCard, loadFlashcards, openFlashcardEditor, restartStudy, revealStudy, saveFlashcardEditor, startStudy } from './features/flashcards.js';
import { advanceLesson, checkLessonAnswer, checkLessonReorder, closeLesson, lessonCurrentIndex, loadCurriculum, loadLessonActivityAudio, openLesson, renderLessonActivity, renderReorderPieces, resetLessonPractice, resetLessonSessionState, revealLessonAnswer, saveLessonCard } from './features/lesson.js';
import { clearMemory, deleteMemory, loadMemory, refreshMemory } from './features/memory.js';
import { closeSelectionPopover, generateReading, handlePassageSelection, saveAllVocab, saveSelection, saveSingleVocab, selectionScopeFor, speakSelection, submitReadingAnswer } from './features/reading.js';
import { loadReviews, markReviewDone } from './features/review.js';
import { loadStats } from './features/stats.js';
import { clearTranslationStage, generateTranslation, handleTranslationDirectionChange } from './features/translation.js';
import { loadToday } from './features/today.js';
import { clearPlacementStage, loadPlacement } from './features/placement.js';
export function showTab(tab) {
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
    if (tab === 'today')
        loadToday();
    if (tab === 'placement')
        loadPlacement();
    if (tab === 'lesson')
        loadCurriculum();
    if (tab === 'flashcards')
        loadFlashcards();
    if (tab === 'review')
        loadReviews();
    if (tab === 'stats') {
        loadStats();
        loadMemory();
    }
    if (tab === 'chat') {
        const box = $('chatBox');
        box.scrollTop = box.scrollHeight;
    }
}
export function clearLessonStage() {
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
}
export function reloadCurriculumTab() {
    clearLessonStage();
    loadCurriculum();
}
export async function onLanguageChange() {
    state.lang = $('langSelect').value;
    state.memory = null;
    if (state.study.active) {
        state.study.active = false;
        const stage = $('studyStage');
        if (stage)
            stage.hidden = true;
        $('flashcardsGrid').hidden = false;
    }
    clearLessonStage();
    clearTranslationStage();
    clearPlacementStage();
    stopAudio();
    await initSession();
    if (!$('view-today').hidden)
        loadToday();
    if (!$('view-placement').hidden)
        loadPlacement();
    if (!$('view-lesson').hidden)
        loadCurriculum();
    if (!$('view-flashcards').hidden)
        loadFlashcards();
    if (!$('view-review').hidden)
        loadReviews();
    if (!$('view-stats').hidden) {
        loadStats();
        loadMemory();
    }
}
export async function onLevelChange() {
    const level = $('levelSelect').value;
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
        if (!$('view-lesson').hidden)
            loadCurriculum();
        if (!$('view-stats').hidden)
            loadStats();
        toast(`Nível atualizado para ${level}.`, 'success');
    }
    catch (error) {
        toast(`Falha ao atualizar o nível: ${error.message}`, 'error');
    }
}
export async function onScenarioChange() {
    const scenario = $('scenarioSelect').value;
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
    }
    catch (error) {
        toast(`Falha ao atualizar o cenário: ${error.message}`, 'error');
    }
}
export async function resetConversation() {
    if (!window.confirm('Salvar a memória deste papo e iniciar uma nova conversa?'))
        return;
    const button = $('resetBtn');
    button.disabled = true;
    button.textContent = 'Salvando…';
    try {
        await api(`/api/chat/reset/${state.lang}`, { method: 'POST' });
        toast('Novo papo iniciado.', 'success');
        await initSession();
    }
    catch (error) {
        toast(`Falha ao reiniciar: ${error.message}`, 'error');
    }
    finally {
        button.disabled = false;
        button.textContent = 'Novo papo';
    }
}
/* --------------------------------------------------------------------------
   Ações delegadas
   -------------------------------------------------------------------------- */
export function handleActionClick(event) {
    const button = event.target.closest('[data-action]');
    if (!button)
        return;
    switch (button.dataset.action) {
        case 'speak':
            readAloud(button.dataset.text || '');
            break;
        case 'play-reading-text':
            if (state.currentReading)
                readAloud(state.currentReading.reading.text);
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
            readAloud($('flashcardTerm')?.value || '');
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
            checkLessonAnswer($('lessonAnswerInput')?.value || '');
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
            }
            else {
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
            if (activity)
                renderReorderPieces(activity, false);
            break;
        }
        case 'lesson-reorder-remove': {
            const optionIndex = Number(button.dataset.index);
            state.lessonReorder = state.lessonReorder.filter((item) => item !== optionIndex);
            const activity = (state.lessonBoard?.activities || [])[lessonCurrentIndex()];
            if (activity)
                renderReorderPieces(activity, false);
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
            if (card)
                readAloud(card.term);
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
export function init() {
    initTheme();
    document.querySelectorAll('.tab').forEach((button) => {
        button.addEventListener('click', () => showTab(button.dataset.tab));
    });
    $('langSelect').addEventListener('change', onLanguageChange);
    $('levelSelect').addEventListener('change', onLevelChange);
    $('scenarioSelect').addEventListener('change', onScenarioChange);
    $('resetBtn').addEventListener('click', resetConversation);
    $('composer').addEventListener('submit', (event) => {
        event.preventDefault();
        sendText();
    });
    $('micBtn').addEventListener('click', () => toggleRecording('chat'));
    $('refreshMemoryBtn').addEventListener('click', refreshMemory);
    $('clearMemoryBtn').addEventListener('click', clearMemory);
    $('readingForm').addEventListener('submit', (event) => {
        event.preventDefault();
        generateReading();
    });
    $('translationForm').addEventListener('submit', (event) => {
        event.preventDefault();
        generateTranslation();
    });
    $('translationDirection').addEventListener('change', handleTranslationDirectionChange);
    document.addEventListener('submit', (event) => {
        const target = event.target;
        if (target.id === 'readingAnswerForm') {
            event.preventDefault();
            submitReadingAnswer($('btnAnsRead'));
        }
        if (target.id === 'lessonAnswerForm') {
            event.preventDefault();
            checkLessonAnswer($('lessonAnswerInput')?.value || '');
        }
        if (target.id === 'flashcardEditorForm') {
            event.preventDefault();
            saveFlashcardEditor($('flashcardSaveBtn'));
        }
    });
    $('stopAudioBtn').addEventListener('click', stopAudio);
    $('rateBtn').addEventListener('click', toggleRate);
    $('startStudyBtn').addEventListener('click', startStudy);
    document.addEventListener('mouseup', (event) => {
        const target = event.target;
        if (target?.closest && target.closest('#selectionPopover'))
            return;
        setTimeout(handlePassageSelection, 0);
    });
    document.addEventListener('touchend', (event) => {
        const target = event.target;
        if (target?.closest && target.closest('#selectionPopover'))
            return;
        setTimeout(handlePassageSelection, 30);
    });
    document.addEventListener('pointerdown', (event) => {
        const popover = $('selectionPopover');
        if (!popover || popover.hidden)
            return;
        const target = event.target;
        if (target?.closest && target.closest('#selectionPopover'))
            return;
        if (target && selectionScopeFor(target))
            return;
        closeSelectionPopover();
    });
    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') {
            closeSelectionPopover();
            closeFlashcardEditor();
        }
    });
    window.addEventListener('scroll', () => {
        const popover = $('selectionPopover');
        if (popover && !popover.hidden)
            closeSelectionPopover();
    }, true);
    document.addEventListener('click', handleActionClick);
    window.addEventListener('hashchange', () => {
        const tab = window.location.hash.replace('#', '');
        if (['today', 'placement', 'chat', 'lesson', 'read', 'translate', 'flashcards', 'review', 'stats'].includes(tab)) {
            showTab(tab);
        }
    });
    updateChatMeta();
    updateRateLabel();
    initSession();
    const initialTab = window.location.hash.replace('#', '');
    if (['today', 'placement', 'chat', 'lesson', 'read', 'translate', 'flashcards', 'review', 'stats'].includes(initialTab)) {
        showTab(initialTab);
        return;
    }
    showTab('today');
}
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
}
else {
    init();
}
