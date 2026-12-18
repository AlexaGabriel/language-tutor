# Usage guide — meu-tutor

This guide explains how to use each part of the app day to day. For installation and setup,
see the [README](../README.en.md).

## 1. Before you start

1. Make sure the server is running:
   ```powershell
   .\run.ps1
   ```
2. Open [http://127.0.0.1:8010](http://127.0.0.1:8010) in your browser.
3. Allow microphone access when the browser asks.
4. On the first run, Whisper may download the `small` model. Wait for it before recording audio.

> Tip: use Chrome or Edge. Recording relies on `AudioContext` and `getUserMedia`.

## 2. Main screen

The interface has three areas:

- **Top bar:** brand, language/level/scenario selectors and the **Novo papo** (New chat) button.
- **Tabs:** Today, Placement test, Chat, Lesson, Reading, Translation, Flashcards, Review and Progress.
- **Footer:** a reminder that everything runs locally.

The **Novo papo** button saves a summary of the current conversation into long-term memory and
starts a new conversation with the opening message for the selected scenario.

### Today

The **Hoje** (Today) tab is the home screen. It shows your study streak, daily action goal, XP and a
plan for the day: continue the current lesson, review due cards, revisit recent mistakes and get
reading, translation or chat suggestions. Mark items as done as you go; each action opens the
matching tab.

## 3. Settings

### Language

Choose **English** or **Spanish**. Each language has its own level, scenario, history, flashcards
and statistics.

### Level

Levels follow the CEFR scale:

| Level | Profile | What to expect |
| --- | --- | --- |
| **A1** | Absolute beginner | Very short sentences, present tense, simple questions. |
| **A2** | Basic | Everyday sentences, simple past, 2–3 sentences per reply. |
| **B1** | Intermediate | Natural conversation, phrasal verbs, tense corrections. |
| **B2** | Upper intermediate | Idiomatic language, idea debates, nuance corrections. |
| **C1** | Advanced | Sophisticated register, cohesion, style and pragmatic precision. |

The level changes the tutor's vocabulary, the audio speed, how strictly it corrects you and where you
start on the adaptive trail.

### Scenario

| Scenario | Focus |
| --- | --- |
| **Daily & Travel** | Restaurants, shopping, health, routines, city life, social interactions. |
| **Career & Tech** | Interviews, software architecture, AI, teamwork. |
| **Culture & Current Affairs** | Movies, music, science, books, society and technology. |

Changing the scenario updates the tutor's behavior for the next messages. To start fresh with that
scenario's opening message, use **Novo papo**.

## 3.1 Placement test

The **Teste de nível** (Placement test) tab estimates your current CEFR in **English or Spanish**
(according to the language selected at the top):

1. Open the **Teste de nível** tab and click **Começar o teste** (Start test).
2. Answer **30 objective questions** on grammar, vocabulary, reading and listening (A1 to C1),
   drawn and shuffled from a validated bank of 60 questions per language. Listening questions can
   be played up to twice.
3. In the final step, write a short response to the prompt (aim for 80–120 words).
4. Click **Enviar teste** (Submit test). Objective questions are graded deterministically on the
   server and writing is evaluated by a local AI judge.
5. Review your estimated CEFR, subscores per skill, strengths/weaknesses and attempt history.
   Applying the level to the trail is optional.

The test takes about 12–18 minutes without consulting references; speaking is not assessed and the
result is an estimate, not an official certificate.

## 4. Chat tab

### Sending text

1. Type in the target language in the bottom field.
2. Press **Enter** or click **Enviar** (Send).
3. The tutor replies in the target language and always ends with a question.

Portuguese is accepted, but try to write in the language you are studying. The tutor will understand
and correct what is needed.

### Recording voice

1. Click **Falar** (Speak). The button enters recording mode (pulsing square).
2. Speak normally, close to the microphone.
3. Click **Parar** (Stop).
4. Whisper transcribes the audio and sends it to the tutor.

If microphone access is denied, check the site permissions in your browser. If nothing is captured,
the app tells you it could not understand the audio.

### Corrections

When there is a mistake relevant to your level, an orange block appears below the reply:

- **Original sentence** struck through;
- **Corrected version** in green;
- **Short explanation** in Portuguese;
- **Grammar topic** (e.g. Prepositions, Present Perfect).

The tutor does not correct everything all the time: it prioritizes mistakes appropriate to your level
so the conversation keeps flowing.

### Reply audio

- Click **Ouvir resposta** (Listen to reply) on any tutor message.
- The audio dock appears in the bottom-right corner with an equalizer.
- Use **1x** to toggle between normal speed and **0.85x**.
- Click **Parar** to stop.

Browsers may block autoplay on the first load. If that happens, click **Ouvir resposta** manually.

### Conversation memory

The app stores history in SQLite. Every few messages, the tutor summarizes the context and saves it
to long-term memory. This lets it remember preferences and experiences across sessions.

**Novo papo** saves that summary and clears the current conversation. The scenario and level stay the
same.

Memory also stores structured facts by category. You can review and edit everything in the
**Progress** tab.

## 5. Lesson tab

**Teacher mode** organizes study into an A1–C1 trail with **40 authored lessons per language**
(English and Spanish), split into two units per level. Each unit combines grammar, vocabulary
chunks, dialogues, applied practice and a checkpoint mission, using general contexts.

The base lessons are ready to use (validated local seed): opening a module does not wait for the
local model to generate anything. AI is only called for chat, reading and, in lessons, to judge open
translation answers that did not match the expected answers. Personal remedial lessons are still
generated on demand.

### How the trail works

- The current module is highlighted.
- Completed modules can be reviewed at any time.
- Earlier levels stay available for review.
- Recurring mistakes can automatically create **Remedial** lessons.
- Each lesson suggests curated external videos by level/theme and a YouTube search.
- Select any text in chat, reading or lessons to translate, listen or save it as a card.

### Taking a lesson

1. Open the **Aula** tab.
2. Click **Começar** (Start) or **Continuar** (Continue) on the current module.
3. Read the board: Portuguese explanation, 3 progressive examples, a common pitfall and the first exercise.
4. Answer the **7 activities** by text or click **Falar** (Speak); you can reveal an answer before advancing.
5. The tutor evaluates, corrects and proposes the next step.
6. The lesson is completed when every activity has been answered.

Module XP is proportional to accuracy (up to **80 XP**) and completion adds **20 XP**, up to
**100 XP per module**. The server calculates XP and accuracy, not the model.

### Progress and review

- The step bar shows how many exercises you have completed.
- **Refazer aula** (Redo lesson) clears the lesson history but **does not remove XP already earned**.
- Total XP appears at the top of the Lesson tab and in the Progress tab.

### Lesson audio

- The first exercise plays automatically when the browser allows it.
- Use **Ouvir** (Listen) on examples and tutor replies.
- The **Falar** button records your answer and sends it through the same evaluation as text.

## 6. Reading tab

### Generating a passage

1. (Optional) Type a topic, for example: `trip to Madrid`, `tech interview`, `cinema`.
2. Click **Gerar texto** (Generate text).
3. The passage is generated at your current level.

If you leave the topic empty, the model picks among travel, technology, culture and science.

### Listening to the passage

Click **Ouvir texto** (Listen to text) at the top of the generated passage. Audio uses the Piper voice
for the selected language and the level's speed.

### Key vocabulary

Each passage comes with 3 important expressions:

- **Ouvir:** pronunciation of the expression alone.
- **+ Card:** saves the expression as a flashcard, with translation and passage title.
- **Salvar todos:** saves all expressions at once.

Repeated expressions are not duplicated within the same language.

### Comprehension question

1. Read the question (or click **Ouvir pergunta**).
2. Write your answer in the target language.
3. Click **Responder** (Answer).
4. The tutor confirms whether you understood, gives short feedback and may correct your grammar.

Feedback also has audio and, if there is a mistake, a correction block.

## 6.1 Translation tab

The **Tradução** (Translation) tab trains guided translation between the target language and
Portuguese:

1. Choose the direction: **target language → Portuguese** or **Portuguese → target language**.
2. (Optional) Type a topic and click **Gerar texto** (Generate text).
3. Type your translation in the answer field and click **Corrigir** (Check).
4. The AI judge evaluates meaning, shows a natural version, an explanation in Portuguese and the
   relevant grammar topic. You can retry or generate another text.

## 7. Flashcards tab

Flashcards can be created from reading vocabulary, selected snippets in chat/lessons through the
selection translator, or manually in the tab itself. Each card stores:

- term in the target language;
- Portuguese translation;
- level;
- source passage;
- mastery counter.

### Flipping the card

Click the card to switch between the front (term) and the back (translation and context).

### Listening

Click **Ouvir** to generate the term's pronunciation.

### Grading mastery

| Button | Effect |
| --- | --- |
| **Errei** (Again) | Resets the mastery counter. The card goes back to the top of the queue. |
| **Difícil** (Hard) | Reduces mastery by 1 (minimum 0). |
| **Dominei** (Good) | Increases mastery by 1. |

Cards are sorted from lowest to highest mastery, so the hardest ones appear first.

### Deleting

Use the trash icon on the card. Deletion is permanent.

## 8. Review tab

Review lists mistakes recorded for the current language:

- grammar topic;
- original sentence (struck through);
- corrected version;
- explanation;
- number of times it has been reviewed.

Actions:

- **Ouvir:** pronunciation of the corrected version.
- **Marcar revisado:** increments the review counter and refreshes the list.

Items with fewer reviews appear first. Mistakes are recorded automatically in the Chat and Reading
tabs when the tutor detects a problem.

## 9. Progress tab

Shows, for English and Spanish:

- current level;
- total XP;
- completed modules and the current module;
- total registered mistakes;
- total completed reviews;
- the topics that appear most in mistakes, with a proportional bar.

Use this tab to decide what to study next. Many `Prepositions` mistakes, for example, mean it is worth
reviewing prepositions before moving on.

### Tutor memory

The bottom of the tab shows what the tutor remembers about you for that language:

- **Narrative summary:** the overall context from previous conversations.
- **Structured facts:** preferences, goals, events, topics and durable information.

Actions:

- **Atualizar** (Refresh): forces a new memory extraction from recent history.
- **Limpar** (Clear): deletes all memory for that language.
- **Trash icon:** removes a specific fact.

Memory is separated by language and also feeds future lessons and conversations.

## 10. Suggested study routine (20 minutes)

1. **5 min — Lesson:** advance one step on the trail and read the board carefully.
2. **3 min — Chat:** answer the opening question and try to use a new structure.
3. **5 min — Reading:** generate a passage about something you like and read it aloud.
4. **4 min — Vocabulary:** save 3–5 expressions and listen to each one.
5. **3 min — Review and Progress:** revisit mistakes, check XP and review tutor memory.

## 11. Data and privacy

- Everything lives in `study_logs.db` at the project root.
- To back up, copy that file while the server is stopped.
- To reset all progress, stop the server and delete `study_logs.db`. The app recreates the database
  on the next start.
- No text or audio is sent to external services. Ollama, Whisper and Piper run locally.

## 12. Shortcuts and details

- **Enter** in the chat field sends the message.
- **Enter** in the reading answer field submits the answer.
- The audio dock can be closed with **Parar**.
- Audio speed is remembered while the page is open.
- The selected language reloads that language's session with its own history.

## 13. Troubleshooting

### The server runs, but the chat does not reply

- Make sure Ollama is running: `ollama list`.
- Make sure the model exists: `meu-tutor` should appear in the list.
- If it does not, run `ollama create meu-tutor -f Modelfile`.

### Voice or audio errors

- Check that the files are in `voices/` with the exact names:
  `en_US-lessac-medium.onnx` and `es_ES-davefx-medium.onnx` (plus their `.json` files).
- If missing, download them with:
  ```powershell
  .\venv\Scripts\python.exe -m piper.download_voices en_US-lessac-medium es_ES-davefx-medium --download-dir voices
  ```

### Microphone does not work

- Check microphone permission in the icon next to the address bar.
- Close other apps that may be using the microphone.
- Test in Chrome or Edge.

### Audio does not play automatically

Browsers block autoplay before a user interaction. Click **Ouvir resposta** or **Ouvir texto** manually.

### The first reply takes a long time

- Whisper downloads the `small` model on the first run.
- The local model must be loaded into memory on the first call.
- CPU generation is slower. An NVIDIA GPU with CUDA 12 speeds it up significantly.

### The Lesson tab does not show the board

- Base lessons are ready-made and do not depend on Ollama to open; if a personal **remedial** lesson
  fails to generate, make sure Ollama is running and the `meu-tutor` model exists, then try again.
- XP and lesson history are saved; restarting does not remove what you already earned.

### GPU is not being used

- Confirm that the `nvidia-*` packages from `requirements-cuda.txt` are installed.
- Check that the NVIDIA driver and CUDA 12 are available.
- The engine automatically falls back to CPU when CUDA is not found.

### Port 8010 is busy

Run on another port:

```powershell
$env:PORT=8011; .\run.ps1
```

Then open `http://127.0.0.1:8011`.

### I want to start over

There is no login. Delete `study_logs.db` while the server is stopped.

## 14. Current limitations

- English and Spanish only.
- Flashcards can be created from reading passages, chat messages and lessons through the selection translator.
- Audio is generated by local Piper voices; quality varies by language.
- Memory combines a short summary and structured facts; it is not a full transcript.
- The trail has 40 authored lessons per language, plus automatically created remedial lessons.
- The app is single-user and runs locally, with no authentication.

## 15. Getting help

- See the [README](../README.en.md) for installation and architecture.
- Check the Uvicorn terminal logs for error messages.
- If the issue is model-related, test Ollama directly:
  ```powershell
  ollama run meu-tutor
  ```
