<p align="center">
  <img src="docs/banner.svg" alt="meu-tutor — tutor de idiomas com IA local" width="100%">
</p>

<h1 align="center">meu-tutor</h1>

<p align="center">
  Um tutor de idiomas pessoal que roda <strong>100% na sua máquina</strong>: conversa por texto ou voz,
  correções em tempo real, trilha adaptativa com modo professor, leitura guiada, flashcards e revisão espaçada.
</p>

<p align="center">
  <a href="README.en.md">English</a> ·
  <a href="docs/GUIA_DE_USO.md">Guia de uso</a> ·
  <a href="#-api">API</a>
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-01212D?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.165-01212D?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="Ollama" src="https://img.shields.io/badge/Ollama-local-01212D?style=flat-square">
  <img alt="Whisper" src="https://img.shields.io/badge/Whisper-STT-4BB2DC?style=flat-square">
  <img alt="Piper" src="https://img.shields.io/badge/Piper-TTS-4BB2DC?style=flat-square">
  <img alt="Licença MIT" src="https://img.shields.io/badge/Licen%C3%A7a-MIT-EF420D?style=flat-square">
</p>

---

## Sobre o projeto

O **meu-tutor** é uma aplicação de estudo de idiomas construída em volta de um modelo de linguagem local.
Em vez de enviar suas conversas para uma API na nuvem, tudo acontece na sua máquina: o modelo responde,
o Whisper transcreve sua voz, o Piper gera o áudio e o SQLite guarda seu progresso.

A interface foi desenhada com uma estética **Tactile Editorial & Zine**: papel, tipografia editorial,
bordas sólidas e sombras deslocadas. Sem gradientes neon, sem glassmorphism, sem distração.

> A ideia é simples: um caderno de estudos que conversa com você.

## Funcionalidades

| Recurso | O que faz |
| --- | --- |
| **Hoje** | Tela inicial com streak, meta diária de ações, XP e um plano do dia (continuar aula, cards vencidos, erros recentes e sugestões de leitura/tradução/conversa). |
| **Teste de nível** | 30 questões objetivas por idioma (inglês e espanhol; gramática, vocabulário, leitura e escuta do A1 ao C1, sorteadas de um banco validado de 60 questões por idioma) + uma escrita curta avaliada por juiz; estima o CEFR atual com subscores, pontos fortes/fracos e botão para aplicar o nível à trilha. |
| **Conversa com correção** | O tutor responde no idioma alvo, adapta o vocabulário ao seu nível CEFR e corrige erros com explicação em português. |
| **Modo Professor** | Trilha adaptativa A1–C1 com 40 aulas autorais prontas por idioma (80 no total, seed local validado sem esperar o modelo ao abrir), correção determinística nas atividades objetivas e juiz de IA apenas nas respostas abertas de tradução. |
| **Voz de ida e volta** | Fale pelo microfone (Whisper/faster-whisper) e ouça as respostas (Piper TTS), com velocidade ajustável. |
| **Leitura guiada** | Gera textos no seu nível sobre qualquer tema, com vocabulário-chave e pergunta de compreensão. |
| **Tradução guiada** | O app envia um texto no seu nível e você traduz — do idioma alvo para o português ou o contrário — com correção semântica, versão natural e explicação. |
| **Flashcards** | Salve expressões da leitura, ouça a pronúncia, avalie seu domínio com Errei / Difícil / Dominei e edite ou crie cards manualmente. |
| **Tradução por seleção** | Selecione texto na conversa, leitura ou aula para traduzir no dicionário offline/cache local (com fallback para IA), ouvir e salvar como card. |
| **Vídeos com contexto** | Cada aula sugere links externos curados por nível/tema e uma busca no YouTube sobre o assunto. |
| **Revisão de erros** | Todos os erros viram itens de revisão com a versão corrigida e a explicação. |
| **Progresso** | XP, módulos concluídos, erros, revisões, tópicos de atenção e módulo atual. |
| **Memória estruturada** | Fatos, preferências, objetivos e resumo narrativo ficam visíveis na aba Progresso e podem ser editados. |
| **Cenários** | Cotidiano & Viagens, Carreira & Tech e Cultura & Atualidades. |
| **100% local** | Sem chave de API, sem telemetria e sem enviar seus dados para fora. |

## Stack

- **Backend:** FastAPI + Uvicorn + SQLite
- **LLM:** [Ollama](https://ollama.com) com o modelo `meu-tutor` (Qwen 4B, quantizado Q4)
- **Fala:** faster-whisper (transcrição) e Piper (síntese)
- **Front-end:** HTML, CSS e JavaScript puro, sem framework e com fontes self-hosted
- **Tipografia:** Fraunces, Plus Jakarta Sans e JetBrains Mono

## Arquitetura

```mermaid
flowchart LR
  B["Navegador<br/>HTML + CSS + JS"] -->|HTTP / JSON| F["FastAPI<br/>app/main.py"]
  F --> D[("SQLite<br/>study_logs.db")]
  F --> O["Ollama<br/>modelo meu-tutor"]
  F --> W["Whisper<br/>faster-whisper"]
  F --> P["Piper<br/>TTS"]
  W -->|texto transcrito| F
  P -->|áudio base64| F
  O -->|JSON estruturado| F
```

O front-end chama a API, que monta o prompt com nível, cenário, erros recorrentes, memória do aluno e
contexto da trilha. A resposta do modelo é validada com Pydantic antes de ser salva e devolvida à
interface. O currículo, as aulas, a memória estruturada e o XP ficam no mesmo SQLite local.

As 80 aulas base são conteúdo autoral versionado em `app/lessons_content/` e mesclado no seed
(`app/lessons_seed.json`), inserido no banco na inicialização. O Ollama só é chamado ao abrir uma aula
se ela ainda não tiver board e não existir no seed (aulas de reforço pessoais). "Refazer aula"
reutiliza o mesmo board e só limpa o progresso. Para alterar o conteúdo, edite os JSONs autorais e
rode `scripts/build_content_seed.py --lang en` / `--lang es`; o builder
(`scripts/build_lessons_seed.py`) preserva aulas `authored-v1` por padrão, e o exportador
(`scripts/export_lessons_content.py`) não sobrescreve aulas autorais sem `--force`.

## Demonstração

<p align="center">
  <img src="docs/screenshots/chat.png" alt="Aba Conversa do meu-tutor" width="100%">
</p>

<p align="center">
  <img src="docs/screenshots/lesson.png" alt="Aba Aula com trilha adaptativa" width="100%">
</p>

<p align="center">
  <img src="docs/screenshots/flashcards.png" alt="Aba Flashcards" width="49%">
  <img src="docs/screenshots/review.png" alt="Aba Revisão de erros" width="49%">
</p>

<p align="center">
  <img src="docs/screenshots/stats.png" alt="Aba Progresso com memória do tutor" width="49%">
  <img src="docs/screenshots/mobile.png" alt="Layout responsivo no celular" width="49%">
</p>

Prints reais da interface nas abas **Conversa**, **Aula**, **Flashcards**, **Revisão** e **Progresso**,
além do layout responsivo. O mockup `docs/screenshots/chat.svg` continua disponível como alternativa leve.

## Como rodar

### Pré-requisitos

- Python **3.12+**
- [Ollama](https://ollama.com) instalado e em execução
- GPU NVIDIA com CUDA 12 (opcional; sem GPU a aplicação roda em CPU, mais devagar)
- Cerca de 3 GB livres para o modelo + ~500 MB para o Whisper `small`
- Navegador moderno com permissão de microfone (Chrome ou Edge recomendados)
- Node.js 18+ (opcional; só necessário para recompilar o front em `front/src`)

### 1. Clone e crie o ambiente

```powershell
git clone https://github.com/AlexaGabriel/language-tutor.git
cd language-tutor
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` instala a base multiplataforma para CPU. Em máquinas com GPU NVIDIA e CUDA 12,
instale também os pacotes opcionais:

```powershell
pip install -r requirements-cuda.txt
```

No Linux/macOS, ative o ambiente com:

```bash
source venv/bin/activate
```

### 2. Modelo local e vozes (script de setup)

Com o ambiente virtual ativo, o caminho mais rápido é rodar o script de setup:

```powershell
.\venv\Scripts\python.exe scripts\setup.py --download-model
```

Ele baixa o GGUF Q4_K_M (~2,7 GB) do repositório
[`unsloth/Qwen3.5-4B-GGUF`](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF), cria o modelo
`meu-tutor` no Ollama e baixa as vozes do Piper. Sem `--download-model`, o script apenas valida o
que já existe e indica o que falta.

#### Passo a passo manual (opcional)

Baixe `Qwen3.5-4B-Q4_K_M.gguf` do [Hugging Face](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF)
e salve na raiz do projeto como `Qwen3.5-4B.Q4_K_M.gguf` (nome usado pelo `Modelfile`):

```text
FROM ./Qwen3.5-4B.Q4_K_M.gguf
```

Crie o modelo no Ollama:

```powershell
ollama create meu-tutor -f Modelfile
ollama list
```

> O arquivo GGUF não é versionado por causa do tamanho. Se o seu arquivo tiver outro nome,
> ajuste a linha `FROM` do `Modelfile` antes de criar o modelo. Também é possível usar outro
> modelo já instalado no Ollama: `ollama pull qwen2.5:3b` e iniciar o app com
> `OLLAMA_MODEL=qwen2.5:3b`.

### 3. Vozes do Piper (opcional)

O script de setup do passo 2 já baixa as vozes. Para baixar manualmente, com o ambiente virtual
ativo:

```powershell
.\venv\Scripts\python.exe -m piper.download_voices en_US-lessac-medium es_ES-davefx-medium --download-dir voices
```

Ou baixe manualmente do repositório [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices):

- `voices/en_US-lessac-medium.onnx` e `voices/en_US-lessac-medium.onnx.json`
- `voices/es_ES-davefx-medium.onnx` e `voices/es_ES-davefx-medium.onnx.json`

Os arquivos esperados pela aplicação são exatamente esses nomes. Sem as vozes o app continua
funcionando em modo texto (o áudio do tutor fica indisponível).

### 4. Inicie o servidor

```powershell
.\run.ps1
```

No Linux/macOS, use `bash run.sh`. Ou manualmente:

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

Abra [http://127.0.0.1:8010](http://127.0.0.1:8010). Para checar se o Ollama, o modelo e as vozes
estão prontos, acesse [http://127.0.0.1:8010/api/health](http://127.0.0.1:8010/api/health).

> Na primeira execução, o faster-whisper baixa o modelo `small` automaticamente **apenas quando você
> usa o microfone**. Isso pode levar alguns minutos dependendo da sua conexão.

### Variáveis de ambiente

Defina no shell antes de iniciar o servidor (o app não carrega `.env` automaticamente):

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `STUDY_DB_PATH` | `study_logs.db` | Caminho do banco SQLite local. |
| `OLLAMA_MODEL` | `meu-tutor` | Nome do modelo usado no Ollama. |
| `OLLAMA_HOST` | vazio (local) | URL do servidor Ollama, ex.: `http://127.0.0.1:11434`. |
| `OLLAMA_TIMEOUT_S` | `300` | Timeout das chamadas ao Ollama (segundos). |
| `WHISPER_MODEL` | `small` | Modelo do faster-whisper para transcrição. |
| `VOICES_DIR` | `voices` | Pasta das vozes Piper. |
| `DICTIONARY_DB` | `data/dictionary.db` | Banco do dicionário offline. |
| `TUTOR_USER_PROFILE` | `student` | Perfil do aluno nos prompts em inglês. |
| `TUTOR_USER_PROFILE_ES` | `estudiante` | Perfil do aluno nos prompts em espanhol. |
| `PORT` | `8010` | Porta usada por `run.ps1`/`run.bat`/`run.sh`. |

Veja `.env.example` para todos os valores. O arquivo serve de referência: exporte as variáveis no
shell ou no `docker-compose.yml`.

### Docker (opcional)

O `docker-compose.yml` sobe o servidor e o Ollama em containers separados, com volumes para dados,
vozes e modelos. O modelo padrão é `qwen2.5:3b` (puxado no serviço Ollama); para usar o modelo
customizado, ajuste `OLLAMA_MODEL` e crie-o no container ou aponte `OLLAMA_HOST` para um Ollama já
existente.

```powershell
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:3b
```

Abra [http://127.0.0.1:8010](http://127.0.0.1:8010). O áudio só funciona se as vozes Piper forem
baixadas no volume `tutor-voices` (`VOICES_DIR=/app/voices`); sem elas o app roda em modo texto.

### GPU ou CPU?

O motor detecta CUDA automaticamente via `ctranslate2`. Com GPU, usa `float16`; sem GPU, usa `int8` em CPU.
`requirements.txt` já funciona sem GPU; `requirements-cuda.txt` contém apenas os pacotes `nvidia-*`
opcionais. Em CPU a geração é mais lenta; uma GPU NVIDIA com CUDA 12 acelera bastante.

## Dicionário offline (opcional)

A tradução por seleção consulta, nesta ordem: seus flashcards, cache persistente no SQLite,
`data/dictionary.db` local e (para frases) Argos Translate — só então cai para o Ollama, gravando o
resultado no cache. Para construir o dicionário local a partir do Wiktionary (Kaikki/Wiktextract):

```powershell
.\venv\Scripts\python.exe scripts\build_dictionary.py --input-en <enwiktionary.jsonl.gz> --input-es <eswiktionary.jsonl.gz>
```

Sem o arquivo, o app continua funcionando com flashcards + cache + IA. Para tradução offline de
frases, instale `requirements-dictionary.txt` e os modelos `translate-en_pt` / `translate-es_pt` do
Argos. `data/dictionary.db` não é versionado (ver `.gitignore`); a fonte é CC BY-SA (Wiktionary).

## Uso rápido

1. Escolha **idioma**, **nível** e **cenário** no topo.
2. Na aba **Aula**, siga a trilha do seu nível, leia o quadro da aula e responda aos 3 passos.
3. Na aba **Conversa**, escreva ou clique em **Falar** para gravar.
4. Leia a correção e ouça a resposta do tutor.
5. Vá para **Leitura**, gere um texto e salve o vocabulário com **+ Card**.
6. Em **Flashcards**, vire os cards e avalie com **Errei / Difícil / Dominei**.
7. Em **Revisão**, revise seus erros. Em **Progresso**, veja XP, módulos e a memória do tutor.

O passo a passo completo, com dicas e solução de problemas, está em
[`docs/GUIA_DE_USO.md`](docs/GUIA_DE_USO.md).

## Estrutura do projeto

```text
language-tutor/
├─ app/
│  ├─ main.py            # montagem da API/rotas e do front
│  ├─ modules/           # módulos por domínio (chat, lessons, placement, review, memory, hoje…)
│  ├─ platform/          # banco, config e integrações locais (Ollama, Whisper, Piper)
│  ├─ shared/            # utilitários compartilhados
│  ├─ dictionary.py      # dicionário offline em camadas + construção atômica
│  ├─ curriculum_seed.json # 40 módulos base por idioma (A1–C1)
│  ├─ placement_seed.json  # 120 questões (60 EN + 60 ES) e 6 prompts de escrita
│  ├─ lessons_content/   # aulas autorais (en/ e es/, 40 JSONs por idioma)
│  ├─ lessons_seed.json  # 80 aulas validadas (40 por idioma)
│  ├─ videos_seed.json   # catálogo curado de canais e vídeos por nível/tema
│  └─ __init__.py
├─ scripts/
│  ├─ setup.py                 # valida Ollama/modelo e baixa GGUF/vozes
│  ├─ build_content_seed.py    # mescla aulas autorais no lessons_seed.json
│  ├─ build_lessons_seed.py    # regenera lessons_seed.json preservando autoria/IA
│  ├─ export_lessons_content.py # exporta seed para conteúdo (protege authored-v1)
│  ├─ build_dictionary.py      # constrói data/dictionary.db do Wiktionary
│  └─ pregenerate_lessons.py   # pré-geração única com IA local para o seed
├─ front/
│  ├─ src/                # TypeScript por feature/componente (core/, components/, features/, main.ts)
│  ├─ package.json        # build do front: npm run build -> static/js/
│  └─ tsconfig.json
├─ static/
│  ├─ index.html          # estrutura da interface
│  ├─ css/                # folhas fatiadas por base/layout/componentes/features
│  ├─ js/                 # saída compilada de front/src (versionada)
│  ├─ favicon.svg
│  └─ fonts/              # Fraunces, Plus Jakarta Sans, JetBrains Mono
├─ docs/
│  ├─ banner.svg
│  ├─ GUIA_DE_USO.md
│  ├─ USAGE_GUIDE.md
│  └─ screenshots/
├─ tests/                  # unittest da API, placement, aulas, pipeline e dicionário
├─ .github/workflows/ci.yml # CI: testes Python e build do front
├─ voices/                 # modelos Piper (não versionados)
├─ data/                   # dicionário/cache local (não versionado)
├─ Modelfile
├─ requirements.txt        # base CPU (+ requirements-cuda.txt opcional)
├─ requirements-cpu.txt
├─ requirements-cuda.txt
├─ requirements-dictionary.txt
├─ .env.example
├─ run.ps1 / run.bat / run.sh
├─ Dockerfile / docker-compose.yml / .dockerignore
├─ CONTRIBUTING.md / SECURITY.md / CODE_OF_CONDUCT.md
├─ study_logs.db           # gerado em runtime (não versionado)
└─ Qwen3.5-4B.Q4_K_M.gguf  # não versionado
```

## API

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/api/health` | Diagnóstico: Ollama acessível, modelo presente e vozes Piper instaladas. |
| `GET` | `/api/init/{lang}` | Carrega nível, cenário, memória e histórico da sessão. |
| `POST` | `/api/level` | Atualiza o nível CEFR do idioma. |
| `POST` | `/api/scenario` | Troca o cenário da conversa. |
| `POST` | `/api/chat` | Envia uma mensagem de texto e recebe a resposta do tutor. |
| `POST` | `/api/audio` | Envia áudio, transcreve e processa o turno. |
| `POST` | `/api/chat/reset/{lang}` | Salva a memória e inicia uma nova conversa. |
| `GET` | `/api/curriculum/{lang}` | Retorna a trilha adaptativa com módulos e progresso. |
| `GET` | `/api/lessons/{id}` | Carrega o quadro, o histórico e o progresso de uma aula. |
| `POST` | `/api/lessons/{id}/start` | Inicia ou retoma uma aula; usa a aula pronta do seed quando existe. |
| `POST` | `/api/lessons/{id}/check` | Confere a resposta da atividade atual (com juiz de IA cacheado apenas em tradução aberta). |
| `POST` | `/api/lessons/{id}/reveal` | Revela a resposta da atividade atual. |
| `POST` | `/api/lessons/{id}/advance` | Avança para a próxima atividade. |
| `POST` | `/api/lessons/{id}/reset` | Refaz a mesma aula (sem gerar novo conteúdo), sem apagar o XP já conquistado. |
| `POST` | `/api/read` | Gera um texto de leitura no nível atual. |
| `POST` | `/api/read/answer` | Avalia a resposta de compreensão. |
| `POST` | `/api/translate` | Traduz um termo ou texto para português (dicionário/cache local primeiro; retorna `source` e `alternatives`). |
| `GET` | `/api/videos/{lang}` | Retorna vídeos externos curados por nível/tema e uma busca no YouTube. |
| `POST` | `/api/tts` | Gera áudio para um texto qualquer. |
| `GET` | `/api/review/{lang}` | Lista os erros para revisão. |
| `POST` | `/api/review/{id}/done` | Marca um erro como revisado. |
| `POST` | `/api/flashcards` | Salva um flashcard de forma idempotente: `200 {"ok": true, "created": true/false}`. |
| `PUT` | `/api/flashcards/{id}` | Edita termo/tradução/contexto/nível (404 se não existe; 409 se o termo colide no idioma). |
| `GET` | `/api/flashcards/{lang}` | Lista os flashcards do idioma. |
| `POST` | `/api/flashcards/{id}/grade` | Avalia um card: `again`, `hard` ou `good`. |
| `POST` | `/api/flashcards/{id}/master` | Incrementa o domínio do card (compatibilidade). |
| `DELETE` | `/api/flashcards/{id}` | Remove um flashcard. |
| `GET` | `/api/stats` | XP, módulos, erros, revisões e tópicos por idioma. |
| `POST` | `/api/placement/start` | Sorteia o teste de nível (inglês ou espanhol) de um banco validado, sem expor o gabarito. |
| `POST` | `/api/placement/submit` | Corrige as objetivas, avalia a escrita e devolve o CEFR estimado com subscores. |
| `GET` | `/api/placement/history/{lang}` | Histórico de testes de nível concluídos. |
| `GET` | `/api/memory/{lang}` | Lista o resumo e os fatos estruturados da memória. |
| `POST` | `/api/memory/{lang}/refresh` | Extrai memórias novas do histórico recente. |
| `DELETE` | `/api/memory/{lang}/{id}` | Remove um fato específico da memória. |
| `DELETE` | `/api/memory/{lang}` | Apaga toda a memória estruturada do idioma. |

## Privacidade e dados

- O modelo roda via **Ollama**, localmente. Não há chamada para APIs de terceiros.
- Áudio e texto são processados na sua máquina.
- O histórico, o currículo, as aulas, a memória estruturada, os erros e os flashcards ficam em `study_logs.db`.
- Para começar do zero, pare o servidor e apague `study_logs.db`.
- A primeira execução pode baixar o modelo do Whisper e as vozes do Piper. Depois disso, o uso é offline.

## Roadmap

- [ ] Mais idiomas além de inglês e espanhol
- [x] Teste de nível completo em inglês e espanhol (120 questões no banco + escrita)
- [x] Aulas autorais prontas em seed local (40 EN + 40 ES, sem gerar com IA ao abrir)
- [x] Pipeline protegido para editar/autorar aulas e validar os seeds
- [x] Dicionário offline em camadas para tradução por seleção
- [x] Editar e criar flashcards manualmente na interface
- [ ] Exportar/importar flashcards (CSV/Anki)
- [x] Metas diárias e sequência de estudos (tela Hoje, sobre a trilha de eventos `study_events`)
- [x] Modo noturno (toggle na topbar; preferência salva no navegador)
- [x] Testes automatizados da API (unittest)
- [x] Empacotamento com Docker e CI no GitHub Actions

## Desenvolvimento e contribuição

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests
cd front; npm run typecheck; npm run build; cd ..
git diff --check
```

O CI (`.github/workflows/ci.yml`) roda os testes Python em 3.12 e o `typecheck`/build do front em
Node 20. Para testar os containers localmente: `docker compose config` e
`docker compose up -d --build`, seguido de `docker compose exec ollama ollama pull qwen2.5:3b`.

Leia [`CONTRIBUTING.md`](CONTRIBUTING.md) antes de abrir contribuições; vulnerabilidades devem ser
reportadas conforme [`SECURITY.md`](SECURITY.md) e a convivência segue o
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

## Licença

Distribuído sob a licença MIT. Veja [`LICENSE`](LICENSE) para mais detalhes.

---

<p align="center">
  Feito para estudar idiomas com calma, curiosidade e privacidade.
</p>
