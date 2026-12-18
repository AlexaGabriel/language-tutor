// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).

interface ApiOptions extends RequestInit { timeoutMs?: number }

export async function api<T = any>(path: string, options: ApiOptions = {}): Promise<T> {
  const { timeoutMs = 300000, ...fetchOptions } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response;
  try {
    response = await fetch(path, { ...fetchOptions, signal: controller.signal });
  } catch (error) {
    clearTimeout(timer);
    if ((error as Error).name === 'AbortError') {
      throw new Error('A requisição demorou demais. Tente novamente.');
    }
    throw error;
  }
  clearTimeout(timer);
  if (!response.ok) {
    let detail = `Erro ${response.status}`;
    try {
      const data = await response.json();
      if (data && data.detail) {
        detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch (_) {
      /* corpo não-JSON */
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

/* --------------------------------------------------------------------------
   Áudio
   -------------------------------------------------------------------------- */
