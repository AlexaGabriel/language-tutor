// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
export const SCENARIO_META = {
    daily: { tag: 'DAILY', label: 'Cotidiano & Viagens' },
    tech: { tag: 'TECH', label: 'Carreira & Tech' },
    debate: { tag: 'DEBATE', label: 'Cultura & Atualidades' },
};
export const LANG_NAMES = { en: 'Inglês', es: 'Espanhol' };
export const LEVEL_ORDER = ['A1', 'A2', 'B1', 'B2', 'C1'];
export const MODULE_TYPE_META = {
    grammar: { tag: 'GRAMMAR', label: 'Gramática' },
    vocabulary_chunks: { tag: 'CHUNKS', label: 'Vocabulário' },
    dialogue: { tag: 'DIALOGUE', label: 'Diálogo' },
    checkpoint_mission: { tag: 'MISSION', label: 'Checkpoint' },
    remedial: { tag: 'REMEDIAL', label: 'Reforço' },
};
export const STATUS_META = {
    locked: { label: 'Bloqueado', action: 'Bloqueado' },
    available: { label: 'Disponível', action: 'Começar' },
    in_progress: { label: 'Em andamento', action: 'Continuar' },
    completed: { label: 'Concluído', action: 'Revisar' },
};
export const MEMORY_CATEGORY_META = {
    fact: 'Fato',
    preference: 'Preferência',
    goal: 'Objetivo',
    event: 'Evento',
    topic: 'Tópico',
};
