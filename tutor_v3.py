import os
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
import sys
from pathlib import Path

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

nvidia_base = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
for sub in ["cublas/bin", "cudnn/bin"]:
    dll_dir = nvidia_base / sub
    if dll_dir.exists():
        os.environ["PATH"] = str(dll_dir) + os.pathsep + os.environ["PATH"]
        os.add_dll_directory(str(dll_dir))

import sqlite3
from datetime import datetime
import numpy as np
import sounddevice as sd
import ollama
from pydantic import BaseModel, Field
from faster_whisper import WhisperModel
from piper import PiperVoice
from piper.config import SynthesisConfig
import ctranslate2
    

# 1. Contratos de resposta estruturada
class TutorResponse(BaseModel):
    spoken_reply: str = Field(
        description="A resposta natural do tutor NO IDIOMA ALVO adaptada estritamente ao nível CEFR do aluno, terminando OBRIGATORIAMENTE com uma pergunta."
    )
    has_error: bool = Field(
        description="True se o aluno cometeu erro gramatical, de vocabulário ou portunhol relevante para o nível dele. False se estiver bom."
    )
    corrected_sentence: str = Field(
        description="A frase do aluno reescrita de forma natural NO IDIOMA ALVO (vazio se has_error for False)."
    )
    explanation_pt: str = Field(
        description="Explicação curta e direta em PORTUGUÊS sobre o erro cometido (vazio se has_error for False)."
    )
    grammar_topic: str = Field(
        description="Categoria curta do erro (ex: 'Present Perfect', 'Falso Cognato', 'Vocabulário Básico', 'Prepositions') ou 'None'."
    )

class ReadingExercise(BaseModel):
    title: str = Field(description="Título curto do texto no idioma alvo.")
    text: str = Field(description="Texto de leitura adaptado ao nível CEFR do aluno (80 palavras para A1, 130 palavras para A2/B1, 180 para B2).")
    key_vocabulary: list[str] = Field(description="Lista de 3 expressões ou palavras-chave do texto com tradução curta para português.")
    comprehension_question: str = Field(description="Uma pergunta no idioma alvo adequada ao nível do aluno.")

# 2. Regras pedagógicas e velocidade de áudio por nível CEFR
LEVEL_CONFIGS = {
    "A1": {
        "label": "Iniciante Absoluto (A1)",
        "speed_scale": 1.25,  # Fala 20% mais devagar para facilitar o listening
        "en_rules": "Student is an absolute beginner (A1). Use VERY simple words, present tense, max 1-2 short sentences. Ask easy, direct questions. If the student uses a Portuguese word because they don't know it, gently translate it.",
        "es_rules": "El alumno es principiante absoluto (A1, nunca estudió español). Usa palabras MUY básicas, tiempo presente, máximo 1 o 2 frases cortas y claras. Haz preguntas muy simples. Si usa alguna palabra en portugués por no saberla, enséñale cómo se dice en español con paciencia."
    },
    "A2": {
        "label": "Básico / Pré-Intermediário (A2)",
        "speed_scale": 1.10,  # Fala levemente pausada
        "en_rules": "Student is A2 level. Use clear everyday English, simple past and present tenses, max 2-3 sentences. Always end with a clear follow-up question.",
        "es_rules": "El alumno es nivel A2. Usa español cotidiano claro, presente y pasado simple, máximo 2-3 frases. Termina siempre con una pregunta clara."
    },
    "B1": {
        "label": "Intermediário (B1)",
        "speed_scale": 1.00,  # Velocidade natural nativa
        "en_rules": "Student is B1 level. Use natural conversational English, common phrasal verbs, and discuss their interests (football tactics, game dev, woodworking) in depth. Be strict with Past Simple vs Present Perfect and prepositions.",
        "es_rules": "El alumno es nivel B1. Usa español natural y fluido sobre sus intereses (tácticas de fútbol, desarrollo de juegos, carpintería). Sé estricto con el portuñol, falsos cognados y tiempos verbales."
    },
    "B2": {
        "label": "Intermediário Superior (B2)",
        "speed_scale": 0.95,  # Ritmo nativo dinâmico
        "en_rules": "Student is B2 level. Use rich, idiomatic English, challenge their opinions, and correct even subtle unnatural phrasing.",
        "es_rules": "El alumno es nivel B2. Usa español idiomático y rico, debate ideas complejas y corrige incluso frases gramaticalmente correctas que suenen poco naturales."
    }
}

LANGUAGES = {
    "en": {
        "name": "Inglês",
        "voice_model": "voices/en_US-lessac-medium.onnx",
        "initial_msgs": {
            "A1": "Hello! Welcome! Let's start with simple English. What is your name and what do you like to do?",
            "A2": "Hey! Good to see you. What did you do today or what project are you working on?",
            "B1": "Hey! Ready to practice English? Tell me: what project or match have you been working on or watching this week?",
            "B2": "Hey there! What's the most interesting technical problem or tactical match analysis you've come across lately?"
        }
    },
    "es": {
        "name": "Espanhol",
        "voice_model": "voices/es_ES-davefx-medium.onnx",
        "initial_msgs": {
            "A1": "¡Hola! Bienvenido. Vamos a empezar despacio. ¿Cómo estás hoy? ¿Te gusta el fútbol?",
            "A2": "¡Hola! ¿Qué tal? Cuéntame, ¿qué hiciste hoy o qué proyecto tienes esta semana?",
            "B1": "¡Hola! ¿Listo para practicar español? Cuéntame: ¿en qué proyecto has estado trabajando o qué partido viste esta semana?",
            "B2": "¡Buenas! ¿Qué partido o proyecto de desarrollo te ha llamado más la atención últimamente?"
        }
    }
}

# 3. Áudio (Whisper + Piper com controle de velocidade)


# 3. Áudio (Whisper 'small' na GPU + Piper com controle de velocidade)
device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
compute_type = "float16" if device == "cuda" else "int8"

print(f"Carregando Whisper ('small' em {device.upper()}) e vozes Piper...")
whisper_model = WhisperModel("small", device=device, compute_type=compute_type)
voices = {
    "en": PiperVoice.load(LANGUAGES["en"]["voice_model"]),
    "es": PiperVoice.load(LANGUAGES["es"]["voice_model"]),
}

def speak(text: str, lang_code: str, level: str):
    voice = voices[lang_code]
    speed_scale = LEVEL_CONFIGS[level]["speed_scale"]
    syn_config = SynthesisConfig(length_scale=speed_scale)
    
    chunks = list(voice.synthesize(text, syn_config=syn_config))
    if not chunks:
        return
    sample_rate = chunks[0].sample_rate
    audio_data = np.concatenate([chunk.audio_int16_array for chunk in chunks])
    sd.play(audio_data, samplerate=sample_rate)
    sd.wait()

def record_and_transcribe(lang_code: str, silence_threshold: float = 0.015, silence_duration: float = 1.6) -> str:
    fs = 16000
    block_size = 1600  # blocos de 0.1 segundo
    recording = []
    has_spoken = False
    silent_blocks = 0
    max_silent_blocks = int(silence_duration / 0.1)

    print("  [Ouvindo... Fale agora! Encerra sozinho após 1.6s de silêncio]")
    
    with sd.InputStream(samplerate=fs, channels=1, dtype="float32", blocksize=block_size) as stream:
        while True:
            data, _ = stream.read(block_size)
            recording.append(data.copy())
            
            # Calcula o volume RMS do bloco atual
            rms = float(np.sqrt(np.mean(data**2)))
            
            if rms > silence_threshold:
                has_spoken = True
                silent_blocks = 0
            elif has_spoken:
                silent_blocks += 1
                if silent_blocks >= max_silent_blocks:
                    break

    if not recording or not has_spoken:
        return ""

    audio_np = np.concatenate(recording, axis=0).flatten()
    segments, _ = whisper_model.transcribe(audio_np, language=lang_code, beam_size=5)
    return " ".join([seg.text for seg in segments]).strip()

# 4. Banco de Dados (Erros + Configurações de Nível por Idioma)
def init_db():
    conn = sqlite3.connect("study_logs.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mistakes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            language TEXT,
            level TEXT,
            user_input TEXT,
            corrected TEXT,
            topic TEXT,
            explanation TEXT,
            reviewed_count INTEGER DEFAULT 0
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            language TEXT PRIMARY KEY,
            level TEXT
        )
    """)
    # Migrações seguras caso a tabela já exista de versões anteriores
    for col in ["reviewed_count INTEGER DEFAULT 0", "level TEXT DEFAULT 'B1'"]:
        try:
            cursor.execute(f"ALTER TABLE mistakes ADD COLUMN {col}")
        except sqlite3.OperationalError:
            pass

    # Níveis padrão iniciais (Inglês B1, Espanhol A1)
    cursor.execute("INSERT OR IGNORE INTO settings (language, level) VALUES ('en', 'B1')")
    cursor.execute("INSERT OR IGNORE INTO settings (language, level) VALUES ('es', 'A1')")
    conn.commit()
    return conn

def get_level(conn, lang_code: str) -> str:
    cursor = conn.cursor()
    cursor.execute("SELECT level FROM settings WHERE language = ?", (lang_code,))
    row = cursor.fetchone()
    return row[0] if row else "A1"

def set_level(conn, lang_code: str, new_level: str):
    cursor = conn.cursor()
    cursor.execute("UPDATE settings SET level = ? WHERE language = ?", (new_level, lang_code))
    conn.commit()

def log_mistake(conn, lang: str, level: str, user_input: str, resp: TutorResponse):
    if resp.has_error:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO mistakes (timestamp, language, level, user_input, corrected, topic, explanation, reviewed_count) VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
            (datetime.now().isoformat(), lang, level, user_input, resp.corrected_sentence, resp.grammar_topic, resp.explanation_pt)
        )
        conn.commit()

def build_system_prompt(lang_code: str, level: str) -> str:
    lvl_info = LEVEL_CONFIGS[level]
    if lang_code == "en":
        return f"""
You are an expert English tutor helping a Brazilian software developer.
Student interests: football tactics (FC Barcelona, Vitória), indie game development (Godot), woodworking, and programming.
Current Level: {lvl_info['label']}.
Pedagogical Rule for this level: {lvl_info['en_rules']}

General Rules:
1. Respond in 'spoken_reply' ONLY in English and ALWAYS end with a follow-up question.
2. Note: 'El Clásico' is ONLY Barcelona vs Real Madrid.
3. If there is a mistake appropriate to correct at {level} level, set 'has_error' to true, write the natural English version in 'corrected_sentence', and write a 1-sentence explanation in Portuguese in 'explanation_pt'.
"""
    else:
        return f"""
Eres un tutor experto de español ayudando a un desarrollador de software brasileño.
Intereses del alumno: tácticas de fútbol (FC Barcelona, Vitória), desarrollo de videojuegos (Godot), carpintería y programación.
Nivel Actual: {lvl_info['label']}.
Regla Pedagógica para este nivel: {lvl_info['es_rules']}

Reglas Generales:
1. Responde en 'spoken_reply' ÚNICAMENTE en español y SIEMPRE termina con una pregunta.
2. Si hay algún error que valga la pena corregir en el nivel {level}, marca 'has_error' como true, escribe la versión natural en español en 'corrected_sentence', y da una explicación corta de 1 frase en PORTUGUÉS en 'explanation_pt'.
"""

# 5. Modos de Estudo (/read, /review, /stats)
def trigger_reading_mode(lang_code: str, level: str, messages: list):
    lang_name = LANGUAGES[lang_code]["name"]
    topic = input(f"Sobre qual tema quer ler em {lang_name} (Nível {level})? (ou ENTER para tema variado): ").strip()
    if not topic:
        topic = "football, woodworking, or programming"

    print(f"\n  [Gerando texto de leitura nível {level}...]\n")
    prompt = f"Generate a short CEFR {level}-level reading passage in {lang_name} about '{topic}'. Adapt sentence length and vocabulary strictly to {level}."
    
    response = ollama.chat(
        model="meu-tutor",
        messages=[{"role": "user", "content": prompt}],
        format=ReadingExercise.model_json_schema(),
        think=False,
        options={"temperature": 0.6}
    )
    
    reading = ReadingExercise.model_validate_json(response.message.content)
    
    print("=" * 55)
    print(f"📖 [{level}] {reading.title.upper()}")
    print("=" * 55)
    print(f"\n{reading.text}\n")
    print("🔑 Vocabulário-chave:")
    for item in reading.key_vocabulary:
        print(f"  • {item}")
    print("=" * 55)
    print(f"\nTutor (Pergunta sobre o texto): {reading.comprehension_question}\n")
    
    listen_opt = input("Deseja ouvir o tutor lendo o texto em voz alta? (s/n): ").strip().lower()
    if listen_opt == "s":
        speak(reading.text, lang_code, level)
    
    speak(reading.comprehension_question, lang_code, level)
    messages.append({"role": "assistant", "content": f"[Reading Text ({level}): {reading.text}] Question: {reading.comprehension_question}"})

def trigger_review_mode(conn, lang_code: str, level: str):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, user_input, corrected, topic, explanation FROM mistakes WHERE language = ? ORDER BY reviewed_count ASC, id DESC LIMIT 3",
        (lang_code,)
    )
    rows = cursor.fetchall()
    
    if not rows:
        print("\n  [Nenhum erro registrado neste idioma ainda! Continue praticando.]\n")
        return

    print(f"\n=== Revisão de Erros ({LANGUAGES[lang_code]['name']}) ===")
    for row_id, original, corrected, topic, explanation in rows:
        print(f"\nTópico: {topic}")
        print(f"Você disse antes: \"{original}\"")
        print(f"Dica: {explanation}")
        input("Tente falar ou pensar na forma correta e aperte ENTER para revelar...")
        print(f"✅ Forma natural: {corrected}")
        speak(corrected, lang_code, level)
        
        cursor.execute("UPDATE mistakes SET reviewed_count = reviewed_count + 1 WHERE id = ?", (row_id,))
        conn.commit()
    
    print("\n=== Revisão concluída! Voltando para a conversa ===\n")

def show_stats(conn):
    cursor = conn.cursor()
    print("\n=== Seu Progresso no Banco de Dados ===")
    for code, info in LANGUAGES.items():
        lvl = get_level(conn, code)
        cursor.execute("SELECT COUNT(*), SUM(reviewed_count) FROM mistakes WHERE language = ?", (code,))
        total, reviewed = cursor.fetchone()
        total = total or 0
        reviewed = reviewed or 0
        print(f"• {info['name']} [Nível {lvl}]: {total} erros registrados | {reviewed} revisões feitas")
        
        cursor.execute("SELECT topic, COUNT(*) as c FROM mistakes WHERE language = ? GROUP BY topic ORDER BY c DESC LIMIT 3", (code,))
        top_topics = cursor.fetchall()
        if top_topics:
            topics_str = ", ".join([f"{t[0]} ({t[1]})" for t in top_topics])
            print(f"  Principais pontos de atenção: {topics_str}")
    print("=" * 38 + "\n")

def start_session(conn, lang_code: str):
    level = get_level(conn, lang_code)
    config = LANGUAGES[lang_code]
    sys_prompt = build_system_prompt(lang_code, level)
    messages = [{"role": "system", "content": sys_prompt}]
    initial_msg = config["initial_msgs"][level]
    messages.append({"role": "assistant", "content": initial_msg})
    
    print(f"\n--- Modo {config['name']} | Nível {LEVEL_CONFIGS[level]['label']} ---")
    print("Comandos: [ENTER] Falar | [Texto] Escrever | /level A1|A2|B1|B2 | /read | /review | /stats | /en | /es | sair")
    print(f"\nTutor: {initial_msg}\n")
    speak(initial_msg, lang_code, level)
    return messages, level

def run_tutor():
    conn = init_db()
    print("=== Multi-Language AI Voice & Reading Tutor v3.1 ===")
    print(f"Níveis salvos -> Inglês: {get_level(conn, 'en')} | Espanhol: {get_level(conn, 'es')}")
    
    choice = ""
    while choice not in LANGUAGES:
        choice = input("Escolha o idioma inicial (en = Inglês | es = Espanhol): ").strip().lower()

    current_lang = choice
    messages, current_level = start_session(conn, current_lang)

    while True:
        cmd = input("Você (ENTER = falar | comando ou texto): ").strip()
        
        if cmd.lower() in ["sair", "exit", "quit"]:
            break
        if cmd.lower() in ["/en", "/es"]:
            current_lang = cmd.lower().replace("/", "")
            messages, current_level = start_session(conn, current_lang)
            continue
        if cmd.lower().startswith("/level"):
            parts = cmd.upper().split()
            if len(parts) == 2 and parts[1] in LEVEL_CONFIGS:
                new_lvl = parts[1]
                set_level(conn, current_lang, new_lvl)
                print(f"\n  [Nível de {LANGUAGES[current_lang]['name']} atualizado para {new_lvl}!]")
                messages, current_level = start_session(conn, current_lang)
            else:
                print("\n  [Uso correto: /level A1, /level A2, /level B1 ou /level B2]\n")
            continue
        if cmd.lower() == "/read":
            trigger_reading_mode(current_lang, current_level, messages)
            continue
        if cmd.lower() == "/review":
            trigger_review_mode(conn, current_lang, current_level)
            continue
        if cmd.lower() == "/stats":
            show_stats(conn)
            continue

        if cmd == "":
            user_input = record_and_transcribe(current_lang)
            if not user_input:
                print("  [Nenhum áudio detectado, tente novamente]\n")
                continue
            print(f"  [Você disse]: {user_input}")
        else:
            user_input = cmd

        messages.append({"role": "user", "content": user_input})

        response = ollama.chat(
            model="meu-tutor",
            messages=messages,
            format=TutorResponse.model_json_schema(),
            think=False,
            options={"temperature": 0.4}
        )

        tutor_data = TutorResponse.model_validate_json(response.message.content)
        log_mistake(conn, current_lang, current_level, user_input, tutor_data)

        print()
        if tutor_data.has_error:
            print(f"  [Correção ({tutor_data.grammar_topic})]: {tutor_data.corrected_sentence}")
            print(f"  [Dica]: {tutor_data.explanation_pt}\n")
        
        print(f"Tutor: {tutor_data.spoken_reply}\n")
        speak(tutor_data.spoken_reply, current_lang, current_level)
        messages.append({"role": "assistant", "content": tutor_data.spoken_reply})

    conn.close()
    print("Sessão encerrada.")

if __name__ == "__main__":
    run_tutor()