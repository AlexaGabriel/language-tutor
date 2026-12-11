// Modo noturno: data-theme no <html> + variáveis CSS em static/css/base.css.
// Precedência: escolha salva (localStorage) > já aplicada pelo boot script no
// index.html > preferência do sistema (prefers-color-scheme).

import { $ } from './dom.js';

export type Theme = 'light' | 'dark';

const STORAGE_KEY = 'mt-theme';

function storedTheme(): Theme | null {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return value === 'dark' || value === 'light' ? value : null;
  } catch {
    return null;
  }
}

function systemTheme(): Theme {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export function currentTheme(): Theme {
  return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
}

export function applyTheme(theme: Theme): void {
  if (theme === 'dark') {
    document.documentElement.dataset.theme = 'dark';
  } else {
    delete document.documentElement.dataset.theme;
  }
  const meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
  if (meta) meta.content = theme === 'dark' ? '#06141a' : '#01212d';
  const button = document.getElementById('themeToggle');
  if (button) {
    button.setAttribute('aria-pressed', String(theme === 'dark'));
    button.textContent = theme === 'dark' ? 'Modo claro' : 'Modo noturno';
  }
}

export function toggleTheme(): void {
  const next: Theme = currentTheme() === 'dark' ? 'light' : 'dark';
  try {
    localStorage.setItem(STORAGE_KEY, next);
  } catch {
    /* sem persistência: vale só para esta sessão */
  }
  applyTheme(next);
}

export function initTheme(): void {
  applyTheme(storedTheme() ?? (document.documentElement.dataset.theme === 'dark' ? 'dark' : systemTheme()));
  $<HTMLButtonElement>('themeToggle').addEventListener('click', toggleTheme);
  // Sem escolha salva, acompanha a preferência do sistema em tempo real.
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (event) => {
    if (!storedTheme()) applyTheme(event.matches ? 'dark' : 'light');
  });
}
