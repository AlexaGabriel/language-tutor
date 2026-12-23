// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).

// Estado global do front (mínimo e explícito). Estado local de cada tela
// vive na feature dona; payloads da API são `any` na fase de migração.

export interface StudyState {
  active: boolean; queue: any[]; index: number; mode: string;
  revealed: boolean; answered: any; userAnswer: string;
  results: Record<string, number>;
}

export interface FrontState {
  lang: string; level: string; scenario: string;
  history: any[]; currentReading: any; currentWriting: any; flashcards: any[];
  editingCardId: number | null; pendingSelection: any;
  study: StudyState; lastFeedbackAudio: string;
  recording: boolean; recordingTarget: string;
  audio: { current: HTMLAudioElement | null; rate: number };
  curriculum: any; activeLesson: any; lessonBoard: any; lessonProgress: any;
  lessonFeedback: Record<string, any>; lessonMistakes: any[];
  lessonHints: Set<number>; lessonReorder: number[]; lessonReorderIndex: number;
  lessonViewIndex: number | null;
  lessonLoading: boolean; lessonChecking: boolean; memory: any;
}

export const state: FrontState = {
  lang: 'en',
  level: 'B1',
  scenario: 'daily',
  history: [],
  currentReading: null,
  currentWriting: null,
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
  lessonViewIndex: null,
  lessonLoading: false,
  lessonChecking: false,
  memory: null,
};
