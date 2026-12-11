// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
export function formatDate(value) {
    if (!value)
        return '';
    const date = new Date(value);
    if (Number.isNaN(date.getTime()))
        return value;
    return date.toLocaleDateString('pt-BR');
}
export function normalizeAnswer(value) {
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
