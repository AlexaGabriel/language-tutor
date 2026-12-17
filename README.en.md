<p align="center">
  <img src="docs/banner.svg" alt="meu-tutor — local AI language tutor" width="100%">
</p>

<h1 align="center">meu-tutor</h1>

<p align="center">
  A personal language tutor that runs <strong>100% on your machine</strong>: text or voice chat,
  real-time corrections, an adaptive teacher mode, guided reading, flashcards and spaced review.
</p>

<p align="center">
  <a href="README.md">Português</a> ·
  <a href="docs/USAGE_GUIDE.md">Usage guide</a> ·
  <a href="#-api">API</a>
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-01212D?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.165-01212D?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="Ollama" src="https://img.shields.io/badge/Ollama-local-01212D?style=flat-square">
  <img alt="Whisper" src="https://img.shields.io/badge/Whisper-STT-4BB2DC?style=flat-square">
  <img alt="Piper" src="https://img.shields.io/badge/Piper-TTS-4BB2DC?style=flat-square">
  <img alt="MIT License" src="https://img.shields.io/badge/License-MIT-EF420D?style=flat-square">
</p>

---

## About

**meu-tutor** is a language-learning app built around a local language model.
Instead of sending your conversations to a cloud API, everything happens on your machine:
the model replies, Whisper transcribes your voice, Piper generates the audio and SQLite stores your progress.

The interface follows a **Tactile Editorial & Zine** aesthetic: paper, editorial typography,
solid borders and hard offset shadows. No neon gradients, no glassmorphism, no clutter.

> The idea is simple: a study notebook that talks back.

## Features

| Feature | What it does |
| --- | --- |
| **Chat with corrections** | The tutor replies in the target language, adapts vocabulary to your CEFR level and explains mistakes in Portuguese. |
| **Teacher mode** | Adaptive A1–C1 trail with 40 base modules per language, organized into units and general themes, with guided lessons, dialogues, checkpoints, missions and automatic remedial work. |
| **Two-way voice** | Speak through the microphone (Whisper/faster-whisper) and listen to replies (Piper TTS) with adjustable speed. |
| **Guided reading** | Generates level-appropriate passages on any topic, with key vocabulary and a comprehension question. |
| **Flashcards** | Save expressions from reading, hear the pronunciation and grade your mastery with Again / Hard / Good. |
| **Selection translator** | Select text in chat, reading or lessons to translate, listen and save it as a card. |
| **Contextual videos** | Each lesson suggests curated external links by level/theme plus a YouTube search for the topic. |
| **Mistake review** | Every mistake becomes a review item with the corrected version and an explanation. |
| **Progress** | XP, completed modules, mistakes, reviews, weak topics and the current module. |
| **Structured memory** | Facts, preferences, goals and a narrative summary are visible in the Progress tab and can be edited. |
| **Scenarios** | Daily & Travel, Career & Tech, and Culture & Current Affairs. |
| **100% local** | No API key, no telemetry and no data leaving your machine. |

## Stack

- **Backend:** FastAPI + Uvicorn + SQLite
- **LLM:** [Ollama](https://ollama.com) with the `meu-tutor` model (Qwen 4B, Q4 quantized)
- **Speech:** faster-whisper (transcription) and Piper (synthesis)
- **Front-end:** plain HTML, CSS and JavaScript, no framework, self-hosted fonts
- **Typography:** Fraunces, Plus Jakarta Sans and JetBrains Mono

## Architecture

```mermaid
flowchart LR
  B["Browser<br/>HTML + CSS + JS"] -->|HTTP / JSON| F["FastAPI<br/>app/main.py"]
  F --> D[("SQLite<br/>study_logs.db")]
  F --> O["Ollama<br/>meu-tutor model"]
  F --> W["Whisper<br/>faster-whisper"]
  F --> P["Piper<br/>TTS"]
  W -->|transcribed text| F
  P -->|base64 audio| F
  O -->|structured JSON| F
```

The front-end calls the API, which builds the prompt from level, scenario, recurring mistakes, student
memory and trail context. The model response is validated with Pydantic before being stored and
returned. Curriculum, lessons, structured memory and XP all live in the same local SQLite database.

## Demo

<p align="center">
  <img src="docs/screenshots/chat.png" alt="meu-tutor Chat tab" width="100%">
</p>

<p align="center">
  <img src="docs/screenshots/lesson.png" alt="Teacher mode with adaptive trail" width="100%">
</p>

<p align="center">
  <img src="docs/screenshots/flashcards.png" alt="Flashcards tab" width="49%">
  <img src="docs/screenshots/review.png" alt="Mistake review tab" width="49%">
</p>

<p align="center">
  <img src="docs/screenshots/stats.png" alt="Progress tab with tutor memory" width="49%">
  <img src="docs/screenshots/mobile.png" alt="Responsive mobile layout" width="49%">
</p>

Real screenshots of the **Chat**, **Lesson**, **Flashcards**, **Review** and **Progress** tabs, plus the
responsive layout. The `docs/screenshots/chat.svg` mockup is still available as a lightweight fallback.

## Getting started

### Requirements

- Python **3.12+**
- [Ollama](https://ollama.com) installed and running
- NVIDIA GPU with CUDA 12 (optional; CPU works, but is slower)
- About 3 GB free for the model + ~500 MB for the Whisper `small` model
- A modern browser with microphone permission (Chrome or Edge recommended)
- Node.js 18+ (optional; only needed to rebuild the front-end from `front/src`)

### 1. Clone and create the environment

```powershell
git clone https://github.com/AlexaGabriel/language-tutor.git
cd language-tutor
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Linux/macOS:

```bash
source venv/bin/activate
```

### 2. Local model and voices (setup script)

With the virtual environment active, the quickest path is to run the setup script:

```powershell
.\venv\Scripts\python.exe scripts\setup.py --download-model
```

It downloads the Q4_K_M GGUF (~2.7 GB) from
[`unsloth/Qwen3.5-4B-GGUF`](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF), creates the
`meu-tutor` model in Ollama and downloads the Piper voices. Without `--download-model`, the script
only validates what is already installed and reports what is missing.

#### Manual steps (optional)

Download `Qwen3.5-4B-Q4_K_M.gguf` from [Hugging Face](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF)
and save it at the project root as `Qwen3.5-4B.Q4_K_M.gguf` (the name used by `Modelfile`):

```text
FROM ./Qwen3.5-4B.Q4_K_M.gguf
```

Create the model in Ollama:

```powershell
ollama create meu-tutor -f Modelfile
ollama list
```

> The GGUF file is not versioned because of its size. If your file has a different name, update the
> `FROM` line in `Modelfile` before creating the model. You can also use another model already
> installed in Ollama: `ollama pull qwen2.5:3b` and start the app with `OLLAMA_MODEL=qwen2.5:3b`.

### 3. Piper voices (optional)

The setup script in step 2 already downloads the voices. To download them manually, with the
virtual environment active:

```powershell
.\venv\Scripts\python.exe -m piper.download_voices en_US-lessac-medium es_ES-davefx-medium --download-dir voices
```

Or download manually from [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices):

- `voices/en_US-lessac-medium.onnx` and `voices/en_US-lessac-medium.onnx.json`
- `voices/es_ES-davefx-medium.onnx` and `voices/es_ES-davefx-medium.onnx.json`

These are the exact filenames expected by the app. Without the voices the app keeps working in
text mode (tutor audio is unavailable).

### 4. Start the server

```powershell
.\run.ps1
```

Or manually:

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

Open [http://127.0.0.1:8010](http://127.0.0.1:8010). To check whether Ollama, the model and the
voices are ready, open [http://127.0.0.1:8010/api/health](http://127.0.0.1:8010/api/health).

> On first use of the microphone, faster-whisper downloads the `small` model automatically.
> This may take a few minutes depending on your connection.

### Environment variables

Set these in your shell before starting the server (the app does not load `.env` automatically):

| Variable | Default | Description |
| --- | --- | --- |
| `STUDY_DB_PATH` | `study_logs.db` | Path to the local SQLite database. |
| `OLLAMA_MODEL` | `meu-tutor` | Ollama model name. |
| `OLLAMA_HOST` | empty (local) | Ollama server URL, e.g. `http://127.0.0.1:11434`. |
| `OLLAMA_TIMEOUT_S` | `300` | Ollama request timeout (seconds). |
| `WHISPER_MODEL` | `small` | faster-whisper model for transcription. |
| `VOICES_DIR` | `voices` | Piper voices directory. |
| `DICTIONARY_DB` | `data/dictionary.db` | Offline dictionary database. |
| `PORT` | `8010` | Port used by `run.ps1`/`run.bat`. |

### GPU or CPU?

The engine detects CUDA automatically through `ctranslate2`. With a GPU it uses `float16`;
without one it uses `int8` on CPU. The `nvidia-*` packages in `requirements.txt` are optional —
remove them for a CPU-only install.

## Quick usage

1. Pick **language**, **level** and **scenario** at the top.
2. In **Aula** (Lesson), follow the trail for your level, read the lesson board and answer the 3 steps.
3. In **Chat**, type or click **Falar** (Speak) to record.
4. Read the correction and listen to the tutor's reply.
5. Go to **Leitura** (Reading), generate a passage and save vocabulary with **+ Card**.
6. In **Flashcards**, flip cards and grade them with **Errei / Difícil / Dominei**.
7. In **Revisão** (Review), revisit mistakes. In **Progresso**, check XP, modules and tutor memory.

The full walkthrough, tips and troubleshooting are in
[`docs/USAGE_GUIDE.md`](docs/USAGE_GUIDE.md).

## Project structure

```text
language-tutor/
├─ app/
│  ├─ main.py            # API routes and front-end mounting
│  ├─ tutor_engine.py    # Ollama, Whisper, Piper and prompts
│  ├─ database.py        # SQLite: curriculum, lessons, memory, mistakes and progress
│  ├─ curriculum_seed.json # 40 base modules per language (A1–C1)
│  ├─ videos_seed.json   # curated channel/video catalog by level and theme
│  └─ __init__.py
├─ scripts/
│  ├─ setup.py           # validates Ollama/model and downloads GGUF/voices
│  ├─ build_lessons_seed.py
│  ├─ pregenerate_lessons.py
│  └─ build_dictionary.py
├─ static/
│  ├─ index.html         # interface structure
│  ├─ styles.css         # editorial design system
│  ├─ app.js             # state, API calls and interactions
│  ├─ favicon.svg
│  └─ fonts/             # Fraunces, Plus Jakarta Sans, JetBrains Mono
├─ docs/
│  ├─ banner.svg
│  ├─ GUIA_DE_USO.md
│  ├─ USAGE_GUIDE.md
│  └─ screenshots/
├─ voices/               # Piper models (not versioned)
├─ Modelfile
├─ requirements.txt
├─ run.ps1
├─ study_logs.db         # generated at runtime (not versioned)
└─ Qwen3.5-4B.Q4_K_M.gguf # not versioned
```

## API

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Diagnostics: Ollama reachable, model present and Piper voices installed. |
| `GET` | `/api/init/{lang}` | Loads level, scenario, memory and session history. |
| `POST` | `/api/level` | Updates the CEFR level for a language. |
| `POST` | `/api/scenario` | Changes the conversation scenario. |
| `POST` | `/api/chat` | Sends a text message and receives the tutor reply. |
| `POST` | `/api/audio` | Sends audio, transcribes it and processes the turn. |
| `POST` | `/api/chat/reset/{lang}` | Saves memory and starts a new conversation. |
| `GET` | `/api/curriculum/{lang}` | Returns the adaptive trail, modules and progress. |
| `GET` | `/api/lessons/{id}` | Loads a lesson board, history and progress. |
| `POST` | `/api/lessons/{id}/start` | Starts or resumes a lesson and generates the board if needed. |
| `POST` | `/api/lessons/{id}/turn` | Evaluates an answer, updates XP and advances the step. |
| `POST` | `/api/lessons/{id}/audio` | Transcribes and evaluates a spoken lesson answer. |
| `POST` | `/api/lessons/{id}/reset` | Restarts a lesson without removing XP already earned. |
| `POST` | `/api/read` | Generates a reading passage at the current level. |
| `POST` | `/api/read/answer` | Evaluates a comprehension answer. |
| `POST` | `/api/translate` | Translates a term or text into Portuguese (with local cache). |
| `GET` | `/api/videos/{lang}` | Returns curated external videos by level/theme and a YouTube search URL. |
| `POST` | `/api/tts` | Generates audio for arbitrary text. |
| `GET` | `/api/review/{lang}` | Lists mistakes for review. |
| `POST` | `/api/review/{id}/done` | Marks a mistake as reviewed. |
| `POST` | `/api/flashcards` | Saves a flashcard. |
| `GET` | `/api/flashcards/{lang}` | Lists flashcards for a language. |
| `POST` | `/api/flashcards/{id}/grade` | Grades a card: `again`, `hard` or `good`. |
| `POST` | `/api/flashcards/{id}/master` | Increments card mastery (legacy compatibility). |
| `DELETE` | `/api/flashcards/{id}` | Deletes a flashcard. |
| `GET` | `/api/stats` | XP, modules, mistakes, reviews and topics per language. |
| `GET` | `/api/memory/{lang}` | Lists the summary and structured memory items. |
| `POST` | `/api/memory/{lang}/refresh` | Extracts new memories from recent history. |
| `DELETE` | `/api/memory/{lang}/{id}` | Deletes a specific memory item. |
| `DELETE` | `/api/memory/{lang}` | Clears all structured memory for a language. |

## Privacy and data

- The model runs through **Ollama**, locally. There are no third-party API calls.
- Audio and text are processed on your machine.
- History, curriculum, lessons, structured memory, mistakes and flashcards live in `study_logs.db`.
- To start over, stop the server and delete `study_logs.db`.
- The first run may download the Whisper model and Piper voices. After that, usage is offline.

## Roadmap

- [ ] More languages beyond English and Spanish
- [ ] Flashcard export/import (CSV/Anki)
- [ ] Daily goals and study streaks
- [ ] Dark mode
- [ ] Automated API tests
- [ ] Docker packaging

## License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for details.

---

<p align="center">
  Built for studying languages with calm, curiosity and privacy.
</p>
