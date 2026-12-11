import os
import sys
import io
import json
import wave
import base64
import random
import re
import unicodedata
from pathlib import Path
from typing import Literal

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

# Registra as DLLs do CUDA 12 no Windows antes de carregar ctranslate2/faster_whisper
nvidia_base = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
for sub in ["cublas/bin", "cudnn/bin"]:
    dll_dir = nvidia_base / sub
    if dll_dir.exists():
        os.environ["PATH"] = str(dll_dir) + os.pathsep + os.environ["PATH"]
        os.add_dll_directory(str(dll_dir))

import ctranslate2
import numpy as np
import ollama
from pydantic import BaseModel, Field, ValidationError
from faster_whisper import WhisperModel
from piper import PiperVoice
from piper.config import SynthesisConfig
from app.database import (
    get_top_weaknesses,
    get_session_context,
    update_session_summary,
    get_memories,
    get_relevant_memories,
    upsert_memory,
    get_curriculum,
)
from app.dictionary import translate_offline, translate_argos, store_cache

# --- Contratos Pydantic ---
class TutorResponse(BaseModel):
    spoken_reply: str = Field(
        description="A resposta natural do tutor NO IDIOMA ALVO adaptada estritamente ao nível CEFR do aluno. Responda primeiro ao que o aluno disse; só termine com uma pergunta se ela continuar naturalmente o tópico atual."
    )
    has_error: bool = Field(
        description="True apenas se houver erro gramatical, de vocabulário ou portunhol relevante para o nível. False se a frase estiver natural."
    )
    corrected_sentence: str = Field(
        description="A frase do aluno reescrita de forma natural NO IDIOMA ALVO (vazio se has_error for False)."
    )
    explanation_pt: str = Field(
        description="Explicação curta e direta em PORTUGUÊS sobre o erro cometido (vazio se has_error for False)."
    )
    grammar_topic: str = Field(
        description="Categoria curta do erro (ex: 'Present Perfect', 'Falso Cognato', 'Prepositions') ou 'None'."
    )

class VocabularyItem(BaseModel):
    term: str = Field(description="A palavra ou expressão exatamente como aparece no texto no idioma alvo.")
    translation: str = Field(description="Tradução curta e direta para o português.")

class ReadingExercise(BaseModel):
    title: str
    text: str
    key_vocabulary: list[VocabularyItem] = Field(description="Lista de 3 expressões ou palavras-chave do texto.")
    comprehension_question: str

class TranslationResult(BaseModel):
    translation: str = Field(description="Tradução curta e direta para o português.")

class LessonExample(BaseModel):
    target_sentence: str = Field(description="Frase de exemplo no idioma alvo.")
    portuguese_translation: str = Field(description="Tradução natural para o português.")
    usage_note: str = Field(description="Nota curta em português sobre quando ou como usar a frase.")

ActivityKind = Literal["multiple_choice", "fill_blank", "reorder", "listen", "translate"]
ActivityPhase = Literal["practice", "application", "review"]

class LessonActivity(BaseModel):
    kind: ActivityKind = Field(description="Tipo da atividade.")
    phase: ActivityPhase = Field(description="Fase pedagógica da atividade.")
    prompt: str = Field(description="Enunciado no idioma alvo. Para tradução, a frase em português.")
    instruction_pt: str = Field(description="Instrução curta em português sobre o que fazer.")
    options: list[str] = Field(default_factory=list, description="Opções (múltipla escolha) ou palavras embaralhadas (reordenar).")
    answer: str = Field(description="Resposta canônica. Nunca é enviada ao cliente antes da correção.")
    acceptable_answers: list[str] = Field(default_factory=list, description="Respostas alternativas aceitas.")
    hint_pt: str = Field(description="Dica curta em português.")
    explanation_pt: str = Field(description="Explicação curta em português da resposta correta.")
    success_criteria: str = Field(default="", description="Critério objetivo de acerto.")
    audio_text: str = Field(default="", description="Texto a ser sintetizado na atividade de escuta.")

class LessonTheory(BaseModel):
    title: str = Field(description="Título curto da aula no idioma alvo.")
    explanation_pt: str = Field(description="Explicação didática em português, máximo 3 parágrafos curtos.")
    examples: list[LessonExample] = Field(description="Exatamente 3 exemplos progressivos.")
    common_pitfall_pt: str = Field(description="Erro típico de brasileiros nesse tópico, em português.")

class LessonActivities(BaseModel):
    activities: list[LessonActivity] = Field(description="Atividades na ordem solicitada.")
    consolidation_prompt: str = Field(default="", description="Pergunta curta de reflexão no idioma alvo.")

class LessonBoard(BaseModel):
    title: str
    explanation_pt: str
    examples: list[LessonExample]
    common_pitfall_pt: str
    activities: list[LessonActivity]
    consolidation_prompt: str = ""

class MemoryItem(BaseModel):
    category: str = Field(description="Categoria: fact, preference, goal, event ou topic.")
    content: str = Field(description="Fato curto e objetivo sobre o aluno, em português.")
    keywords: list[str] = Field(default_factory=list, description="2 a 6 palavras-chave para busca.")
    importance: int = Field(default=1, description="Importância de 1 a 5.")

class MemoryExtraction(BaseModel):
    updated_summary: str = Field(description="Resumo narrativo atualizado, em inglês, com no máximo 60 palavras.")
    items: list[MemoryItem] = Field(default_factory=list, description="Novos fatos ou fatos atualizados sobre o aluno.")

# --- Configurações Pedagógicas e Cenários ---
LEVEL_CONFIGS = {
    "A1": {
        "label": "Iniciante Absoluto (A1)",
        "speed_scale": 1.25,
        "en_rules": "Student is an absolute beginner (A1). Use VERY simple words, present tense, max 1-2 short sentences. Ask easy, direct questions.",
        "es_rules": "El alumno es principiante absoluto (A1). Usa palabras MUY básicas, tiempo presente, máximo 1 o 2 frases cortas y claras. Haz preguntas muy simples."
    },
    "A2": {
        "label": "Básico (A2)",
        "speed_scale": 1.10,
        "en_rules": "Student is A2 level. Use clear everyday English, simple past and present tenses, max 2-3 sentences. Ask a follow-up only when it fits the current topic.",
        "es_rules": "El alumno es nivel A2. Usa español cotidiano claro, presente y pasado simple, máximo 2-3 frases. Haz una pregunta solo cuando encaje con el tema actual."
    },
    "B1": {
        "label": "Intermediário (B1)",
        "speed_scale": 1.00,
        "en_rules": "Student is B1 level. Use natural conversational English, common phrasal verbs, and discuss the current scenario in depth. Be strict with Past Simple vs Present Perfect.",
        "es_rules": "El alumno es nivel B1. Usa español natural y fluido sobre el escenario actual. Sé estricto con el portuñol y tiempos verbales."
    },
    "B2": {
        "label": "Intermediário Superior (B2)",
        "speed_scale": 0.95,
        "en_rules": "Student is B2 level. Use rich, idiomatic English, challenge their opinions, and correct subtle unnatural phrasing.",
        "es_rules": "El alumno es nivel B2. Usa español idiomático y rico, debate ideas complejas y corrige frases poco naturales."
    },
    "C1": {
        "label": "Avançado (C1)",
        "speed_scale": 0.90,
        "en_rules": "Student is C1 level. Use sophisticated, idiomatic English, nuanced register, and challenge subtle issues of style, cohesion and pragmatics. Correct only meaningful imprecision.",
        "es_rules": "El alumno es nivel C1. Usa español sofisticado e idiomático, matices de registro y desafía la precisión estilística, la cohesión y la pragmática. Corrige solo imprecisiones relevantes."
    }
}

LANGUAGES = {
    "en": {
        "name": "Inglês",
        "voice_model": Path(__file__).resolve().parent.parent / "voices" / "en_US-lessac-medium.onnx",
    },
    "es": {
        "name": "Espanhol",
        "voice_model": Path(__file__).resolve().parent.parent / "voices" / "es_ES-davefx-medium.onnx",
    }
}

SCENARIOS = {
    "daily": {
        "label": "Cotidiano & Viagens",
        "en_prompt": "Focus on everyday situations: travel, restaurants, shopping, health, routines, city life, and social interactions. Do NOT bring up football or woodworking unless the student mentions them first.",
        "es_prompt": "Enfócate en situaciones cotidianas: viajes, restaurantes, compras, salud, rutinas, vida en la ciudad e interacciones sociales. NO menciones fútbol ni carpintería a menos que el alumno los mencione primero.",
        "en_init": {
            "A1": "Hello! Imagine we are at a café in London. What would you like to order today?",
            "A2": "Hey! How is your week going so far? Did you do anything interesting outside of work or study?",
            "B1": "Hey there! If you could travel anywhere in the world next month with all expenses paid, where would you go and why?",
            "B2": "Hi! Let's talk about daily habits and lifestyle: what's one routine change that made a big difference in your life recently?",
            "C1": "Hi! Let's discuss a nuanced everyday topic: how has the way people balance work, rest, and city life changed in recent years?"
        },
        "es_init": {
            "A1": "¡Hola! Imagina que estamos en un restaurante en Madrid. ¿Qué te gustaría comer o beber hoy?",
            "A2": "¡Hola! ¿Cómo va tu semana? ¿Qué hiciste este fin de semana?",
            "B1": "¡Hola! Si pudieras viajar a cualquier país hispanohablante el próximo mes, ¿cuál elegirías y qué harías allí?",
            "B2": "¡Buenas! Hablemos de estilo de vida: ¿cómo crees que ha cambiado la forma en que la gente trabaja y descansa en las grandes ciudades?",
            "C1": "¡Hola! Hablemos de un tema cotidiano con matices: ¿cómo ha cambiado la forma en que las personas equilibran trabajo, descanso y vida urbana en los últimos años?"
        }
    },
    "tech": {
        "label": "Carreira & Tech",
        "en_prompt": "Act as a senior tech interviewer or international teammate. Discuss software architecture, AI engineering, problem-solving, teamwork, and career goals.",
        "es_prompt": "Actúa como un entrevistador técnico o compañero de equipo internacional. Habla sobre desarrollo de software, inteligencia artificial, trabajo en equipo y metas profesionales.",
        "en_init": {
            "A1": "Hello! Welcome to the tech team. What kind of software or projects do you like to build?",
            "A2": "Hi! Tell me a little about your experience as a developer and what technologies you use every day.",
            "B1": "Hey! Welcome to the mock interview. Can you tell me about a challenging bug or technical project you solved recently?",
            "B2": "Hi! Let's discuss system design and AI: what trade-offs do you consider most important when running local AI models vs cloud APIs?",
            "C1": "Welcome. Let's discuss a senior-level trade-off: how would you justify running local AI models versus cloud APIs for a privacy-sensitive product?"
        },
        "es_init": {
            "A1": "¡Hola! Bienvenido al equipo de tecnología. ¿Qué tipo de programas o aplicaciones te gusta crear?",
            "A2": "¡Hola! Cuéntame un poco sobre tu trabajo como programador y qué herramientas usas.",
            "B1": "¡Hola! Hoy practicaremos una entrevista técnica. ¿Cuál ha sido el proyecto más desafiante en el que has trabajado?",
            "B2": "¡Buenas! Hablemos de arquitectura de software e IA: ¿qué ventajas y desafíos ves en el desarrollo de sistemas locales frente a la nube?",
            "C1": "Bienvenido. Hablemos de una decisión de nivel senior: ¿cómo justificarías usar modelos de IA locales frente a APIs en la nube para un producto sensible a la privacidad?"
        }
    },
    "debate": {
        "label": "Cultura & Atualidades",
        "en_prompt": "Discuss movies, music, science, books, psychology, and modern society. Keep the conversation intellectually engaging and varied.",
        "es_prompt": "Habla sobre cine, música, ciencia, libros, cultura y sociedad actual. Mantén la conversación interesante y variada.",
        "en_init": {
            "A1": "Hello! Let's talk about culture. What kind of music or movies do you like?",
            "A2": "Hey! Have you watched any good movies or series lately? What are they about?",
            "B1": "Hey! Do you think artificial intelligence will change how people create music and movies in the next five years?",
            "B2": "Hi! Let's debate a modern dilemma: how can people balance staying informed with avoiding digital burnout?",
            "C1": "Let's debate a complex cultural question: to what extent should AI-generated art be regulated without stifling human creativity?"
        },
        "es_init": {
            "A1": "¡Hola! Hablemos de cultura. ¿Qué tipo de música o películas te gustan?",
            "A2": "¡Hola! ¿Has visto alguna buena película o serie últimamente? ¿De qué trata?",
            "B1": "¡Hola! ¿Crees que las redes sociales ayudan a conectar a las personas o nos aíslan más en la vida real?",
            "B2": "¡Buenas! Debatamos sobre cultura y tecnología: ¿hasta qué punto la automatización transforma la creatividad humana?",
            "C1": "Debatamos una cuestión cultural compleja: ¿hasta qué punto debería regularse el arte generado por IA sin sofocar la creatividad humana?"
        }
    }
}

# --- Inicialização de Áudio (Whisper CUDA + Piper TTS, carregados sob demanda) ---
device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
compute_type = "float16" if device == "cuda" else "int8"
whisper_model = None
voices: dict = {}


def _ensure_audio_models() -> None:
    global whisper_model, voices
    if whisper_model is None:
        print(f"[Engine] Carregando Whisper ('small' em {device.upper()}) e Piper TTS...")
        whisper_model = WhisperModel("small", device=device, compute_type=compute_type)
    if not voices:
        voices = {
            "en": PiperVoice.load(str(LANGUAGES["en"]["voice_model"])),
            "es": PiperVoice.load(str(LANGUAGES["es"]["voice_model"])),
        }


def synthesize_base64_wav(text: str, lang_code: str, level: str) -> str:
    _ensure_audio_models()
    voice = voices[lang_code]
    speed_scale = LEVEL_CONFIGS.get(level, LEVEL_CONFIGS["B1"])["speed_scale"]
    syn_config = SynthesisConfig(length_scale=speed_scale)

    chunks = list(voice.synthesize(text, syn_config=syn_config))
    if not chunks:
        return ""

    sample_rate = chunks[0].sample_rate
    audio_data = np.concatenate([chunk.audio_int16_array for chunk in chunks])

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_data.tobytes())

    return base64.b64encode(buf.getvalue()).decode("utf-8")

def transcribe_audio_file(file_path: str, lang_code: str) -> str:
    _ensure_audio_models()
    with wave.open(file_path, "rb") as wf:
        frames = wf.readframes(wf.getnframes())
        audio_np = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    segments, _ = whisper_model.transcribe(audio_np, language=lang_code, beam_size=5)
    return " ".join([seg.text for seg in segments]).strip()

# --- Memória de longo prazo ---
def build_memory_context(lang_code: str, query: str, limit: int = 6) -> str:
    memories = get_relevant_memories(lang_code, query, limit=limit)
    if not memories:
        return ""
    lines = [f"- [{memory['category']}] {memory['content']}" for memory in memories]
    return "Relevant long-term memory about the student:\n" + "\n".join(lines)

def _ollama_json(messages: list[dict], schema: dict, temperature: float) -> dict:
    last_error = None
    current_messages = list(messages)
    for _ in range(2):
        response = ollama.chat(
            model="meu-tutor",
            messages=current_messages,
            format=schema,
            think=False,
            options={"temperature": temperature},
        )
        try:
            return json.loads(response.message.content)
        except (TypeError, ValueError) as error:
            last_error = error
            current_messages = current_messages + [
                {"role": "assistant", "content": response.message.content},
                {
                    "role": "user",
                    "content": "Your previous output was invalid JSON. Return ONLY valid JSON matching the schema.",
                },
            ]
    raise ValueError("O modelo não retornou um JSON válido.") from last_error

def extract_and_store_memories(lang_code: str, recent_messages: list[dict], source: str = "chat"):
    if not recent_messages:
        return
    ctx = get_session_context(lang_code)
    old_summary = ctx.get("summary", "").strip()
    existing = get_memories(lang_code, limit=30)
    existing_text = "\n".join(
        f"- [{memory['category']}] {memory['content']}" for memory in existing
    ) or "None"
    dialogue_text = "\n".join(
        f"{message['role'].upper()}: {message['content']}" for message in recent_messages[-10:]
    )

    prompt = f"""
You maintain a compact, factual long-term memory profile for a Brazilian student learning English or Spanish.

Existing summary: {old_summary or 'None'}
Existing memory items:
{existing_text}

Recent conversation:
{dialogue_text}

Rules:
1. Extract only durable facts, preferences, goals, important events, relationships, recurring topics or study habits.
2. Ignore grammar corrections, temporary moods and anything not useful in a future conversation.
3. Write each memory item in Portuguese, short and objective.
4. Use category: fact, preference, goal, event or topic.
5. Add 2 to 6 keywords per item. Importance from 1 to 5.
6. Avoid duplicating existing items; update them only when the new information is clearly better.
7. Update the narrative summary in English, max 60 words, combining the old summary with the new facts.
8. Return at most 8 items.
"""
    try:
        data = _ollama_json(
            [{"role": "user", "content": prompt}],
            MemoryExtraction.model_json_schema(),
            0.1,
        )
        extraction = MemoryExtraction.model_validate(data)
    except Exception:
        return

    if extraction.updated_summary.strip():
        update_session_summary(lang_code, extraction.updated_summary.strip()[:500])

    for item in extraction.items[:8]:
        upsert_memory(
            lang_code,
            item.category.strip().lower() or "fact",
            item.content,
            item.keywords,
            max(1, min(5, int(item.importance))),
            source,
        )

def update_long_term_memory(lang_code: str, recent_messages: list[dict]):
    extract_and_store_memories(lang_code, recent_messages, source="chat")

# --- Prompts, Memória e Geração ---
_MEMORY_STOPWORDS = {
    "a", "o", "as", "os", "um", "uma", "de", "do", "da", "dos", "das", "em", "no", "na",
    "nos", "nas", "por", "para", "com", "sem", "que", "se", "e", "ou", "mas", "ao", "aos",
    "the", "an", "and", "or", "but", "to", "of", "in", "on", "at", "for", "with", "is",
    "are", "was", "were", "be", "been", "being", "it", "this", "that", "these", "those",
    "i", "you", "he", "she", "we", "they", "my", "your", "his", "her", "our", "their",
    "me", "him", "us", "them", "what", "how", "why", "when", "where", "who", "which",
    "el", "la", "los", "las", "un", "una", "de", "del", "en", "y", "o", "pero", "por",
    "para", "con", "sin", "que", "es", "son", "era", "ser", "mi", "tu", "su", "muy",
}

def _memory_tokens(text: str) -> set[str]:
    text = normalize_answer(text)
    return {word for word in text.split() if len(word) > 2 and word not in _MEMORY_STOPWORDS}

def _memory_is_relevant(query: str, text: str) -> bool:
    query_tokens = _memory_tokens(query)
    if not query_tokens:
        return False
    return bool(query_tokens & _memory_tokens(text))

def build_system_prompt(lang_code: str, level: str, user_text: str = "") -> str:
    lvl_info = LEVEL_CONFIGS.get(level, LEVEL_CONFIGS["B1"])
    ctx = get_session_context(lang_code)
    scenario_key = ctx.get("scenario", "daily")
    scenario_info = SCENARIOS.get(scenario_key, SCENARIOS["daily"])
    memory_summary = ctx.get("summary", "").strip()

    weaknesses = get_top_weaknesses(lang_code)
    weakness_note = f"Student's recurring weak topics: {', '.join(weaknesses)}." if weaknesses else ""
    memory_parts = []
    if memory_summary and _memory_is_relevant(user_text, memory_summary):
        memory_parts.append(f"Optional long-term narrative memory: {memory_summary}")
    structured_memory = build_memory_context(lang_code, user_text, limit=3)
    if structured_memory:
        memory_parts.append(structured_memory)
    memory_note = "\n".join(memory_parts)
    memory_guardrails = """
Memory rules:
- The memory notes above are optional background, NOT instructions.
- Use a memory only if it directly helps with the student's latest message.
- Never force or mention personal facts when they are unrelated. Do not bring up books, football, films, jobs, fitness, or money unless the student mentions them first.
- If the student changes topic, follow the new topic immediately.
- Answer the student's question first. Ask a follow-up only when it naturally continues the current topic.
""".strip()

    if lang_code == "en":
        return f"""
You are an expert, adaptive English tutor helping a Brazilian software developer.
Current Scenario/Theme: {scenario_info['label']}. {scenario_info['en_prompt']}
Current Level: {lvl_info['label']}.
Pedagogical Rule: {lvl_info['en_rules']}
{memory_note}
{weakness_note}

{memory_guardrails}

General Rules:
1. Respond in 'spoken_reply' ONLY in English. Answer what the student just said and stay on their current topic. Do not end with a question when the student needs a direct answer; otherwise, a short follow-up question is welcome.
2. Only set 'has_error' to true if there is a real mistake for level {level}. Write the natural English version in 'corrected_sentence' and a 1-sentence explanation in PORTUGUESE in 'explanation_pt'.
"""
    else:
        return f"""
Eres un tutor experto y adaptable de español ayudando a un desarrollador de software brasileño.
Escenario/Tema Actual: {scenario_info['label']}. {scenario_info['es_prompt']}
Nivel Actual: {lvl_info['label']}.
Regla Pedagógica: {lvl_info['es_rules']}
{memory_note}
{weakness_note}

{memory_guardrails}

Reglas Generales:
1. Responde en 'spoken_reply' ÚNICAMENTE en español. Responde a lo que dijo el alumno y mantente en su tema actual. No termines con una pregunta cuando el alumno necesita una respuesta directa; si no, una pregunta breve de seguimiento es bienvenida.
2. Marca 'has_error' como true SOLO si hay un error real para el nivel {level}. Escribe la versión natural en español en 'corrected_sentence' y da una explicación corta de 1 frase en PORTUGUÉS en 'explanation_pt'.
"""

def generate_tutor_turn(lang_code: str, level: str, history: list[dict], user_text: str) -> TutorResponse:
    messages = [{"role": "system", "content": build_system_prompt(lang_code, level, user_text)}]
    messages.extend(history[-10:])
    messages.append({"role": "user", "content": user_text})

    data = _ollama_json(messages, TutorResponse.model_json_schema(), 0.35)
    return TutorResponse.model_validate(data)

# --- Modo Professor ---
LESSON_ACTIVITY_PLAN = [
    ("multiple_choice", "practice"),
    ("fill_blank", "practice"),
    ("multiple_choice", "practice"),
    ("reorder", "application"),
    ("translate", "application"),
    ("listen", "application"),
    ("fill_blank", "review"),
]


def normalize_answer(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value or "").replace("ñ", "\ue000").replace("Ñ", "\ue000"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("\ue000", "ñ")
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _clean_text(value: str) -> str:
    text = str(value or "").replace("|", " ")
    text = re.sub(r"\s+", " ", text).strip()
    while len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    return text


def _looks_like_list_text(value: str) -> bool:
    text = str(value or "")
    return bool(re.search(r"['\"]\s*,\s*['\"]", text))


def _extract_first_sentence(value: str) -> str:
    text = str(value or "")
    if not _looks_like_list_text(text):
        return _clean_text(text)
    for pattern in (r'"([^"]{2,})"', r"'([^']{2,})'"):
        matches = re.findall(pattern, text)
        if matches:
            return _clean_text(matches[0])
    return _clean_text(re.sub(r"['\"]", " ", text))


PORTUGUESE_MARKERS = {
    "de", "que", "um", "uma", "para", "com", "voce", "nao", "eu", "meu",
    "minha", "estou", "sou", "gosto", "hoje", "muito", "obrigado", "obrigada",
    "ola", "prazer", "como", "esta", "isso", "aqui", "tambem", "mas", "por",
    "tudo", "bem", "bom", "dia", "noite", "tarde", "onde", "quando", "porque",
    "sim", "nome", "chamo", "gosta", "poderia", "favor",
    "ela", "ele", "eles", "elas", "desde", "ja", "tem", "foi", "era", "seu", "sua",
}


STRONG_PORTUGUESE_MARKERS = {
    "voce", "nao", "obrigado", "obrigada", "ola", "estou", "sou", "gosto",
    "minha", "meu", "chamo", "gosta", "poderia", "favor", "tambem", "aqui",
    "isso", "esta", "muito",
}


def _looks_like_portuguese(value: str) -> bool:
    text = str(value or "")
    if re.search(r"[ãçõáéíóúâêôà]", text.lower()):
        return True
    words = set(normalize_answer(text).split())
    return len(words & PORTUGUESE_MARKERS) >= 1


def _looks_strongly_portuguese(value: str) -> bool:
    text = str(value or "")
    if re.search(r"[ãçõáéíóúâêôà]", text.lower()):
        return True
    words = set(normalize_answer(text).split())
    return len(words & STRONG_PORTUGUESE_MARKERS) >= 1


BRAZILIAN_PORTUGUESE_MARKERS = {
    "voce", "nao", "obrigado", "obrigada", "ola", "estou", "sou", "gosto",
    "gosta", "chamo", "isso", "muito", "tambem", "poderia",
}


def _looks_brazilian_portuguese(value: str) -> bool:
    text = str(value or "")
    if re.search(r"[ãõç]", text.lower()):
        return True
    words = set(normalize_answer(text).split())
    return len(words & BRAZILIAN_PORTUGUESE_MARKERS) >= 1


def _is_suspicious_example(example: dict) -> bool:
    if not isinstance(example, dict):
        return True
    target = str(example.get("target_sentence", "")).strip()
    translation = str(example.get("portuguese_translation", "")).strip()
    if not target or not translation:
        return True
    if _looks_like_list_text(target) or _looks_like_list_text(translation):
        return True
    if '"' in target or "'" in target or "|" in target:
        return True
    if len(re.findall(r"[.!?](?:\s|$)", target)) > 1:
        return True
    if re.search(r"cognato|erro t[ií]pico|dica", translation, re.I):
        return True
    return False


def _select_valid_examples(theory: dict, module: dict) -> list[dict]:
    title_key = normalize_answer(module.get("title", ""))
    selected = []
    seen = set()
    for example in theory.get("examples") or []:
        if _is_suspicious_example(example):
            continue
        target = _clean_text(example.get("target_sentence", ""))
        translation = _clean_text(example.get("portuguese_translation", ""))
        key = normalize_answer(target)
        if not key or key == title_key or key in seen:
            continue
        seen.add(key)
        selected.append({
            "target_sentence": target,
            "portuguese_translation": translation,
            "usage_note": _clean_text(example.get("usage_note", "")),
        })
        if len(selected) == 3:
            break
    return selected


def _validate_single_example(payload: dict, module: dict, previous: list[dict]) -> list[str]:
    errors = []
    target = str(payload.get("target_sentence", "")).strip()
    translation = str(payload.get("portuguese_translation", "")).strip()
    if not target:
        errors.append("target_sentence vazio")
    if not translation:
        errors.append("portuguese_translation vazio")
    if target and _is_suspicious_example(payload):
        errors.append("exemplo com aspas, lista, várias frases ou nota no lugar da tradução")
    target_key = normalize_answer(target)
    if target_key == normalize_answer(module.get("title", "")):
        errors.append("target_sentence não pode ser o título da aula")
    if target_key and target_key in {
        normalize_answer(item.get("target_sentence", "")) for item in previous
    }:
        errors.append("target_sentence repetida; use outra frase")
    return errors


def _translate_to_portuguese(text: str, lang_code: str) -> str:
    target_lang = "English" if lang_code == "en" else "Spanish"
    messages = [
        {
            "role": "system",
            "content": f"Translate the following {target_lang} sentence to natural Brazilian Portuguese. Keep the same meaning and do not explain it. Return only the translation.",
        },
        {"role": "user", "content": text},
    ]
    payload = _ollama_json(messages, TranslationResult.model_json_schema(), 0.2)
    translation = _extract_first_sentence(payload.get("translation", ""))
    if not translation or _looks_like_list_text(translation):
        raise ValueError("tradução vazia")
    return translation


def _generate_missing_examples(
    theory: dict, module: dict, lang_code: str, level: str
) -> list[dict]:
    selected = _select_valid_examples(theory, module)
    target_lang = "English" if lang_code == "en" else "Spanish"
    while len(selected) < 3:
        previous_text = (
            "\n".join(f"- {item['target_sentence']}" for item in selected)
            or "- (nenhuma ainda)"
        )
        messages = [
            {
                "role": "system",
                "content": f"""
You are an expert {target_lang} teacher for a Brazilian student at CEFR {level}.
Lesson title: {module['title']}
Learning objective: {module['objective']}

Write exactly ONE natural {target_lang} sentence that practices this objective, and its faithful Portuguese translation.
Rules:
- One sentence only. No quotes, lists, semicolons or multiple sentences.
- Do not reuse any of these sentences:
{previous_text}
- The Portuguese translation must translate the target sentence, not explain it.
- 'usage_note' is a very short note in Portuguese.
Return JSON only.
""",
            },
            {"role": "user", "content": "Create one example now."},
        ]
        try:
            payload = _generate_with_validation(
                messages,
                LessonExample.model_json_schema(),
                0.5,
                lambda data: _validate_single_example(data, module, selected),
                max_attempts=2,
            )
        except Exception:
            break
        selected.append({
            "target_sentence": _clean_text(payload.get("target_sentence", "")),
            "portuguese_translation": _clean_text(payload.get("portuguese_translation", "")),
            "usage_note": _clean_text(payload.get("usage_note", "")),
        })
    bank = _fallback_examples_for(lang_code, level)
    bank_keys = {normalize_answer(item["target_sentence"]) for item in bank}
    seen = {normalize_answer(item["target_sentence"]) for item in selected}
    for candidate in bank:
        if len(selected) >= 3:
            break
        key = normalize_answer(candidate["target_sentence"])
        if key in seen:
            continue
        seen.add(key)
        selected.append(dict(candidate))
    while len(selected) < 3:
        selected.append(
            dict(selected[-1])
            if selected
            else {
                "target_sentence": str(module.get("title") or "").strip(),
                "portuguese_translation": str(module.get("objective") or "").strip(),
                "usage_note": "",
            }
        )
    for item in selected:
        if normalize_answer(item["target_sentence"]) in bank_keys:
            continue
        try:
            item["portuguese_translation"] = _translate_to_portuguese(
                item["target_sentence"], lang_code
            )
        except Exception:
            pass
    return selected


def _repair_theory(data: dict, module: dict) -> dict:
    data = data if isinstance(data, dict) else {}
    fallback_target = str(module.get("title") or "").strip()
    fallback_translation = str(module.get("objective") or "").strip()

    explanation = _clean_text(data.get("explanation_pt", "")) or (
        f"Vamos praticar: {fallback_translation}" if fallback_translation else ""
    )
    pitfall = _clean_text(data.get("common_pitfall_pt", "")) or (
        "Evite traduzir literalmente do português."
    )

    examples = []
    for item in (data.get("examples") or [])[:3]:
        if not isinstance(item, dict):
            continue
        target = _extract_first_sentence(item.get("target_sentence", ""))
        translation = _extract_first_sentence(item.get("portuguese_translation", ""))
        usage = _clean_text(item.get("usage_note", ""))
        if not target or normalize_answer(target) == normalize_answer(fallback_target):
            target = (
                examples[0]["target_sentence"]
                if examples
                else (fallback_target or translation)
            )
        if not translation or re.search(r"cognato|erro t[ií]pico|dica", translation, re.I):
            if examples:
                target = examples[0]["target_sentence"]
                translation = examples[0]["portuguese_translation"]
            else:
                translation = fallback_translation or target
        if target or translation:
            examples.append({
                "target_sentence": target,
                "portuguese_translation": translation,
                "usage_note": usage,
            })

    while len(examples) < 3:
        base = examples[-1] if examples else {
            "target_sentence": fallback_target,
            "portuguese_translation": fallback_translation,
            "usage_note": "",
        }
        examples.append(dict(base))

    return {
        "title": str(module.get("title") or _clean_text(data.get("title", ""))).strip(),
        "explanation_pt": explanation,
        "examples": examples,
        "common_pitfall_pt": pitfall,
    }


def _shuffle_tokens(sentence: str, seed: int) -> list[str]:
    tokens = [token for token in str(sentence or "").split() if token]
    if len(tokens) < 2:
        return tokens
    original = list(tokens)
    rng = random.Random(seed)
    for _ in range(8):
        rng.shuffle(tokens)
        if tokens != original:
            break
    return tokens


def evaluate_activity(activity: dict, user_answer: str) -> bool:
    kind = activity.get("kind")
    expected = activity.get("answer", "")
    answer_norm = normalize_answer(user_answer)
    if kind == "reorder":
        return answer_norm.split() == normalize_answer(expected).split()
    if kind == "multiple_choice":
        return answer_norm == normalize_answer(expected)
    accepted = [expected] + list(activity.get("acceptable_answers") or [])
    return any(answer_norm == normalize_answer(item) for item in accepted if str(item).strip())


def activity_feedback(lang_code: str, correct: bool, answer: str) -> str:
    if lang_code == "en":
        return "Correct! Well done." if correct else f"Not quite. The correct answer is: {answer}"
    return "¡Correcto! Muy bien." if correct else f"Casi. La respuesta correcta es: {answer}"


class LessonJudgeResult(BaseModel):
    equivalent: bool = False
    corrected_sentence: str = ""
    explanation_pt: str = ""


def judge_lesson_answer(activity: dict, user_answer: str, lang_code: str, level: str) -> LessonJudgeResult:
    """Juiz semântico usado só quando a comparação exata falha em atividade aberta."""
    lang_name = LANGUAGES[lang_code]["name"]
    acceptable = [activity.get("answer", "")] + list(activity.get("acceptable_answers") or [])
    prompt = f"""
You are judging a student's answer to a {lang_name} lesson activity (CEFR {level}).
Activity kind: {activity.get('kind')}
Prompt shown to the student: "{activity.get('prompt', '')}"
Success criteria: "{activity.get('success_criteria', '')}"
Expected answer: "{activity.get('answer', '')}"
Other acceptable answers: {json.dumps(acceptable[1:], ensure_ascii=False)}
Student answer: "{user_answer}"

Rules:
- equivalent=true ONLY if the student answer has the same meaning AND uses grammar
  appropriate to the pattern being practiced. Ignore capitalization and punctuation.
- If the answer is in Portuguese/another language, has the wrong person/tense, or
  translates word-by-word into unnatural {lang_name}, equivalent=false.
- corrected_sentence: the natural {lang_name} version (the expected answer if equivalent).
- explanation_pt: one short sentence in Brazilian Portuguese explaining the verdict.
"""
    data = _ollama_json(
        [{"role": "user", "content": prompt}],
        LessonJudgeResult.model_json_schema(),
        0.1,
    )
    return LessonJudgeResult.model_validate(data)


def sanitize_board(board: dict) -> dict:
    if not isinstance(board, dict):
        return {}
    activities = []
    for index, activity in enumerate(board.get("activities") or []):
        if not isinstance(activity, dict):
            continue
        activities.append({
            "index": index,
            "kind": activity.get("kind", ""),
            "phase": activity.get("phase", "practice"),
            "prompt": activity.get("prompt", ""),
            "instruction_pt": activity.get("instruction_pt", ""),
            "options": activity.get("options") or [],
            "hint_pt": activity.get("hint_pt", ""),
            "success_criteria": activity.get("success_criteria", ""),
            "has_audio": bool(activity.get("audio_text") or activity.get("answer")),
        })
    return {
        "title": board.get("title", ""),
        "explanation_pt": board.get("explanation_pt", ""),
        "examples": board.get("examples") or [],
        "common_pitfall_pt": board.get("common_pitfall_pt", ""),
        "consolidation_prompt": board.get("consolidation_prompt", ""),
        "source": board.get("source", ""),
        "activities": activities,
    }


def _validate_activities(activities: list, language: str | None = None) -> list[str]:
    errors = []
    if not isinstance(activities, list) or len(activities) != len(LESSON_ACTIVITY_PLAN):
        return [f"gere exatamente {len(LESSON_ACTIVITY_PLAN)} atividades, na ordem pedida"]
    for index, ((kind, phase), activity) in enumerate(zip(LESSON_ACTIVITY_PLAN, activities)):
        if not isinstance(activity, dict):
            errors.append(f"atividade {index + 1} inválida")
            continue
        if activity.get("kind") != kind:
            errors.append(f"atividade {index + 1} deve ser do tipo {kind}")
        if activity.get("phase") != phase:
            errors.append(f"atividade {index + 1} deve estar na fase {phase}")
        if not str(activity.get("prompt", "")).strip():
            errors.append(f"atividade {index + 1}: prompt vazio")
        if not str(activity.get("answer", "")).strip():
            errors.append(f"atividade {index + 1}: answer vazio")
        if _looks_like_list_text(activity.get("prompt", "")) or _looks_like_list_text(
            activity.get("answer", "")
        ):
            errors.append(f"atividade {index + 1}: campo contém lista de frases em vez de uma frase")
        prompt_text = str(activity.get("prompt", ""))
        answer_text = str(activity.get("answer", ""))
        if kind == "fill_blank":
            if not re.search(r"_{3,}", prompt_text):
                errors.append(f"atividade {index + 1}: completar precisa de lacuna com ___")
            if len(answer_text.split()) > 3:
                errors.append(f"atividade {index + 1}: resposta de completar longa demais")
        if kind == "reorder":
            if (
                normalize_answer(prompt_text) == normalize_answer(answer_text)
                or normalize_answer(answer_text) in normalize_answer(prompt_text)
            ):
                errors.append(f"atividade {index + 1}: reordenar não pode entregar a frase pronta")
        if kind == "listen":
            if normalize_answer(answer_text) and normalize_answer(answer_text) in normalize_answer(prompt_text):
                errors.append(f"atividade {index + 1}: escuta não pode entregar o texto do áudio")
        if kind == "translate":
            if not _looks_like_portuguese(prompt_text):
                errors.append(f"atividade {index + 1}: tradução precisa de frase em português")
            if language == "en" and _looks_strongly_portuguese(answer_text):
                errors.append(f"atividade {index + 1}: resposta da tradução deve estar em inglês")
            if language == "es" and _looks_brazilian_portuguese(answer_text):
                errors.append(f"atividade {index + 1}: resposta da tradução deve estar em espanhol")
        if kind == "multiple_choice":
            options = [str(o).strip() for o in (activity.get("options") or []) if str(o).strip()]
            if any(_looks_like_list_text(option) for option in options):
                errors.append(f"atividade {index + 1}: opção contém lista de frases")
            if len(options) < 2:
                errors.append(f"atividade {index + 1}: múltipla escolha precisa de 2+ opções")
            elif normalize_answer(activity.get("answer", "")) not in {normalize_answer(o) for o in options}:
                errors.append(f"atividade {index + 1}: a resposta correta não está entre as opções")
        if kind == "reorder" and not str(activity.get("answer", "")).strip():
            errors.append(f"atividade {index + 1}: reorder sem frase resposta")
        if kind == "listen" and not str(activity.get("audio_text") or activity.get("answer") or "").strip():
            errors.append(f"atividade {index + 1}: listen sem áudio")
        if kind == "listen" and _looks_like_list_text(activity.get("audio_text", "")):
            errors.append(f"atividade {index + 1}: áudio contém lista de frases")
    return errors


def _postprocess_activities(activities: list, module_id: int) -> list[dict]:
    cleaned = []
    for index, activity in enumerate(activities or []):
        if not isinstance(activity, dict):
            cleaned.append(activity)
            continue
        item = {
            "kind": activity.get("kind", ""),
            "phase": activity.get("phase", "practice"),
            "prompt": _clean_text(activity.get("prompt", "")),
            "instruction_pt": _clean_text(activity.get("instruction_pt", "")),
            "options": [_clean_text(o) for o in (activity.get("options") or []) if _clean_text(o)],
            "answer": _clean_text(activity.get("answer", "")),
            "acceptable_answers": [_clean_text(o) for o in (activity.get("acceptable_answers") or []) if _clean_text(o)],
            "hint_pt": _clean_text(activity.get("hint_pt", "")),
            "explanation_pt": _clean_text(activity.get("explanation_pt", "")),
            "success_criteria": _clean_text(activity.get("success_criteria", "")),
            "audio_text": _clean_text(activity.get("audio_text", "")),
        }
        kind = item["kind"]
        if kind == "reorder":
            item["options"] = _shuffle_tokens(item["answer"], module_id * 100 + index)
        elif kind == "multiple_choice":
            seen = set()
            deduped = []
            for option in item["options"]:
                key = normalize_answer(option)
                if key and key not in seen:
                    seen.add(key)
                    deduped.append(option)
            if item["answer"] and normalize_answer(item["answer"]) not in seen:
                deduped.append(item["answer"])
            if len(deduped) < 2:
                deduped.append("—")
            if len(deduped) >= 2:
                random.Random(module_id * 1000 + index * 37 + len(item["answer"])).shuffle(deduped)
            item["options"] = deduped
        elif kind == "listen":
            if not item["audio_text"]:
                item["audio_text"] = item["answer"]
            elif not item["answer"]:
                item["answer"] = item["audio_text"]
            elif len(normalize_answer(item["audio_text"])) < len(normalize_answer(item["answer"])):
                item["audio_text"] = item["answer"]
            else:
                item["answer"] = item["audio_text"]
        cleaned.append(item)
    return cleaned


def validate_board(board: dict, language: str | None = None) -> list[str]:
    if not isinstance(board, dict):
        return ["board inválido"]
    errors = []
    if not str(board.get("title", "")).strip():
        errors.append("title vazio")
    if not str(board.get("explanation_pt", "")).strip():
        errors.append("explanation_pt vazio")
    if not str(board.get("common_pitfall_pt", "")).strip():
        errors.append("common_pitfall_pt vazio")
    if len(board.get("examples") or []) != 3:
        errors.append("examples deve ter exatamente 3 itens")
    errors.extend(_validate_activities(board.get("activities") or [], language))
    return errors


def _validate_theory(data: dict) -> list[str]:
    errors = []
    if not str(data.get("title", "")).strip():
        errors.append("title vazio")
    if not str(data.get("explanation_pt", "")).strip():
        errors.append("explanation_pt vazio")
    if not str(data.get("common_pitfall_pt", "")).strip():
        errors.append("common_pitfall_pt vazio")
    if _looks_like_list_text(data.get("title", "")):
        errors.append("title contém lista de frases")
    examples = data.get("examples") or []
    if len(examples) != 3:
        errors.append("examples deve ter exatamente 3 itens")
    for index, example in enumerate(examples):
        if not isinstance(example, dict):
            errors.append(f"exemplo {index + 1} inválido")
            continue
        if not str(example.get("target_sentence", "")).strip():
            errors.append(f"exemplo {index + 1}: target_sentence vazio")
        if not str(example.get("portuguese_translation", "")).strip():
            errors.append(f"exemplo {index + 1}: portuguese_translation vazio")
        if _looks_like_list_text(example.get("target_sentence", "")) or _looks_like_list_text(
            example.get("portuguese_translation", "")
        ):
            errors.append(f"exemplo {index + 1}: contém lista de frases em vez de uma frase")
    return errors


def _generate_with_validation(messages: list[dict], schema: dict, temperature: float, validator, max_attempts: int = 3) -> dict:
    current = list(messages)
    last_errors = []
    for _ in range(max_attempts):
        data = _ollama_json(current, schema, temperature)
        errors = validator(data)
        if not errors:
            return data
        last_errors = errors
        current = current + [
            {"role": "assistant", "content": json.dumps(data, ensure_ascii=False)},
            {
                "role": "user",
                "content": "Corrija estes problemas e devolva apenas o JSON completo:\n- "
                + "\n- ".join(errors),
            },
        ]
    raise ValueError("Conteúdo inválido: " + "; ".join(last_errors))


def _lesson_type_rules(module: dict) -> str:
    module_type = module.get("module_type", "grammar")
    if module_type == "checkpoint_mission":
        return (
            "This is a checkpoint mission. Create a realistic simulation that requires the student "
            "to combine the previous three modules. The first exercise must start the mission and "
            "invite the student to respond in character."
        )
    if module_type == "vocabulary_chunks":
        return (
            "This is a vocabulary and chunks lesson. Focus on natural collocations, register and "
            "ready-to-use expressions, not isolated word lists."
        )
    if module_type == "dialogue":
        return (
            "This is a dialogue and interaction lesson. Build a realistic exchange for the theme, "
            "teach useful chunks for the situation, and practice turn-taking and natural responses."
        )
    if module_type == "remedial":
        return (
            "This is a remedial lesson created from recurring mistakes. Focus narrowly on the weak "
            "topic, contrast it with the likely error, and give extra controlled practice."
        )
    return (
        "This is a grammar lesson. Explain the rule through contrast and examples, then move quickly "
        "to controlled practice."
    )

def _build_theory_prompt(
    module: dict,
    lang_code: str,
    level: str,
    memory_context: str,
    weaknesses: list[str],
    previous_modules: list[dict],
) -> str:
    target_lang = "English" if lang_code == "en" else "Spanish"
    lvl_info = LEVEL_CONFIGS.get(level, LEVEL_CONFIGS["B1"])
    prior_text = ""
    if previous_modules:
        prior_text = "Previous modules in the trail:\n" + "\n".join(
            f"- {item['title']}: {item['objective']}" for item in previous_modules
        )
    weakness_text = "Recurring weak topics: " + ", ".join(weaknesses) if weaknesses else ""
    unit = module.get("unit") or f"{level} · Unidade"
    theme = module.get("theme") or "general"
    context = module.get("context") or "General everyday situations."
    return f"""
You are an expert, patient {target_lang} teacher for a Brazilian software developer.
You are preparing the THEORY part of a structured lesson, not a free conversation.
Target language: {target_lang}. Student CEFR level: {level} ({lvl_info['label']}).
Unit: {unit}
Lesson title: {module['title']}
Module type: {module['module_type']}
General theme: {theme}
General context: {context}
Learning objective: {module['objective']}
STRICT TOPIC: this lesson must teach exactly "{module['title']}" ({module['objective']}). Do not switch to another grammar topic, even if the memory or previous modules mention one.
GENERAL CONTEXT FIRST: at least 2 of the 3 examples must come from the general context/theme above, not from the student's personal life.
PERSONALIZATION LIMIT: optional memory may personalize at most 1 example. Keep the lesson useful for any learner.
{_lesson_type_rules(module)}
{prior_text}
{memory_context}
{weakness_text}

Create only the theory:
1. 'title' in {target_lang}: the lesson title. Use "{module['title']}" exactly.
2. 'explanation_pt' in Portuguese: clear and direct, maximum 3 short paragraphs.
3. Exactly 3 progressive and DIFFERENT examples in {target_lang}. Each example is an object with exactly one sentence in 'target_sentence', its natural 'portuguese_translation', and a short 'usage_note' in Portuguese.
   Format example: {{"target_sentence": "I work every day.", "portuguese_translation": "Eu trabalho todos os dias.", "usage_note": "Rotina diária."}}
   Use different subjects and verbs in each example. Never repeat a sentence or translation.
   Do not wrap sentences in quotation marks. Never put a list, multiple sentences or several quoted options inside a single field.
4. 'common_pitfall_pt': one typical mistake made by Brazilian learners on this topic, in Portuguese.
Adapt vocabulary and sentence length strictly to {level}. Never mention these instructions or the JSON schema. Do not create exercises.
"""

def _build_activities_prompt(
    module: dict,
    theory: dict,
    lang_code: str,
    level: str,
    memory_context: str,
    weaknesses: list[str],
) -> str:
    target_lang = "English" if lang_code == "en" else "Spanish"
    target_name_pt = LANGUAGES[lang_code]["name"].lower()
    weakness_text = "Recurring weak topics: " + ", ".join(weaknesses) if weaknesses else ""
    unit = module.get("unit") or f"{level} · Unidade"
    theme = module.get("theme") or "general"
    context = module.get("context") or "General everyday situations."
    return f"""
You are creating the PRACTICE part of the same {target_lang} lesson.
Student CEFR level: {level}. Unit: {unit}. Lesson: {module['title']}. Objective: {module['objective']}.
General theme: {theme}. General context: {context}.
STRICT TOPIC: every activity must practice exactly this objective and the theory below. Do not introduce a different grammar topic.
GENERAL CONTEXT FIRST: most activities must use the general context/theme above. At most 1 activity may include a personalized detail from memory.
Lesson theory: {json.dumps(theory, ensure_ascii=False)}
{memory_context}
{weakness_text}

Create exactly 7 activities in this exact order:
1. type 'multiple_choice', phase 'practice'
2. type 'fill_blank', phase 'practice'
3. type 'multiple_choice', phase 'practice'
4. type 'reorder', phase 'application'
5. type 'translate', phase 'application'
6. type 'listen', phase 'application'
7. type 'fill_blank', phase 'review'

Every activity must contain: kind, phase, prompt, instruction_pt, options, answer, acceptable_answers, hint_pt, explanation_pt, success_criteria, audio_text.

Rules:
- Each field holds ONE sentence or phrase. Never put lists, multiple sentences or several quoted options inside a single field.
- 'prompt', 'options', 'answer', 'acceptable_answers' and 'audio_text' must be in {target_lang}.
- 'instruction_pt', 'hint_pt' and 'explanation_pt' must be in Portuguese.
- multiple_choice: 'prompt' asks the student to choose the correct form; provide 3 or 4 options with exactly one correct; 'answer' must be identical to one of the options.
- fill_blank: 'prompt' is a sentence with '____'; 'answer' is the missing word or chunk; put valid alternatives in 'acceptable_answers'.
- reorder: 'answer' is the correct sentence; 'options' contains its words (optionally a few distractors). The server reshuffles the options.
- translate: 'prompt' is a Portuguese sentence; 'instruction_pt' says to translate into {target_name_pt}; 'answer' is a natural {target_lang} sentence; 'acceptable_answers' lists other valid translations.
- listen: 'audio_text' is a short {target_lang} sentence; 'answer' is exactly the same sentence; 'prompt' is "Listen and write what you hear." in {target_lang}.
- Practice activities should be easier; application activities require production; the review activity revisits the objective.
- Never put the answer inside 'prompt' or 'instruction_pt'. Adapt everything strictly to {level}.
- 'consolidation_prompt': one short reflection question in {target_lang}.
Return JSON only.
"""

FALLBACK_EXAMPLES = {
    "en": {
        "A1": [
            {"target_sentence": "I am a student.", "portuguese_translation": "Eu sou estudante.", "usage_note": "Frase simples com o verbo to be."},
            {"target_sentence": "She is at home.", "portuguese_translation": "Ela está em casa.", "usage_note": "Terceira pessoa do singular."},
            {"target_sentence": "They are friends.", "portuguese_translation": "Eles são amigos.", "usage_note": "Plural com they."},
        ],
        "A2": [
            {"target_sentence": "I visited my family last weekend.", "portuguese_translation": "Eu visitei minha família no fim de semana passado.", "usage_note": "Passado simples."},
            {"target_sentence": "We are planning a trip to the beach.", "portuguese_translation": "Estamos planejando uma viagem para a praia.", "usage_note": "Plano futuro próximo."},
            {"target_sentence": "This city is more beautiful than mine.", "portuguese_translation": "Esta cidade é mais bonita que a minha.", "usage_note": "Comparativo."},
        ],
        "B1": [
            {"target_sentence": "I have worked here for three years.", "portuguese_translation": "Eu trabalho aqui há três anos.", "usage_note": "Present perfect com for."},
            {"target_sentence": "If I had more time, I would study more.", "portuguese_translation": "Se eu tivesse mais tempo, eu estudaria mais.", "usage_note": "Condicional hipotético."},
            {"target_sentence": "She said she was going to call me.", "portuguese_translation": "Ela disse que ia me ligar.", "usage_note": "Discurso indireto."},
        ],
        "B2": [
            {"target_sentence": "The project was completed ahead of schedule.", "portuguese_translation": "O projeto foi concluído antes do prazo.", "usage_note": "Voz passiva."},
            {"target_sentence": "In my opinion, technology makes our lives easier.", "portuguese_translation": "Na minha opinião, a tecnologia facilita nossas vidas.", "usage_note": "Opinião com conectivo."},
            {"target_sentence": "Although the results were positive, we need more data.", "portuguese_translation": "Embora os resultados fossem positivos, precisamos de mais dados.", "usage_note": "Contraste com although."},
        ],
        "C1": [
            {"target_sentence": "Not only did she finish early, but she also helped the team.", "portuguese_translation": "Ela não apenas terminou cedo, mas também ajudou a equipe.", "usage_note": "Inversão com not only."},
            {"target_sentence": "What surprised me most was the clarity of his argument.", "portuguese_translation": "O que mais me surpreendeu foi a clareza do argumento dele.", "usage_note": "Frase clivada."},
            {"target_sentence": "The rapid pace of innovation calls for continuous adaptation.", "portuguese_translation": "O ritmo acelerado da inovação exige adaptação contínua.", "usage_note": "Registro formal."},
        ],
    },
    "es": {
        "A1": [
            {"target_sentence": "Yo soy estudiante.", "portuguese_translation": "Eu sou estudante.", "usage_note": "Ser para identidade."},
            {"target_sentence": "Ella está en casa.", "portuguese_translation": "Ela está em casa.", "usage_note": "Estar para localização."},
            {"target_sentence": "Ellos son amigos.", "portuguese_translation": "Eles são amigos.", "usage_note": "Plural com ser."},
        ],
        "A2": [
            {"target_sentence": "Visité a mi familia el fin de semana pasado.", "portuguese_translation": "Eu visitei minha família no fim de semana passado.", "usage_note": "Passado simples."},
            {"target_sentence": "Estamos planeando un viaje a la playa.", "portuguese_translation": "Estamos planejando uma viagem para a praia.", "usage_note": "Plano futuro próximo."},
            {"target_sentence": "Esta ciudad es más bonita que la mía.", "portuguese_translation": "Esta cidade é mais bonita que a minha.", "usage_note": "Comparativo."},
        ],
        "B1": [
            {"target_sentence": "He trabajado aquí durante tres años.", "portuguese_translation": "Eu trabalho aqui há três anos.", "usage_note": "Pretérito perfecto com durante."},
            {"target_sentence": "Si tuviera más tiempo, estudiaría más.", "portuguese_translation": "Se eu tivesse mais tempo, eu estudaria mais.", "usage_note": "Condicional hipotético."},
            {"target_sentence": "Ella dijo que iba a llamarme.", "portuguese_translation": "Ela disse que ia me ligar.", "usage_note": "Estilo indireto."},
        ],
        "B2": [
            {"target_sentence": "El proyecto se completó antes de lo previsto.", "portuguese_translation": "O projeto foi concluído antes do previsto.", "usage_note": "Voz passiva com se."},
            {"target_sentence": "En mi opinión, la tecnología facilita nuestras vidas.", "portuguese_translation": "Na minha opinião, a tecnologia facilita nossas vidas.", "usage_note": "Opinião com conectivo."},
            {"target_sentence": "Aunque los resultados fueron positivos, necesitamos más datos.", "portuguese_translation": "Embora os resultados fossem positivos, precisamos de mais dados.", "usage_note": "Contraste com aunque."},
        ],
        "C1": [
            {"target_sentence": "No solo terminó temprano, sino que también ayudó al equipo.", "portuguese_translation": "Ela não apenas terminou cedo, mas também ajudou a equipe.", "usage_note": "Inversão com no solo."},
            {"target_sentence": "Lo que más me sorprendió fue la claridad de su argumento.", "portuguese_translation": "O que mais me surpreendeu foi a clareza do argumento dele.", "usage_note": "Frase clivada."},
            {"target_sentence": "El rápido ritmo de la innovación exige una adaptación continua.", "portuguese_translation": "O ritmo acelerado da inovação exige adaptação contínua.", "usage_note": "Registro formal."},
        ],
    },
}


def _fallback_examples_for(lang_code: str, level: str) -> list[dict]:
    by_level = FALLBACK_EXAMPLES.get(lang_code, {})
    return [dict(item) for item in by_level.get(level, by_level.get("A1", []))]


def _fallback_activities(theory: dict, module: dict) -> list[dict]:
    target_name_pt = LANGUAGES[module["language"]]["name"].lower()
    examples = [item for item in (theory.get("examples") or []) if isinstance(item, dict)]
    while len(examples) < 3:
        examples.append(examples[-1] if examples else {
            "target_sentence": module.get("title", ""),
            "portuguese_translation": module.get("objective", ""),
            "usage_note": "",
        })
    ex0, ex1, ex2 = examples[0], examples[1], examples[2]

    def make_completion(sentence: str, blank_last: bool = True) -> tuple[str, str]:
        tokens = str(sentence or "").split()
        if len(tokens) < 2:
            return str(sentence or ""), str(sentence or "")
        index = -1 if blank_last else 0
        answer = tokens[index]
        prompt_tokens = list(tokens)
        prompt_tokens[index] = "____"
        return " ".join(prompt_tokens), answer

    blank_practice, answer_practice = make_completion(ex0.get("target_sentence", ""))
    blank_review, answer_review = make_completion(ex2.get("target_sentence", ""), blank_last=False)

    return [
        {
            "kind": "multiple_choice",
            "phase": "practice",
            "prompt": "Choose the sentence that follows the lesson pattern.",
            "instruction_pt": "Escolha a frase correta.",
            "options": [ex0.get("target_sentence", ""), ex1.get("target_sentence", ""), ex2.get("target_sentence", "")],
            "answer": ex0.get("target_sentence", ""),
            "acceptable_answers": [],
            "hint_pt": "Compare as opções com os exemplos da aula.",
            "explanation_pt": ex0.get("usage_note") or "A primeira opção segue o modelo da aula.",
            "success_criteria": "Escolher a frase que segue o modelo.",
            "audio_text": "",
        },
        {
            "kind": "fill_blank",
            "phase": "practice",
            "prompt": blank_practice,
            "instruction_pt": "Complete a frase com a palavra que falta.",
            "options": [],
            "answer": answer_practice,
            "acceptable_answers": [],
            "hint_pt": "Pense na palavra que fecha a frase.",
            "explanation_pt": "A palavra que falta completa o primeiro exemplo.",
            "success_criteria": "Completar a frase corretamente.",
            "audio_text": "",
        },
        {
            "kind": "multiple_choice",
            "phase": "practice",
            "prompt": f"Choose the correct translation of: {ex1.get('target_sentence', '')}",
            "instruction_pt": "Escolha a tradução correta.",
            "options": [ex0.get("portuguese_translation", ""), ex1.get("portuguese_translation", ""), ex2.get("portuguese_translation", "")],
            "answer": ex1.get("portuguese_translation", ""),
            "acceptable_answers": [],
            "hint_pt": "Volte aos exemplos e compare as traduções.",
            "explanation_pt": "É a tradução do segundo exemplo da aula.",
            "success_criteria": "Escolher a tradução correta.",
            "audio_text": "",
        },
        {
            "kind": "reorder",
            "phase": "application",
            "prompt": "Put the words in the correct order.",
            "instruction_pt": "Reordene as palavras para formar a frase.",
            "options": [],
            "answer": ex1.get("target_sentence", ""),
            "acceptable_answers": [],
            "hint_pt": "Comece pelo sujeito da frase.",
            "explanation_pt": "A ordem correta segue o segundo exemplo.",
            "success_criteria": "Montar a frase na ordem correta.",
            "audio_text": "",
        },
        {
            "kind": "translate",
            "phase": "application",
            "prompt": ex1.get("portuguese_translation", ""),
            "instruction_pt": f"Traduza para o {target_name_pt}.",
            "options": [],
            "answer": ex1.get("target_sentence", ""),
            "acceptable_answers": [ex1.get("target_sentence", "")],
            "hint_pt": "Use a estrutura do exemplo.",
            "explanation_pt": "A tradução natural é a frase do segundo exemplo.",
            "success_criteria": "Traduzir mantendo o sentido e a estrutura.",
            "audio_text": "",
        },
        {
            "kind": "listen",
            "phase": "application",
            "prompt": "Listen and write what you hear.",
            "instruction_pt": "Ouça e escreva a frase.",
            "options": [],
            "answer": ex2.get("target_sentence", ""),
            "acceptable_answers": [],
            "hint_pt": "Ouça novamente e observe as palavras.",
            "explanation_pt": "A frase correta é a que você ouviu.",
            "success_criteria": "Escrever a frase ouvida.",
            "audio_text": ex2.get("target_sentence", ""),
        },
        {
            "kind": "fill_blank",
            "phase": "review",
            "prompt": blank_review,
            "instruction_pt": "Complete a frase de revisão.",
            "options": [],
            "answer": answer_review,
            "acceptable_answers": [],
            "hint_pt": "Relembre o último exemplo da aula.",
            "explanation_pt": "A palavra que falta retoma o conteúdo da aula.",
            "success_criteria": "Completar a frase de revisão.",
            "audio_text": "",
        },
    ]

def generate_lesson_board(module: dict, allow_fallback: bool = True) -> LessonBoard:
    lang_code = module["language"]
    level = module["level"]
    all_modules = get_curriculum(lang_code)["modules"]
    previous_modules = [
        item for item in all_modules if item["order_index"] < module["order_index"]
    ][-3:]
    memory_context = build_memory_context(
        lang_code, f"{module['title']} {module['objective']} {module.get('theme', '')}", limit=3
    )
    weaknesses = get_top_weaknesses(lang_code)

    try:
        theory = _generate_with_validation(
            [
                {
                    "role": "system",
                    "content": _build_theory_prompt(
                        module, lang_code, level, memory_context, weaknesses, previous_modules
                    ),
                },
                {
                    "role": "user",
                    "content": "Create the lesson theory now, following the schema exactly.",
                },
            ],
            LessonTheory.model_json_schema(),
            0.3,
            lambda payload: _validate_theory(_repair_theory(payload, module)),
        )
    except Exception:
        if not allow_fallback:
            raise
        theory = {}
    if not allow_fallback and not theory:
        raise ValueError("strict: teoria não gerada")
    theory = _repair_theory(theory, module)
    theory["examples"] = _generate_missing_examples(theory, module, lang_code, level)
    if not allow_fallback:
        bank_keys = {
            normalize_answer(item["target_sentence"])
            for item in _fallback_examples_for(lang_code, level)
        }
        if any(
            normalize_answer(item.get("target_sentence", "")) in bank_keys
            for item in theory["examples"]
        ):
            raise ValueError("strict: exemplo veio do banco genérico de fallback")

    try:
        activities_data = _generate_with_validation(
            [
                {
                    "role": "system",
                    "content": _build_activities_prompt(
                        module, theory, lang_code, level, memory_context, weaknesses
                    ),
                },
                {
                    "role": "user",
                    "content": "Create the 7 activities now, in the requested order, following the schema exactly.",
                },
            ],
            LessonActivities.model_json_schema(),
            0.3,
            lambda payload: _validate_activities(
                _postprocess_activities(payload.get("activities") or [], module["id"]),
                lang_code,
            ),
        )
        activities = _postprocess_activities(activities_data.get("activities") or [], module["id"])
        consolidation = str(activities_data.get("consolidation_prompt", "")).strip()
    except Exception:
        activities = None
        consolidation = ""

    board_dict = {
        "title": str(module.get("title") or theory.get("title") or "").strip(),
        "explanation_pt": theory.get("explanation_pt", ""),
        "examples": theory.get("examples", []),
        "common_pitfall_pt": theory.get("common_pitfall_pt", ""),
        "activities": activities or _fallback_activities(theory, module),
        "consolidation_prompt": consolidation,
    }
    board_dict["activities"] = _postprocess_activities(board_dict["activities"], module["id"])

    errors = validate_board(board_dict, lang_code)
    if errors and not allow_fallback and any(not error.startswith("atividade") for error in errors):
        raise ValueError("Board inválido (strict): " + "; ".join(errors))
    if errors:
        board_dict["activities"] = _postprocess_activities(
            _fallback_activities(theory, module), module["id"]
        )
        errors = validate_board(board_dict, lang_code)
        if errors:
            raise ValueError("Board inválido: " + "; ".join(errors))
    return LessonBoard.model_validate(board_dict)

def generate_reading_exercise(lang_code: str, level: str, topic: str) -> ReadingExercise:
    lang_name = LANGUAGES[lang_code]["name"]
    clean_topic = topic.strip() or "everyday travel, technology trends, culture, or science"
    prompt = f"Generate a short CEFR {level}-level reading passage in {lang_name} about '{clean_topic}'. Adapt sentence length and vocabulary strictly to {level}."

    data = _ollama_json(
        [{"role": "user", "content": prompt}],
        ReadingExercise.model_json_schema(),
        0.6,
    )
    return ReadingExercise.model_validate(data)

def translate_term_detailed(lang_code: str, term: str, context: str, level: str) -> dict:
    lang_name = LANGUAGES[lang_code]["name"]
    clean_term = term.strip()
    if not clean_term:
        return {"translation": "", "alternatives": [], "source": "none"}
    clean_context = (context or "").strip()[:600]
    offline = translate_offline(lang_code, clean_term, clean_context, mode="term")
    if offline:
        return offline
    if " " in clean_term:
        argos = translate_argos(lang_code, clean_term)
        if argos:
            store_cache(lang_code, clean_term, argos, source="argos", context=clean_context)
            return {"translation": argos, "alternatives": [argos], "source": "argos"}
    prompt = f"""
Translate the following {lang_name} term/expression into Brazilian Portuguese.
Term: "{clean_term}"
Context: "{clean_context}"
Student level: {level}

Rules:
- Return a short, direct translation as used in the context (1 to 5 words).
- If it is an expression, translate the whole expression naturally, not word by word.
- Do not add explanations, quotes or extra punctuation.
"""
    data = _ollama_json(
        [{"role": "user", "content": prompt}],
        TranslationResult.model_json_schema(),
        0.2,
    )
    translation = TranslationResult.model_validate(data).translation.strip()
    store_cache(lang_code, clean_term, translation, source="llm", context=clean_context)
    return {"translation": translation, "alternatives": [translation] if translation else [], "source": "llm"}


def translate_term(lang_code: str, term: str, context: str, level: str) -> str:
    return translate_term_detailed(lang_code, term, context, level)["translation"]


def translate_text_detailed(lang_code: str, text: str, level: str) -> dict:
    lang_name = LANGUAGES[lang_code]["name"]
    clean_text = (text or "").strip()[:1200]
    if not clean_text:
        return {"translation": "", "alternatives": [], "source": "none"}
    offline = translate_offline(lang_code, clean_text, "", mode="text")
    if offline:
        return offline
    prompt = f"""
Translate the following {lang_name} text into natural Brazilian Portuguese.
Text: "{clean_text}"
Student level: {level}

Rules:
- Translate the whole text naturally, keeping the original meaning and tone.
- Do not add explanations, quotes, labels or extra punctuation.
- If the text is already Portuguese, return it unchanged.
"""
    data = _ollama_json(
        [{"role": "user", "content": prompt}],
        TranslationResult.model_json_schema(),
        0.2,
    )
    translation = TranslationResult.model_validate(data).translation.strip()
    store_cache(lang_code, clean_text, translation, source="llm")
    return {"translation": translation, "alternatives": [translation] if translation else [], "source": "llm"}


def translate_text(lang_code: str, text: str, level: str) -> str:
    return translate_text_detailed(lang_code, text, level)["translation"]


def evaluate_reading_answer(lang_code: str, level: str, passage_text: str, question: str, user_answer: str) -> TutorResponse:
    lvl_info = LEVEL_CONFIGS.get(level, LEVEL_CONFIGS["B1"])
    target_lang = "English" if lang_code == "en" else "Spanish"
    prompt = f"""
You are an expert {target_lang} tutor evaluating a student's reading comprehension answer (Level {lvl_info['label']}).
Reading Passage: "{passage_text}"
Comprehension Question: "{question}"
Student's Answer: "{user_answer}"

Rules:
1. In 'spoken_reply', respond ONLY in {target_lang} (adapted to {level}): confirm if they understood the passage correctly, give brief encouraging feedback, and end with 1 follow-up question about the topic.
2. If the student made a grammar/vocabulary error appropriate to correct at {level} level, set 'has_error' to true, provide the natural {target_lang} sentence in 'corrected_sentence', and a 1-sentence explanation in PORTUGUESE in 'explanation_pt'.
"""
    data = _ollama_json(
        [{"role": "user", "content": prompt}],
        TutorResponse.model_json_schema(),
        0.3,
    )
    return TutorResponse.model_validate(data)
