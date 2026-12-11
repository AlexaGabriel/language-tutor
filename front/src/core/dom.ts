// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).

// Acesso a elemento por id já tipado e não-nulo: se o id sumir do HTML,
// o erro aparece aqui na hora (em dev/console) em vez de virar TypeError distante.
export function $<T extends HTMLElement = HTMLElement>(id: string): T {
  const el = document.getElementById(id);
  if (!el) throw new Error(`Elemento #${id} não encontrado no HTML.`);
  return el as T;
}

const HTML_ESCAPES: Record<string, string> = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

export function escapeHtml(value: unknown): string {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => HTML_ESCAPES[ch] ?? ch);
}
