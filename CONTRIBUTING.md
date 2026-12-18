# Contribuindo

Obrigado pelo interesse em melhorar o `meu-tutor`. O projeto prioriza uso local, privacidade e uma experiência de estudo tranquila.

## Antes de abrir uma mudança

- Abra uma issue para discutir mudanças grandes de arquitetura, currículo ou interface.
- Não envie dados pessoais de estudo, bancos `study_logs.db`, modelos GGUF, vozes ou arquivos `.env`.
- Para vulnerabilidades, siga [`SECURITY.md`](SECURITY.md) em vez de abrir uma issue pública.

## Ambiente de desenvolvimento

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
.\venv\Scripts\python.exe scripts\setup.py
```

No Linux/macOS use `python3 -m venv .venv` e `source .venv/bin/activate`. Para GPU NVIDIA com CUDA 12, instale também `requirements-cuda.txt`.

Para mexer no front-end:

```powershell
cd front
npm ci
npm run typecheck
npm run build
```

O build grava os arquivos compilados em `static/js/`; mantenha-os atualizados no mesmo commit das mudanças em `front/src/`.

## Conteúdo das aulas

- Aulas autorais ficam em `app/lessons_content/<lang>/<nn>.json` e usam `"source": "authored-v1"`.
- Depois de editar ou criar uma aula, valide e mescle com `scripts/build_content_seed.py --lang <lang>`.
- O seed gerado é `app/lessons_seed.json`. `scripts/build_lessons_seed.py` preserva aulas autorais e pré-geradas por padrão; use `--force-static` apenas quando quiser regenerar tudo.
- `scripts/export_lessons_content.py` não sobrescreve arquivos `authored-v1` existentes sem `--force`.

## Testes e estilo

Antes de enviar um pull request:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

- Mantenha o código existente sem comentários decorativos.
- Não adicione segredos, chaves, caminhos pessoais ou credenciais.
- Atualize a documentação quando mudar rotas, variáveis de ambiente ou o fluxo de instalação.
- Descreva no PR o problema resolvido, a abordagem e os testes executados.

Ao contribuir, você concorda em seguir o [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
