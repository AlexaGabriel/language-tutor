// Fatiado de static/app.js na migração para TypeScript.
// Editar aqui e rodar `npm run build` em front/ (saída em static/js/).
export function toast(message, type = 'info') {
    const host = document.getElementById('toastHost');
    if (!host)
        return;
    const node = document.createElement('div');
    node.className = `toast toast-${type}`;
    node.textContent = message;
    host.appendChild(node);
    window.setTimeout(() => {
        node.classList.add('is-leaving');
        window.setTimeout(() => node.remove(), 220);
    }, 3600);
}
